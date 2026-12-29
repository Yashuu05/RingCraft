"""Alembic migration verification tests on isolated temporary SQLite databases."""

from __future__ import annotations

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.models import Base


def _alembic_cfg(db_url: str) -> Config:
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_migration_upgrade_downgrade_reupgrade_and_schema_match(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'mig_test.db').as_posix()}"
    cfg = _alembic_cfg(db_url)

    # Fresh upgrade
    command.upgrade(cfg, "head")
    # Repeated upgrade is safe
    command.upgrade(cfg, "head")

    engine = create_engine(db_url, future=True)

    @event.listens_for(engine, "connect")
    def _fk(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

    inspector = inspect(engine)
    migrated_tables = set(inspector.get_table_names())
    expected_tables = set(Base.metadata.tables.keys())
    assert expected_tables.issubset(migrated_tables)
    assert "alembic_version" in migrated_tables

    # Verify FK enforcement blocks invalid profile reference
    with engine.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO workflow_definitions (id, owner_profile_id, name, description, category, source, status, created_at, updated_at) "
                    "VALUES ('wf1', 'missing-profile', 'Test', '', 'general', 'USER_CREATED', 'DRAFT', '2026-01-01', '2026-01-01')"
                )
            )
    engine.dispose()

    # Disposable downgrade & re-upgrade
    command.downgrade(cfg, "base")
    engine2 = create_engine(db_url, future=True)
    assert expected_tables.isdisjoint(set(inspect(engine2).get_table_names()))
    engine2.dispose()

    command.upgrade(cfg, "head")
    engine3 = create_engine(db_url, future=True)
    assert expected_tables.issubset(set(inspect(engine3).get_table_names()))
    engine3.dispose()
