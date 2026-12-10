from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import StatusLote
from app.db.database import Base
from app.models.redacao import Redacao
from app.models.turma import Turma


class Lote(Base):
    """Conjunto de redações de uma turma, do mesmo tipo e tema, processadas juntas."""

    __tablename__ = "lotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    turma_id: Mapped[int] = mapped_column(ForeignKey("turmas.id"), index=True)
    tipo_redacao: Mapped[str] = mapped_column(String(30))
    tema: Mapped[str | None] = mapped_column(String(500))
    textos_motivadores: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(30), default=StatusLote.CRIADO)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    turma: Mapped[Turma] = relationship()
    redacoes: Mapped[list[Redacao]] = relationship(
        back_populates="lote", cascade="all, delete-orphan", order_by=Redacao.id
    )
