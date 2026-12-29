"""Security-specific exceptions for deterministic policy enforcement (fail-closed)."""

from __future__ import annotations


class SecurityPolicyError(Exception):
    """Base exception for deterministic security policy failures."""

    def __init__(self, reason_code: str, message: str) -> None:
        self.reason_code = reason_code
        self.message = message
        super().__init__(message)
