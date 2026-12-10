from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.routers.deps import Db, ProfessorLogado
from app.schemas.auth import ProfessorCreate, ProfessorOut, TokenOut
from app.services import auth_service as service

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/cadastro", response_model=ProfessorOut, status_code=status.HTTP_201_CREATED)
def cadastrar(dados: ProfessorCreate, db: Db):
    return service.cadastrar(db, dados)


@router.post("/login", response_model=TokenOut, summary="Entrar (username = e-mail)")
def entrar(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Db):
    return TokenOut(access_token=service.entrar(db, form.username, form.password))


@router.get("/eu", response_model=ProfessorOut, summary="Professor logado")
def eu(professor: ProfessorLogado):
    return professor
