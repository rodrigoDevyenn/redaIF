from pydantic import BaseModel, ConfigDict, Field


class TurmaCreate(BaseModel):
    instituicao: str = Field(min_length=2, max_length=150, examples=["Instituto Federal do Piauí"])
    campus: str = Field(min_length=2, max_length=100, examples=["Teresina-Central"])
    disciplina: str = Field(min_length=2, max_length=100, examples=["Redação"])
    nome: str = Field(min_length=1, max_length=50, examples=["3ºA"])
    ano: int = Field(ge=2000, le=2100, examples=[2026])


class TurmaOut(TurmaCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class AlunoCreate(BaseModel):
    nome: str = Field(min_length=3, max_length=150, examples=["João Silva"])
    matricula: str | None = Field(default=None, min_length=1, max_length=30)


class AlunoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    matricula: str | None


class ImportacaoOut(BaseModel):
    importados: int
    ignorados: int = Field(description="Linhas com matrícula já cadastrada na turma")
