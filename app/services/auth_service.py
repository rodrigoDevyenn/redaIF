from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AcessoNegado, CredenciaisInvalidas, RegraViolada
from app.core.security import (
    conferir_senha, criar_token_acesso, gerar_hash_senha, ler_token_acesso,
)
from app.models import Professor
from app.schemas.auth import ProfessorCreate


def cadastrar(db: Session, dados: ProfessorCreate) -> Professor:
    if not settings.permitir_cadastro:
        raise AcessoNegado("O cadastro de novos professores está fechado.")
    professor = Professor(
        nome=dados.nome, email=dados.email.lower(), senha_hash=gerar_hash_senha(dados.senha)
    )
    db.add(professor)
    try:
        db.commit()
    except IntegrityError as erro:
        db.rollback()
        raise RegraViolada("E-mail já cadastrado.") from erro
    return professor


def entrar(db: Session, email: str, senha: str) -> str:
    professor = db.scalar(select(Professor).where(Professor.email == email.strip().lower()))
    if professor is None or not conferir_senha(senha, professor.senha_hash):
        raise CredenciaisInvalidas("E-mail ou senha incorretos.")
    return criar_token_acesso(professor.id)


def professor_do_token(db: Session, token: str) -> Professor:
    professor = db.get(Professor, ler_token_acesso(token))
    if professor is None:
        raise CredenciaisInvalidas("Token inválido ou expirado.")
    return professor
