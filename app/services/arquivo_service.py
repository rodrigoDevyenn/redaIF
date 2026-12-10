"""Guarda os arquivos enviados em disco. Para usar S3 ou similar, troque só este módulo."""

from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.core.exceptions import NaoEncontrado
from app.services.corretores.base import DOCX, JPG, PDF, PNG

EXTENSOES = {PDF: "pdf", JPG: "jpg", PNG: "png", DOCX: "docx"}


def salvar(lote_id: int, dados: bytes, tipo_mime: str) -> str:
    # O nome enviado pelo usuário nunca vira caminho no disco
    chave = f"{lote_id}/{uuid4().hex}.{EXTENSOES[tipo_mime]}"
    destino = settings.upload_dir / chave
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return chave


def caminho(chave: str) -> Path:
    arquivo = settings.upload_dir / chave
    if not arquivo.is_file():
        raise NaoEncontrado("O arquivo original não está mais disponível no servidor.")
    return arquivo


def apagar(chave: str) -> None:
    (settings.upload_dir / chave).unlink(missing_ok=True)
