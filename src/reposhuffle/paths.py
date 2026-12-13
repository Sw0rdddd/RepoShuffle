"""Project selection, TOML loading and portable path checks shared by all adapters."""

from __future__ import annotations

from pathlib import Path, PurePosixPath

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from .models import ShuffleError


def select_project(source: str | Path, subproject: str | Path | None = None) -> Path:
    root = Path(source).expanduser().resolve()
    if subproject is None:
        return root
    relative = Path(subproject)
    selected = (root / relative).resolve()
    if relative.is_absolute() or not selected.is_relative_to(root):
        raise ShuffleError("Subproject must be a relative path inside the input workspace.")
    if not selected.is_dir():
        raise ShuffleError("Subproject directory does not exist.")
    return selected


def load_toml(path: Path, label: str) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        raise ShuffleError(f"Invalid {label}: {exc}") from exc


def is_safe_relative_path(path: str) -> bool:
    parsed = PurePosixPath(path)
    return not (parsed.is_absolute() or ".." in parsed.parts or "\\" in path or ":" in path)
