"""Regression artifact storage and legacy path resolution."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def regression_storage_root(workspace_dir: str | Path, project_id: int) -> Path:
    return Path(workspace_dir) / str(project_id) / "automation" / "regression"


def import_storage_dir(
    workspace_dir: str | Path,
    project_id: int,
    import_id: int,
) -> Path:
    return regression_storage_root(workspace_dir, project_id) / "imports" / str(import_id)


def report_storage_dir(
    workspace_dir: str | Path,
    project_id: int,
    report_id: int,
) -> Path:
    return regression_storage_root(workspace_dir, project_id) / "reports" / str(report_id)


def resolve_artifact_path(workspace_dir: str | Path, stored_path: str | Path) -> Path:
    """Resolve historical absolute paths and new workspace-relative paths."""
    raw = str(stored_path or "").strip()
    if not raw:
        return Path()
    normalized = Path(raw.replace("\\", "/"))
    if normalized.is_absolute():
        return normalized
    return Path(workspace_dir) / normalized


def ensure_directory(path: str | Path) -> Path:
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def write_bytes(path: str | Path, content: bytes) -> Path:
    target = Path(path)
    ensure_directory(target.parent)
    target.write_bytes(content)
    return target


def write_text(path: str | Path, content: str) -> Path:
    target = Path(path)
    ensure_directory(target.parent)
    target.write_text(content, encoding="utf-8")
    return target


def write_json(path: str | Path, content: Any) -> Path:
    return write_text(
        path,
        json.dumps(content, ensure_ascii=False, indent=2, default=str),
    )
