from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import StatusLote


class CriterioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    nome: str
    nota_maxima: float


class TipoRedacaoOut(BaseModel):
    codigo: str
    nome: str
    versao_rubrica: str
    nota_maxima: float
    formatos: list[str]
    tamanho_max_mb: int
    exige_tema: bool
    criterios: list[CriterioOut]


class LoteCreate(BaseModel):
    turma_id: int
    tipo_redacao: str = Field(examples=["enem"], description="Código de GET /tipos-redacao")
    tema: str | None = Field(
        default=None, min_length=5, max_length=500,
        examples=["Desafios para a valorização da herança africana no Brasil"],
    )
    textos_motivadores: list[Annotated[str, Field(min_length=1, max_length=10_000)]] = Field(
        default=[], max_length=10
    )


class LoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    turma_id: int
    tipo_redacao: str
    tema: str | None
    textos_motivadores: list[str]
    status: StatusLote
    criado_em: datetime


class ProgressoOut(BaseModel):
    lote_id: int
    status: StatusLote
    total: int
    concluidas: int
    falhas: int
    pendentes: int
    percentual: float
    tempo_estimado_segundos: int | None = Field(
        description="Vazio enquanto não houver redações corrigidas para calcular a média"
    )
