"""Unit tests for centralised Pydantic Settings configuration."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.config import Settings


def test_default_settings_are_valid_and_secrets_masked() -> None:
    settings = Settings(GROQ_API_KEY="gsk_super_secret_value", LOCAL_API_TOKEN="tok_secret_value")
    assert settings.API_HOST == "127.0.0.1"
    assert settings.API_PORT == 8000
    assert settings.API_PREFIX == "/api/v1"
    assert settings.RINGS_ENABLED is False
    rendered = repr(settings)
    assert "gsk_super_secret_value" not in rendered
    assert "tok_secret_value" not in rendered


def test_cors_wildcard_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(CORS_ORIGINS=["*"])


def test_invalid_cors_scheme_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(CORS_ORIGINS=["ftp://localhost:5173"])


def test_api_prefix_normalized() -> None:
    settings = Settings(API_PREFIX="/api/v1/")
    assert settings.API_PREFIX == "/api/v1"
