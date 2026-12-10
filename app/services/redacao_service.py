import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import StatusLote, StatusRedacao
from app.core.exceptions import (
    ArquivoGrande, FormatoNaoAceito, NaoEncontrado, RegraViolada,
)
from app.core.security import criar_token_link, hash_token_link
from app.models import Aluno, Lote, Redacao, Turma
from app.schemas.redacao import LinkOut, RedacaoUpdate
from app.services import arquivo_service, lote_service
from app.services.corretores import obter_tipo
from app.services.corretores.base import palavras
from app.services.extracao_service import detectar_tipo

MAX_ARQUIVOS = 50


def _conferir_lote_aberto(lote: Lote) -> None:
    if lote.status != StatusLote.CRIADO:
        raise RegraViolada("O lote já foi processado. Crie um novo lote para enviar mais redações.")


def limite_de_upload(db: Session, professor_id: int, lote_id: int, quantidade: int) -> int:
    """Confere o lote antes de ler os arquivos e devolve o tamanho máximo, em bytes."""
    lote = lote_service.obter(db, professor_id, lote_id)
    _conferir_lote_aberto(lote)
    if quantidade > MAX_ARQUIVOS:
        raise ArquivoGrande(f"Envie no máximo {MAX_ARQUIVOS} arquivos por vez.")
    return obter_tipo(lote.tipo_redacao).tamanho_max_mb * 1024 * 1024


def enviar(
    db: Session, professor_id: int, lote_id: int, arquivos: list[tuple[str, bytes]]
) -> list[Redacao]:
    """Tudo ou nada: se um arquivo for recusado, nenhum é gravado."""
    lote = lote_service.obter(db, professor_id, lote_id)
    _conferir_lote_aberto(lote)
    tipo = obter_tipo(lote.tipo_redacao)
    hashes = {r.sha256 for r in lote.redacoes}

    redacoes: list[tuple[Redacao, bytes]] = []
    for nome, dados in arquivos:
        if len(dados) > tipo.tamanho_max_mb * 1024 * 1024:
            raise ArquivoGrande(f"{nome}: acima de {tipo.tamanho_max_mb} MB.")
        mime = detectar_tipo(dados)
        if mime not in tipo.formatos:
            aceitos = ", ".join(sorted(arquivo_service.EXTENSOES[f].upper() for f in tipo.formatos))
            raise FormatoNaoAceito(f"{nome}: formato não aceito. Envie {aceitos}.")
        sha256 = hashlib.sha256(dados).hexdigest()
        if sha256 in hashes:
            raise RegraViolada(f"{nome}: arquivo repetido neste lote.")
        hashes.add(sha256)
        aluno = identificar_aluno(nome, lote.turma.alunos)
        redacoes.append((Redacao(
            lote_id=lote.id, aluno_id=aluno.id if aluno else None, nome_arquivo=nome[:255],
            tipo_mime=mime, tamanho_bytes=len(dados), sha256=sha256,
        ), dados))

    try:
        for redacao, dados in redacoes:
            redacao.chave_arquivo = arquivo_service.salvar(lote.id, dados, redacao.tipo_mime)
            db.add(redacao)
        db.commit()
    except Exception as erro:
        db.rollback()
        for redacao, _ in redacoes:
            if redacao.chave_arquivo:
                arquivo_service.apagar(redacao.chave_arquivo)
        if isinstance(erro, IntegrityError):
            raise RegraViolada("Arquivo repetido neste lote.") from erro
        raise
    return [redacao for redacao, _ in redacoes]


def identificar_aluno(nome_arquivo: str, alunos: list[Aluno]) -> Aluno | None:
    """redacao_joao_silva.pdf -> João Pedro da Silva. Na dúvida, não vincula ninguém."""
    partes = set(palavras(Path(nome_arquivo).stem)) - {"redacao", "tcc", "enem"}
    por_matricula = [a for a in alunos if a.matricula and "".join(palavras(a.matricula)) in partes]
    if len(por_matricula) == 1:
        return por_matricula[0]
    nomes = {p for p in partes if not p.isdigit()}
    if len(nomes) < 2:
        return None
    por_nome = [a for a in alunos if nomes <= set(palavras(a.nome))]
    return por_nome[0] if len(por_nome) == 1 else None


def obter(db: Session, professor_id: int, redacao_id: int) -> Redacao:
    q = (
        select(Redacao).join(Lote).join(Turma)
        .where(Redacao.id == redacao_id, Turma.professor_id == professor_id)
    )
    redacao = db.scalar(q)
    if redacao is None:
        raise NaoEncontrado("Redação não encontrada.")
    return redacao


def _conferir_livre(redacao: Redacao) -> None:
    if (redacao.status == StatusRedacao.EM_ANALISE
            or redacao.lote.status == StatusLote.PROCESSANDO):
        raise RegraViolada("A redação está em processamento. Aguarde terminar.")


def atualizar(db: Session, professor_id: int, redacao_id: int, dados: RedacaoUpdate) -> Redacao:
    redacao = obter(db, professor_id, redacao_id)
    _conferir_livre(redacao)
    enviados = dados.model_dump(exclude_unset=True)
    if "aluno_id" in enviados:
        aluno_id = enviados["aluno_id"]
        if aluno_id is not None and aluno_id not in {a.id for a in redacao.lote.turma.alunos}:
            raise NaoEncontrado("Aluno não encontrado nesta turma.")
        redacao.aluno_id = aluno_id
    if enviados.get("texto_extraido") is not None:
        redacao.texto_extraido = enviados["texto_extraido"].strip()
        redacao.confianca_extracao = 1.0  # texto conferido por uma pessoa
    db.commit()
    return redacao


def remover(db: Session, professor_id: int, redacao_id: int) -> None:
    redacao = obter(db, professor_id, redacao_id)
    _conferir_livre(redacao)
    chave = redacao.chave_arquivo
    db.delete(redacao)
    db.commit()
    arquivo_service.apagar(chave)


def iniciar_reprocessamento(db: Session, professor_id: int, redacao_id: int) -> Redacao:
    redacao = obter(db, professor_id, redacao_id)
    _conferir_livre(redacao)
    reservada = db.execute(
        update(Redacao)
        .where(
            Redacao.id == redacao_id,
            Redacao.status.in_([StatusRedacao.CONCLUIDO, StatusRedacao.ERRO]),
        )
        .values(status=StatusRedacao.EM_ANALISE, mensagem_erro=None)
    )
    if reservada.rowcount == 0:
        db.rollback()
        raise RegraViolada("Processe o lote antes de reprocessar uma redação.")
    db.commit()
    return redacao


# ---- Compartilhamento com o aluno ----

def compartilhar(db: Session, redacao: Redacao, dias: int) -> LinkOut:
    """Gera um link novo. O link anterior da mesma redação deixa de funcionar."""
    if redacao.correcao_atual is None:
        raise RegraViolada("A redação ainda não tem correção para compartilhar.")
    token, redacao.link_hash = criar_token_link()
    redacao.link_expira_em = datetime.now(UTC) + timedelta(days=dias)
    expira_em = redacao.link_expira_em
    db.commit()
    return LinkOut(
        redacao_id=redacao.id,
        aluno=redacao.aluno.nome if redacao.aluno else None,
        url=f"{settings.url_publica.rstrip('/')}/publico/pareceres/{token}",
        expira_em=expira_em,
    )


def revogar_link(db: Session, professor_id: int, redacao_id: int) -> None:
    redacao = obter(db, professor_id, redacao_id)
    redacao.link_hash = redacao.link_expira_em = None
    db.commit()


def obter_por_link(db: Session, token: str) -> Redacao:
    q = select(Redacao).where(
        Redacao.link_hash == hash_token_link(token), Redacao.link_expira_em > datetime.now(UTC)
    )
    redacao = db.scalar(q)
    if redacao is None:
        raise NaoEncontrado("Link inválido ou expirado.")
    return redacao
