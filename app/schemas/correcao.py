from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import OrigemCorrecao


class NotaCriterioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    nome: str
    nota: float
    nota_maxima: float
    justificativa: str


class AnotacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo_criterio: str
    trecho: str
    posicao_inicio: int | None
    posicao_fim: int | None
    mensagem: str
    sugestao: str


class CorrecaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    redacao_id: int
    versao: int
    origem: OrigemCorrecao
    modelo: str
    versao_rubrica: str
    nota_total: float
    nota_maxima: float
    zerada: bool
    motivo_zero: str | None
    comentario_geral: str
    criterios: list[NotaCriterioOut]
    anotacoes: list[AnotacaoOut]
    criado_em: datetime


class NotaRevisada(BaseModel):
    codigo: str = Field(examples=["C1"])
    nota: float = Field(ge=0, examples=[160])
    justificativa: str | None = Field(default=None, min_length=1, max_length=5000)


class RevisaoIn(BaseModel):
    """Só o que mudou. Critérios não enviados continuam como estavam."""

    criterios: list[NotaRevisada] = []
    comentario_geral: str | None = Field(default=None, min_length=1, max_length=10_000)


class ParecerPublicoOut(BaseModel):
    """O que o aluno vê pelo link: sem ids internos e sem dados de processamento."""

    aluno: str | None
    instituicao: str
    campus: str
    disciplina: str
    turma: str
    tema: str | None
    nota_total: float
    nota_maxima: float
    motivo_zero: str | None
    comentario_geral: str
    criterios: list[NotaCriterioOut]
    anotacoes: list[AnotacaoOut]
