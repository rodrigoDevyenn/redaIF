"""Pareceres em PDF e relatório de notas em CSV."""

import csv
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import OrigemCorrecao
from app.core.exceptions import RegraViolada
from app.models import Correcao, Redacao
from app.schemas.correcao import AnotacaoOut, NotaCriterioOut, ParecerPublicoOut
from app.services import correcao_service, lote_service
from app.services.corretores import obter_tipo
from app.services.corretores.base import normalizar

VERDE = colors.HexColor("#0B7A75")
CINZA = colors.HexColor("#5B6573")
FUNDO = colors.HexColor("#EAF5F4")

NORMAL = ParagraphStyle("normal", fontName="Helvetica", fontSize=10, leading=14)
PEQUENO = ParagraphStyle("pequeno", parent=NORMAL, fontSize=9, leading=12)
TITULO = ParagraphStyle("titulo", parent=NORMAL, fontName="Helvetica-Bold", fontSize=16, leading=22)
SECAO = ParagraphStyle(
    "secao", parent=NORMAL, fontName="Helvetica-Bold", fontSize=12, leading=16,
    textColor=VERDE, spaceBefore=14, spaceAfter=6, keepWithNext=1,
)
NOTA = ParagraphStyle(
    "nota", parent=NORMAL, fontName="Helvetica-Bold", fontSize=18, leading=24, alignment=TA_CENTER
)
CABECALHO = ParagraphStyle(
    "cabecalho", parent=PEQUENO, fontName="Helvetica-Bold", textColor=colors.white
)


def numero(valor: float) -> str:
    """760.0 -> 760 | 7.5 -> 7,5"""
    return f"{round(valor, 2):g}".replace(".", ",")


def _texto(valor: str) -> str:
    """Escapa o texto para o PDF e troca o que a fonte padrão não desenha."""
    return escape(valor.encode("cp1252", "replace").decode("cp1252")).replace("\n", "<br/>")


def nome_exibido(redacao: Redacao) -> str:
    return redacao.aluno.nome if redacao.aluno else f"Aluno não vinculado ({redacao.nome_arquivo})"


# ---- PDF ----

def parecer_pdf(redacao: Redacao) -> bytes:
    return _gerar_pdf([_blocos_parecer(redacao, correcao_service.atual(redacao))])


def pareceres_lote_pdf(db: Session, professor_id: int, lote_id: int) -> bytes:
    redacoes = _corrigidas(db, professor_id, lote_id)
    return _gerar_pdf([_blocos_parecer(r, r.correcao_atual) for r in redacoes])


def _corrigidas(db: Session, professor_id: int, lote_id: int) -> list[Redacao]:
    """Redações corrigidas do lote, em ordem alfabética pelo nome do aluno."""
    lote_service.obter(db, professor_id, lote_id)
    q = select(Redacao).where(Redacao.lote_id == lote_id).options(
        selectinload(Redacao.aluno),
        selectinload(Redacao.correcoes).selectinload(Correcao.criterios),
        selectinload(Redacao.correcoes).selectinload(Correcao.anotacoes),
    )
    redacoes = [r for r in db.scalars(q) if r.correcao_atual]
    if not redacoes:
        raise RegraViolada("O lote ainda não tem redações corrigidas.")
    return sorted(redacoes, key=lambda r: (r.aluno is None, normalizar(nome_exibido(r))))


def _gerar_pdf(pareceres: list[list]) -> bytes:
    blocos = []
    for i, parecer in enumerate(pareceres):
        if i:
            blocos.append(PageBreak())
        blocos += parecer
    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=A4, title="Parecer de correção", author="RedaIF",
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
    ).build(blocos, onFirstPage=_rodape, onLaterPages=_rodape)
    return buffer.getvalue()


def _rodape(canvas, documento) -> None:
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(CINZA)
    canvas.drawString(2 * cm, 1.2 * cm, "RedaIF - Sistema de Correção de Redações")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Página {documento.page}")


def _blocos_parecer(redacao: Redacao, correcao: Correcao) -> list:
    lote, turma = redacao.lote, redacao.lote.turma
    dados = [
        ("Aluno", nome_exibido(redacao)),
        ("Instituição", f"{turma.instituicao} - Campus {turma.campus}"),
        ("Turma", f"{turma.nome} ({turma.ano}) - {turma.disciplina}"),
        ("Tipo", obter_tipo(lote.tipo_redacao).nome),
    ]
    if lote.tema:
        dados.append(("Tema", lote.tema))

    blocos = [Paragraph("Parecer de correção", TITULO)]
    blocos += [Paragraph(f"<b>{rotulo}:</b> {_texto(valor)}", NORMAL) for rotulo, valor in dados]
    nota = f"Nota: {numero(correcao.nota_total)} de {numero(correcao.nota_maxima)}"
    blocos += [Spacer(1, 10), Table(
        [[Paragraph(nota, NOTA)]], colWidths=[17 * cm],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), FUNDO),
            ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]),
    )]
    if correcao.motivo_zero:
        blocos.append(Paragraph(f"<b>Redação zerada.</b> {_texto(correcao.motivo_zero)}", NORMAL))

    blocos.append(Paragraph("Notas por critério", SECAO))
    linhas = [[Paragraph(t, CABECALHO) for t in ("Critério", "Nota", "Justificativa")]]
    for c in correcao.criterios:
        linhas.append([
            Paragraph(f"<b>{_texto(c.codigo)}</b><br/>{_texto(c.nome)}", PEQUENO),
            Paragraph(f"{numero(c.nota)} / {numero(c.nota_maxima)}", PEQUENO),
            Paragraph(_texto(c.justificativa), PEQUENO),
        ])
    blocos.append(Table(
        linhas, colWidths=[5.5 * cm, 2 * cm, 9.5 * cm], repeatRows=1, splitInRow=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), VERDE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.lightgrey),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]),
    ))

    blocos += [
        Paragraph("Comentário geral", SECAO),
        Paragraph(_texto(correcao.comentario_geral), NORMAL),
    ]
    if correcao.anotacoes:
        blocos.append(Paragraph("Trechos para revisar", SECAO))
        for i, a in enumerate(correcao.anotacoes, 1):
            blocos += [
                Paragraph(
                    f"<b>{i}. [{_texto(a.codigo_criterio)}]</b> <i>“{_texto(a.trecho)}”</i><br/>"
                    f"{_texto(a.mensagem)} <b>Sugestão:</b> {_texto(a.sugestao)}", PEQUENO,
                ),
                Spacer(1, 6),
            ]
    if correcao.origem == OrigemCorrecao.PROFESSOR:
        autoria = "Correção revisada pelo professor."
    else:
        autoria = "Correção automática, ainda não revisada pelo professor."
    blocos += [Spacer(1, 10), Paragraph(f'<font color="#5B6573">{autoria}</font>', PEQUENO)]
    return blocos


# ---- CSV ----

def lote_csv(db: Session, professor_id: int, lote_id: int) -> bytes:
    """Uma linha por redação, uma coluna por critério. Formato do Excel em português."""
    redacoes = _corrigidas(db, professor_id, lote_id)
    codigos = [c.codigo for c in redacoes[0].correcao_atual.criterios]
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(
        ["Aluno", "Matrícula", "Arquivo", *codigos, "Total", "Revisada pelo professor"]
    )
    for r in redacoes:
        correcao = r.correcao_atual
        notas = {c.codigo: numero(c.nota) for c in correcao.criterios}
        escritor.writerow([
            _celula(r.aluno.nome if r.aluno else ""),
            _celula((r.aluno.matricula if r.aluno else "") or ""),
            _celula(r.nome_arquivo),
            *[notas.get(codigo, "") for codigo in codigos],
            numero(correcao.nota_total),
            "Sim" if correcao.origem == OrigemCorrecao.PROFESSOR else "Não",
        ])
    return buffer.getvalue().encode("utf-8-sig")


def _celula(valor: str) -> str:
    """Impede que um nome começado por = + - @ vire fórmula no Excel."""
    return f"'{valor}" if valor.startswith(("=", "+", "-", "@", "\t", "\r")) else valor


# ---- Link do aluno ----

def parecer_publico(redacao: Redacao) -> ParecerPublicoOut:
    correcao, lote = correcao_service.atual(redacao), redacao.lote
    return ParecerPublicoOut(
        aluno=redacao.aluno.nome if redacao.aluno else None,
        instituicao=lote.turma.instituicao, campus=lote.turma.campus,
        disciplina=lote.turma.disciplina, turma=lote.turma.nome, tema=lote.tema,
        nota_total=correcao.nota_total, nota_maxima=correcao.nota_maxima,
        motivo_zero=correcao.motivo_zero, comentario_geral=correcao.comentario_geral,
        criterios=[NotaCriterioOut.model_validate(c) for c in correcao.criterios],
        anotacoes=[AnotacaoOut.model_validate(a) for a in correcao.anotacoes],
    )
