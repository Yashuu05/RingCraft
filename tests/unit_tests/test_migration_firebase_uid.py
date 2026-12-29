"""Migration tests for Phase 03 -> Phase 03B UserProfile.firebase_uid mapping."""

from __future__ import annotations

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.exceptions import DuplicateEntityError
from backend.repositories import UserProfileRepository


def test_upgrade_from_phase_03_preserves_offline_profiles_and_enforces_uniqueness(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'mig_03b.db').as_posix()}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Start at Phase 03 revision and insert an offline profile
    command.upgrade(cfg, "824fd2fccd0f")
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=db_url,
        SANDBOX_ROOT=tmp_path / "sandboxes",
    )
    engine, session_factory = init_database(settings)
    with session_factory() as session:
        session.execute(
            text(
                "INSERT INTO user_profiles (id, display_name, preferred_language, timezone, preferences_json, status, created_at, updated_at) "
                "VALUES ('offline-1', 'Offline User', 'en', 'UTC', '{}', 'ACTIVE', '2026-01-01', '2026-01-01')"
            )
        )
        session.commit()
    dispose_database(engine)

    # Upgrade to Phase 03B head
    command.upgrade(cfg, "head")
    engine2, session_factory2 = init_database(settings)
    try:
        with session_factory2() as session2:
            repo = UserProfileRepository(session2)
            offline = repo.require_by_id("offline-1")
            assert offline.firebase_uid is None

            p2 = repo.create(display_name="Hybrid User")
            with pytest.raises(ValueError):
                repo.link_firebase_uid(profile_id=p2.id, firebase_uid="fb_123", explicit_consent=False)

            repo.link_firebase_uid(profile_id=p2.id, firebase_uid="fb_123", explicit_consent=True)
            session2.commit()

            # Prevent another local profile from claiming same firebase_uid
            with pytest.raises(DuplicateEntityError):
                repo.link_firebase_uid(profile_id="offline-1", firebase_uid="fb_123", explicit_consent=True)
    finally:
        dispose_database(engine2)

    # Disposable downgrade back to Phase 03 & re-upgrade
    command.downgrade(cfg, "824fd2fccd0f")
    command.upgrade(cfg, "head")
