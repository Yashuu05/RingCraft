"""Unit tests for SQLite + SQLAlchemy 2.x database foundation."""

from __future__ import annotations

from pathlib import Path
import pytest
from sqlalchemy import text

from backend.core.config import Settings
from backend.core.database import (
    check_database_connectivity,
    dispose_database,
    get_db_session,
    init_database,
)


def test_sqlite_connectivity_and_foreign_keys(tmp_path: Path) -> None:
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'unit.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
    )
    engine, session_factory = init_database(settings)
    try:
        gen = get_db_session(session_factory)
        session = next(gen)
        assert check_database_connectivity(session) is True
        fk_status = session.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1
        with pytest.raises(StopIteration):
            next(gen)
    finally:
        dispose_database(engine)


def test_failed_transaction_rolls_back(tmp_path: Path) -> None:
    settings = Settings(
        DATA_DIR=tmp_path / "data",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'data' / 'rollback.db').as_posix()}",
        SANDBOX_ROOT=tmp_path / "sandboxes",
    )
    engine, session_factory = init_database(settings)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)"))

        gen = get_db_session(session_factory)
        session = next(gen)
        session.execute(text("INSERT INTO items (id, name) VALUES (1, 'temp')"))
        with pytest.raises(RuntimeError):
            gen.throw(RuntimeError("Simulated failure"))

        with session_factory() as verify_session:
            count = verify_session.execute(text("SELECT COUNT(*) FROM items")).scalar()
            assert count == 0
    finally:
        dispose_database(engine)
