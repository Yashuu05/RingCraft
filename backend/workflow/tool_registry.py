# all registered tools
import os
import shutil
import sys
from pathlib import Path

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(project_root)

from langchain.tools import tool

@tool("read_folder_dir", description="lists all files or folders in directory")
def read_folder_dir(path: str) -> list[str]:
    """
    Use this tool to explore all available folders and files in target directory.
    Parameters:
        1. path: target path or directory
    Returns:
        list[str]: list of all file and folder paths available in the target directory
    """
    folder_path = Path(path)
    if not folder_path.exists() or not folder_path.is_dir():
        return []

    return sorted(str(entry) for entry in folder_path.rglob("*"))


@tool("create_single_folder", description="create a new folder")
def create_single_folder(path: str) -> str:
    """
    Use this function to create a single new folder in target path.
    Parameters:
        1. path: new directory or path to create
    Returns:
        str: status message indicating success or error
    """
    try:
        folder_path = Path(path)
        folder_path.mkdir(parents=True, exist_ok=True)
        return f"Folder '{folder_path}' created successfully."
    except OSError as exc:
        return f"Error creating folder '{path}': {exc}"


@tool("create_multiple_folders", description="Create Multiple Subfolders Under a Base Folder")
def create_multiple_folders(base_dir: str, subfolders: list[str]) -> str:
    """
    Use this function to create multiple subfolders inside a main folder.
    Parameters:
        1. base_dir: root directory or main folder
        2. subfolders: list of subfolders inside main folder
    Returns:
        str: status message indicating success or error
    """
    try:
        base_path = Path(base_dir)
        created = []
        for folder in subfolders:
            target = base_path / folder
            target.mkdir(parents=True, exist_ok=True)
            created.append(str(target))
        return f"Created {len(created)} subfolder(s) under '{base_path}'."
    except OSError as exc:
        return f"Error creating subfolders under '{base_dir}': {exc}"


@tool("create_file", description="create and write a new file")
def create_file(path: str, content: str = "") -> str:
    """
    Use this tool to create a new file (e.g. main.txt, src.py, read.md, config.json, settings.yml).
    To create an empty file, leave `content` parameter empty.
    Parameters:
        1. path: path of a file
        2. content: text or content to write into file (if any)
    Returns:
        str: status message indicating success or error
    """
    try:
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return f"File '{file_path}' created successfully."
    except OSError as exc:
        return f"Error creating file '{path}': {exc}"


@tool("rename_file", description="rename an existing file")
def rename_file(src_path: str, new_name: str) -> str:
    """
    Use this tool to rename an existing file.
    Parameters:
        1. src_path: path of the existing file to rename
        2. new_name: new filename (e.g. 'report_final.md')
    Returns:
        str: status message indicating success or error
    """
    try:
        source = Path(src_path)
        if not source.exists() or not source.is_file():
            return f"Error: Source file '{src_path}' does not exist."

        target = source.with_name(new_name)
        if target.exists():
            return f"Error: Target file '{target}' already exists."

        source.rename(target)
        return f"File '{source}' renamed to '{target}' successfully."
    except OSError as exc:
        return f"Error renaming file '{src_path}': {exc}"


@tool("delete_file", description="delete an existing file (requires user consent)")
def delete_file(path: str) -> str:
    """
    Use this tool to delete an existing file. Requires human approval before execution.
    Parameters:
        1. path: path of the file to delete
    Returns:
        str: status message indicating success or error
    """
    try:
        file_path = Path(path)
        if not file_path.exists():
            return f"Error: File '{path}' does not exist."
        if not file_path.is_file():
            return f"Error: '{path}' is not a file."

        file_path.unlink()
        return f"File '{file_path}' deleted successfully."
    except OSError as exc:
        return f"Error deleting file '{path}': {exc}"


@tool("zip_folder", description="create a zip archive of a folder")
def zip_folder(folder_path: str, output_zip_path: str = "") -> str:
    """
    Use this tool to create a zip archive from a target folder.
    Parameters:
        1. folder_path: path of the folder to compress
        2. output_zip_path: optional output .zip file path; defaults to '<folder_path>.zip'
    Returns:
        str: path to the created zip archive or an error message
    """
    try:
        source_dir = Path(folder_path)
        if not source_dir.exists() or not source_dir.is_dir():
            return f"Error: Folder '{folder_path}' does not exist or is not a directory."

        if output_zip_path:
            out_path = Path(output_zip_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            base_name = str(out_path.with_suffix(""))
        else:
            base_name = str(source_dir)

        archive_path = shutil.make_archive(base_name=base_name, format="zip", root_dir=source_dir)
        return f"Zip archive created successfully at '{archive_path}'."
    except OSError as exc:
        return f"Error creating zip archive for '{folder_path}': {exc}"


@tool("move_file", description="move an existing file from source path to destination path")
def move_file(src_path: str, dest_path: str) -> str:
    """
    Use this tool to move an existing file from a source path to a destination path.
    If `dest_path` is an existing directory, the file is moved inside it keeping the original name.
    Missing parent directories at the destination are created automatically.
    Parameters:
        1. src_path: path of the existing file to move
        2. dest_path: destination file path or destination directory path
    Returns:
        str: status message indicating success or error
    """
    try:
        source = Path(src_path)
        if not source.exists():
            return f"Error: Source file '{src_path}' does not exist."
        if not source.is_file():
            return f"Error: '{src_path}' is not a file."

        destination = Path(dest_path)
        if destination.exists() and destination.is_dir():
            target = destination / source.name
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            target = destination

        if target.exists():
            return f"Error: Destination file '{target}' already exists."

        moved_path = shutil.move(str(source), str(target))
        return f"File '{source}' moved to '{moved_path}' successfully."
    except OSError as exc:
        return f"Error moving file '{src_path}' to '{dest_path}': {exc}"


# registered tools
tool_inventory = {
    "read_folder_dir":read_folder_dir,
    "create_single_folder":create_single_folder,
    "create_multiple_folders":create_multiple_folders,
    "create_file":create_file,
    "rename_file":rename_file,
    "delete_file":delete_file,
    "zip_folder":zip_folder,
    "move_file":move_file
}
