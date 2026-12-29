"""Deterministic pytest coverage verifying legacy tool blocking and synthetic generator."""

from __future__ import annotations

import os
from pathlib import Path

from backend.synthetic import generator
from backend.workflow.tool_registry import tool_inventory


def test_legacy_unguarded_tools_fail_closed(tmp_path: Path) -> None:
    assert len(tool_inventory) == 14
    assert "move_file" in tool_inventory
    assert "LEGACY_UNGUARDED_BLOCKED" in tool_inventory["read_folder_dir"].invoke({"path": str(tmp_path)})
    assert "LEGACY_UNGUARDED_BLOCKED" in tool_inventory["create_file"].invoke({"path": str(tmp_path / "a.txt")})
    assert "LEGACY_UNGUARDED_BLOCKED" in tool_inventory["delete_file"].invoke({"path": str(tmp_path / "a.txt")})
    assert "LEGACY_UNGUARDED_BLOCKED" in tool_inventory["move_file"].invoke(
        {"src_path": str(tmp_path / "a.txt"), "dest_path": str(tmp_path / "b.txt")}
    )


def test_synthetic_scenarios_in_isolated_temp_dir(tmp_path: Path) -> None:
    orig_sandbox = generator.SANDBOX
    orig_cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        for scenario in ("normal", "mutated", "security"):
            generator.SANDBOX = tmp_path / f"sb_{scenario}"
            generator.create_demo_workspace(scenerio=scenario)
            assert generator.SANDBOX.exists()
            assert len(list(generator.SANDBOX.rglob("*"))) > 40
    finally:
        generator.SANDBOX = orig_sandbox
        os.chdir(orig_cwd)
