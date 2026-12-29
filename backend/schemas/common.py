"""Shared error and metadata schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(description="Machine-readable error code")
    message: str = Field(description="Sanitised human-readable error message")
    request_id: str = Field(description="Correlation request ID")


class ErrorResponse(BaseModel):
    error: ErrorDetail
