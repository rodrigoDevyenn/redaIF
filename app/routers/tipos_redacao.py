from fastapi import APIRouter

from app.schemas.lote import CriterioOut, TipoRedacaoOut
from app.services.arquivo_service import EXTENSOES
from app.services.corretores import TIPOS

router = APIRouter(prefix="/tipos-redacao", tags=["Tipos de redação"])


@router.get("", response_model=list[TipoRedacaoOut], summary="Tipos, critérios e formatos aceitos")
def listar():
    return [
        TipoRedacaoOut(
            codigo=t.codigo, nome=t.nome, versao_rubrica=t.versao_rubrica,
            nota_maxima=t.nota_maxima, tamanho_max_mb=t.tamanho_max_mb, exige_tema=t.exige_tema,
            formatos=sorted(EXTENSOES[f] for f in t.formatos),
            criterios=[CriterioOut.model_validate(c) for c in t.criterios],
        )
        for t in TIPOS.values()
    ]
