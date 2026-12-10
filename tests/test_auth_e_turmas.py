from tests.conftest import SENHA


def test_api_no_ar(anonimo):
    assert anonimo.get("/").status_code == 200


def test_rotas_exigem_login(anonimo):
    assert anonimo.get("/turmas").status_code == 401
    anonimo.headers["Authorization"] = "Bearer token-falso"
    assert anonimo.get("/turmas").status_code == 401


def test_cadastro_login_e_dto_sem_senha(anonimo):
    dados = {"nome": "Maria Souza", "email": "Maria@escola.edu.br", "senha": SENHA}
    resposta = anonimo.post("/auth/cadastro", json=dados)
    assert resposta.status_code == 201
    assert set(resposta.json()) == {"id", "nome", "email"}
    # e-mail repetido, mesmo com maiúsculas diferentes
    assert anonimo.post("/auth/cadastro", json=dados | {"email": "maria@escola.edu.br"}).status_code == 409
    errada = {"username": "maria@escola.edu.br", "password": "outra-senha"}
    assert anonimo.post("/auth/login", data=errada).status_code == 401


def test_senha_curta_e_recusada(anonimo):
    dados = {"nome": "Maria", "email": "curta@escola.edu.br", "senha": "123"}
    assert anonimo.post("/auth/cadastro", json=dados).status_code == 422


def test_cadastro_fechado(anonimo, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.permitir_cadastro", False)
    dados = {"nome": "Maria", "email": "fechado@escola.edu.br", "senha": SENHA}
    assert anonimo.post("/auth/cadastro", json=dados).status_code == 403


def test_professor_nao_ve_dados_de_outro(novo_professor, cliente, turma, novo_lote, redacao_pdf):
    from tests.conftest import enviar
    lote = novo_lote()
    redacao = enviar(cliente, lote, ("a.pdf", redacao_pdf)).json()[0]["id"]
    outro = novo_professor()
    assert outro.get("/turmas").json() == []
    assert outro.get("/lotes").json() == []
    for caminho in (f"/turmas/{turma['id']}", f"/lotes/{lote}", f"/lotes/{lote}/progresso",
                    f"/lotes/{lote}/relatorio.csv", f"/redacoes/{redacao}",
                    f"/redacoes/{redacao}/arquivo"):
        assert outro.get(caminho).status_code == 404, caminho
    assert outro.delete(f"/redacoes/{redacao}").status_code == 404


def test_importacao_de_alunos(cliente, turma):
    url = f"/turmas/{turma['id']}/alunos"
    # CSV do Excel: ponto e vírgula e acentos em Windows-1252; 2026001 já existe
    csv = "Nome;Matricula\nJosé Araújo;2026010\nRepetido;2026001\n".encode("cp1252")
    resposta = cliente.post(f"{url}/importar", files={"arquivo": csv})
    assert resposta.json() == {"importados": 1, "ignorados": 1}
    assert "José Araújo" in [a["nome"] for a in cliente.get(url).json()]
    assert cliente.post(f"{url}/importar", files={"arquivo": b"x,y\n1,2"}).status_code == 422
    repetida = {"nome": "Outra Pessoa", "matricula": "2026001"}
    assert cliente.post(url, json=repetida).status_code == 409


def test_turma_com_lote_nao_e_excluida(cliente, turma, novo_lote):
    lote = novo_lote()
    assert cliente.delete(f"/turmas/{turma['id']}").status_code == 409
    assert cliente.delete(f"/lotes/{lote}").status_code == 204
    assert cliente.delete(f"/turmas/{turma['id']}").status_code == 204
