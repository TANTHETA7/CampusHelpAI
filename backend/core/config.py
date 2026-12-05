"""Application configuration with strict environment validation."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "CampusHelpAI API"
    APP_VERSION: str = "2.0.0"
    APP_ENV: Literal["development", "testing", "production"] = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = Field(..., min_length=12)
    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)

    CORS_ALLOW_ORIGINS: str = "http://localhost:8501,http://127.0.0.1:8501"
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=60, ge=1, le=10000)
    AUTH_RATE_LIMIT_PER_MINUTE: int = Field(default=15, ge=1, le=1000)

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_CHAT_MODEL: str = "llama3.1:8b"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text:latest"
    EMBEDDING_DIM: int = Field(default=768, ge=64, le=4096)
    LLM_TIMEOUT_SECONDS: float = Field(default=60.0, ge=1.0, le=300.0)
    EMBED_TIMEOUT_SECONDS: float = Field(default=20.0, ge=1.0, le=120.0)

    AUTO_APPROVE_CONFIDENCE_THRESHOLD: float = Field(default=0.80, ge=0.0, le=1.0)
    MIN_EVIDENCE_SCORE: float = Field(default=0.35, ge=0.0, le=1.0)

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = ""

    IMAP_HOST: str = ""
    IMAP_PORT: int = 993
    IMAP_USER: str = ""
    IMAP_PASSWORD: str = ""

    @field_validator("DATABASE_URL")
    @classmethod
    def _validate_db_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL SQLAlchemy URL (postgresql+psycopg://...).")
        return cleaned

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _validate_secret(cls, value: str) -> str:
        cleaned = value.strip()
        weak_tokens = {"changeme", "secret", "default", "dev-secret", "password", "test-secret"}
        if len(cleaned) < 32 or cleaned.lower() in weak_tokens:
            raise ValueError("JWT_SECRET_KEY must be a non-placeholder secret with at least 32 characters.")
        return cleaned

    @field_validator("CORS_ALLOW_ORIGINS")
    @classmethod
    def _validate_cors(cls, value: str) -> str:
        origins = [o.strip() for o in value.split(",") if o.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ALLOW_ORIGINS when credentials are used.")
        return ",".join(origins)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOW_ORIGINS.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated Settings instance."""
    return Settings()
