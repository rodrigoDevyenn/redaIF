from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, Response, UploadFile, status

from app.core.enums import StatusLote, StatusRedacao
from app.routers.deps import Db, ProfessorLogado
from app.schemas.lote import LoteCreate, LoteOut, ProgressoOut
from app.schemas.redacao import CompartilharIn, LinkOut, RedacaoOut
from app.services import lote_service as service
from app.services import processamento_service, redacao_service, relatorio_service

router = APIRouter(prefix="/lotes", tags=["Lotes"])


@router.post("", response_model=LoteOut, status_code=status.HTTP_201_CREATED)
def criar(dados: LoteCreate, db: Db, professor: ProfessorLogado):
    return service.criar(db, professor.id, dados)


@router.get("", response_model=list[LoteOut])
def listar(
    db: Db, professor: ProfessorLogado,
    turma_id: int | None = None,
    status: StatusLote | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 20,
    pular: Annotated[int, Query(ge=0)] = 0,
):
    return service.listar(db, professor.id, turma_id, status, limite, pular)


@router.get("/{lote_id}", response_model=LoteOut)
def obter(lote_id: int, db: Db, professor: ProfessorLogado):
    return service.obter(db, professor.id, lote_id)


@router.delete(
    "/{lote_id}", status_code=status.HTTP_204_NO_CONTENT,
    summary="Excluir lote com redações, correções e arquivos",
)
def remover(lote_id: int, db: Db, professor: ProfessorLogado):
    service.remover(db, professor.id, lote_id)


@router.post(
    "/{lote_id}/redacoes", response_model=list[RedacaoOut], status_code=status.HTTP_201_CREATED,
    summary="Enviar redações (até 50 arquivos)",
)
def enviar_redacoes(
    lote_id: int, arquivos: list[UploadFile], db: Db, professor: ProfessorLogado
):
    limite = redacao_service.limite_de_upload(db, professor.id, lote_id, len(arquivos))
    # Lê 1 byte além do limite: basta para o service recusar sem carregar um arquivo enorme
    lidos = [(a.filename or "arquivo", a.file.read(limite + 1)) for a in arquivos]
    return redacao_service.enviar(db, professor.id, lote_id, lidos)


@router.get("/{lote_id}/redacoes", response_model=list[RedacaoOut])
def listar_redacoes(
    lote_id: int, db: Db, professor: ProfessorLogado, status: StatusRedacao | None = None
):
    return service.listar_redacoes(db, professor.id, lote_id, status)


@router.post(
    "/{lote_id}/processar", response_model=LoteOut, status_code=status.HTTP_202_ACCEPTED,
    summary="Iniciar a correção (ou repetir as que deram erro)",
)
def processar(lote_id: int, tarefas: BackgroundTasks, db: Db, professor: ProfessorLogado):
    lote = service.iniciar_processamento(db, professor.id, lote_id)
    tarefas.add_task(processamento_service.processar_lote, lote_id)
    return lote


@router.get("/{lote_id}/progresso", response_model=ProgressoOut)
def progresso(lote_id: int, db: Db, professor: ProfessorLogado):
    return service.progresso(db, professor.id, lote_id)


@router.get("/{lote_id}/pareceres.pdf", summary="Todos os pareceres em um PDF, em ordem alfabética")
def pareceres_pdf(lote_id: int, db: Db, professor: ProfessorLogado):
    pdf = relatorio_service.pareceres_lote_pdf(db, professor.id, lote_id)
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="pareceres_lote_{lote_id}.pdf"'
    })


@router.get("/{lote_id}/relatorio.csv", summary="Notas do lote em CSV")
def relatorio_csv(lote_id: int, db: Db, professor: ProfessorLogado):
    conteudo = relatorio_service.lote_csv(db, professor.id, lote_id)
    return Response(conteudo, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="notas_lote_{lote_id}.csv"'
    })


@router.post(
    "/{lote_id}/compartilhar", response_model=list[LinkOut],
    summary="Gerar um link por redação corrigida",
)
def compartilhar(lote_id: int, dados: CompartilharIn, db: Db, professor: ProfessorLogado):
    redacoes = service.listar_redacoes(db, professor.id, lote_id, None)
    return [redacao_service.compartilhar(db, r, dados.dias) for r in redacoes if r.correcao_atual]
