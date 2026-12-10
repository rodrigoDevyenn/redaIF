"""Redação do ENEM: 5 competências de 0 a 200, total de 0 a 1000.

Base: Matriz de Referência de "A Redação do Enem - Cartilha do Participante" (Inep).
Revise este arquivo e a versao_rubrica a cada nova edição da cartilha.
"""

from math import ceil

from app.services.corretores.base import (
    JPG, PDF, PNG, Contexto, Criterio, TipoRedacao, palavras,
)

MAX_LINHAS_INSUFICIENTE = 7       # até 7 linhas = texto insuficiente
CARACTERES_POR_LINHA = 100        # parágrafo digitado em uma linha só conta como várias
SIMILARIDADE_COPIA = 0.8


def _trios(texto: str) -> set[tuple[str, ...]]:
    p = palavras(texto)
    return set(zip(p, p[1:], p[2:]))


def linha_copiada(linha: str, trios_motivadores: set[tuple[str, ...]]) -> bool:
    trios = _trios(linha)
    if not trios:
        return False
    return len(trios & trios_motivadores) / len(trios) >= SIMILARIDADE_COPIA


def contar_linhas_validas(ctx: Contexto) -> int:
    """Linhas escritas, descontadas as copiadas dos textos motivadores."""
    trios_motivadores = set().union(*(_trios(t) for t in ctx.textos_motivadores))
    linhas = [linha.strip() for linha in ctx.texto.splitlines() if linha.strip()]
    return sum(
        ceil(len(linha) / CARACTERES_POR_LINHA)
        for linha in linhas
        if not linha_copiada(linha, trios_motivadores)
    )


def verificar_zero(ctx: Contexto) -> str | None:
    if not palavras(ctx.texto):
        return "Folha em branco."
    linhas = contar_linhas_validas(ctx)
    if linhas <= MAX_LINHAS_INSUFICIENTE:
        return (
            f"Texto insuficiente: {linhas} linha(s) válida(s), descontadas as copiadas dos "
            f"textos motivadores. São necessárias mais de {MAX_LINHAS_INSUFICIENTE}."
        )
    return None


ENEM = TipoRedacao(
    codigo="enem",
    nome="Redação do ENEM",
    versao_rubrica="enem-2026.1",
    formatos=frozenset({PDF, JPG, PNG}),
    tamanho_max_mb=10,
    exige_tema=True,
    passo_nota=40,
    verificar_zero=verificar_zero,
    motivos_zero={
        "FUGA_AO_TEMA": "Fuga total ao tema.",
        "TIPO_TEXTUAL": "Não atende ao tipo dissertativo-argumentativo.",
        "PARTE_DESCONECTADA": "Parte do texto deliberadamente desconectada do tema.",
        "DESRESPEITO": "Impropérios ou outra forma de desrespeito à seriedade do exame.",
        "LINGUA_ESTRANGEIRA": "Texto predominantemente em língua estrangeira.",
    },
    instrucoes=(
        "Você corrige redações do ENEM conforme a Matriz de Referência do Inep. "
        "Cada competência recebe somente 0, 40, 80, 120, 160 ou 200 pontos, conforme o nível: "
        "0 = ausente; 40 = precário; 80 = insuficiente; 120 = mediano; 160 = bom; 200 = excelente. "
        "Se o texto apenas tangencia o tema, sem fuga total, limite C2, C3 e C5 a 40 pontos. "
        "Um mesmo problema não deve ser penalizado em mais de uma competência."
    ),
    criterios=(
        Criterio(
            "C1", "Domínio da modalidade escrita formal da língua portuguesa", 200,
            "Avalie estrutura sintática e desvios de ortografia, acentuação, pontuação, "
            "concordância, regência e registro. 200 admite desvios só como exceção.",
        ),
        Criterio(
            "C2", "Compreensão da proposta e uso de conceitos de várias áreas do conhecimento", 200,
            "Avalie abordagem completa do tema, estrutura dissertativo-argumentativa e repertório "
            "sociocultural legitimado, pertinente e de uso produtivo. Repertório genérico, que "
            "serviria a qualquer tema, não é produtivo.",
        ),
        Criterio(
            "C3", "Seleção e organização de argumentos em defesa de um ponto de vista", 200,
            "Avalie a clareza da tese, o projeto de texto e o desenvolvimento dos argumentos, "
            "sem lacunas nem contradições.",
        ),
        Criterio(
            "C4", "Mecanismos linguísticos de coesão para a argumentação", 200,
            "Avalie a variedade e a adequação dos conectivos dentro dos parágrafos e entre eles, "
            "além de repetições e retomadas.",
        ),
        Criterio(
            "C5", "Proposta de intervenção com respeito aos direitos humanos", 200,
            "Procure os 5 elementos: agente, ação, modo ou meio, finalidade e detalhamento. Cada "
            "elemento presente vale 40 pontos. Apenas constatar um problema não é propor "
            "intervenção. Proposta que desrespeita os direitos humanos recebe 0. Diga na "
            "justificativa quais elementos faltam.",
        ),
    ),
)
