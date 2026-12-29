"""FastAPI lifespan management supporting LOCAL, CLOUD, and TEST modes."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.database import dispose_database, get_db_session, init_database
from backend.integrations.firebase.app import FirebaseAppManager
from backend.integrations.firebase.firestore import create_firestore_client

logger = logging.getLogger("ringcraft.lifecycle")


@asynccontextmanager
async def app_lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize mode-appropriate resources; release cleanly on shutdown."""
    settings: Settings = getattr(app.state, "settings", get_settings())

    # Local SQLite database (LOCAL and TEST modes only; CLOUD mode is stateless)
    if settings.APP_MODE in ("LOCAL", "TEST"):
        engine, session_factory = init_database(settings)
        app.state.db_engine = engine
        app.state.db_session_factory = session_factory
    else:
        app.state.db_engine = None
        app.state.db_session_factory = None

    # Firebase Admin SDK (required in CLOUD mode; optional in LOCAL/TEST)
    fb_manager: FirebaseAppManager | None = None
    if settings.FIREBASE_ENABLED and getattr(app.state, "cloud_service", None) is None:
        fb_manager = FirebaseAppManager(settings)
        fb_manager.initialize()
        app.state.firebase_manager = fb_manager
        if settings.FIREBASE_FIRESTORE_ENABLED:
            app.state.firestore_client = create_firestore_client(fb_manager)
    else:
        app.state.firebase_manager = getattr(app.state, "firebase_manager", None)

    logger.info(
        "RingCraft API initialized (mode=%s, env=%s, firebase=%s, rings=%s)",
        settings.APP_MODE,
        settings.APP_ENV,
        settings.FIREBASE_ENABLED,
        settings.RINGS_ENABLED,
    )
    try:
        yield
    finally:
        if fb_manager is not None:
            fb_manager.close()
        dispose_database(getattr(app.state, "db_engine", None))
        logger.info("RingCraft API shutdown complete.")


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    session_factory = getattr(request.app.state, "db_session_factory", None)
    if session_factory is None:
        raise RuntimeError("Local SQLite database is not initialized in CLOUD mode.")
    yield from get_db_session(session_factory)


def get_optional_db(request: Request) -> Generator[Session | None, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session in LOCAL/TEST modes, or None in CLOUD mode."""
    session_factory = getattr(request.app.state, "db_session_factory", None)
    if session_factory is None:
        yield None
        return
    yield from get_db_session(session_factory)
