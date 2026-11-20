"""
AL2002 Artificial Intelligence Lab — Fall 2026
Smart Campus AI Decision Support and Automation System
Authors: Azka (24F-3068), Noor (24F-3094)
Purpose: Build dist/24F-3068_24F-3094_Project.zip excluding caches and reference.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Iterable, List, Set

ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = ROOT / "dist"
ZIP_NAME = "24F-3068_24F-3094_Project.zip"
ZIP_PATH = DIST_DIR / ZIP_NAME

EXCLUDE_DIR_NAMES: Set[str] = {
    "__pycache__",
    ".git",
    "dist",
    "reference",
    "venv",
    ".venv",
    "env",
    "ENV",
    ".idea",
    ".vscode",
}

EXCLUDE_FILE_NAMES: Set[str] = {
    "prompt.docx",
    "_prompt_extract.txt",
}


def _should_skip(path: Path) -> bool:
    """Return True when a path should be omitted from the submission zip."""
    try:
        relative = path.relative_to(ROOT)
    except ValueError:
        return True
    parts = relative.parts
    if any(part in EXCLUDE_DIR_NAMES for part in parts):
        return True
    if path.name in EXCLUDE_FILE_NAMES:
        return True
    if path.suffix in {".pyc", ".pyo"}:
        return True
    return False


def iter_project_files() -> Iterable[Path]:
    """Yield every file under the project root that belongs in the zip."""
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if _should_skip(path):
            continue
        yield path


def make_submission_zip() -> Path:
    """
    Create the submission zip with relative paths preserved.

    Returns the path to the written zip archive.
    """
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()

    members: List[str] = []
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in iter_project_files():
            arcname = file_path.relative_to(ROOT).as_posix()
            archive.write(file_path, arcname)
            members.append(arcname)

    print(f"Created: {ZIP_PATH}")
    print(f"Files in zip ({len(members)}):")
    for name in members:
        print(f"  {name}")
    return ZIP_PATH


def main() -> int:
    """Build the submission zip and print its contents."""
    make_submission_zip()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
