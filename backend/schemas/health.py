"""Health, readiness, provider status, and version response schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str


class ReadinessChecks(BaseModel):
    database: Literal["available", "unavailable"]
    configuration: Literal["valid", "invalid"]
    runtime_storage: Literal["available", "unavailable"]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks


class ProviderStatusItem(BaseModel):
    name: Literal["groq", "gemini", "ollama"]
    model: str
    configured: bool
    dependency_available: bool
    reachable: Literal["not_checked"] = "not_checked"
    authentication_verified: Literal["not_verified"] = "not_verified"
    model_compatibility_verified: Literal["not_verified"] = "not_verified"
    verification_status: Literal["not_verified"] = "not_verified"


class ProvidersStatusResponse(BaseModel):
    providers: list[ProviderStatusItem]


class VersionResponse(BaseModel):
    service: str
    version: str
    api_version: str = Field(default="v1")
    rings_enabled: bool = Field(default=False)
