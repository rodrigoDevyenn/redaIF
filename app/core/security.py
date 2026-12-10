import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

from app.core.config import settings
from app.core.exceptions import CredenciaisInvalidas

ALGORITMO = "HS256"
_hasher = PasswordHasher()


def gerar_hash_senha(senha: str) -> str:
    return _hasher.hash(senha)


def conferir_senha(senha: str, senha_hash: str) -> bool:
    try:
        return _hasher.verify(senha_hash, senha)
    except (Argon2Error, InvalidHashError):
        return False


def criar_token_acesso(professor_id: int) -> str:
    expira = datetime.now(UTC) + timedelta(minutes=settings.token_minutos)
    return jwt.encode({"sub": str(professor_id), "exp": expira}, settings.secret_key, ALGORITMO)


def ler_token_acesso(token: str) -> int:
    try:
        dados = jwt.decode(
            token, settings.secret_key, [ALGORITMO], options={"require": ["sub", "exp"]}
        )
        return int(dados["sub"])
    except (jwt.InvalidTokenError, ValueError) as erro:
        raise CredenciaisInvalidas("Token inválido ou expirado.") from erro


def criar_token_link() -> tuple[str, str]:
    """Devolve (token, hash). O token vai para o aluno; só o hash fica no banco."""
    token = secrets.token_urlsafe(32)
    return token, hash_token_link(token)


def hash_token_link(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
