from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Lê o .env e as variáveis de ambiente. Faltou algo obrigatório, a API nem sobe."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "RedaIF API"
    secret_key: str = Field(min_length=32)  # sem padrão = OBRIGATÓRIA
    token_minutos: int = Field(default=480, gt=0)
    permitir_cadastro: bool = True
    url_publica: str = "http://localhost:8000"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5500"]

    database_url: str = "sqlite:///./redaif.db"
    upload_dir: Path = Path("uploads")

    corretor: Literal["local", "claude"] = "local"
    ocr: Literal["tesseract", "claude"] = "tesseract"
    anthropic_api_key: str = ""
    claude_modelo: str = "claude-sonnet-5-5"

    redacoes_em_paralelo: int = Field(default=4, ge=1, le=16)
    confianca_minima_ocr: float = Field(default=0.80, ge=0, le=1)

    @field_validator("database_url")
    @classmethod
    def usar_driver_psycopg(cls, url: str) -> str:
        # Render e Supabase entregam postgres:// ou postgresql://; o SQLAlchemy precisa do driver.
        for prefixo in ("postgres://", "postgresql://"):
            if url.startswith(prefixo):
                return "postgresql+psycopg://" + url.removeprefix(prefixo)
        return url

    @model_validator(mode="after")
    def exigir_chave_da_ia(self):
        if "claude" in (self.corretor, self.ocr) and not self.anthropic_api_key:
            raise ValueError("CORRETOR=claude ou OCR=claude exige ANTHROPIC_API_KEY no .env")
        return self


settings = Settings()
