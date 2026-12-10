from fastapi import APIRouter, status

from app.routers.deps import Db, ProfessorLogado
from app.schemas.correcao import CorrecaoOut, RevisaoIn
from app.services import correcao_service as service

router = APIRouter(prefix="/correcoes", tags=["Correções"])


@router.patch(
    "/{correcao_id}", response_model=CorrecaoOut, status_code=status.HTTP_201_CREATED,
    summary="Revisão do professor (cria uma nova versão)",
)
def revisar(correcao_id: int, dados: RevisaoIn, db: Db, professor: ProfessorLogado):
    return service.revisar(db, professor.id, correcao_id, dados)
