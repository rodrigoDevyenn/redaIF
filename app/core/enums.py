from enum import StrEnum


class StatusLote(StrEnum):
    CRIADO = "CRIADO"                                # aceita upload
    PROCESSANDO = "PROCESSANDO"
    CONCLUIDO = "CONCLUIDO"
    CONCLUIDO_COM_ERROS = "CONCLUIDO_COM_ERROS"      # pode ser processado de novo


class StatusRedacao(StrEnum):
    ENVIADO = "ENVIADO"
    EM_ANALISE = "EM_ANALISE"
    CONCLUIDO = "CONCLUIDO"
    ERRO = "ERRO"


class OrigemCorrecao(StrEnum):
    AUTOMATICA = "AUTOMATICA"
    PROFESSOR = "PROFESSOR"


class EtapaProcessamento(StrEnum):
    EXTRACAO = "extracao"    # lê o arquivo de novo e corrige
    CORRECAO = "correcao"    # só corrige, com o texto já extraído
