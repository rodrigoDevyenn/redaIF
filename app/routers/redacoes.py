from fastapi import APIRouter, BackgroundTasks, Response, status
from fastapi.responses import FileResponse

from app.routers.deps import Db, ProfessorLogado
from app.schemas.correcao import CorrecaoOut
from app.schemas.redacao import (
    CompartilharIn, LinkOut, RedacaoDetalhe, RedacaoUpdate, ReprocessarIn,
)
from app.services import arquivo_service, correcao_service, processamento_service, relatorio_service
from app.services import redacao_service as service

router = APIRouter(prefix="/redacoes", tags=["Redações"])


@router.get("/{redacao_id}", response_model=RedacaoDetalhe)
def obter(redacao_id: int, db: Db, professor: ProfessorLogado):
    return service.obter(db, professor.id, redacao_id)


@router.patch(
    "/{redacao_id}", response_model=RedacaoDetalhe, summary="Vincular aluno ou corrigir o texto lido"
)
def atualizar(redacao_id: int, dados: RedacaoUpdate, db: Db, professor: ProfessorLogado):
    return service.atualizar(db, professor.id, redacao_id, dados)


@router.delete("/{redacao_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover(redacao_id: int, db: Db, professor: ProfessorLogado):
    service.remover(db, professor.id, redacao_id)


@router.post(
    "/{redacao_id}/reprocessar", response_model=RedacaoDetalhe,
    status_code=status.HTTP_202_ACCEPTED,
)
def reprocessar(
    redacao_id: int, dados: ReprocessarIn, tarefas: BackgroundTasks, db: Db,
    professor: ProfessorLogado,
):
    redacao = service.iniciar_reprocessamento(db, professor.id, redacao_id)
    tarefas.add_task(processamento_service.reprocessar_redacao, redacao_id, dados.etapa)
    return redacao


@router.get("/{redacao_id}/arquivo", summary="Baixar o arquivo original")
def arquivo(redacao_id: int, db: Db, professor: ProfessorLogado):
    redacao = service.obter(db, professor.id, redacao_id)
    return FileResponse(
        arquivo_service.caminho(redacao.chave_arquivo),
        media_type=redacao.tipo_mime, filename=redacao.nome_arquivo,
    )


@router.get("/{redacao_id}/correcao", response_model=CorrecaoOut, summary="Correção atual")
def correcao(redacao_id: int, db: Db, professor: ProfessorLogado):
    return correcao_service.atual(service.obter(db, professor.id, redacao_id))


@router.get(
    "/{redacao_id}/correcoes", response_model=list[CorrecaoOut], summary="Histórico de versões"
)
def correcoes(redacao_id: int, db: Db, professor: ProfessorLogado):
    return service.obter(db, professor.id, redacao_id).correcoes


@router.get("/{redacao_id}/parecer.pdf", summary="Parecer individual em PDF")
def parecer_pdf(redacao_id: int, db: Db, professor: ProfessorLogado):
    pdf = relatorio_service.parecer_pdf(service.obter(db, professor.id, redacao_id))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="parecer_{redacao_id}.pdf"'
    })


@router.post(
    "/{redacao_id}/compartilhar", response_model=LinkOut, summary="Gerar link para o aluno"
)
def compartilhar(redacao_id: int, dados: CompartilharIn, db: Db, professor: ProfessorLogado):
    return service.compartilhar(db, service.obter(db, professor.id, redacao_id), dados.dias)


@router.delete(
    "/{redacao_id}/compartilhar", status_code=status.HTTP_204_NO_CONTENT, summary="Revogar o link"
)
def revogar_link(redacao_id: int, db: Db, professor: ProfessorLogado):
    service.revogar_link(db, professor.id, redacao_id)
