"""Centralised Pydantic Settings configuration for RingCraft (LOCAL, CLOUD, and TEST modes)."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application & Mode
    APP_NAME: str = "RingCraft"
    APP_VERSION: str = "0.2.0"
    APP_ENV: Literal["development", "testing", "production"] = "development"
    APP_MODE: Literal["LOCAL", "CLOUD", "TEST"] = "LOCAL"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Local API Server
    API_HOST: str = "127.0.0.1"
    API_PORT: int = Field(default=8000, ge=1, le=65535)
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "https://ringcraft-web.chillalyash2005.workers.dev",
        ]
    )
    ALLOWED_HOSTS: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "localhost", "testserver"]
    )
    LOCAL_API_TOKEN: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32))
    )

    # Local Storage & SQLite Database
    DATA_DIR: Path = Path("runtime_data")
    DATABASE_URL: str = "sqlite:///./runtime_data/ringcraft.db"
    SANDBOX_ROOT: Path = Path("runtime_data/sandboxes")
    UNDO_ROOT: Path = Path("runtime_data/.rings_undo")
    MAX_SANDBOX_COUNT: int = Field(default=50, ge=1, le=1000)
    MAX_SNAPSHOT_STORAGE_BYTES: int = Field(default=100 * 1024 * 1024, ge=1024)

    # LLM Providers (preserved from backend/workflow/agents.py; no network calls at init)
    GROQ_API_KEY: SecretStr | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    GEMINI_API_KEY: SecretStr | None = None
    GOOGLE_API_KEY: SecretStr | None = None
    GEMINI_MODEL: str = "gemini-3.6-flash"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen3:8b"

    # Official Rings Integration (disabled until official runtime/SDK is verified)
    RINGS_ENABLED: bool = False

    # Firebase Cloud Infrastructure (disabled by default for offline LOCAL mode)
    FIREBASE_ENABLED: bool = False
    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_AUTH_ENABLED: bool = False
    FIREBASE_FIRESTORE_ENABLED: bool = False
    FIREBASE_STORAGE_ENABLED: bool = False
    FIREBASE_STORAGE_BUCKET: str | None = None
    GOOGLE_APPLICATION_CREDENTIALS: SecretStr | None = None
    FIRESTORE_EMULATOR_HOST: str | None = None
    FIREBASE_AUTH_EMULATOR_HOST: str | None = None

    @field_validator("API_PREFIX")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_PREFIX must start with '/'.")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _validate_cors_origins(cls, origins: list[str]) -> list[str]:
        validated: list[str] = []
        for origin in origins:
            item = origin.strip().rstrip("/")
            if item == "*":
                raise ValueError("Wildcard '*' is not permitted in CORS_ORIGINS.")
            if not (item.startswith("http://") or item.startswith("https://")):
                raise ValueError(f"Invalid CORS origin '{origin}': must use http:// or https://.")
            validated.append(item)
        return validated

    @field_validator("LOCAL_API_TOKEN", mode="before")
    @classmethod
    def _ensure_non_empty_token(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return SecretStr(secrets.token_urlsafe(32))
        return value

    @model_validator(mode="after")
    def _validate_mode_and_firebase(self) -> "Settings":
        if self.APP_MODE == "CLOUD":
            if self.FIRESTORE_EMULATOR_HOST or self.FIREBASE_AUTH_EMULATOR_HOST:
                raise ValueError("Firebase emulator hosts are forbidden in CLOUD mode.")
            if not self.FIREBASE_ENABLED:
                raise ValueError("FIREBASE_ENABLED must be true in CLOUD mode.")
            if not (self.FIREBASE_PROJECT_ID and self.FIREBASE_PROJECT_ID.strip()):
                raise ValueError("FIREBASE_PROJECT_ID is required in CLOUD mode.")
            if not self.FIREBASE_AUTH_ENABLED or not self.FIREBASE_FIRESTORE_ENABLED:
                raise ValueError("FIREBASE_AUTH_ENABLED and FIREBASE_FIRESTORE_ENABLED are required in CLOUD mode.")

        if self.FIREBASE_STORAGE_ENABLED and not (
            self.FIREBASE_STORAGE_BUCKET and self.FIREBASE_STORAGE_BUCKET.strip()
        ):
            raise ValueError("FIREBASE_STORAGE_BUCKET is required when FIREBASE_STORAGE_ENABLED is true.")

        return self

    @property
    def has_groq_key(self) -> bool:
        return bool(self.GROQ_API_KEY and self.GROQ_API_KEY.get_secret_value().strip())

    @property
    def has_gemini_key(self) -> bool:
        g1 = self.GEMINI_API_KEY and self.GEMINI_API_KEY.get_secret_value().strip()
        g2 = self.GOOGLE_API_KEY and self.GOOGLE_API_KEY.get_secret_value().strip()
        return bool(g1 or g2)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
