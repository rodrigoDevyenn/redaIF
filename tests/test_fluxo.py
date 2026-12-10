"""Fluxo completo pela API: upload -> processamento -> revisão -> parecer -> link do aluno."""

import csv
import io

import pymupdf
import pytest

from app.core.enums import StatusLote, StatusRedacao
from app.db.database import SessionLocal
from app.models import Lote, Redacao
from app.services.processamento_service import recuperar_interrompidos
from tests.conftest import criar_pdf, enviar


def texto_do_pdf(dados: bytes) -> str:
    with pymupdf.open(stream=dados, filetype="pdf") as pdf:
        return " ".join(" ".join(p.get_text() for p in pdf).split())


@pytest.fixture
def lote_corrigido(cliente, novo_lote, redacao_pdf):
    lote = novo_lote()
    resposta = enviar(
        cliente, lote,
        ("redacao_joao_silva.pdf", redacao_pdf),
        ("redacao_ana_lima.pdf", criar_pdf("Texto curto demais.\nSó duas linhas.")),
    )
    assert resposta.status_code == 201, resposta.text
    assert cliente.post(f"/lotes/{lote}/processar").status_code == 202
    return lote, [r["id"] for r in resposta.json()]


def test_upload_vincula_aluno_pelo_nome_do_arquivo(cliente, novo_lote, redacao_pdf):
    redacao = enviar(cliente, novo_lote(), ("redacao_joao_silva.pdf", redacao_pdf)).json()[0]
    assert redacao["aluno"]["nome"] == "João Pedro da Silva"
    assert redacao["status"] == "ENVIADO"
    assert not {"chave_arquivo", "sha256"} & set(redacao)


def test_processamento_enem(cliente, lote_corrigido):
    lote, (joao, ana) = lote_corrigido
    progresso = cliente.get(f"/lotes/{lote}/progresso").json()
    assert progresso == {
        "lote_id": lote, "status": "CONCLUIDO", "total": 2, "concluidas": 2, "falhas": 0,
        "pendentes": 0, "percentual": 100.0, "tempo_estimado_segundos": 0,
    }
    correcao = cliente.get(f"/redacoes/{joao}/correcao").json()
    assert [c["codigo"] for c in correcao["criterios"]] == ["C1", "C2", "C3", "C4", "C5"]
    assert all(c["nota"] in (0, 40, 80, 120, 160, 200) for c in correcao["criterios"])
    assert correcao["nota_total"] == sum(c["nota"] for c in correcao["criterios"]) > 0
    # a anotação aponta para o lugar certo do texto
    texto = cliente.get(f"/redacoes/{joao}").json()["texto_extraido"]
    marca = correcao["anotacoes"][0]
    assert texto[marca["posicao_inicio"]:marca["posicao_fim"]].lower() == "fazem muitos anos"

    zerada = cliente.get(f"/redacoes/{ana}/correcao").json()
    assert zerada["zerada"] and zerada["nota_total"] == 0
    assert "Texto insuficiente" in zerada["motivo_zero"]
    assert cliente.get(f"/redacoes/{ana}").json()["requer_revisao"] is True


def test_revisao_do_professor_cria_versao(cliente, lote_corrigido):
    _, (_, ana) = lote_corrigido
    original = cliente.get(f"/redacoes/{ana}/correcao").json()
    url = f"/correcoes/{original['id']}"
    assert cliente.patch(url, json={"criterios": [{"codigo": "C1", "nota": 130}]}).status_code == 422
    assert cliente.patch(url, json={"criterios": [{"codigo": "C9", "nota": 40}]}).status_code == 422
    assert cliente.patch(url, json={}).status_code == 422

    revisao = {"criterios": [{"codigo": "C1", "nota": 120, "justificativa": "Bom."}]}
    nova = cliente.patch(url, json=revisao)
    assert nova.status_code == 201
    assert nova.json()["versao"] == 2
    assert nova.json()["origem"] == "PROFESSOR"
    assert nova.json()["nota_total"] == 120
    assert nova.json()["zerada"] is False
    assert cliente.get(f"/redacoes/{ana}").json()["requer_revisao"] is False
    assert [c["nota_total"] for c in cliente.get(f"/redacoes/{ana}/correcoes").json()] == [0, 120]
    assert cliente.patch(url, json=revisao).status_code == 409  # versão antiga


def test_pdf_do_lote_em_ordem_alfabetica_e_csv(cliente, lote_corrigido):
    lote, _ = lote_corrigido
    pdf = cliente.get(f"/lotes/{lote}/pareceres.pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    texto = texto_do_pdf(pdf.content)
    assert 0 < texto.index("Ana Lima") < texto.index("João Pedro da Silva")
    for esperado in ("3ºA", "Redação", "Teresina-Central"):
        assert esperado in texto

    conteudo = cliente.get(f"/lotes/{lote}/relatorio.csv").content.decode("utf-8-sig")
    linhas = list(csv.DictReader(io.StringIO(conteudo), delimiter=";"))
    assert [linha["Aluno"] for linha in linhas] == ["Ana Lima", "João Pedro da Silva"]
    assert linhas[0]["C1"] == linhas[0]["Total"] == "0"


def test_link_do_aluno(cliente, anonimo, lote_corrigido):
    lote, (joao, _) = lote_corrigido
    url = cliente.post(f"/redacoes/{joao}/compartilhar", json={"dias": 7}).json()["url"]
    assert "João Pedro da Silva" in texto_do_pdf(anonimo.get(url).content)
    dados = anonimo.get(f"{url}/dados").json()
    assert dados["aluno"] == "João Pedro da Silva"
    assert not {"id", "redacao_id", "modelo"} & set(dados)

    # um link novo derruba o antigo; revogar derruba o novo
    links = cliente.post(f"/lotes/{lote}/compartilhar", json={}).json()
    assert len(links) == 2
    assert anonimo.get(url).status_code == 404
    novo = next(link["url"] for link in links if link["redacao_id"] == joao)
    assert anonimo.get(novo).status_code == 200
    assert cliente.delete(f"/redacoes/{joao}/compartilhar").status_code == 204
    assert anonimo.get(novo).status_code == 404


def test_link_expirado(cliente, anonimo, lote_corrigido):
    from datetime import UTC, datetime, timedelta
    _, (joao, _) = lote_corrigido
    url = cliente.post(f"/redacoes/{joao}/compartilhar", json={"dias": 1}).json()["url"]
    with SessionLocal() as db:
        db.get(Redacao, joao).link_expira_em = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()
    assert anonimo.get(url).status_code == 404


def test_regras_de_upload(cliente, novo_lote, redacao_pdf):
    lote = novo_lote()
    assert enviar(cliente, lote, ("x.pdf", b"isto nao e um pdf")).status_code == 415
    assert enviar(cliente, lote, ("x.pdf", b"%PDF-" + b"0" * 10 * 1024 * 1024)).status_code == 413
    muitos = [(f"{i}.pdf", b"%PDF-" + str(i).encode()) for i in range(51)]
    assert enviar(cliente, lote, *muitos).status_code == 413
    # tudo ou nada: o segundo arquivo é cópia do primeiro
    assert enviar(cliente, lote, ("a.pdf", redacao_pdf), ("b.pdf", redacao_pdf)).status_code == 409
    assert cliente.get(f"/lotes/{lote}/redacoes").json() == []


def test_regras_de_lote(cliente, turma, novo_lote, lote_corrigido, redacao_pdf):
    vazio = novo_lote()
    assert cliente.post(f"/lotes/{vazio}/processar").status_code == 409
    assert cliente.get(f"/lotes/{vazio}/pareceres.pdf").status_code == 409
    sem_tema = {"turma_id": turma["id"], "tipo_redacao": "enem"}
    assert cliente.post("/lotes", json=sem_tema).status_code == 409
    assert cliente.post("/lotes", json=sem_tema | {"tipo_redacao": "xyz"}).status_code == 422
    concluido, _ = lote_corrigido
    assert cliente.post(f"/lotes/{concluido}/processar").status_code == 409
    assert enviar(cliente, concluido, ("novo.pdf", redacao_pdf + b" ")).status_code == 409


def test_erro_em_uma_redacao_nao_para_o_lote(cliente, novo_lote, redacao_pdf):
    lote = novo_lote()
    _, ruim = enviar(
        cliente, lote, ("joao_silva.pdf", redacao_pdf), ("corrompido.pdf", b"%PDF-1.7 lixo")
    ).json()
    cliente.post(f"/lotes/{lote}/processar")
    progresso = cliente.get(f"/lotes/{lote}/progresso").json()
    assert (progresso["status"], progresso["concluidas"], progresso["falhas"]) == (
        "CONCLUIDO_COM_ERROS", 1, 1)
    detalhe = cliente.get(f"/redacoes/{ruim['id']}").json()
    assert detalhe["status"] == "ERRO" and "corrompido" in detalhe["mensagem_erro"]

    # o professor digita o texto e processa de novo só o que falhou
    texto = "Portanto, o governo deve valorizar a herança africana no Brasil. " * 20
    assert cliente.patch(f"/redacoes/{ruim['id']}", json={"texto_extraido": texto}).status_code == 200
    assert cliente.post(f"/lotes/{lote}/processar").status_code == 202
    assert cliente.get(f"/lotes/{lote}").json()["status"] == "CONCLUIDO"
    assert len(cliente.get(f"/redacoes/{ruim['id']}/correcoes").json()) == 1


def test_reprocessar_guarda_versoes(cliente, novo_lote, redacao_pdf):
    lote = novo_lote()
    redacao = enviar(cliente, lote, ("joao_silva.pdf", redacao_pdf)).json()[0]["id"]
    url = f"/redacoes/{redacao}/reprocessar"
    assert cliente.post(url, json={"etapa": "correcao"}).status_code == 409  # lote não processado
    cliente.post(f"/lotes/{lote}/processar")
    for etapa in ("extracao", "correcao"):
        resposta = cliente.post(url, json={"etapa": etapa})
        assert resposta.status_code == 202
        assert resposta.json()["status"] == "EM_ANALISE"
    assert [c["versao"] for c in cliente.get(f"/redacoes/{redacao}/correcoes").json()] == [1, 2, 3]
    assert cliente.get(f"/lotes/{lote}").json()["status"] == "CONCLUIDO"


def test_vincular_aluno_e_baixar_original(cliente, turma, novo_lote, redacao_pdf):
    redacao = enviar(cliente, novo_lote(), ("foto 123.pdf", redacao_pdf)).json()[0]
    assert redacao["aluno"] is None
    aluno = cliente.get(f"/turmas/{turma['id']}/alunos").json()[0]
    url = f"/redacoes/{redacao['id']}"
    assert cliente.patch(url, json={"aluno_id": aluno["id"]}).json()["aluno"] == aluno
    assert cliente.patch(url, json={"aluno_id": 999999}).status_code == 404
    assert cliente.get(f"{url}/arquivo").content == redacao_pdf
    assert cliente.delete(f"/turmas/{turma['id']}/alunos/{aluno['id']}").status_code == 409
    assert cliente.delete(url).status_code == 204
    assert cliente.get(url).status_code == 404


def test_servidor_caiu_no_meio_do_lote(cliente, novo_lote, redacao_pdf):
    lote = novo_lote()
    em_analise, na_fila = enviar(
        cliente, lote, ("a.pdf", redacao_pdf), ("b.pdf", criar_pdf("outro"))
    ).json()
    with SessionLocal() as db:
        db.get(Lote, lote).status = StatusLote.PROCESSANDO
        db.get(Redacao, em_analise["id"]).status = StatusRedacao.EM_ANALISE
        db.commit()
    assert cliente.post(f"/lotes/{lote}/processar").status_code == 409
    assert cliente.delete(f"/lotes/{lote}").status_code == 409
    recuperar_interrompidos()
    assert cliente.get(f"/lotes/{lote}").json()["status"] == "CONCLUIDO_COM_ERROS"
    assert cliente.post(f"/lotes/{lote}/processar").status_code == 202
    assert cliente.get(f"/lotes/{lote}").json()["status"] == "CONCLUIDO"
