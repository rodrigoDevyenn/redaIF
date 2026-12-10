"""Entidades. Importar todas aqui registra as tabelas para o ORM e para o Alembic."""

from app.models.correcao import Anotacao, Correcao, NotaCriterio
from app.models.lote import Lote
from app.models.professor import Professor
from app.models.redacao import Redacao
from app.models.turma import Aluno, Turma

__all__ = [
    "Aluno", "Anotacao", "Correcao", "Lote", "NotaCriterio", "Professor", "Redacao", "Turma",
]
