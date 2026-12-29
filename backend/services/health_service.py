"""Health, readiness, and safe LLM provider inspection services (no network calls)."""

from __future__ import annotations

import importlib.util

from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.core.database import check_database_connectivity
from backend.schemas.health import (
    ProviderStatusItem,
    ProvidersStatusResponse,
    ReadinessChecks,
    ReadinessResponse,
)


def _is_module_installed(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def evaluate_readiness(settings: Settings, db: Session) -> ReadinessResponse:
    """Check database connectivity, configuration validity, and runtime storage."""
    db_ok = False
    try:
        db_ok = check_database_connectivity(db)
    except Exception:
        db_ok = False

    storage_ok = settings.DATA_DIR.exists() and settings.SANDBOX_ROOT.exists()
    config_ok = bool(settings.APP_NAME and settings.API_PREFIX)

    checks = ReadinessChecks(
        database="available" if db_ok else "unavailable",
        configuration="valid" if config_ok else "invalid",
        runtime_storage="available" if storage_ok else "unavailable",
    )
    overall = "ready" if (db_ok and storage_ok and config_ok) else "not_ready"
    return ReadinessResponse(status=overall, checks=checks)


def get_providers_status(settings: Settings) -> ProvidersStatusResponse:
    """Inspect local provider dependency and configuration state without calling external APIs."""
    providers = [
        ProviderStatusItem(
            name="groq",
            model=settings.GROQ_MODEL,
            configured=settings.has_groq_key,
            dependency_available=_is_module_installed("langchain_groq"),
        ),
        ProviderStatusItem(
            name="gemini",
            model=settings.GEMINI_MODEL,
            configured=settings.has_gemini_key,
            dependency_available=_is_module_installed("langchain_google_genai"),
        ),
        ProviderStatusItem(
            name="ollama",
            model=settings.OLLAMA_MODEL,
            configured=bool(settings.OLLAMA_BASE_URL.strip()),
            dependency_available=_is_module_installed("langchain_ollama"),
        ),
    ]
    return ProvidersStatusResponse(providers=providers)
