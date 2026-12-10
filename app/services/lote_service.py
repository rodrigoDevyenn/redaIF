from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.enums import StatusLote, StatusRedacao
from app.core.exceptions import NaoEncontrado, RegraViolada
from app.models import Lote, Redacao, Turma
from app.schemas.lote import LoteCreate, ProgressoOut
from app.services import arquivo_service, turma_service
from app.services.corretores import obter_tipo


def criar(db: Session, professor_id: int, dados: LoteCreate) -> Lote:
    turma_service.obter(db, professor_id, dados.turma_id)
    tipo = obter_tipo(dados.tipo_redacao)
    if tipo.exige_tema and not dados.tema:
        raise RegraViolada(f"{tipo.nome} exige o tema da proposta.")
    lote = Lote(**dados.model_dump())
    db.add(lote)
    db.commit()
    return lote


def listar(
    db: Session, professor_id: int, turma_id: int | None, status: StatusLote | None,
    limite: int, pular: int,
) -> list[Lote]:
    q = select(Lote).join(Turma).where(Turma.professor_id == professor_id)
    if turma_id is not None:
        q = q.where(Lote.turma_id == turma_id)
    if status is not None:
        q = q.where(Lote.status == status)
    return list(db.scalars(q.order_by(Lote.id.desc()).limit(limite).offset(pular)))


def obter(db: Session, professor_id: int, lote_id: int) -> Lote:
    q = select(Lote).join(Turma).where(Lote.id == lote_id, Turma.professor_id == professor_id)
    lote = db.scalar(q)
    if lote is None:
        raise NaoEncontrado("Lote não encontrado.")
    return lote


def remover(db: Session, professor_id: int, lote_id: int) -> None:
    """Apaga o lote com redações, correções e arquivos."""
    lote = obter(db, professor_id, lote_id)
    em_analise = any(r.status == StatusRedacao.EM_ANALISE for r in lote.redacoes)
    if lote.status == StatusLote.PROCESSANDO or em_analise:
        raise RegraViolada("O lote está em processamento. Aguarde terminar.")
    chaves = [r.chave_arquivo for r in lote.redacoes]
    db.delete(lote)
    db.commit()
    for chave in chaves:
        arquivo_service.apagar(chave)


def listar_redacoes(
    db: Session, professor_id: int, lote_id: int, status: StatusRedacao | None
) -> list[Redacao]:
    obter(db, professor_id, lote_id)
    q = select(Redacao).where(Redacao.lote_id == lote_id).order_by(Redacao.id)
    if status is not None:
        q = q.where(Redacao.status == status)
    return list(db.scalars(
        q.options(selectinload(Redacao.aluno), selectinload(Redacao.correcoes))
    ))


def iniciar_processamento(db: Session, professor_id: int, lote_id: int) -> Lote:
    """Reserva o lote. Serve para a primeira vez e para repetir só as que deram erro."""
    lote = obter(db, professor_id, lote_id)
    if not lote.redacoes:
        raise RegraViolada("Envie pelo menos uma redação antes de processar.")

    # UPDATE com condição: dois cliques ao mesmo tempo não processam o lote em dobro
    reservado = db.execute(
        update(Lote)
        .where(
            Lote.id == lote_id,
            Lote.status.in_([StatusLote.CRIADO, StatusLote.CONCLUIDO_COM_ERROS]),
        )
        .values(status=StatusLote.PROCESSANDO)
    )
    if reservado.rowcount == 0:
        db.rollback()
        raise RegraViolada("O lote já está em processamento ou já foi concluído.")
    db.execute(
        update(Redacao)
        .where(Redacao.lote_id == lote_id, Redacao.status == StatusRedacao.ERRO)
        .values(status=StatusRedacao.ENVIADO, mensagem_erro=None)
    )
    db.commit()
    return lote


def progresso(db: Session, professor_id: int, lote_id: int) -> ProgressoOut:
    lote = obter(db, professor_id, lote_id)
    total, concluidas, falhas = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(case((Redacao.status == StatusRedacao.CONCLUIDO, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Redacao.status == StatusRedacao.ERRO, 1), else_=0)), 0),
        ).where(Redacao.lote_id == lote_id)
    ).one()
    pendentes = total - concluidas - falhas

    # Estimativa: duração média das últimas 50 redações do mesmo tipo
    ultimas = (
        select(Redacao.tempo_processamento_ms)
        .join(Lote)
        .where(
            Lote.tipo_redacao == lote.tipo_redacao,
            Redacao.status == StatusRedacao.CONCLUIDO,
            Redacao.tempo_processamento_ms.is_not(None),
        )
        .order_by(Redacao.id.desc())
        .limit(50)
        .subquery()
    )
    media_ms = db.scalar(select(func.avg(ultimas.c.tempo_processamento_ms)))
    estimado = None
    if pendentes == 0:
        estimado = 0
    elif media_ms is not None:
        estimado = round(pendentes * float(media_ms) / 1000 / settings.redacoes_em_paralelo)

    return ProgressoOut(
        lote_id=lote.id, status=lote.status, total=total, concluidas=concluidas, falhas=falhas,
        pendentes=pendentes,
        percentual=round(100 * (concluidas + falhas) / total, 1) if total else 0.0,
        tempo_estimado_segundos=estimado,
    )
