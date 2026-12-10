"""Cada execução usa um banco SQLite e uma pasta de arquivos temporários."""

import os
import tempfile
from pathlib import Path

# As variáveis precisam existir ANTES de importar o app. TEST_DATABASE_URL permite testar no Postgres.
_pasta = Path(tempfile.mkdtemp(prefix="redaif-testes-"))
os.environ.update({
    "SECRET_KEY": "chave-usada-somente-nos-testes-automatizados",
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_pasta / 'teste.db'}"),
    "UPLOAD_DIR": str(_pasta / "uploads"),
    "URL_PUBLICA": "http://testserver",
    "PERMITIR_CADASTRO": "true",
    "CORRETOR": "local",
    "OCR": "tesseract",
})

import pymupdf  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

RAIZ = Path(__file__).parent.parent
TEMA = "Desafios para a valorização da herança africana no Brasil"
SENHA = "senha-bem-longa"


@pytest.fixture(scope="session", autouse=True)
def banco():
    """O esquema dos testes vem das migrações, igual à produção."""
    config = Config(RAIZ / "alembic.ini")
    command.upgrade(config, "head")
    yield
    command.downgrade(config, "base")


@pytest.fixture
def anonimo(banco):
    with TestClient(app) as cliente:
        yield cliente


_contador = 0


@pytest.fixture
def novo_professor(banco):
    """Cria um professor novo e devolve um cliente já logado."""
    def criar() -> TestClient:
        global _contador
        _contador += 1
        email = f"professor{_contador}@escola.edu.br"
        cliente = TestClient(app)
        dados = {"nome": "Carlos Mendes", "email": email, "senha": SENHA}
        assert cliente.post("/auth/cadastro", json=dados).status_code == 201
        login = cliente.post("/auth/login", data={"username": email, "password": SENHA})
        cliente.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
        return cliente
    return criar


@pytest.fixture
def cliente(novo_professor):
    return novo_professor()


@pytest.fixture
def turma(cliente):
    dados = {"instituicao": "Instituto Federal do Piauí", "campus": "Teresina-Central",
             "disciplina": "Redação", "nome": "3ºA", "ano": 2026}
    turma = cliente.post("/turmas", json=dados).json()
    csv = (RAIZ / "exemplos" / "alunos.csv").read_bytes()
    resposta = cliente.post(f"/turmas/{turma['id']}/alunos/importar", files={"arquivo": csv})
    assert resposta.json() == {"importados": 3, "ignorados": 0}
    return turma


@pytest.fixture
def novo_lote(cliente, turma):
    def criar(tipo: str = "enem", **extra) -> int:
        dados = {"turma_id": turma["id"], "tipo_redacao": tipo, "tema": TEMA, **extra}
        resposta = cliente.post("/lotes", json=dados)
        assert resposta.status_code == 201, resposta.text
        return resposta.json()["id"]
    return criar


@pytest.fixture(scope="session")
def redacao_pdf() -> bytes:
    return (RAIZ / "exemplos" / "redacao_joao_silva.pdf").read_bytes()


def criar_pdf(texto: str) -> bytes:
    documento = pymupdf.open()
    documento.new_page().insert_text((50, 60), texto, fontsize=11)
    return documento.tobytes()


def enviar(cliente, lote_id: int, *arquivos: tuple[str, bytes]):
    return cliente.post(f"/lotes/{lote_id}/redacoes", files=[("arquivos", a) for a in arquivos])
