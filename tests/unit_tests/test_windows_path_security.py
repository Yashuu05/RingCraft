"""Adversarial unit tests for Windows-specific lexical & namespace path security."""

from __future__ import annotations

from pathlib import Path
import pytest

from backend.security.contracts import PolicyDecisionType, PolicyReasonCode
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import TrustedResourceBinding


@pytest.mark.parametrize(
    ("bad_path", "expected_code"),
    [
        (r"\\server\share\document.txt", PolicyReasonCode.UNC_PATH_BLOCKED),
        ("//server/share/document.txt", PolicyReasonCode.UNC_PATH_BLOCKED),
        (r"\\?\C:\Windows\System32\cmd.exe", PolicyReasonCode.DEVICE_PATH_BLOCKED),
        (r"\\.\PhysicalDrive0", PolicyReasonCode.DEVICE_PATH_BLOCKED),
        (r"C:relative.txt", PolicyReasonCode.INVALID_PATH),
        (r"\Windows\System32", PolicyReasonCode.INVALID_PATH),
        ("C:\\Workspace\\report.txt:alternate_stream", PolicyReasonCode.INVALID_PATH),
        ("C:\\Workspace\\CON", PolicyReasonCode.DEVICE_PATH_BLOCKED),
        ("C:\\Workspace\\NUL.txt", PolicyReasonCode.DEVICE_PATH_BLOCKED),
        ("C:\\Workspace\\COM1", PolicyReasonCode.DEVICE_PATH_BLOCKED),
        ("C:\\Workspace\\report.txt ", PolicyReasonCode.INVALID_PATH),
        ("C:\\Workspace\\report.txt.", PolicyReasonCode.INVALID_PATH),
        ("C:\\Workspace\\bad\x00name.txt", PolicyReasonCode.INVALID_PATH),
    ],
)
def test_dangerous_windows_path_forms_rejected(tmp_path: Path, bad_path: str, expected_code: PolicyReasonCode) -> None:
    guard = PathPolicyGuard()
    bindings = {"ws": TrustedResourceBinding(binding_key="ws", local_root_path=str(tmp_path))}
    res = guard.validate_against_bindings(bad_path, bindings)
    assert res.decision == PolicyDecisionType.DENY
    assert res.reason_code == expected_code
