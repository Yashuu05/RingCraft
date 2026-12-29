"""Adversarial unit tests for SensitiveResourcePolicy and RecursiveValidator."""

from __future__ import annotations

from pathlib import Path

from backend.security.contracts import PolicyDecisionType, PolicyReasonCode, SecurityPolicyConfig
from backend.security.path_policy import PathPolicyGuard
from backend.security.recursive_validator import RecursiveValidator
from backend.security.security_context import TrustedResourceBinding
from backend.security.sensitive_resources import SensitiveResourcePolicy


def test_sensitive_resources_blocked_even_inside_allowed_root(tmp_path: Path) -> None:
    ws = tmp_path / "Workspace"
    ws.mkdir()
    bindings = {"ws": TrustedResourceBinding(binding_key="ws", local_root_path=str(ws))}
    guard = PathPolicyGuard()

    for rel in (
        ".env",
        ".ENV.local",
        "id_rsa",
        "private_key.pem",
        "incursion-ringcraft-firebase-adminsdk-test.json",
        "serviceAccountKey.json",
        "ringcraft.db",
        "credentials/secret.txt",
    ):
        p = ws / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("synthetic", encoding="utf-8")
        res = guard.validate_read_path(str(p), bindings)
        assert res.decision == PolicyDecisionType.DENY
        assert res.reason_code == PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED
        assert res.sensitive_blocked is True

    # Ordinary file with non-sensitive name is allowed
    normal = ws / "weekly_summary.md"
    normal.write_text("hello", encoding="utf-8")
    assert guard.validate_read_path(str(normal), bindings).decision == PolicyDecisionType.ALLOW


def test_recursive_archive_blocks_sensitive_members_self_output_and_limits(tmp_path: Path) -> None:
    ws = tmp_path / "Workspace"
    ws.mkdir()
    (ws / "a.txt").write_text("ok", encoding="utf-8")
    (ws / ".env").write_text("SECRET=1", encoding="utf-8")

    rec = RecursiveValidator()
    # Sensitive member inside archive input -> DENY
    r_sens = rec.validate_tree(ws, output_path=tmp_path / "out.zip", reject_on_sensitive=True)
    assert r_sens.decision == PolicyDecisionType.DENY
    assert r_sens.reason_code == PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED

    # Archive output inside input -> DENY
    r_self = rec.validate_tree(ws, output_path=ws / "out.zip", reject_on_sensitive=False)
    assert r_self.decision == PolicyDecisionType.DENY
    assert r_self.reason_code == PolicyReasonCode.RECURSIVE_SCOPE_VIOLATION

    # Entry count limit enforced
    small_rec = RecursiveValidator(SecurityPolicyConfig(max_inspected_entries=1))
    r_lim = small_rec.validate_tree(ws, reject_on_sensitive=False)
    assert r_lim.decision == PolicyDecisionType.DENY
    assert r_lim.reason_code == PolicyReasonCode.RESOURCE_LIMIT_EXCEEDED
