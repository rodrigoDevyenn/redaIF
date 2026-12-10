from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ProfessorCreate(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    email: EmailStr
    senha: str = Field(min_length=10, max_length=128)


class ProfessorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: EmailStr  # senha_hash NÃO sai!


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
