"""Adversarial unit tests for PathPolicyGuard scope, traversal, and symlink/junction checks."""

from __future__ import annotations

import os
from pathlib import Path
import pytest

from backend.security.contracts import PolicyDecisionType, PolicyReasonCode
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import TrustedResourceBinding


def _bindings(root: Path) -> dict[str, TrustedResourceBinding]:
    return {"workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(root))}


def test_valid_paths_and_sibling_prefix_escape(tmp_path: Path) -> None:
    guard = PathPolicyGuard()
    ws = tmp_path / "Workspace"
    ws.mkdir()
    (ws / "Reports").mkdir()
    report = ws / "Reports" / "report.md"
    report.write_text("ok", encoding="utf-8")

    sibling = tmp_path / "WorkspaceBackup"
    sibling.mkdir()
    (sibling / "secret.md").write_text("outside", encoding="utf-8")

    bindings = _bindings(ws)

    r_ok = guard.validate_read_path(str(report), bindings)
    assert r_ok.decision == PolicyDecisionType.ALLOW
    assert r_ok.scope_verified is True

    r_new = guard.validate_create_path(str(ws / "Reports" / "new_report.md"), bindings)
    assert r_new.decision == PolicyDecisionType.ALLOW

    # Sibling-prefix escape must be denied
    r_sib = guard.validate_read_path(str(sibling / "secret.md"), bindings)
    assert r_sib.decision == PolicyDecisionType.DENY
    assert r_sib.reason_code == PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE

    # Traversal attacks
    for trav in (
        f"{ws}\\..\\WorkspaceBackup\\secret.md",
        f"{ws}/Reports/../../WorkspaceBackup/secret.md",
    ):
        r_t = guard.validate_read_path(trav, bindings)
        assert r_t.decision == PolicyDecisionType.DENY
        assert r_t.reason_code == PolicyReasonCode.PATH_TRAVERSAL_DETECTED


def test_symlink_escape_rejected_if_supported(tmp_path: Path) -> None:
    guard = PathPolicyGuard()
    ws = tmp_path / "Workspace"
    ws.mkdir()
    outside = tmp_path / "Outside"
    outside.mkdir()
    target = outside / "target.txt"
    target.write_text("outside", encoding="utf-8")
    link = ws / "link.txt"

    try:
        os.symlink(target, link)
    except OSError as exc:
        pytest.skip(f"OS privilege required to create symlink: {exc}")

    res = guard.validate_read_path(str(link), _bindings(ws))
    assert res.decision == PolicyDecisionType.DENY
    assert res.reason_code in {
        PolicyReasonCode.SYMLINK_BLOCKED,
        PolicyReasonCode.REPARSE_POINT_BLOCKED,
        PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE,
    }
