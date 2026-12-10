"""TCC: 6 critérios com pesos, total de 0 a 10. A nota máxima de cada critério é o seu peso."""

import re

from app.services.corretores.base import (
    DOCX, PDF, Contexto, Criterio, CriterioAvaliado, TipoRedacao, normalizar,
)

PESO_ESTRUTURA = 1.5

# Seções obrigatórias (NBR 14724) que dá para reconhecer pelo título.
# O desenvolvimento fica de fora porque cada trabalho dá um nome a ele.
SECOES = {
    "Resumo": r"resumo",
    "Resumo em língua estrangeira": r"abstract|resumen|resume en francais",
    "Sumário": r"sumario",
    "Introdução": r"introducao",
    "Conclusão": r"conclusao|conclusoes|consideracoes finais",
    "Referências": r"referencias|referencias bibliograficas",
}


def secoes_ausentes(texto: str) -> list[str]:
    linhas = [normalizar(linha).strip() for linha in texto.splitlines()]
    return [
        nome
        for nome, titulo in SECOES.items()
        # Título sozinho na linha, com ou sem número: "INTRODUÇÃO", "1 Introdução", "1. Introdução"
        if not any(re.fullmatch(rf"(\d+[\d.]*\s*[-–—]?\s*)?({titulo})\s*:?", x) for x in linhas)
    ]


def avaliar_estrutura(ctx: Contexto) -> CriterioAvaliado:
    ausentes = secoes_ausentes(ctx.texto)
    encontradas = len(SECOES) - len(ausentes)
    justificativa = f"{encontradas} de {len(SECOES)} seções obrigatórias encontradas pelo título."
    if ausentes:
        justificativa += f" Não localizadas: {', '.join(ausentes)}."
    return CriterioAvaliado(
        codigo="ESTRUTURA",
        nota=round(PESO_ESTRUTURA * encontradas / len(SECOES), 2),
        justificativa=justificativa,
    )


TCC = TipoRedacao(
    codigo="tcc",
    nome="Trabalho de Conclusão de Curso",
    versao_rubrica="tcc-2026.1",
    formatos=frozenset({PDF, DOCX}),
    tamanho_max_mb=25,
    avaliar_por_regra=avaliar_estrutura,
    instrucoes=(
        "Você avalia Trabalhos de Conclusão de Curso brasileiros. O texto foi extraído de um "
        "arquivo e não traz formatação visual: não comente margens, fonte nem espaçamento."
    ),
    criterios=(
        Criterio("ESTRUTURA", "Estrutura do trabalho (NBR 14724)", PESO_ESTRUTURA, ""),
        Criterio(
            "ABNT", "Citações e referências (NBR 10520 e NBR 6023)", 2.0,
            "Verifique o padrão das citações, o padrão das referências e se toda obra citada "
            "está na lista de referências e vice-versa.",
        ),
        Criterio(
            "LINGUAGEM", "Correção gramatical e registro acadêmico", 1.5,
            "Avalie desvios gramaticais, impessoalidade, precisão e clareza.",
        ),
        Criterio(
            "COESAO", "Coesão e coerência entre as seções", 1.5,
            "Avalie a progressão das ideias e a ligação entre parágrafos e seções.",
        ),
        Criterio(
            "FUNDAMENTACAO", "Referencial teórico e uso das fontes", 1.5,
            "Avalie pertinência, atualidade e diálogo crítico com as fontes.",
        ),
        Criterio(
            "METODOLOGIA", "Objetivos, método e alinhamento com resultados e conclusão", 2.0,
            "Avalie se os objetivos são claros, se o método responde a eles e se a conclusão "
            "retoma os objetivos.",
        ),
    ),
)
