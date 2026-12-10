from fastapi import APIRouter, UploadFile, status

from app.routers.deps import Db, ProfessorLogado
from app.schemas.turma import AlunoCreate, AlunoOut, ImportacaoOut, TurmaCreate, TurmaOut
from app.services import turma_service as service

router = APIRouter(prefix="/turmas", tags=["Turmas e alunos"])


@router.post("", response_model=TurmaOut, status_code=status.HTTP_201_CREATED)
def criar(dados: TurmaCreate, db: Db, professor: ProfessorLogado):
    return service.criar(db, professor.id, dados)


@router.get("", response_model=list[TurmaOut])
def listar(db: Db, professor: ProfessorLogado):
    return service.listar(db, professor.id)


@router.get("/{turma_id}", response_model=TurmaOut)
def obter(turma_id: int, db: Db, professor: ProfessorLogado):
    return service.obter(db, professor.id, turma_id)


@router.put("/{turma_id}", response_model=TurmaOut)
def atualizar(turma_id: int, dados: TurmaCreate, db: Db, professor: ProfessorLogado):
    return service.atualizar(db, professor.id, turma_id, dados)


@router.delete("/{turma_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover(turma_id: int, db: Db, professor: ProfessorLogado):
    service.remover(db, professor.id, turma_id)


@router.post(
    "/{turma_id}/alunos", response_model=AlunoOut, status_code=status.HTTP_201_CREATED
)
def adicionar_aluno(turma_id: int, dados: AlunoCreate, db: Db, professor: ProfessorLogado):
    return service.adicionar_aluno(db, professor.id, turma_id, dados)


@router.get("/{turma_id}/alunos", response_model=list[AlunoOut])
def listar_alunos(turma_id: int, db: Db, professor: ProfessorLogado):
    return service.listar_alunos(db, professor.id, turma_id)


@router.post(
    "/{turma_id}/alunos/importar", response_model=ImportacaoOut,
    summary="Importar alunos de um CSV (nome,matricula)",
)
def importar_alunos(turma_id: int, arquivo: UploadFile, db: Db, professor: ProfessorLogado):
    importados, ignorados = service.importar_alunos(
        db, professor.id, turma_id, arquivo.file.read()
    )
    return ImportacaoOut(importados=importados, ignorados=ignorados)


@router.delete("/{turma_id}/alunos/{aluno_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_aluno(turma_id: int, aluno_id: int, db: Db, professor: ProfessorLogado):
    service.remover_aluno(db, professor.id, turma_id, aluno_id)
