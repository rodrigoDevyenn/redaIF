from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import EtapaProcessamento, StatusRedacao
from app.schemas.turma import AlunoOut


class RedacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lote_id: int
    nome_arquivo: str
    aluno: AlunoOut | None
    status: StatusRedacao
    nota_total: float | None
    requer_revisao: bool
    mensagem_erro: str | None


class RedacaoDetalhe(RedacaoOut):
    texto_extraido: str | None
    confianca_extracao: float | None
    criado_em: datetime


class RedacaoUpdate(BaseModel):
    aluno_id: int | None = None
    texto_extraido: str | None = Field(
        default=None, max_length=1_000_000,
        description="Corrige o texto lido do arquivo. Depois, reprocesse com etapa=correcao.",
    )


class ReprocessarIn(BaseModel):
    etapa: EtapaProcessamento


class CompartilharIn(BaseModel):
    dias: int = Field(default=30, ge=1, le=365)


class LinkOut(BaseModel):
    redacao_id: int
    aluno: str | None
    url: str
    expira_em: datetime
