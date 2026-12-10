from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Turma(Base):
    __tablename__ = "turmas"

    id: Mapped[int] = mapped_column(primary_key=True)
    professor_id: Mapped[int] = mapped_column(ForeignKey("professores.id"), index=True)
    instituicao: Mapped[str] = mapped_column(String(150))
    campus: Mapped[str] = mapped_column(String(100))
    disciplina: Mapped[str] = mapped_column(String(100))
    nome: Mapped[str] = mapped_column(String(50))
    ano: Mapped[int]
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    alunos: Mapped[list["Aluno"]] = relationship(
        back_populates="turma", cascade="all, delete-orphan", order_by="Aluno.nome"
    )


class Aluno(Base):
    __tablename__ = "alunos"
    __table_args__ = (UniqueConstraint("turma_id", "matricula", name="uq_aluno_matricula"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    turma_id: Mapped[int] = mapped_column(ForeignKey("turmas.id"), index=True)
    nome: Mapped[str] = mapped_column(String(150))
    matricula: Mapped[str | None] = mapped_column(String(30))

    turma: Mapped[Turma] = relationship(back_populates="alunos")
