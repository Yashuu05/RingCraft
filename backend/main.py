"""FastAPI application factory and ASGI entrypoint for RingCraft (LOCAL, CLOUD, TEST)."""

from __future__ import annotations
import os, sys 
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from backend.core.config import Settings, get_settings
from backend.core.exceptions import register_exception_handlers
from backend.core.lifecycle import app_lifespan
from backend.core.logging import configure_logging, request_id_ctx
from backend.routers import capabilities, cloud, health, packages, plans, profiles, runs, sandbox


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the RingCraft FastAPI application with mode-gated routing."""
    settings = settings_override or get_settings()
    logger = configure_logging(settings.LOG_LEVEL)

    application = FastAPI(
        title=f"{settings.APP_NAME} API ({settings.APP_MODE})",
        description=(
            "RingCraft hybrid backend. LOCAL mode serves SQLite + sandbox; "
            "CLOUD mode serves Firebase Auth + Firestore without local filesystem access."
        ),
        version=settings.APP_VERSION,
        lifespan=app_lifespan,
    )
    application.state.settings = settings

    if settings_override is not None:
        application.dependency_overrides[get_settings] = lambda: settings_override

    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "X-RingCraft-Token", "Authorization"],
    )

    @application.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = req_id
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000.0
            request_id_ctx.reset(token)
        response.headers["X-Request-ID"] = req_id
        logger.info(
            "mode=%s method=%s path=%s status=%s duration_ms=%.2f",
            settings.APP_MODE,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    register_exception_handlers(application)

    api_prefix = settings.API_PREFIX
    application.include_router(health.router, prefix=api_prefix, tags=["Health"])
    application.include_router(capabilities.router, prefix=api_prefix, tags=["Capabilities"])
    application.include_router(cloud.router, prefix=api_prefix)

    # Local-only routes are omitted completely in CLOUD mode
    if settings.APP_MODE in ("LOCAL", "TEST"):
        application.include_router(sandbox.router, prefix=api_prefix)
        application.include_router(profiles.router, prefix=api_prefix)
        application.include_router(plans.router, prefix=api_prefix)
        application.include_router(runs.router, prefix=api_prefix)
        application.include_router(packages.router, prefix=api_prefix)

    return application


app = create_app()