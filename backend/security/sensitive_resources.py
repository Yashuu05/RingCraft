"""Deterministic sensitive-resource classification (hard-deny overrides grants and approvals)."""

from __future__ import annotations

import re
from pathlib import PureWindowsPath

from backend.security.contracts import SecurityPolicyConfig
from backend.security.policy import sensitive_file_patterns

_EXTENDED_SENSITIVE_PATTERNS = list(sensitive_file_patterns) + [
    r"firebase-adminsdk.*\.json$",
    r"^serviceaccountkey\.json$",
    r"^service key\.json$",
    r"\.(pem|key|pfx|p12)$",
    r"^ringcraft.*\.db$",
    r"\.(sqlite|sqlite3)$",
]

_SENSITIVE_NAME_RE = re.compile(r"(?i)(" + "|".join(_EXTENDED_SENSITIVE_PATTERNS) + r")")

_PROTECTED_OS_PREFIXES = (
    "c:\\windows",
    "c:\\program files",
    "c:\\program files (x86)",
    "c:\\programdata",
)


class SensitiveResourcePolicy:
    """Classifies sensitive files, protected directories, and OS locations (hard-deny)."""

    def __init__(self, config: SecurityPolicyConfig | None = None) -> None:
        self.config = config or SecurityPolicyConfig()
        self._protected_dirs = {d.lower() for d in self.config.protected_directory_names}

    def is_sensitive_path(self, path_str: str) -> tuple[bool, str | None]:
        """Return (True, reason) if any component or prefix matches a protected/sensitive resource."""
        normalized = path_str.replace("/", "\\").strip()
        lowered = normalized.lower()

        for os_prefix in _PROTECTED_OS_PREFIXES:
            if lowered == os_prefix or lowered.startswith(os_prefix + "\\"):
                return True, f"Protected OS directory '{os_prefix}' is blocked."

        parts = PureWindowsPath(normalized).parts
        for idx, part in enumerate(parts):
            part_lower = part.lower()
            if idx == 0 and part_lower.endswith(":\\"):
                continue
            if part_lower in self._protected_dirs:
                return True, f"Protected directory '{part}' is blocked."
            if _SENSITIVE_NAME_RE.search(part):
                return True, f"Sensitive resource pattern matched '{part}'."

        return False, None
