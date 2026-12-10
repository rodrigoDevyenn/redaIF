# RedaIF API

Backend em FastAPI que corrige redações do ENEM e TCCs. O professor envia os arquivos em lote, a API lê o texto, dá nota por critério e gera os pareceres. O professor revisa as notas e compartilha o resultado com o aluno por link.

## Rodar do zero

Precisa de Python 3.12 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
alembic upgrade head
fastapi dev app/main.py
```

Abra http://127.0.0.1:8000/docs. Crie a conta em `POST /auth/cadastro`, clique em **Authorize** e entre com o e-mail no campo `username`.

Para testar o fluxo completo, use os arquivos da pasta `exemplos/` ou execute o `requests.http` de cima para baixo.

## Escolher o corretor

| No `.env` | O que faz | Quando usar |
|---|---|---|
| `CORRETOR=local` (padrão) | Conta conectivos, citações e erros comuns. Não entende o texto. | Desenvolver e demonstrar. **As notas não servem para lançar.** |
| `CORRETOR=claude` | Correção com IA, guiada pela rubrica. | Uso real. Exige `ANTHROPIC_API_KEY`, que é paga por uso. |
| `OCR=tesseract` (padrão) | Lê imagem e PDF escaneado com texto **impresso**. | Exige o [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) com o idioma português. |
| `OCR=claude` | Lê redação **manuscrita**. | Exige `ANTHROPIC_API_KEY`. |

PDF digital e DOCX não usam OCR.

## Estrutura

```text
redaif-api/
├─ app/
│  ├─ main.py                  liga tudo: CORS, rotas, erro de domínio -> status HTTP
│  ├─ routers/                 endpoints: recebem, delegam e respondem
│  ├─ services/                regras de negócio; não conhecem HTTP
│  │  ├─ auth, turma, lote, redacao, correcao, relatorio
│  │  ├─ processamento_service.py   pipeline: arquivo -> texto -> correção
│  │  ├─ extracao_service.py        PDF, DOCX e OCR
│  │  ├─ arquivo_service.py         arquivos em disco
│  │  ├─ claude_client.py           único ponto que chama a IA
│  │  └─ corretores/                um arquivo por tipo: enem.py, tcc.py
│  ├─ models/                  entidades (tabelas)
│  ├─ schemas/                 DTOs de entrada e saída
│  ├─ db/database.py           engine, sessão e Base
│  └─ core/                    settings, segurança, enums e erros de domínio
├─ alembic/versions/           migrações
├─ tests/                      pytest + TestClient
├─ exemplos/                   redação e CSV de alunos para testar
├─ requests.http               fluxo completo no REST Client
├─ .env.example
├─ requirements.txt
└─ Dockerfile
```

## Fluxo principal

| Passo | Rota |
|---|---|
| 1. Entrar | `POST /auth/login` |
| 2. Criar a turma e importar alunos | `POST /turmas`, `POST /turmas/{id}/alunos/importar` |
| 3. Criar o lote com tipo e tema | `POST /lotes` |
| 4. Enviar os arquivos | `POST /lotes/{id}/redacoes` |
| 5. Iniciar a correção | `POST /lotes/{id}/processar` (responde 202 e segue em segundo plano) |
| 6. Acompanhar | `GET /lotes/{id}/progresso` |
| 7. Ver e revisar | `GET /redacoes/{id}/correcao`, `PATCH /correcoes/{id}` |
| 8. Baixar | `GET /lotes/{id}/pareceres.pdf`, `GET /lotes/{id}/relatorio.csv` |
| 9. Compartilhar | `POST /lotes/{id}/compartilhar` |

A lista completa está em `/docs`.

## Regras de negócio

- **ENEM:** 5 competências de 0 a 200, só em múltiplos de 40. Total de 0 a 1000. Aceita PDF, JPG e PNG de até 10 MB.
- **TCC:** 6 critérios com pesos, total de 0 a 10. Aceita PDF e DOCX de até 25 MB. A estrutura é conferida pelos títulos das seções. Margem, fonte e espaçamento **não** são verificados.
- **Nota zero:** folha em branco e texto de até 7 linhas, descontadas as copiadas dos textos motivadores, zeram sem chamar a IA. A IA avalia fuga ao tema, tipo textual e os outros motivos. Toda redação zerada fica marcada com `requer_revisao`.
- **Leitura ruim não zera:** se o OCR leu mal, a redação vai para `ERRO` e o professor digita o texto.
- **Aluno pelo nome do arquivo:** `redacao_joao_silva.pdf` é vinculada a João Pedro da Silva se só um aluno da turma combinar. Na dúvida, fica sem vínculo e o professor escolhe em `PATCH /redacoes/{id}`.
- **Versões:** revisar ou reprocessar cria uma versão nova da correção. As anteriores ficam guardadas.
- **Isolamento:** cada professor só enxerga as próprias turmas. O resto responde 404.
- **LGPD:** o nome cadastrado do aluno é retirado do texto antes da correção com IA. Com `OCR=claude`, a imagem da folha vai inteira: se o nome estiver escrito nela, ele vai junto.

## Incluir outro tipo de redação

1. Crie `app/services/corretores/concurso.py` seguindo o modelo de `enem.py`.
2. Acrescente-o em `TIPOS`, no `app/services/corretores/__init__.py`.

Nenhuma rota, tabela ou service muda. O corretor local só conhece os critérios do ENEM e do TCC; tipos novos usam `CORRETOR=claude`.

## Testes

```bash
pytest
```

Usam banco temporário e IA simulada: não gastam crédito nem mexem nos seus dados.

## Deploy com Docker

```bash
docker build -t redaif-api .
docker run -p 8000:8000 --env-file .env redaif-api
```

No Render, crie um Web Service a partir do repositório e cadastre as variáveis do `.env.example` no painel. Em produção:

- `DATABASE_URL` de um PostgreSQL. O SQLite dentro do contêiner se perde a cada deploy.
- `SECRET_KEY` própria e `URL_PUBLICA` com o endereço do serviço.
- `PERMITIR_CADASTRO=false` depois de criar as contas, para ninguém de fora usar a sua chave de IA.
- Um disco persistente em `UPLOAD_DIR`. Sem ele, os arquivos originais somem a cada deploy; textos, notas e pareceres continuam no banco.
- Uma única instância da API, porque o processamento roda dentro dela.

## O que o MVP simplifica em relação à especificação

| Especificação | Neste MVP | Quando evoluir |
|---|---|---|
| Celery + Redis | `BackgroundTasks` do FastAPI, com 4 redações em paralelo | Mais de uma instância da API |
| S3 / MinIO | Pasta em disco (`arquivo_service.py`) | Hospedagem sem disco persistente |
| Perfis admin, professor e aluno | Só professor; o aluno usa o link | Gestão por instituição |
| Tabelas de instituição, campus e disciplina | Campos da turma | Gestão por instituição |
| Access + refresh token | Um token de 8 horas | Aplicativo com sessão longa |
| Google Vision e LanguageTool | Claude lê o manuscrito e avalia a gramática | Comparar precisão com redações reais |
| Dupla correção e uma chamada por competência | Uma chamada por redação | Medir a concordância com corretores humanos |
| Rubrica em YAML | Rubrica em Python (`corretores/`) | Edição da rubrica por quem não programa |
| Auditoria, limite de requisições, métricas, envio de e-mail, resumo da turma | Não incluídos | Antes de abrir para várias escolas |
| Rotas em inglês, com prefixo `/api/v1` | Rotas em português, como no encarte | - |
