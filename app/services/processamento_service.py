"""Pipeline: arquivo -> texto -> correção. Roda em segundo plano, depois da resposta da API."""

import logging
import re
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import EtapaProcessamento, StatusLote, StatusRedacao
from app.core.exceptions import ErroDominio, ErroProcessamento
from app.db.database import SessionLocal
from app.models import Lote, Redacao
from app.services import arquivo_service, correcao_service, extracao_service
from app.services.corretores import corrigir, obter_tipo
from app.services.corretores.base import Contexto

logger = logging.getLogger("redaif")


def processar_lote(lote_id: int) -> None:
    with SessionLocal() as db:
        q = select(Redacao.id).where(
            Redacao.lote_id == lote_id, Redacao.status == StatusRedacao.ENVIADO
        )
        ids = list(db.scalars(q))
    with ThreadPoolExecutor(settings.redacoes_em_paralelo) as executor:
        list(executor.map(processar_redacao, ids))
    with SessionLocal() as db:
        _fechar_lote(db, lote_id)


def reprocessar_redacao(redacao_id: int, etapa: EtapaProcessamento) -> None:
    processar_redacao(redacao_id, reler_arquivo=etapa == EtapaProcessamento.EXTRACAO)
    with SessionLocal() as db:
        _fechar_lote(db, db.get(Redacao, redacao_id).lote_id)


def processar_redacao(redacao_id: int, reler_arquivo: bool = False) -> None:
    inicio = time.monotonic()
    with SessionLocal() as db:
        redacao = db.get(Redacao, redacao_id)
        redacao.status = StatusRedacao.EM_ANALISE
        db.commit()
        try:
            # O texto já lido é reaproveitado: se só a correção falhou, não paga o OCR de novo
            if reler_arquivo or redacao.texto_extraido is None:
                _extrair(db, redacao)
            _corrigir(db, redacao)
            redacao.status = StatusRedacao.CONCLUIDO
            redacao.mensagem_erro = None
            redacao.tempo_processamento_ms = round((time.monotonic() - inicio) * 1000)
            db.commit()
        except Exception as erro:
            db.rollback()
            _registrar_erro(db, redacao_id, erro)


def _extrair(db: Session, redacao: Redacao) -> None:
    dados = arquivo_service.caminho(redacao.chave_arquivo).read_bytes()
    tipo_mime = redacao.tipo_mime
    db.commit()  # solta a conexão com o banco durante o OCR, que é demorado
    extracao = extracao_service.extrair(dados, tipo_mime)
    redacao.texto_extraido = extracao.texto
    redacao.confianca_extracao = extracao.confianca
    db.commit()


def _corrigir(db: Session, redacao: Redacao) -> None:
    lote = redacao.lote
    tipo = obter_tipo(lote.tipo_redacao)
    texto = redacao.texto_extraido or ""
    leitura_ruim = (redacao.confianca_extracao or 0) < settings.confianca_minima_ocr
    ctx = Contexto(
        # LGPD: o nome do aluno não vai para a IA
        texto=ocultar_nome(texto, redacao.aluno.nome) if redacao.aluno else texto,
        tema=lote.tema,
        textos_motivadores=lote.textos_motivadores,
    )
    # Não zera ninguém por falha de leitura: com OCR ruim, quem decide é o professor
    if leitura_ruim and tipo.verificar_zero(ctx):
        raise ErroProcessamento(
            "Não foi possível ler a redação com segurança. Confira o arquivo, digite o texto em "
            "PATCH /redacoes/{id} e reprocesse com etapa=correcao."
        )
    db.commit()  # solta a conexão com o banco durante a correção
    resultado = corrigir(tipo, ctx)
    correcao_service.salvar_resultado(redacao, resultado)
    redacao.requer_revisao = leitura_ruim or resultado.motivo_zero is not None


def ocultar_nome(texto: str, nome: str) -> str:
    """Troca o nome completo, ou o primeiro e o último nome juntos, por [ALUNO]."""
    partes = nome.split()
    if len(partes) < 2:
        return texto
    for candidato in (partes, [partes[0], partes[-1]]):
        padrao = r"\b" + r"\s+".join(map(re.escape, candidato)) + r"\b"
        texto = re.sub(padrao, "[ALUNO]", texto, flags=re.IGNORECASE)
    return texto


def _registrar_erro(db: Session, redacao_id: int, erro: Exception) -> None:
    if isinstance(erro, ErroDominio):
        mensagem = erro.mensagem
        logger.warning("Redação %s não processada: %s", redacao_id, type(erro).__name__)
    else:
        mensagem = "Erro inesperado ao processar a redação. Tente de novo."
        # LGPD: grava onde falhou, mas não a mensagem, que pode conter texto do aluno
        onde = "".join(traceback.format_tb(erro.__traceback__))
        logger.error("Redação %s: %s\n%s", redacao_id, type(erro).__name__, onde)
    db.execute(
        update(Redacao).where(Redacao.id == redacao_id)
        .values(status=StatusRedacao.ERRO, mensagem_erro=mensagem[:500])
    )
    db.commit()


def _fechar_lote(db: Session, lote_id: int) -> None:
    contagem = dict(db.execute(
        select(Redacao.status, func.count()).where(Redacao.lote_id == lote_id)
        .group_by(Redacao.status)
    ).all())
    if contagem.get(StatusRedacao.ENVIADO) or contagem.get(StatusRedacao.EM_ANALISE):
        return
    com_erro = contagem.get(StatusRedacao.ERRO)
    status = StatusLote.CONCLUIDO_COM_ERROS if com_erro else StatusLote.CONCLUIDO
    db.execute(update(Lote).where(Lote.id == lote_id).values(status=status))
    db.commit()


def recuperar_interrompidos() -> None:
    """Se o servidor caiu no meio de um lote, libera as redações para processar de novo."""
    with SessionLocal() as db:
        presos = select(Lote.id).where(Lote.status == StatusLote.PROCESSANDO)
        afetadas = list(db.scalars(select(Redacao.id).where(
            (Redacao.status == StatusRedacao.EM_ANALISE)
            | (Redacao.lote_id.in_(presos) & (Redacao.status == StatusRedacao.ENVIADO))
        )))
        db.execute(
            update(Redacao).where(Redacao.id.in_(afetadas)).values(
                status=StatusRedacao.ERRO,
                mensagem_erro="Processamento interrompido. Processe o lote de novo.",
            )
        )
        lotes = set(db.scalars(presos)) | set(
            db.scalars(select(Redacao.lote_id).where(Redacao.id.in_(afetadas)))
        )
        db.commit()
        for lote_id in lotes:
            _fechar_lote(db, lote_id)
