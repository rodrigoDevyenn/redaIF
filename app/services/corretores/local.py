"""Avaliador local: sem IA, sem internet e sem custo.

Só conta sinais do texto (conectivos, citações, erros comuns). Serve para desenvolver, testar
e demonstrar o sistema. NÃO entende o texto: a nota é uma estimativa e não deve ser lançada.
"""

import re

from app.core.exceptions import ErroProcessamento
from app.services.corretores.base import (
    AnotacaoAvaliada, Avaliacao, Contexto, Criterio, CriterioAvaliado, TipoRedacao,
    palavras,
)

AVISO = (
    "Nota estimada por regras automáticas, sem IA e sem leitura do sentido do texto. "
    "Use apenas para demonstração."
)

CONECTIVOS = (
    "portanto", "entretanto", "contudo", "todavia", "alem disso", "ademais", "assim", "logo",
    "porem", "no entanto", "dessa forma", "desse modo", "por conseguinte", "visto que",
    "uma vez que", "embora", "em primeiro lugar", "por fim", "sob essa otica", "nesse sentido",
    "diante disso", "outrossim", "ou seja", "por exemplo",
)
ARGUMENTACAO = (
    "segundo", "de acordo com", "conforme", "porque", "dados", "pesquisa", "por exemplo",
    "consequencia", "causa", "historia", "lei", "constituicao",
)
INTERVENCAO = {
    "agente": ("governo", "ministerio", "estado", "escolas", "ongs", "midia", "prefeituras"),
    "ação": ("deve", "devem", "cabe ao", "cabe a", "e preciso que", "e necessario que"),
    "modo ou meio": ("por meio de", "por meio da", "por meio do", "mediante", "atraves de"),
    "finalidade": ("a fim de", "para que", "com o objetivo de", "com o intuito de"),
}
METODO = (
    "objetivo geral", "objetivos especificos", "metodologia", "pesquisa qualitativa",
    "pesquisa quantitativa", "coleta de dados", "amostra", "resultados", "estudo de caso",
)
ERROS_COMUNS = {
    r"concerteza": "com certeza",
    r"derrepente": "de repente",
    r"menas": "menos",
    r"seje": "seja",
    r"esteje": "esteja",
    r"houveram": "houve",
    r"oque": "o que",
    r"fazem (?:\w+) anos": "faz ... anos (verbo impessoal)",
    r"vc|você": "evite dirigir-se ao leitor",
    r"pra": "para",
    r"pq": "porque",
    r"a gente": "nós",
}


def _achados(texto: str, termos) -> list[str]:
    alvo = f" {' '.join(palavras(texto))} "
    return [t for t in termos if f" {t} " in alvo]


def _fracao(quantidade: float, ideal: float) -> float:
    return min(quantidade / ideal, 1.0)


def _linguagem(ctx: Contexto):
    anotacoes = []
    for erro, sugestao in ERROS_COMUNS.items():
        for achado in re.finditer(rf"\b(?:{erro})\b", ctx.texto, re.IGNORECASE):
            anotacoes.append((achado.group(), "Desvio da modalidade escrita formal.", sugestao))
    por_100_palavras = 100 * len(anotacoes) / max(len(palavras(ctx.texto)), 1)
    fracao = max(0.8 - 0.2 * por_100_palavras, 0.2)
    return fracao, f"{len(anotacoes)} desvio(s) de uma lista de erros comuns.", anotacoes


def _tema(ctx: Contexto):
    chaves = {p for p in palavras(ctx.tema or "") if len(p) > 4}
    usadas = chaves & set(palavras(ctx.texto))
    fracao = 0.2 + 0.6 * _fracao(len(usadas), max(len(chaves) * 0.6, 1))
    return fracao, f"{len(usadas)} de {len(chaves)} palavras-chave do tema aparecem no texto.", []


def _argumentos(ctx: Contexto):
    achados = _achados(ctx.texto, ARGUMENTACAO)
    fracao = 0.4 * _fracao(len(palavras(ctx.texto)), 300) + 0.4 * _fracao(len(achados), 4)
    return fracao, f"{len(achados)} marca(s) de argumentação encontradas.", []


def _coesao(ctx: Contexto):
    achados = _achados(ctx.texto, CONECTIVOS)
    return 0.8 * _fracao(len(achados), 6), f"{len(achados)} conectivo(s) diferentes.", []


def _intervencao(ctx: Contexto):
    # A proposta costuma estar no fim do texto
    final = ctx.texto[-len(ctx.texto) // 3:]
    presentes = [nome for nome, termos in INTERVENCAO.items() if _achados(final, termos)]
    lista = ", ".join(presentes) or "nenhum"
    return len(presentes) / 5, f"Elementos da proposta com indício no texto: {lista}.", []


def _citacoes(ctx: Contexto) -> int:
    return len(re.findall(r"\(\s*[A-ZÀ-Ý][^()]{1,80},\s*\d{4}[^()]*\)|[A-ZÀ-Ý]\w+ \(\d{4}", ctx.texto))


def _abnt(ctx: Contexto):
    referencias = re.findall(r"(?m)^\s*[A-ZÀ-Ý]{2,}[A-ZÀ-Ý\s]*,\s.+", ctx.texto)
    fracao = 0.4 * _fracao(_citacoes(ctx), 10) + 0.4 * _fracao(len(referencias), 10)
    return fracao, f"{_citacoes(ctx)} citação(ões) e {len(referencias)} referência(s) no padrão.", []


def _fundamentacao(ctx: Contexto):
    return 0.8 * _fracao(_citacoes(ctx), 15), f"{_citacoes(ctx)} citação(ões) autor-data.", []


def _metodologia(ctx: Contexto):
    achados = _achados(ctx.texto, METODO)
    return 0.8 * _fracao(len(achados), 5), f"{len(achados)} termo(s) de método encontrados.", []


AVALIADORES = {
    "C1": _linguagem, "C2": _tema, "C3": _argumentos, "C4": _coesao, "C5": _intervencao,
    "ABNT": _abnt, "LINGUAGEM": _linguagem, "COESAO": _coesao,
    "FUNDAMENTACAO": _fundamentacao, "METODOLOGIA": _metodologia,
}


def avaliar(
    tipo: TipoRedacao, ctx: Contexto, criterios: list[Criterio]
) -> tuple[Avaliacao, int, int]:
    avaliados, anotacoes = [], []
    for criterio in criterios:
        if criterio.codigo not in AVALIADORES:
            raise ErroProcessamento(
                f"O corretor local não avalia {criterio.codigo}. Use CORRETOR=claude."
            )
        fracao, justificativa, marcas = AVALIADORES[criterio.codigo](ctx)
        nota = fracao * criterio.nota_maxima
        if tipo.passo_nota:
            nota = round(nota / tipo.passo_nota) * tipo.passo_nota
        avaliados.append(CriterioAvaliado(
            codigo=criterio.codigo, nota=round(nota, 2), justificativa=justificativa
        ))
        anotacoes += [
            AnotacaoAvaliada(codigo_criterio=criterio.codigo, trecho=t, mensagem=m, sugestao=s)
            for t, m, s in marcas
        ]
    avaliacao = Avaliacao(
        motivo_zero=None, criterios=avaliados, anotacoes=anotacoes, comentario_geral=AVISO
    )
    return avaliacao, 0, 0
