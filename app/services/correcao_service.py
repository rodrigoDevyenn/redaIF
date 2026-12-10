import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import OrigemCorrecao
from app.core.exceptions import DadosInvalidos, NaoEncontrado, RegraViolada
from app.models import Anotacao, Correcao, Lote, NotaCriterio, Redacao, Turma
from app.schemas.correcao import RevisaoIn
from app.services.corretores import obter_tipo
from app.services.corretores.base import Resultado


def atual(redacao: Redacao) -> Correcao:
    if redacao.correcao_atual is None:
        raise NaoEncontrado("A redação ainda não foi corrigida.")
    return redacao.correcao_atual


def localizar_trecho(texto: str, trecho: str) -> tuple[int, int] | None:
    """Posição do trecho no texto, mesmo que ele atravesse uma quebra de linha."""
    partes = trecho.split()
    if not partes:
        return None
    achado = re.search(r"\s+".join(map(re.escape, partes)), texto, re.IGNORECASE)
    return achado.span() if achado else None


def salvar_resultado(redacao: Redacao, resultado: Resultado) -> Correcao:
    """Acrescenta uma nova versão à redação. Quem chama faz o commit."""
    tipo = obter_tipo(redacao.lote.tipo_redacao)
    anotacoes = []
    for a in resultado.anotacoes:
        inicio, fim = localizar_trecho(redacao.texto_extraido or "", a.trecho) or (None, None)
        anotacoes.append(Anotacao(**a.model_dump(), posicao_inicio=inicio, posicao_fim=fim))

    correcao = Correcao(
        versao=_proxima_versao(redacao),
        origem=OrigemCorrecao.AUTOMATICA,
        modelo=resultado.modelo,
        versao_rubrica=tipo.versao_rubrica,
        nota_total=round(sum(c.nota for c in resultado.criterios), 2),
        nota_maxima=tipo.nota_maxima,
        zerada=resultado.motivo_zero is not None,
        motivo_zero=resultado.motivo_zero,
        comentario_geral=resultado.comentario_geral,
        tokens_entrada=resultado.tokens_entrada,
        tokens_saida=resultado.tokens_saida,
        criterios=[
            NotaCriterio(
                codigo=c.codigo, nome=tipo.criterio(c.codigo).nome, nota=c.nota,
                nota_maxima=tipo.criterio(c.codigo).nota_maxima, justificativa=c.justificativa,
            )
            for c in resultado.criterios
        ],
        anotacoes=anotacoes,
    )
    redacao.correcoes.append(correcao)
    return correcao


def revisar(db: Session, professor_id: int, correcao_id: int, dados: RevisaoIn) -> Correcao:
    """O professor tem a palavra final. A revisão vira uma nova versão; a anterior fica guardada."""
    q = (
        select(Correcao).join(Redacao).join(Lote).join(Turma)
        .where(Correcao.id == correcao_id, Turma.professor_id == professor_id)
    )
    anterior = db.scalar(q)
    if anterior is None:
        raise NaoEncontrado("Correção não encontrada.")
    redacao = anterior.redacao
    if anterior is not redacao.correcao_atual:
        raise RegraViolada("Só a versão mais recente da correção pode ser revisada.")
    if not dados.criterios and dados.comentario_geral is None:
        raise DadosInvalidos("Envie pelo menos uma nota ou um comentário.")

    tipo = obter_tipo(redacao.lote.tipo_redacao)
    for c in dados.criterios:
        if not tipo.nota_valida(c.codigo, c.nota):
            raise DadosInvalidos(f"Nota {c.nota:g} inválida para o critério {c.codigo}.")
    mudancas = {c.codigo: c for c in dados.criterios}

    criterios = []
    for c in anterior.criterios:
        mudou = mudancas.get(c.codigo)
        criterios.append(NotaCriterio(
            codigo=c.codigo, nome=c.nome, nota_maxima=c.nota_maxima,
            nota=mudou.nota if mudou else c.nota,
            justificativa=(mudou and mudou.justificativa) or c.justificativa,
        ))
    total = round(sum(c.nota for c in criterios), 2)
    zerada = anterior.zerada and total == 0

    nova = Correcao(
        versao=_proxima_versao(redacao),
        origem=OrigemCorrecao.PROFESSOR,
        modelo=anterior.modelo,
        versao_rubrica=anterior.versao_rubrica,
        nota_total=total,
        nota_maxima=anterior.nota_maxima,
        zerada=zerada,
        motivo_zero=anterior.motivo_zero if zerada else None,
        comentario_geral=dados.comentario_geral or anterior.comentario_geral,
        criterios=criterios,
        anotacoes=[
            Anotacao(
                codigo_criterio=a.codigo_criterio, trecho=a.trecho, mensagem=a.mensagem,
                sugestao=a.sugestao, posicao_inicio=a.posicao_inicio, posicao_fim=a.posicao_fim,
            )
            for a in anterior.anotacoes
        ],
    )
    redacao.correcoes.append(nova)
    redacao.requer_revisao = False
    try:
        db.commit()
    except IntegrityError as erro:
        db.rollback()
        raise RegraViolada("A correção mudou enquanto você revisava. Abra de novo.") from erro
    return nova


def _proxima_versao(redacao: Redacao) -> int:
    return redacao.correcao_atual.versao + 1 if redacao.correcao_atual else 1
