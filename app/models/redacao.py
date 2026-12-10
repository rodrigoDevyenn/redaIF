from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import StatusRedacao
from app.db.database import Base
from app.models.correcao import Correcao
from app.models.turma import Aluno

if TYPE_CHECKING:
    from app.models.lote import Lote


class Redacao(Base):
    __tablename__ = "redacoes"
    __table_args__ = (
        UniqueConstraint("lote_id", "sha256", name="uq_redacao_arquivo"),  # bloqueia repetido
        Index("ix_redacoes_lote_status", "lote_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    aluno_id: Mapped[int | None] = mapped_column(ForeignKey("alunos.id"), index=True)

    # Arquivo enviado
    nome_arquivo: Mapped[str] = mapped_column(String(255))
    chave_arquivo: Mapped[str] = mapped_column(String(255))  # caminho interno, não sai pela API
    tipo_mime: Mapped[str] = mapped_column(String(100))
    tamanho_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))

    # Processamento
    status: Mapped[str] = mapped_column(String(20), default=StatusRedacao.ENVIADO)
    texto_extraido: Mapped[str | None] = mapped_column(Text)
    confianca_extracao: Mapped[float | None]
    requer_revisao: Mapped[bool] = mapped_column(default=False)
    mensagem_erro: Mapped[str | None] = mapped_column(String(500))
    tempo_processamento_ms: Mapped[int | None]

    # Link de compartilhamento com o aluno (um por redação)
    link_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    link_expira_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    lote: Mapped["Lote"] = relationship(back_populates="redacoes")
    aluno: Mapped[Aluno | None] = relationship()
    correcoes: Mapped[list[Correcao]] = relationship(
        back_populates="redacao", cascade="all, delete-orphan", order_by=Correcao.versao
    )

    @property
    def correcao_atual(self) -> Correcao | None:
        """A versão mais recente é a que vale."""
        return self.correcoes[-1] if self.correcoes else None

    @property
    def nota_total(self) -> float | None:
        return self.correcao_atual.nota_total if self.correcao_atual else None
