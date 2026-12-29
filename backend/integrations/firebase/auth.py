"""Firebase ID token verification and AuthenticatedPrincipal FastAPI dependency."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from fastapi import Depends, Header, Request, status
from firebase_admin import auth as fb_auth

from backend.core.config import Settings, get_settings
from backend.core.exceptions import RingCraftAPIError
from backend.integrations.firebase.app import FirebaseAppManager
from backend.integrations.firebase.exceptions import FirebaseAuthError


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Server-verified Firebase identity; never grants local filesystem permissions."""

    firebase_uid: str
    email: str | None = None
    email_verified: bool = False
    display_name: str | None = None
    authentication_provider: str | None = None
    trusted_roles: tuple[str, ...] = field(default_factory=tuple)


class TokenVerifier(Protocol):
    def verify_id_token(self, id_token: str) -> AuthenticatedPrincipal: ...


class FirebaseAuthenticationService:
    """Verifies Firebase ID tokens via Firebase Admin SDK (signature, expiry, project, revocation)."""

    def __init__(self, app_manager: FirebaseAppManager, expected_project_id: str) -> None:
        self.app_manager = app_manager
        self.expected_project_id = expected_project_id

    def verify_id_token(self, id_token: str) -> AuthenticatedPrincipal:
        if not id_token or id_token.count(".") != 2:
            raise FirebaseAuthError("INVALID_TOKEN", "Malformed Firebase ID token.")

        try:
            decoded = fb_auth.verify_id_token(
                id_token,
                app=self.app_manager.app,
                check_revoked=True,
            )
        except fb_auth.ExpiredIdTokenError as exc:
            raise FirebaseAuthError("TOKEN_EXPIRED", "Firebase ID token has expired.") from exc
        except fb_auth.RevokedIdTokenError as exc:
            raise FirebaseAuthError("TOKEN_REVOKED", "Firebase ID token has been revoked.") from exc
        except fb_auth.UserDisabledError as exc:
            raise FirebaseAuthError("USER_DISABLED", "Firebase user account is disabled.", status.HTTP_403_FORBIDDEN) from exc
        except fb_auth.InvalidIdTokenError as exc:
            raise FirebaseAuthError("INVALID_TOKEN", "Invalid Firebase ID token.") from exc
        except Exception as exc:
            raise FirebaseAuthError("AUTH_UNAVAILABLE", "Firebase token verification failed.") from exc

        aud = decoded.get("aud")
        iss = decoded.get("iss", "")
        if aud != self.expected_project_id or not str(iss).endswith(f"/{self.expected_project_id}"):
            raise FirebaseAuthError("WRONG_PROJECT", "Token audience/issuer does not match project.")

        uid = decoded.get("uid") or decoded.get("sub")
        if not uid or not isinstance(uid, str):
            raise FirebaseAuthError("INVALID_TOKEN", "Token missing subject UID.")

        firebase_claim = decoded.get("firebase") or {}
        provider = firebase_claim.get("sign_in_provider") if isinstance(firebase_claim, dict) else None

        return AuthenticatedPrincipal(
            firebase_uid=uid,
            email=decoded.get("email"),
            email_verified=bool(decoded.get("email_verified", False)),
            display_name=decoded.get("name"),
            authentication_provider=provider,
            trusted_roles=(),
        )


def _extract_bearer(authorization: str | None = Header(default=None, alias="Authorization")) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def get_firebase_auth_service(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> TokenVerifier:
    service = getattr(request.app.state, "firebase_auth_service", None)
    if service is not None:
        return service

    manager: FirebaseAppManager | None = getattr(request.app.state, "firebase_manager", None)
    if manager is None or not manager.is_initialized or not settings.FIREBASE_AUTH_ENABLED:
        raise RingCraftAPIError(
            code="FIREBASE_AUTH_UNAVAILABLE",
            message="Firebase authentication is not enabled or initialized.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return FirebaseAuthenticationService(manager, settings.FIREBASE_PROJECT_ID or "")


def get_current_principal(
    token: str | None = Depends(_extract_bearer),
    verifier: TokenVerifier = Depends(get_firebase_auth_service),
) -> AuthenticatedPrincipal:
    """Require and verify a Firebase ID token for cloud endpoints."""
    if not token:
        raise RingCraftAPIError(
            code="UNAUTHORIZED",
            message="Firebase Bearer ID token is required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    try:
        return verifier.verify_id_token(token)
    except FirebaseAuthError as exc:
        raise RingCraftAPIError(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
        ) from exc
