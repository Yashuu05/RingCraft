"""Deterministic pytest coverage for the 8 registered filesystem tools and synthetic generator."""

from __future__ import annotations

import os
from pathlib import Path

from backend.synthetic import generator
from backend.workflow.tool_registry import (
    create_file,
    create_multiple_folders,
    create_single_folder,
    delete_file,
    move_file,
    read_folder_dir,
    rename_file,
    zip_folder,
)


def test_all_eight_tools_in_isolated_temp_dir(tmp_path: Path) -> None:
    assert "created successfully" in create_single_folder.invoke({"path": str(tmp_path / "root")})
    assert "Created 2 subfolder(s)" in create_multiple_folders.invoke(
        {"base_dir": str(tmp_path / "root"), "subfolders": ["src", "out"]}
    )
    file_a = tmp_path / "root" / "src" / "a.txt"
    assert "created successfully" in create_file.invoke({"path": str(file_a), "content": "hello"})
    assert "renamed" in rename_file.invoke({"src_path": str(file_a), "new_name": "b.txt"})
    file_b = tmp_path / "root" / "src" / "b.txt"
    assert "moved" in move_file.invoke({"src_path": str(file_b), "dest_path": str(tmp_path / "root" / "out")})
    moved = tmp_path / "root" / "out" / "b.txt"
    assert moved.exists()
    entries = read_folder_dir.invoke({"path": str(tmp_path / "root")})
    assert str(moved) in entries
    zip_msg = zip_folder.invoke(
        {"folder_path": str(tmp_path / "root" / "out"), "output_zip_path": str(tmp_path / "out.zip")}
    )
    assert "created successfully" in zip_msg
    assert (tmp_path / "out.zip").exists()
    assert "deleted successfully" in delete_file.invoke({"path": str(moved)})
    assert not moved.exists()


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
