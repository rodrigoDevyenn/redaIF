"""Erros de domínio. Os services lançam; o main.py traduz para status HTTP."""


class ErroDominio(Exception):
    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem


class NaoEncontrado(ErroDominio):
    pass


class RegraViolada(ErroDominio):
    pass


class CredenciaisInvalidas(ErroDominio):
    pass


class AcessoNegado(ErroDominio):
    pass


class ArquivoGrande(ErroDominio):
    pass


class FormatoNaoAceito(ErroDominio):
    pass


class DadosInvalidos(ErroDominio):
    pass


class ErroProcessamento(ErroDominio):
    """Falha ao ler ou corrigir uma redação. Fica gravada em redacoes.mensagem_erro."""
