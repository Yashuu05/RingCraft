"""Consistent structured error responses and FastAPI exception handlers."""

from __future__ import annotations

import logging
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.core.logging import request_id_ctx

logger = logging.getLogger("ringcraft.errors")


class RingCraftAPIError(Exception):
    """Domain/API exception carrying a safe machine-readable code and HTTP status."""

    def __init__(self, code: str, message: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _error_payload(code: str, message: str, request_id: str | None = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id or request_id_ctx.get("-"),
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register sanitised global exception handlers on the FastAPI app."""

    @app.exception_handler(RingCraftAPIError)
    async def handle_ringcraft_error(request: Request, exc: RingCraftAPIError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.warning("Handled API error code=%s status=%s", exc.code, exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, req_id),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMITED",
            503: "SERVICE_UNAVAILABLE",
        }
        code = code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        logger.warning("HTTP exception code=%s status=%s", code, exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code, message, req_id),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.warning("Validation error on path=%s errors=%d", request.url.path, len(exc.errors()))
        return JSONResponse(
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
            content=_error_payload(
                "VALIDATION_ERROR",
                "The request contains invalid or unexpected parameters.",
                req_id,
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.error("Database error type=%s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                "DATABASE_ERROR",
                "Local database service is currently unavailable.",
                req_id,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.error("Unhandled exception type=%s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "INTERNAL_SERVER_ERROR",
                "An unexpected internal error occurred.",
                req_id,
            ),
        )
