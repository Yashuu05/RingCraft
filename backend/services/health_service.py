"""Health, readiness (LOCAL SQLite + CLOUD Firebase), and safe LLM provider inspection."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.core.database import check_database_connectivity
from backend.models import Base
from backend.schemas.health import (
    ProviderStatusItem,
    ProvidersStatusResponse,
    ReadinessChecks,
    ReadinessResponse,
    SchemaStatus,
)


def _is_module_installed(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def _get_expected_alembic_head() -> str | None:
    ini_path = Path("alembic.ini")
    if not ini_path.exists():
        return None
    cfg = AlembicConfig(str(ini_path))
    script = ScriptDirectory.from_config(cfg)
    return script.get_current_head()


def _inspect_schema_status(db: Session) -> tuple[SchemaStatus, str | None, str | None]:
    expected_head = _get_expected_alembic_head()
    bind = db.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names())
    required_tables = set(Base.metadata.tables.keys())

    if not existing_tables or ("alembic_version" not in existing_tables and not required_tables.intersection(existing_tables)):
        return "uninitialized", None, expected_head

    current_rev: str | None = None
    if "alembic_version" in existing_tables:
        current_rev = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()

    if not required_tables.issubset(existing_tables):
        return "incompatible" if current_rev == expected_head else "migration_required", current_rev, expected_head

    if expected_head is not None and current_rev != expected_head:
        return "migration_required", current_rev, expected_head

    return "current", current_rev, expected_head


def evaluate_readiness(settings: Settings, db: Session | None) -> ReadinessResponse:
    """Check readiness according to APP_MODE (LOCAL/TEST -> SQLite+Alembic; CLOUD -> Firebase)."""
    config_ok = bool(settings.APP_NAME and settings.API_PREFIX)

    if settings.APP_MODE == "CLOUD":
        fb_ok = bool(
            settings.FIREBASE_ENABLED
            and settings.FIREBASE_PROJECT_ID
            and settings.FIREBASE_AUTH_ENABLED
            and settings.FIREBASE_FIRESTORE_ENABLED
        )
        checks = ReadinessChecks(
            database="unavailable",
            configuration="valid" if config_ok else "invalid",
            runtime_storage="unavailable",
            schema_status="unknown",
        )
        return ReadinessResponse(
            status="ready" if (config_ok and fb_ok) else "not_ready",
            checks=checks,
        )

    db_ok = False
    schema_status: SchemaStatus = "unknown"
    current_rev: str | None = None
    expected_rev: str | None = None
    migration_hint: str | None = None

    if db is not None:
        try:
            db_ok = check_database_connectivity(db)
            if db_ok:
                schema_status, current_rev, expected_rev = _inspect_schema_status(db)
        except Exception:
            db_ok = False

    if db_ok and schema_status != "current":
        migration_hint = "Run: python -m alembic upgrade head"

    storage_ok = settings.DATA_DIR.exists() and settings.SANDBOX_ROOT.exists()
    checks = ReadinessChecks(
        database="available" if db_ok else "unavailable",
        configuration="valid" if config_ok else "invalid",
        runtime_storage="available" if storage_ok else "unavailable",
        schema_status=schema_status,
        migration_revision=current_rev,
        expected_revision=expected_rev,
    )
    overall = (
        "ready"
        if (db_ok and schema_status == "current" and storage_ok and config_ok)
        else "not_ready"
    )
    return ReadinessResponse(status=overall, checks=checks, migration_hint=migration_hint)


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
