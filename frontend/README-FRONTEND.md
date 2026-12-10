# RedaIF Frontend

Frontend estático em HTML, CSS e JavaScript puro, integrado à API FastAPI existente.

## Requisitos
- Backend RedaIF executando em `http://127.0.0.1:8000`.
- Navegador moderno.
- Extensão Live Server do VS Code (ou outro servidor estático local).

## Executar
1. Mantenha a pasta `frontend` ao lado da pasta `app` do backend, ou em outro local.
2. No backend, confira `CORS_ORIGINS` no `.env`. Inclua a origem em que o Live Server abrirá o frontend, por exemplo:
   `CORS_ORIGINS=["http://localhost:5500","http://127.0.0.1:5500"]`
3. Inicie o backend na raiz do projeto:
   `fastapi dev app/main.py`
4. Abra `frontend/index.html` com Live Server no VS Code.
5. Acesse a URL exibida pelo Live Server, normalmente `http://127.0.0.1:5500`.

## URL da API
A URL está definida em `js/api.js`:
`const API_BASE = "http://127.0.0.1:8000";`

Altere se o backend estiver em outra porta/host.

## Funcionalidades incluídas
- Cadastro e login de professor.
- Dashboard com resumo das turmas, alunos, lotes e redações concluídas.
- Criação de turmas.
- Cadastro individual e importação CSV de alunos.
- Criação de lotes usando os tipos disponibilizados por `GET /tipos-redacao`.
- Upload de até 50 arquivos por lote.
- Início do processamento e consulta do progresso.
- Consulta das redações e texto extraído.
- Revisão de notas por critério.
- Download de pareceres PDF e relatório CSV.

## Observações
- O login usa OAuth2 form (`username` = e-mail; `password` = senha), conforme o backend.
- O backend precisa estar com `CORRETOR=local` ou `CORRETOR=claude` conforme o modo de uso.
- O corretor local é demonstrativo; suas notas não devem ser usadas como avaliação oficial.
- Este frontend é uma primeira versão funcional para desenvolvimento local, não uma versão pronta para produção.
- O backend aceita origens CORS configuradas em `CORS_ORIGINS`.
- O frontend não implementa ainda tela pública do aluno, histórico de versões detalhado, edição de vínculo aluno/redação ou gestão de textos motivadores.
