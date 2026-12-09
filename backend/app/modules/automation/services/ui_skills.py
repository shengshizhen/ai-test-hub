from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from app.config import settings
from app.modules.automation.services import ui_artifacts
from app.services.skill_usage_service import (
    SkillInvocationContext,
    run_tracked_internal_skill,
)

UI_SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills" / "ui"


class UiSkillError(RuntimeError):
    def __init__(self, message: str, stderr: str = "", stdout: str = ""):
        super().__init__(message)
        self.stderr = stderr
        self.stdout = stdout


def _repo_root() -> Path:
    return settings.workspace_dir.parent


def _node_runtime_cwd() -> Path:
    frontend_dir = _repo_root() / "frontend"
    return frontend_dir if frontend_dir.is_dir() else _repo_root()


def _skill_script(skill_name: str, script_name: str) -> Path:
    return UI_SKILLS_DIR / skill_name / "scripts" / script_name


def _run_json(command: list[str], timeout: int = 60, cwd: Path | None = None) -> dict[str, Any]:
    completed = subprocess.run(
        command,
        cwd=cwd or _repo_root(),
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if completed.returncode != 0:
        raise UiSkillError(
            f"UI skill command failed with code {completed.returncode}",
            stderr=completed.stderr[-4000:],
            stdout=completed.stdout[-4000:],
        )
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise UiSkillError("UI skill did not return JSON", completed.stderr, completed.stdout[-4000:]) from exc


async def build_page_object_from_json_tracked(
    context: SkillInvocationContext,
    payload: dict[str, Any],
    page: str = "",
    output_root: str | Path | None = None,
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: build_page_object_from_json(payload, page, output_root),
    )


def build_page_object_from_json(
    payload: dict[str, Any],
    page: str = "",
    output_root: str | Path | None = None,
) -> dict[str, Any]:
    output_root = Path(output_root) if output_root is not None else ui_artifacts.page_objects_root()
    output_root.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False, dir=ui_artifacts.automation_workspace()) as file_obj:
        json.dump(payload, file_obj, ensure_ascii=False)
        input_path = Path(file_obj.name)
    command = [
        sys.executable,
        str(_skill_script("page-object-builder", "build_page_object.py")),
        "--input",
        ui_artifacts.relative_to_repo(input_path),
        "--output",
        ui_artifacts.relative_to_repo(output_root),
    ]
    if page:
        command.extend(["--page", page])
    return _run_json(command)


async def extract_web_page_from_html_tracked(
    context: SkillInvocationContext,
    html_path: str | Path,
    page_name: str = "",
    page_url: str = "",
    output_dir: str | Path | None = None,
    output_format: str = "both",
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: extract_web_page_from_html(
            html_path, page_name, page_url, output_dir, output_format
        ),
    )


def extract_web_page_from_html(
    html_path: str | Path,
    page_name: str = "",
    page_url: str = "",
    output_dir: str | Path | None = None,
    output_format: str = "both",
) -> dict[str, Any]:
    target_dir = Path(output_dir) if output_dir is not None else ui_artifacts.automation_workspace() / "element-imports" / "latest"
    target_dir.mkdir(parents=True, exist_ok=True)
    command = [
        "node",
        str(_skill_script("web-page-extractor", "extract_page_cli.mjs")),
        "--html",
        str(Path(html_path)),
        "--page-name",
        page_name,
        "--page-url",
        page_url,
        "--output-dir",
        str(target_dir),
        "--format",
        output_format,
    ]
    return _run_json(command, timeout=120, cwd=_node_runtime_cwd())


async def plan_ui_case_tracked(
    context: SkillInvocationContext,
    case_name: str,
    case_text: str,
    assertion_text: str = "",
    literal_values: bool = False,
    output_root: str | Path | None = None,
    page_objects_root: str | Path | None = None,
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: plan_ui_case(
            case_name,
            case_text,
            assertion_text,
            literal_values,
            output_root=output_root,
            page_objects_root=page_objects_root,
        ),
    )


def plan_ui_case(
    case_name: str,
    case_text: str,
    assertion_text: str = "",
    literal_values: bool = False,
    output_root: str | Path | None = None,
    page_objects_root: str | Path | None = None,
) -> dict[str, Any]:
    output_root = Path(output_root) if output_root is not None else ui_artifacts.test_plans_root()
    page_objects_root = Path(page_objects_root) if page_objects_root is not None else ui_artifacts.page_objects_root()
    output_root.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(_skill_script("ui-test-case-planner", "plan_test_case.py")),
        "--case-name",
        case_name,
        "--case-text",
        case_text,
        "--assertion",
        assertion_text,
        "--page-objects",
        ui_artifacts.relative_to_repo(page_objects_root),
        "--output",
        ui_artifacts.relative_to_repo(output_root),
    ]
    if literal_values:
        command.append("--literal-values")
    return _run_json(command)


async def generate_ui_report_tracked(
    context: SkillInvocationContext,
    payload: dict[str, Any],
    output_dir: str | Path,
    prefix: str = "ui_test_report",
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: generate_ui_report(payload, output_dir, prefix),
    )


def generate_ui_report(payload: dict[str, Any], output_dir: str | Path, prefix: str = "ui_test_report") -> dict[str, Any]:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    input_path = output_path / f"{prefix}_input.json"
    input_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    command = [
        sys.executable,
        str(_skill_script("ui-test-report-generator", "generate_ui_test_report.py")),
        str(input_path),
        "--out-dir",
        str(output_path),
        "--prefix",
        prefix,
    ]
    return _run_json(command)
