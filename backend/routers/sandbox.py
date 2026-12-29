"""Protected synthetic sandbox generation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status

from backend.core.api_security import require_local_api_auth
from backend.core.config import Settings, get_settings
from backend.schemas.sandbox import SandboxGenerateRequest, SandboxGenerateResponse
from backend.services.sandbox_service import generate_isolated_sandbox

router = APIRouter(prefix="/sandbox", tags=["Synthetic Sandbox"])


@router.post(
    "/generate",
    response_model=SandboxGenerateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_local_api_auth)],
    summary="Generate an isolated synthetic test workspace",
)
def create_sandbox(
    payload: SandboxGenerateRequest,
    settings: Settings = Depends(get_settings),
) -> SandboxGenerateResponse:
    return generate_isolated_sandbox(scenario=payload.scenario, settings=settings)
