"""Dependências usadas pelas rotas: sessão do banco e professor logado."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models import Professor
from app.services import auth_service

Db = Annotated[Session, Depends(get_db)]

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")


def professor_atual(db: Db, token: Annotated[str, Depends(oauth2)]) -> Professor:
    return auth_service.professor_do_token(db, token)


ProfessorLogado = Annotated[Professor, Depends(professor_atual)]
