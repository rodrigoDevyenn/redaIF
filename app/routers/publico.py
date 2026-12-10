from fastapi import APIRouter, Response

from app.routers.deps import Db
from app.schemas.correcao import ParecerPublicoOut
from app.services import redacao_service, relatorio_service

router = APIRouter(prefix="/publico/pareceres", tags=["Link do aluno (sem login)"])


@router.get("/{token}", summary="Parecer em PDF, aberto pelo aluno")
def parecer_pdf(token: str, db: Db):
    pdf = relatorio_service.parecer_pdf(redacao_service.obter_por_link(db, token))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'inline; filename="parecer.pdf"', "Cache-Control": "no-store",
    })


@router.get("/{token}/dados", response_model=ParecerPublicoOut, summary="O mesmo parecer em JSON")
def parecer_json(token: str, db: Db):
    return relatorio_service.parecer_publico(redacao_service.obter_por_link(db, token))
