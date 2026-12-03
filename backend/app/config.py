"""Application settings, loaded from environment variables and `backend/.env`.

Every setting is required: there are no defaults in code. Copy `.env.example` to `.env`.
Relative paths in `.env` are resolved from the `backend/` folder, not from the folder
the command is started in.
"""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

Currency = Literal["EUR", "USD"]
FailureTarget = Literal["none", "google", "meta", "both"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: Path
    data_dir: Path
    default_currency: Currency
    fx_api_url: str
    # Divides EUR amounts when reporting in USD: 0 or less would break every conversion.
    fx_fallback_usd_eur: Decimal = Field(gt=0)
    simulate_failure: FailureTarget
    log_level: str

    @field_validator("database_path", "data_dir")
    @classmethod
    def resolve_from_backend_dir(cls, path: Path) -> Path:
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
