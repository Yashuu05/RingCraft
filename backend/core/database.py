"""SQLite and SQLAlchemy 2.x database foundation (Phase 02: connectivity only, no domain tables)."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.core.config import Settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.x Declarative Base for future Phase 03 domain models."""


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy Engine; enforces foreign keys for SQLite."""
    connect_args: dict = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
            raw_path = database_url.replace("sqlite:///", "", 1)
            db_path = Path(raw_path)
            db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )

    if database_url.startswith("sqlite"):
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create a SQLAlchemy session factory bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_database(settings: Settings) -> tuple[Engine, sessionmaker[Session]]:
    """Initialize application-owned storage directories, Engine, and Session factory."""
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)
    engine = create_db_engine(settings.DATABASE_URL)
    session_factory = create_session_factory(engine)
    return engine, session_factory


def check_database_connectivity(session: Session) -> bool:
    """Verify database connectivity using a minimal SELECT 1 query."""
    result = session.execute(text("SELECT 1")).scalar()
    return result == 1


def dispose_database(engine: Engine | None) -> None:
    """Dispose SQLAlchemy engine connections during application shutdown."""
    if engine is not None:
        engine.dispose()


def get_db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy Session, rolling back on errors and always closing."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
