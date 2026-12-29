"""FastAPI lifespan management and request dependencies."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.database import dispose_database, get_db_session, init_database

logger = logging.getLogger("ringcraft.lifecycle")


@asynccontextmanager
async def app_lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize approved runtime storage and database engine; release on shutdown."""
    settings: Settings = getattr(app.state, "settings", get_settings())
    engine, session_factory = init_database(settings)
    app.state.db_engine = engine
    app.state.db_session_factory = session_factory
    logger.info("RingCraft API initialized (env=%s, rings_enabled=%s)", settings.APP_ENV, settings.RINGS_ENABLED)
    try:
        yield
    finally:
        dispose_database(getattr(app.state, "db_engine", None))
        logger.info("RingCraft API shutdown complete; database engine disposed.")


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    session_factory = request.app.state.db_session_factory
    yield from get_db_session(session_factory)
