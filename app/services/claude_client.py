"""Único ponto do projeto que fala com a API da Anthropic."""

from functools import lru_cache

import anthropic
from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.exceptions import ErroProcessamento


@lru_cache
def _cliente() -> anthropic.Anthropic:
    # O SDK já repete sozinho em falhas temporárias (limite de uso, timeout, erro 5xx).
    return anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=3, timeout=180)


def pedir[T: BaseModel](sistema: str, conteudo: str | list, formato: type[T]) -> tuple[T, int, int]:
    """Devolve (resposta validada, tokens de entrada, tokens de saída)."""
    try:
        resposta = _cliente().messages.parse(
            model=settings.claude_modelo,
            max_tokens=16_000,
            system=sistema,
            messages=[{"role": "user", "content": conteudo}],
            output_format=formato,
        )
    except ValidationError as erro:
        raise ErroProcessamento("A IA devolveu uma resposta incompleta. Tente de novo.") from erro
    except anthropic.AuthenticationError as erro:
        raise ErroProcessamento("ANTHROPIC_API_KEY inválida.") from erro
    except anthropic.APIStatusError as erro:
        raise ErroProcessamento(f"A IA recusou o pedido (HTTP {erro.status_code}).") from erro
    except anthropic.APIConnectionError as erro:
        raise ErroProcessamento("Não foi possível conectar à IA. Tente de novo.") from erro

    if resposta.parsed_output is None:
        raise ErroProcessamento("A IA não avaliou este texto. Corrija manualmente.")
    return resposta.parsed_output, resposta.usage.input_tokens, resposta.usage.output_tokens
