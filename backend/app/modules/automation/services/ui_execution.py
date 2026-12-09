from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.config import settings
from app.modules.automation.framework import PageObjectPlanCompiler, RuntimeEnvironment
from app.modules.automation.services import ui_artifacts
from app.modules.automation.services.ui_plan_quality import require_plan_quality
from app.modules.automation.services.ui_skills import UI_SKILLS_DIR, UiSkillError
from app.services.skill_usage_service import (
    SkillInvocationContext,
    run_tracked_internal_skill,
)


def _repo_root() -> Path:
    return settings.workspace_dir.parent


def compile_case_plan(
    plan_path: str | Path,
    strict: bool = False,
    output_dir: str | Path | None = None,
    environment: dict[str, Any] | None = None,
) -> Path:
    plan_path = ui_artifacts.resolve_workspace_path(plan_path)
    try:
        plan_payload = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise UiSkillError(
            f"UI test plan invalid JSON: {exc.msg}",
            stderr=str(exc),
            stdout=str(plan_path),
        ) from exc
    require_plan_quality(plan_payload)
    output_dir = Path(output_dir) if output_dir is not None else ui_artifacts.generated_cases_root() / plan_path.parent.name
    environment = RuntimeEnvironment.from_mapping(
        environment or {
            "artifact_root": ui_artifacts.relative_to_repo(ui_artifacts.automation_workspace() / "artifacts"),
            "report_root": ui_artifacts.relative_to_repo(ui_artifacts.reports_root()),
        }
    )
    return PageObjectPlanCompiler(environment=environment, strict=strict).compile_file(plan_path, output_dir, strict=strict)


async def run_script_tracked(
    context: SkillInvocationContext,
    script_path: str | Path,
    plan_path: str | Path | None = None,
    environment: dict[str, Any] | None = None,
    variables: dict[str, Any] | None = None,
    mock_data: dict[str, Any] | None = None,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: run_script(
            script_path,
            plan_path,
            environment,
            variables,
            mock_data,
            timeout_seconds,
        ),
    )


def run_script(
    script_path: str | Path,
    plan_path: str | Path | None = None,
    environment: dict[str, Any] | None = None,
    variables: dict[str, Any] | None = None,
    mock_data: dict[str, Any] | None = None,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    script_path = ui_artifacts.resolve_workspace_path(script_path)
    command = [
        sys.executable,
        str(UI_SKILLS_DIR / "ui-test-script-runner" / "scripts" / "run_ui_script.py"),
        "--script",
        ui_artifacts.relative_to_repo(script_path),
        "--output",
        ui_artifacts.relative_to_repo(ui_artifacts.script_runs_root()),
        "--timeout-seconds",
        str(timeout_seconds),
    ]
    if plan_path:
        command.extend(["--plan", ui_artifacts.relative_to_repo(ui_artifacts.resolve_workspace_path(plan_path))])
    if environment:
        command.extend(["--environment-json", json.dumps(environment, ensure_ascii=False)])
    if variables:
        command.extend(["--variables-json", json.dumps(variables, ensure_ascii=False)])
    if mock_data:
        command.extend(["--mock-json", json.dumps(mock_data, ensure_ascii=False)])

    completed = subprocess.run(
        command,
        cwd=_repo_root(),
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=timeout_seconds + 30,
        check=False,
    )
    try:
        parsed = json.loads(completed.stdout)
    except json.JSONDecodeError:
        parsed = None

    if completed.returncode != 0 and parsed is None:
        raise UiSkillError(
            f"UI script runner failed with code {completed.returncode}",
            stderr=completed.stderr[-4000:],
            stdout=completed.stdout[-4000:],
        )

    if parsed is not None:
        if completed.returncode != 0:
            parsed.setdefault("pytest", {})["runner_returncode"] = completed.returncode
            parsed.setdefault("runner_stderr", completed.stderr[-4000:])
        return parsed

    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise UiSkillError("UI script runner did not return JSON", completed.stderr, completed.stdout[-4000:]) from exc
