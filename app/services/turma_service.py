import csv
import io

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import DadosInvalidos, NaoEncontrado, RegraViolada
from app.models import Aluno, Lote, Redacao, Turma
from app.schemas.turma import AlunoCreate, TurmaCreate


def criar(db: Session, professor_id: int, dados: TurmaCreate) -> Turma:
    turma = Turma(professor_id=professor_id, **dados.model_dump())
    db.add(turma)
    db.commit()
    return turma


def listar(db: Session, professor_id: int) -> list[Turma]:
    q = select(Turma).where(Turma.professor_id == professor_id).order_by(Turma.ano.desc(), Turma.nome)
    return list(db.scalars(q))


def obter(db: Session, professor_id: int, turma_id: int) -> Turma:
    # Turma de outro professor também é "não encontrada": a API não revela que ela existe.
    q = select(Turma).where(Turma.id == turma_id, Turma.professor_id == professor_id)
    turma = db.scalar(q)
    if turma is None:
        raise NaoEncontrado("Turma não encontrada.")
    return turma


def atualizar(db: Session, professor_id: int, turma_id: int, dados: TurmaCreate) -> Turma:
    turma = obter(db, professor_id, turma_id)
    for campo, valor in dados.model_dump().items():
        setattr(turma, campo, valor)
    db.commit()
    return turma


def remover(db: Session, professor_id: int, turma_id: int) -> None:
    turma = obter(db, professor_id, turma_id)
    if db.scalar(select(Lote.id).where(Lote.turma_id == turma_id).limit(1)):
        raise RegraViolada("A turma tem lotes. Exclua os lotes antes.")
    db.delete(turma)
    db.commit()


def adicionar_aluno(db: Session, professor_id: int, turma_id: int, dados: AlunoCreate) -> Aluno:
    turma = obter(db, professor_id, turma_id)
    aluno = Aluno(turma_id=turma.id, **dados.model_dump())
    db.add(aluno)
    try:
        db.commit()
    except IntegrityError as erro:
        db.rollback()
        raise RegraViolada("Matrícula já cadastrada nesta turma.") from erro
    return aluno


def listar_alunos(db: Session, professor_id: int, turma_id: int) -> list[Aluno]:
    return obter(db, professor_id, turma_id).alunos


def remover_aluno(db: Session, professor_id: int, turma_id: int, aluno_id: int) -> None:
    turma = obter(db, professor_id, turma_id)
    aluno = next((a for a in turma.alunos if a.id == aluno_id), None)
    if aluno is None:
        raise NaoEncontrado("Aluno não encontrado.")
    if db.scalar(select(Redacao.id).where(Redacao.aluno_id == aluno_id).limit(1)):
        raise RegraViolada("O aluno tem redações. Exclua as redações antes.")
    db.delete(aluno)
    db.commit()


def importar_alunos(
    db: Session, professor_id: int, turma_id: int, conteudo: bytes
) -> tuple[int, int]:
    """CSV com cabeçalho nome,matricula. Aceita vírgula ou ponto e vírgula (Excel)."""
    turma = obter(db, professor_id, turma_id)
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("cp1252", errors="replace")

    cabecalho = texto.partition("\n")[0]
    leitor = csv.DictReader(io.StringIO(texto), delimiter=";" if ";" in cabecalho else ",")
    leitor.fieldnames = [(c or "").strip().lower() for c in leitor.fieldnames or []]
    if "nome" not in leitor.fieldnames:
        raise DadosInvalidos("O CSV precisa ter um cabeçalho com a coluna nome.")

    matriculas = {a.matricula for a in turma.alunos if a.matricula}
    importados = ignorados = 0
    for linha in leitor:
        nome = (linha.get("nome") or "").strip()
        matricula = (linha.get("matricula") or "").strip() or None
        if not nome and not matricula:
            continue
        try:
            dados = AlunoCreate(nome=nome, matricula=matricula)
        except ValidationError as erro:
            raise DadosInvalidos(
                f"Linha {leitor.line_num} do CSV inválida. Nada foi importado."
            ) from erro
        if matricula in matriculas:
            ignorados += 1
            continue
        if matricula:
            matriculas.add(matricula)
        db.add(Aluno(turma_id=turma.id, **dados.model_dump()))
        importados += 1
    db.commit()
    return importados, ignorados
