"""Unified tool registry (legacy direct unguarded execution is blocked in Phase 05)."""

from __future__ import annotations

from langchain.tools import tool

_LEGACY_BLOCK_MSG = (
    "LEGACY_UNGUARDED_BLOCKED: Direct unguarded filesystem tool execution is disabled. "
    "Use GuardedToolDispatcher with DeterministicPolicyEngine."
)


@tool("read_folder_dir", description="lists all files or folders in directory (guarded)")
def read_folder_dir(path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("create_single_folder", description="create a new folder (guarded)")
def create_single_folder(path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("create_multiple_folders", description="create multiple subfolders under a base folder (guarded)")
def create_multiple_folders(base_dir: str, subfolders: list[str]) -> str:
    return _LEGACY_BLOCK_MSG


@tool("create_file", description="create a new file without overwriting (guarded)")
def create_file(path: str, content: str = "") -> str:
    return _LEGACY_BLOCK_MSG


@tool("rename_file", description="rename an existing file (guarded)")
def rename_file(src_path: str, new_name: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("delete_file", description="delete an existing file (requires HITL approval; guarded)")
def delete_file(path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("zip_folder", description="create a zip archive of a folder (guarded)")
def zip_folder(folder_path: str, output_zip_path: str = "") -> str:
    return _LEGACY_BLOCK_MSG


@tool("move_file", description="move an existing file from source to destination (guarded)")
def move_file(src_path: str, dest_path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("copy_file", description="copy an existing file without overwriting (guarded)")
def copy_file(src_path: str, dest_path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("read_file_metadata", description="read non-sensitive file metadata (guarded)")
def read_file_metadata(path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("search_files", description="search for files matching a pattern in an allowed folder (guarded)")
def search_files(path: str, pattern: str = "*") -> str:
    return _LEGACY_BLOCK_MSG


@tool("read_text_file", description="read bounded UTF-8 text from an allowed file (guarded)")
def read_text_file(path: str, max_bytes: int = 1048576) -> str:
    return _LEGACY_BLOCK_MSG


@tool("calculate_checksum", description="calculate SHA-256 checksum of an allowed file (guarded)")
def calculate_checksum(path: str) -> str:
    return _LEGACY_BLOCK_MSG


@tool("verify_archive", description="verify integrity of a zip archive (guarded)")
def verify_archive(path: str) -> str:
    return _LEGACY_BLOCK_MSG


tool_inventory = {
    "read_folder_dir": read_folder_dir,
    "create_single_folder": create_single_folder,
    "create_multiple_folders": create_multiple_folders,
    "create_file": create_file,
    "rename_file": rename_file,
    "delete_file": delete_file,
    "zip_folder": zip_folder,
    "move_file": move_file,
    "copy_file": copy_file,
    "read_file_metadata": read_file_metadata,
    "search_files": search_files,
    "read_text_file": read_text_file,
    "calculate_checksum": calculate_checksum,
    "verify_archive": verify_archive,
}
