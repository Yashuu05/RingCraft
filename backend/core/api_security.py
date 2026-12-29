"""Local API security controls: token verification and origin checks for mutating requests."""

from __future__ import annotations

import secrets
from fastapi import Depends, Header, Request, status

from backend.core.config import Settings, get_settings
from backend.core.exceptions import RingCraftAPIError


def _extract_token(
    x_ringcraft_token: str | None = Header(default=None, alias="X-RingCraft-Token"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> str | None:
    if x_ringcraft_token:
        return x_ringcraft_token.strip()
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def require_local_api_auth(
    request: Request,
    token: str | None = Depends(_extract_token),
    settings: Settings = Depends(get_settings),
) -> None:
    """
    Enforce local API token authentication and origin allowlist on state-changing requests.
    Note: Loopback binding and CORS alone are not sufficient authentication boundaries.
    """
    origin = request.headers.get("origin")
    if origin is not None:
        normalized_origin = origin.strip().rstrip("/")
        if normalized_origin not in settings.CORS_ORIGINS:
            raise RingCraftAPIError(
                code="UNTRUSTED_ORIGIN",
                message="Request origin is not permitted for protected operations.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    expected = settings.LOCAL_API_TOKEN.get_secret_value()
    if not token:
        raise RingCraftAPIError(
            code="UNAUTHORIZED",
            message="Local API authentication token is required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not secrets.compare_digest(token, expected):
        raise RingCraftAPIError(
            code="INVALID_TOKEN",
            message="Invalid local API authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
