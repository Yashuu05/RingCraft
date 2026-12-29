"""Health, readiness, provider inspection, and version endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.lifecycle import get_optional_db
from backend.schemas.health import (
    HealthResponse,
    ProvidersStatusResponse,
    ReadinessResponse,
    VersionResponse,
)
from backend.services.health_service import evaluate_readiness, get_providers_status

router = APIRouter()


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
    )


@router.get("/health/ready", response_model=ReadinessResponse, summary="Readiness check")
def get_readiness(
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session | None = Depends(get_optional_db),
) -> ReadinessResponse:
    result = evaluate_readiness(settings=settings, db=db)
    if result.status != "ready":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result


@router.get(
    "/health/providers",
    response_model=ProvidersStatusResponse,
    summary="LLM provider configuration & dependency status",
)
def get_providers(settings: Settings = Depends(get_settings)) -> ProvidersStatusResponse:
    return get_providers_status(settings=settings)


@router.get("/version", response_model=VersionResponse, summary="Application & API version")
def get_version(settings: Settings = Depends(get_settings)) -> VersionResponse:
    return VersionResponse(
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        api_version="v1",
        rings_enabled=settings.RINGS_ENABLED,
    )
