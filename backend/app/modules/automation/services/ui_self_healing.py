from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationUiCase, AutomationUiRun, AutomationUiScriptHealing, ModelConfig, Project
from app.modules.automation.services import ui_artifacts
from app.services.provider import ProviderError, get_client
from app.services.time_utils import beijing_now_naive
from app.services.skill_usage_service import SkillInvocationContext, finish_failure, finish_success, start_invocation

REVIEW_PENDING = "pending_review"
REVIEW_CONFIRMED = "confirmed"
REVIEW_REJECTED = "rejected"
REVIEW_MESSAGE = "脚本已自愈，待人工审核"


def _parse_json_object(content: str) -> dict[str, Any]:
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise
        parsed = json.loads(match.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("ui-self-healing response must be a JSON object")
    return parsed


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value, ensure_ascii=False)
        return value
    except TypeError:
        return str(value)


def _latest_report(runner_result: Mapping[str, Any]) -> Mapping[str, Any]:
    reports = runner_result.get("reports")
    if isinstance(reports, list) and reports:
        latest = reports[-1]
        return latest if isinstance(latest, Mapping) else {}
    return {}


async def _default_model_config(db: AsyncSession, project_id: int) -> ModelConfig | None:
    result = await db.execute(
        select(ModelConfig)
        .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
        .order_by(ModelConfig.id.desc())
    )
    return result.scalars().first()


def build_healing_context(
    project: Project,
    case: AutomationUiCase,
    run: AutomationUiRun,
    case_result: Mapping[str, Any],
    script_path: Path,
    plan_payload: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    runner_result = case_result.get("runner_result")
    runner_result = runner_result if isinstance(runner_result, Mapping) else {}
    report = _latest_report(runner_result)
    script_content = script_path.read_text(encoding="utf-8") if script_path.is_file() else ""
    return {
        "schemaVersion": "1.0.0",
        "skill": "ui-self-healing",
        "project": {"id": project.id, "name": project.name},
        "case": {
            "id": case.id,
            "name": case.name,
            "target_url": case.target_url or "",
            "natural_language": case.natural_language or case.description or "",
            "assertion_text": case.assertion_text or "",
            "plan_path": case.plan_path or "",
            "script_path": str(script_path),
            "script_review_status": case.script_review_status or REVIEW_CONFIRMED,
            "script_version": case.script_version or 0,
        },
        "run": {
            "id": run.id,
            "status": run.status,
            "summary": _json_safe(run.summary or {}),
            "logs": _json_safe(run.logs or []),
        },
        "script": {"path": str(script_path), "content": script_content},
        "plan": _json_safe(plan_payload or {}),
        "failure": {
            "execution": _json_safe(case_result.get("execution") or {}),
            "runner_result": _json_safe(runner_result),
            "failure_analysis": _json_safe(case_result.get("failure_analysis") or {}),
            "logs": _json_safe(case_result.get("logs") or runner_result.get("logs") or runner_result.get("executions") or []),
        },
        "page_snapshot": {
            "final_url": report.get("final_url"),
            "final_title": report.get("final_title"),
            "final_page_text": report.get("final_page_text"),
            "final_page_html": report.get("final_page_html"),
            "steps": _json_safe(report.get("steps") or []),
        },
        "artifacts": _json_safe(case_result.get("artifacts") or runner_result.get("artifacts") or {}),
    }


def validate_healed_script(content: str) -> tuple[bool, str]:
    if re.search(r"runtime\.run_step\([^\n]*\bselector\s*=", content):
        return False, "runtime.run_step does not support selector; use PageObject UIElement arguments"
    try:
        compile(content, "<healed-ui-script>", "exec")
    except SyntaxError as exc:
        return False, f"healed script syntax error: {exc.msg}"
    return True, ""

def _healing_system_prompt() -> str:
    return (
        "You are the ui-self-healing skill for Playwright + pytest UI automation. "
        "Use the failed script, pytest/runtime evidence, page snapshot, locator hints, screenshots, trace paths, "
        "and natural-language case intent to repair only the failing UI automation script. "
        "Return JSON only with keys: status ('healed','skipped','failed'), failure_reason, confidence_score, "
        "manual_review_required, review_message, healed_script_content, locator_patches, evidence. "
        "Set manual_review_required to true whenever status is healed. "
        "healed_script_content must be the complete updated Python script when status is healed. "
        "When the script uses runtime.solve_captcha(...), preserve that runtime call. "
        "Do not initialize ddddocr or copy OCR implementation details into the generated script. "
        "Do not remove or bypass the environment and host allowlist policy. "
        "For captcha login failures, repair only captcha image, captcha input, or login button locators when evidence supports it. "
        "Do not repeatedly submit the login form or add an unbounded retry loop. "
        "If the evidence points to browser startup crashes, script import failures, pytest collection failures, or runner startup failures, return status 'skipped' instead of trying to repair UI locators. "
        "Generated business steps must call PageObject methods or runtime.run_step(..., element=page_object.element). "
        "Never pass selector= to runtime.run_step and never hard-code Playwright selectors in the test script; repair PageObject locators instead."
    )

async def generate_healing_result(
    db: AsyncSession,
    project_id: int,
    context: Mapping[str, Any],
) -> dict[str, Any]:
    model_config = await _default_model_config(db, project_id)
    if model_config is None:
        return {
            "status": "skipped",
            "manual_review_required": False,
            "failure_reason": "no default model config found",
            "review_message": "",
            "confidence_score": 0,
            "locator_patches": [],
            "healed_script_content": "",
        }

    messages = [
        {
            "role": "system",
            "content": _healing_system_prompt(),
        },
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]
    try:
        content = await get_client(model_config).complete(messages, max_tokens=4000)
        parsed = _parse_json_object(content)
        parsed.setdefault("manual_review_required", parsed.get("status") == "healed")
        parsed.setdefault("review_message", REVIEW_MESSAGE if parsed.get("status") == "healed" else "")
        parsed.setdefault("confidence_score", 0)
        parsed.setdefault("locator_patches", [])
        parsed["model"] = model_config.model
        return parsed
    except (ProviderError, json.JSONDecodeError, TypeError, ValueError) as exc:
        return {
            "status": "failed",
            "manual_review_required": False,
            "failure_reason": f"ui-self-healing model call failed: {exc}",
            "review_message": "",
            "confidence_score": 0,
            "locator_patches": [],
            "healed_script_content": "",
        }


def _healing_status(result: Mapping[str, Any]) -> str:
    status = str(result.get("status") or "").strip().lower()
    return status if status in {"healed", "skipped", "failed"} else "failed"


def _confidence(result: Mapping[str, Any]) -> float:
    try:
        return float(result.get("confidence_score") or 0)
    except (TypeError, ValueError):
        return 0.0


_NON_HEALABLE_STARTUP_TYPES = {
    "browser_startup_error",
    "script_import_error",
    "runner_startup_error",
}

_INFRASTRUCTURE_FAILURE_MARKERS: tuple[tuple[str, str], ...] = (
    ("browser_startup_error", "status_access_violation"),
    ("browser_startup_error", "browsertype.launch"),
    ("browser_startup_error", "browser process"),
    ("browser_startup_error", "browser has been closed"),
    ("browser_startup_error", "target page, context or browser has been closed"),
    ("browser_startup_error", "failed to launch"),
    ("browser_startup_error", "executable doesn't exist"),
    ("browser_startup_error", "playwright install"),
    ("script_import_error", "syntaxerror"),
    ("script_import_error", "importerror"),
    ("script_import_error", "modulenotfounderror"),
    ("script_import_error", "importpathmismatcherror"),
    ("script_import_error", "error collecting"),
    ("runner_startup_error", "pytest collection"),
    ("runner_startup_error", "collected 0 items"),
    ("runner_startup_error", "ui script runner failed"),
)

_NON_HEALABLE_MESSAGES = {
    "browser_startup_error": "检测到浏览器启动/崩溃类基础设施异常，已跳过 AI 自愈；请先修复 Playwright/浏览器运行环境后重试。",
    "script_import_error": "检测到脚本导入或 pytest 收集失败，已跳过 AI 自愈；请先修复脚本生成或依赖问题。",
    "runner_startup_error": "检测到执行器启动失败，已跳过 AI 自愈；请先修复 runner 或执行环境。",
    "passed": "用例已通过，无需执行 AI 自愈。",
}


def classify_healing_failure_context(case_result: Mapping[str, Any]) -> dict[str, Any]:
    if not case_result:
        return {"category": "unknown", "should_heal": True, "reason": "", "evidence": {}}

    runner_result = case_result.get("runner_result")
    runner_result = runner_result if isinstance(runner_result, Mapping) else case_result
    execution = case_result.get("execution")
    execution = execution if isinstance(execution, Mapping) else {}
    if case_result.get("status") == "passed" or runner_result.get("status") == "passed" or execution.get("status") == "passed":
        return {
            "category": "passed",
            "should_heal": False,
            "reason": _NON_HEALABLE_MESSAGES["passed"],
            "evidence": {},
        }

    startup_diagnostics = runner_result.get("startup_diagnostics")
    startup_diagnostics = startup_diagnostics if isinstance(startup_diagnostics, Mapping) else {}
    startup_type = str(startup_diagnostics.get("error_type") or "").strip()
    if startup_type in _NON_HEALABLE_STARTUP_TYPES:
        return {
            "category": startup_type,
            "should_heal": False,
            "reason": _NON_HEALABLE_MESSAGES[startup_type],
            "evidence": {"startup_diagnostics": _json_safe(dict(startup_diagnostics))},
        }

    failure_analysis = case_result.get("failure_analysis") or runner_result.get("failure_analysis") or {}
    failure_analysis = failure_analysis if isinstance(failure_analysis, Mapping) else {}
    pytest_info = runner_result.get("pytest")
    pytest_info = pytest_info if isinstance(pytest_info, Mapping) else {}
    text = "\n".join(
        str(value or "")
        for value in (
            case_result.get("error"),
            case_result.get("failure_reason"),
            runner_result.get("error"),
            failure_analysis.get("root_cause"),
            failure_analysis.get("recommendation"),
            pytest_info.get("stderr_tail"),
            pytest_info.get("stdout_tail"),
            runner_result.get("runner_stderr"),
        )
    ).lower()
    for category, marker in _INFRASTRUCTURE_FAILURE_MARKERS:
        if marker in text:
            return {
                "category": category,
                "should_heal": False,
                "reason": _NON_HEALABLE_MESSAGES[category],
                "evidence": {
                    "matched_marker": marker,
                    "failure_analysis": _json_safe(dict(failure_analysis)),
                },
            }

    return {"category": "ui_failure", "should_heal": True, "reason": "", "evidence": {}}


async def _pending_healing_record(
    db: AsyncSession,
    project_id: int,
    case: AutomationUiCase,
) -> AutomationUiScriptHealing | None:
    query = select(AutomationUiScriptHealing).where(
        AutomationUiScriptHealing.project_id == project_id,
        AutomationUiScriptHealing.case_id == case.id,
        AutomationUiScriptHealing.status.in_([REVIEW_PENDING, "passed_pending_review"]),
    )
    if case.last_healing_id:
        query = query.where(AutomationUiScriptHealing.id == case.last_healing_id)
    query = query.order_by(AutomationUiScriptHealing.id.desc())
    result = await db.execute(query)
    return result.scalars().first()


def _mark_review_result(
    case: AutomationUiCase,
    record: AutomationUiScriptHealing,
    review_status: str,
    reviewed_at: datetime,
    restored_backup: bool = False,
) -> None:
    healing_result = dict(record.healing_result or {})
    healing_result.update(
        {
            "manual_review_required": False,
            "review_status": review_status,
            "reviewed_at": reviewed_at.isoformat(),
        }
    )
    if restored_backup:
        healing_result["restored_backup"] = True
    record.healing_result = healing_result

    latest_result = dict(case.latest_result or {})
    latest_healing = latest_result.get("healing")
    if isinstance(latest_healing, Mapping):
        latest_healing = dict(latest_healing)
        latest_healing.update(
            {
                "manual_review_required": False,
                "review_status": review_status,
                "reviewed_at": reviewed_at.isoformat(),
            }
        )
        if restored_backup:
            latest_healing["restored_backup"] = True
        latest_result["healing"] = latest_healing
        case.latest_result = latest_result

    result_path = Path(record.result_json_path or "")
    if result_path.is_file():
        result_path.write_text(json.dumps(healing_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


async def confirm_case_script_review(
    db: AsyncSession,
    project_id: int,
    case: AutomationUiCase,
) -> AutomationUiScriptHealing | None:
    record = await _pending_healing_record(db, project_id, case)
    if record is None:
        return None
    reviewed_at = beijing_now_naive()
    record.status = REVIEW_CONFIRMED
    record.reviewed_at = reviewed_at
    case.script_review_status = REVIEW_CONFIRMED
    _mark_review_result(case, record, REVIEW_CONFIRMED, reviewed_at)
    await db.flush()
    return record


async def reject_case_script_review(
    db: AsyncSession,
    project_id: int,
    case: AutomationUiCase,
) -> AutomationUiScriptHealing | None:
    record = await _pending_healing_record(db, project_id, case)
    if record is None:
        return None

    backup_path = ui_artifacts.resolve_workspace_path(record.backup_script_path or "")
    script_path = ui_artifacts.resolve_workspace_path(record.healed_script_path or record.original_script_path or case.script_path or "")
    if not backup_path.is_file():
        raise FileNotFoundError(f"backup script not found: {backup_path}")
    script_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(backup_path, script_path)

    reviewed_at = beijing_now_naive()
    record.status = REVIEW_REJECTED
    record.reviewed_at = reviewed_at
    case.script_path = str(script_path)
    case.script_review_status = REVIEW_CONFIRMED
    _mark_review_result(case, record, REVIEW_REJECTED, reviewed_at, restored_backup=True)
    await db.flush()
    return record


def compare_case_element_locators(previous_elements: Mapping[str, Any], current_elements: Mapping[str, Any]) -> list[dict[str, Any]]:
    previous = {str(key): str(value or "") for key, value in (previous_elements or {}).items()}
    current = {str(key): str(value or "") for key, value in (current_elements or {}).items()}
    changes = []
    for name in list(previous) + [key for key in current if key not in previous]:
        old_locator = previous.get(name, "")
        new_locator = current.get(name, "")
        if name not in previous:
            changes.append({"name": name, "old_locator": "", "new_locator": new_locator, "reason": "element_added"})
        elif name not in current:
            changes.append({"name": name, "old_locator": old_locator, "new_locator": "", "reason": "element_removed"})
        elif old_locator != new_locator:
            changes.append({"name": name, "old_locator": old_locator, "new_locator": new_locator, "reason": "locator_changed"})
    return changes


async def run_validation_attempts(attempt_callback, max_attempts: int = 3) -> dict[str, Any]:
    limit = max(1, min(int(max_attempts or 3), 3))
    attempts = []
    for attempt_number in range(1, limit + 1):
        try:
            result = await attempt_callback(attempt_number)
            result = dict(result or {})
        except Exception as exc:
            result = {"status": "failed", "failure_reason": str(exc)}
        result["attempt"] = attempt_number
        attempts.append(result)
        if str(result.get("status") or "").lower() == "passed":
            return {
                "status": "passed",
                "attempt_count": attempt_number,
                "attempts": attempts,
                "message": "AI 自愈完成，脚本验证通过，等待审核",
            }
    return {
        "status": "failed",
        "attempt_count": len(attempts),
        "attempts": attempts,
        "message": "AI 自愈已尝试 3 次，脚本仍未验证通过，原脚本未修改",
    }


async def heal_case_script(
    db: AsyncSession,
    project: Project,
    case: AutomationUiCase,
    run: AutomationUiRun,
    case_result: Mapping[str, Any],
    plan_payload: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    project_id = getattr(project, "id", None)
    context = SkillInvocationContext(
        project_id=project_id,
        skill_name="ui-self-healing",
        skill_source="automation",
        caller_type="system",
        invocation_kind="internal",
        source_module="ui_automation",
        metadata={"case_id": getattr(case, "id", None), "run_id": getattr(run, "id", None)},
    )
    if project_id is None:
        return await _heal_case_script(db, project, case, run, case_result, plan_payload)
    invocation_id = await start_invocation(context)
    try:
        result = await _heal_case_script(db, project, case, run, case_result, plan_payload)
    except Exception as exc:
        await finish_failure(invocation_id, exc)
        raise
    await finish_success(invocation_id, {"healing_status": result.get("status") if isinstance(result, dict) else "completed"})
    return result


async def _heal_case_script(
    db: AsyncSession,
    project: Project,
    case: AutomationUiCase,
    run: AutomationUiRun,
    case_result: Mapping[str, Any],
    plan_payload: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    failure_context = classify_healing_failure_context(case_result)
    if not failure_context.get("should_heal", True):
        return {
            "status": "skipped",
            "manual_review_required": False,
            "failure_reason": failure_context.get("reason") or "non-healable failure detected",
            "failure_category": failure_context.get("category") or "unknown",
            "evidence": failure_context.get("evidence") or {},
            "source": {"skill": "ui-self-healing"},
        }

    execution = case_result.get("execution")
    execution = execution if isinstance(execution, Mapping) else {}
    if execution.get("status") == "passed":
        return {"status": "skipped", "manual_review_required": False, "failure_reason": "case already passed"}

    script_value = case_result.get("script_file") or case.script_path or ""
    if not script_value:
        return {"status": "skipped", "manual_review_required": False, "failure_reason": "no script path found"}
    script_path = ui_artifacts.resolve_workspace_path(script_value)
    if not script_path.is_file():
        return {"status": "skipped", "manual_review_required": False, "failure_reason": "script file not found"}

    context = build_healing_context(project, case, run, case_result, script_path, plan_payload)
    raw_result = await generate_healing_result(db, project.id, context)
    status = _healing_status(raw_result)
    if status != "healed":
        return {**raw_result, "status": status, "source": {"skill": "ui-self-healing"}}

    healed_script_content = str(
        raw_result.get("healed_script_content")
        or raw_result.get("script_content")
        or raw_result.get("updated_script_content")
        or ""
    )
    if not healed_script_content.strip():
        return {
            **raw_result,
            "status": "failed",
            "manual_review_required": False,
            "failure_reason": raw_result.get("failure_reason") or "healed script content is empty",
            "source": {"skill": "ui-self-healing"},
        }

    valid_script, validation_reason = validate_healed_script(healed_script_content)
    if not valid_script:
        return {
            **raw_result,
            "status": "failed",
            "manual_review_required": False,
            "failure_reason": validation_reason,
            "source": {"skill": "ui-self-healing"},
        }
    timestamp = beijing_now_naive().strftime("%Y%m%d_%H%M%S")
    healing_root = ui_artifacts.case_self_healing_root(project.id, case.id)
    backup_dir = healing_root / "backups"
    record_dir = healing_root / "records"
    backup_dir.mkdir(parents=True, exist_ok=True)
    record_dir.mkdir(parents=True, exist_ok=True)
    next_version = int(case.script_version or 0) + 1
    backup_path = backup_dir / f"v{next_version}_{timestamp}_{script_path.name}"
    result_path = record_dir / f"run_{run.id}_{timestamp}.json"
    shutil.copyfile(script_path, backup_path)
    script_path.write_text(healed_script_content, encoding="utf-8")

    result = {
        **raw_result,
        "status": "healed",
        "manual_review_required": True,
        "review_message": raw_result.get("review_message") or REVIEW_MESSAGE,
        "script_path": str(script_path),
        "healed_script_path": str(script_path),
        "backup_script_path": str(backup_path),
        "result_json_path": str(result_path),
        "script_version": next_version,
        "source": {"skill": "ui-self-healing"},
    }
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    record = AutomationUiScriptHealing(
        project_id=project.id,
        case_id=case.id,
        run_id=run.id,
        status=REVIEW_PENDING,
        failure_reason=str(result.get("failure_reason") or ""),
        original_script_path=str(script_path),
        healed_script_path=str(script_path),
        backup_script_path=str(backup_path),
        result_json_path=str(result_path),
        confidence_score=_confidence(result),
        healing_result=result,
    )
    db.add(record)
    await db.flush()
    case.script_path = str(script_path)
    case.script_review_status = REVIEW_PENDING
    case.last_healing_id = record.id
    case.script_version = next_version
    await db.flush()
    result["record_id"] = record.id
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record.healing_result = result
    return result
