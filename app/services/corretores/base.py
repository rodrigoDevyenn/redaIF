"""Contrato comum a todos os tipos de redação."""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

PDF = "application/pdf"
JPG = "image/jpeg"
PNG = "image/png"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass(frozen=True)
class Contexto:
    """Tudo que um corretor recebe. Não tem banco, HTTP nem dados do aluno."""

    texto: str
    tema: str | None = None
    textos_motivadores: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Criterio:
    codigo: str
    nome: str
    nota_maxima: float
    orientacao: str  # como avaliar; vai para a IA


# ---- O que o avaliador (IA ou local) devolve. O Pydantic valida a resposta da IA. ----

class CriterioAvaliado(BaseModel):
    codigo: str
    nota: float
    justificativa: str


class AnotacaoAvaliada(BaseModel):
    codigo_criterio: str
    trecho: str = Field(description="Cópia exata de um trecho curto do texto")
    mensagem: str = Field(description="Qual é o problema")
    sugestao: str = Field(description="Como corrigir")


class Avaliacao(BaseModel):
    motivo_zero: str | None = Field(
        description="Código de um dos motivos de nota zero, ou null se nenhum se aplica"
    )
    criterios: list[CriterioAvaliado]
    anotacoes: list[AnotacaoAvaliada]
    comentario_geral: str


@dataclass
class Resultado:
    criterios: list[CriterioAvaliado]
    anotacoes: list[AnotacaoAvaliada]
    comentario_geral: str
    modelo: str
    motivo_zero: str | None = None
    tokens_entrada: int = 0
    tokens_saida: int = 0


def _sem_regra(ctx: Contexto):
    return None


@dataclass(frozen=True)
class TipoRedacao:
    codigo: str
    nome: str
    versao_rubrica: str
    criterios: tuple[Criterio, ...]
    formatos: frozenset[str]
    tamanho_max_mb: int
    instrucoes: str
    exige_tema: bool = False
    passo_nota: float | None = None  # ENEM: notas só de 40 em 40
    motivos_zero: dict[str, str] = field(default_factory=dict)  # avaliados pela IA
    # Regras sem IA:
    verificar_zero: Callable[[Contexto], str | None] = _sem_regra
    avaliar_por_regra: Callable[[Contexto], CriterioAvaliado | None] = _sem_regra

    @property
    def nota_maxima(self) -> float:
        return round(sum(c.nota_maxima for c in self.criterios), 2)

    def criterio(self, codigo: str) -> Criterio | None:
        return next((c for c in self.criterios if c.codigo == codigo), None)

    def nota_valida(self, codigo: str, nota: float) -> bool:
        criterio = self.criterio(codigo)
        if criterio is None or not 0 <= nota <= criterio.nota_maxima:
            return False
        return self.passo_nota is None or nota % self.passo_nota == 0


def normalizar(texto: str) -> str:
    """Minúsculas e sem acento, para comparar textos."""
    sem_acento = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def palavras(texto: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalizar(texto))
