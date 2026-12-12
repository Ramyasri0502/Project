from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TrustVault"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "dev-only-change-before-production-32bytes"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/trustvault"
    TEST_DATABASE_URL: str | None = None

    FRONTEND_ORIGIN: str = "http://localhost:5173"
    SESSION_COOKIE_NAME: str = "trustvault_session"
    SESSION_TTL_HOURS: int = 24
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MiB default

    STORAGE_BACKEND: Literal["local", "supabase"] = "local"
    STORAGE_LOCAL_DIR: str = str(BASE_DIR / "private_storage")

    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "trustvault-private"

    @field_validator("COOKIE_SAMESITE", "STORAGE_BACKEND", mode="before")
    @classmethod
    def normalize_lowercase_literals(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("DATABASE_URL", "TEST_DATABASE_URL", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value: str | None) -> str | None:
        if not value:
            return value
        # Normalize Render/Heroku/Supabase postgres:// or postgresql:// URLs to psycopg3 driver.
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def effective_cookie_secure(self) -> bool:
        # Always require Secure cookies in production.
        return True if self.is_production else self.COOKIE_SECURE


@lru_cache
def get_settings() -> Settings:
    return Settings()
