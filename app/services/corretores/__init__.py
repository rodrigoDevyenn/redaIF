"""Motor de correção.

Para incluir um novo tipo (ex.: concurso): crie um arquivo como enem.py ou tcc.py e acrescente-o
em TIPOS. Nenhuma rota, tabela ou service muda.
"""

from app.core.config import settings
from app.core.exceptions import DadosInvalidos, ErroProcessamento
from app.services.corretores import ia, local
from app.services.corretores.base import (
    Avaliacao, Contexto, Criterio, CriterioAvaliado, Resultado, TipoRedacao,
)
from app.services.corretores.enem import ENEM
from app.services.corretores.tcc import TCC

TIPOS: dict[str, TipoRedacao] = {t.codigo: t for t in (ENEM, TCC)}

TENTATIVAS_IA = 2
MAX_CARACTERES = 600_000  # cerca de 250 páginas


def obter_tipo(codigo: str) -> TipoRedacao:
    if codigo not in TIPOS:
        raise DadosInvalidos(
            f"Tipo de redação desconhecido: {codigo}. Disponíveis: {', '.join(TIPOS)}."
        )
    return TIPOS[codigo]


def corrigir(tipo: TipoRedacao, ctx: Contexto) -> Resultado:
    """Regras primeiro: se elas zeram a redação, a IA nem é chamada."""
    motivo = tipo.verificar_zero(ctx)
    if motivo:
        return _resultado_zero(tipo, motivo, modelo="regras")
    if not ctx.texto.strip():
        raise ErroProcessamento("O arquivo não tem texto para corrigir.")
    if len(ctx.texto) > MAX_CARACTERES:
        raise ErroProcessamento("Documento longo demais para a correção automática.")

    por_regra = tipo.avaliar_por_regra(ctx)
    restantes = [c for c in tipo.criterios if por_regra is None or c.codigo != por_regra.codigo]
    avaliacao, entrada, saida = _avaliar(tipo, ctx, restantes)
    modelo = settings.claude_modelo if settings.corretor == "claude" else "local"

    if avaliacao.motivo_zero:
        resultado = _resultado_zero(tipo, tipo.motivos_zero[avaliacao.motivo_zero], modelo)
        resultado.comentario_geral = avaliacao.comentario_geral
    else:
        avaliados = {c.codigo: c for c in avaliacao.criterios}
        if por_regra:
            avaliados[por_regra.codigo] = por_regra
        resultado = Resultado(
            criterios=[avaliados[c.codigo] for c in tipo.criterios],
            anotacoes=[a for a in avaliacao.anotacoes if tipo.criterio(a.codigo_criterio)],
            comentario_geral=avaliacao.comentario_geral,
            modelo=modelo,
        )
    resultado.tokens_entrada, resultado.tokens_saida = entrada, saida
    return resultado


def _avaliar(
    tipo: TipoRedacao, ctx: Contexto, criterios: list[Criterio]
) -> tuple[Avaliacao, int, int]:
    if settings.corretor == "local":
        return local.avaliar(tipo, ctx, criterios)

    entrada = saida = 0
    for _ in range(TENTATIVAS_IA):
        avaliacao, tokens_entrada, tokens_saida = ia.avaliar(tipo, ctx, criterios)
        entrada, saida = entrada + tokens_entrada, saida + tokens_saida
        if _resposta_valida(tipo, avaliacao, criterios):
            return avaliacao, entrada, saida
    raise ErroProcessamento("A IA devolveu notas fora da rubrica. Tente de novo.")


def _resposta_valida(tipo: TipoRedacao, avaliacao: Avaliacao, criterios: list[Criterio]) -> bool:
    if avaliacao.motivo_zero:
        return avaliacao.motivo_zero in tipo.motivos_zero
    codigos = sorted(c.codigo for c in avaliacao.criterios)
    return codigos == sorted(c.codigo for c in criterios) and all(
        tipo.nota_valida(c.codigo, c.nota) for c in avaliacao.criterios
    )


def _resultado_zero(tipo: TipoRedacao, motivo: str, modelo: str) -> Resultado:
    return Resultado(
        criterios=[
            CriterioAvaliado(codigo=c.codigo, nota=0, justificativa=f"Redação zerada. {motivo}")
            for c in tipo.criterios
        ],
        anotacoes=[],
        comentario_geral=f"Redação zerada. {motivo}",
        modelo=modelo,
        motivo_zero=motivo,
    )
