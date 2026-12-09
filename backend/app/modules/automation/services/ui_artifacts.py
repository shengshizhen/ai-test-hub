from __future__ import annotations

from pathlib import Path

from app.modules.automation.services import artifact_paths


def automation_workspace() -> Path:
    return artifact_paths.ui_artifacts_root()


def page_objects_root() -> Path:
    return automation_workspace() / "page_objects"


def project_root(project_id: int) -> Path:
    return automation_workspace() / "projects" / f"project_{project_id}"


def project_page_objects_root(project_id: int) -> Path:
    return project_root(project_id) / "page_objects"


def case_root(project_id: int, case_id: int) -> Path:
    return project_root(project_id) / "cases" / f"case_{case_id}"


def case_test_plans_root(project_id: int, case_id: int) -> Path:
    return case_root(project_id, case_id) / "test_plans"


def case_generated_scripts_root(project_id: int, case_id: int) -> Path:
    return case_root(project_id, case_id) / "generated_scripts"


def case_self_healing_root(project_id: int, case_id: int) -> Path:
    return case_root(project_id, case_id) / "self_healing"


def run_root(project_id: int, run_id: int) -> Path:
    return project_root(project_id) / "runs" / f"run_{run_id}"


def case_run_root(project_id: int, run_id: int, case_id: int) -> Path:
    return run_root(project_id, run_id) / "cases" / f"case_{case_id}"


def case_run_artifact_root(project_id: int, run_id: int, case_id: int) -> Path:
    return case_run_root(project_id, run_id, case_id) / "artifacts"


def case_run_report_root(project_id: int, run_id: int, case_id: int) -> Path:
    return case_run_root(project_id, run_id, case_id) / "runtime_reports"


def run_report_root(project_id: int, run_id: int) -> Path:
    return run_root(project_id, run_id) / "reports"


def test_plans_root() -> Path:
    return automation_workspace() / "test_plans"


def generated_cases_root() -> Path:
    return automation_workspace() / "generated_cases"


def script_runs_root() -> Path:
    return automation_workspace() / "script_runs"


def reports_root() -> Path:
    return automation_workspace() / "reports"


def test_plan_reports_root() -> Path:
    return automation_workspace() / "test-plan-reports"


def relative_to_repo(path: Path) -> str:
    return artifact_paths.relative_to_repo_root(path)


def resolve_workspace_path(path: str | Path) -> Path:
    return artifact_paths.resolve_backend_path(path)

