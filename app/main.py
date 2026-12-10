import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError

from app.core import exceptions as erros
from app.core.config import settings
from app.routers import auth, correcoes, lotes, publico, redacoes, tipos_redacao, turmas
from app.services.processamento_service import recuperar_interrompidos

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    try:
        recuperar_interrompidos()
    except DBAPIError:
        logger.error("Banco sem tabelas ou fora do ar. Confira o .env e rode: alembic upgrade head")
    yield


app = FastAPI(
    title=settings.app_name,
    description="Correção de redações do ENEM e de TCCs: upload em lote, notas por critério, "
                "revisão do professor e pareceres.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,  # quem PODE
    allow_methods=["*"],
    allow_headers=["*"],
)

# Os services lançam erros de domínio; só aqui eles viram status HTTP
STATUS_HTTP = {
    erros.CredenciaisInvalidas: 401,
    erros.AcessoNegado: 403,
    erros.NaoEncontrado: 404,
    erros.RegraViolada: 409,
    erros.ArquivoGrande: 413,
    erros.FormatoNaoAceito: 415,
    erros.DadosInvalidos: 422,
}


@app.exception_handler(erros.ErroDominio)
def tratar_erro_dominio(request: Request, erro: erros.ErroDominio) -> JSONResponse:
    status = STATUS_HTTP.get(type(erro), 500)
    cabecalhos = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse({"detail": erro.mensagem}, status_code=status, headers=cabecalhos)


for modulo in (auth, turmas, tipos_redacao, lotes, redacoes, correcoes, publico):
    app.include_router(modulo.router)
# Sem create_all(): quem cria tabela é a MIGRAÇÃO


@app.get("/", tags=["Status"], summary="API no ar")
def raiz():
    return {"mensagem": f"{settings.app_name} no ar!", "corretor": settings.corretor, "docs": "/docs"}
