from __future__ import annotations

from pathlib import Path

from app.config import settings


def repo_root() -> Path:
    return settings.workspace_dir.parent


def backend_root() -> Path:
    return repo_root() / "backend"


def automation_module_root() -> Path:
    return backend_root() / "app" / "modules" / "automation"


def api_artifacts_root() -> Path:
    return automation_module_root() / "api"


def ui_artifacts_root() -> Path:
    return automation_module_root() / "ui_automation"


def relative_to_repo_root(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root().resolve()))
    except ValueError:
        return str(path)


def resolve_backend_path(path: str | Path) -> Path:
    return resolve_artifact_path(path)


def resolve_artifact_path(path: str | Path) -> Path:
    value = Path(path)
    normalized = str(path).replace("\\", "/")
    candidates: list[Path] = []
    if value.is_absolute():
        candidates.append(value)
        absolute = value.as_posix()
        ui_marker = "/workspace/ui_automation/"
        api_marker = "/workspace/automation/api/"
        if ui_marker in absolute:
            candidates.append(ui_artifacts_root() / absolute.split(ui_marker, 1)[1])
        if api_marker in absolute:
            candidates.append(api_artifacts_root() / absolute.split(api_marker, 1)[1])
    else:
        if normalized.startswith("workspace/ui_automation/"):
            candidates.append(ui_artifacts_root() / normalized[len("workspace/ui_automation/"):])
        if normalized.startswith("workspace/automation/api/"):
            candidates.append(api_artifacts_root() / normalized[len("workspace/automation/api/"):])
        candidates.append(repo_root() / value)

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]
