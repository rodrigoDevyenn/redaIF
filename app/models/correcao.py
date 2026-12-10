from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.redacao import Redacao


class Correcao(Base):
    """Uma versão da correção. Versões antigas nunca são alteradas nem apagadas."""

    __tablename__ = "correcoes"
    __table_args__ = (UniqueConstraint("redacao_id", "versao", name="uq_correcao_versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    redacao_id: Mapped[int] = mapped_column(ForeignKey("redacoes.id"), index=True)
    versao: Mapped[int]
    origem: Mapped[str] = mapped_column(String(20))
    modelo: Mapped[str] = mapped_column(String(60))  # quem corrigiu: modelo de IA ou "local"
    versao_rubrica: Mapped[str] = mapped_column(String(20))
    nota_total: Mapped[float]
    nota_maxima: Mapped[float]
    zerada: Mapped[bool] = mapped_column(default=False)
    motivo_zero: Mapped[str | None] = mapped_column(String(300))
    comentario_geral: Mapped[str] = mapped_column(Text)
    tokens_entrada: Mapped[int] = mapped_column(default=0)
    tokens_saida: Mapped[int] = mapped_column(default=0)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    redacao: Mapped["Redacao"] = relationship(back_populates="correcoes")
    criterios: Mapped[list["NotaCriterio"]] = relationship(
        cascade="all, delete-orphan", order_by="NotaCriterio.id"
    )
    anotacoes: Mapped[list["Anotacao"]] = relationship(
        cascade="all, delete-orphan", order_by="Anotacao.id"
    )


class NotaCriterio(Base):
    __tablename__ = "notas_criterios"

    id: Mapped[int] = mapped_column(primary_key=True)
    correcao_id: Mapped[int] = mapped_column(ForeignKey("correcoes.id"), index=True)
    codigo: Mapped[str] = mapped_column(String(30))
    nome: Mapped[str] = mapped_column(String(200))
    nota: Mapped[float]
    nota_maxima: Mapped[float]
    justificativa: Mapped[str] = mapped_column(Text)


class Anotacao(Base):
    """Trecho marcado na redação. As posições apontam para redacoes.texto_extraido."""

    __tablename__ = "anotacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    correcao_id: Mapped[int] = mapped_column(ForeignKey("correcoes.id"), index=True)
    codigo_criterio: Mapped[str] = mapped_column(String(30))
    trecho: Mapped[str] = mapped_column(Text)
    posicao_inicio: Mapped[int | None]
    posicao_fim: Mapped[int | None]
    mensagem: Mapped[str] = mapped_column(Text)
    sugestao: Mapped[str] = mapped_column(Text)
