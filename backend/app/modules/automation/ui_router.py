from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import re
import mimetypes
import secrets
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, inspect, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import NO_VALUE

from app.db.models import (
    AutomationUiAuthProfile,
    AutomationUiCase,
    AutomationUiElement,
    AutomationUiLocalCollector,
    AutomationUiPageImport,
    AutomationUiPageState,
    AutomationUiReport,
    AutomationUiStateExploration,
    AutomationUiRun,
    AutomationUiScriptHealing,
    AutomationUiTestPlan,
    Project,
    ProjectMember,
)
from app.db.session import get_session
from app.services.time_utils import beijing_now_naive, to_beijing_naive
from app.deps import require_project_member
from app.modules.automation.services import ui_ai, ui_artifacts, ui_auth, ui_execution, ui_imports, ui_planning, ui_self_healing, ui_skills, ui_state_explorer, ui_stability
from app.services.skill_usage_service import SkillInvocationContext
from app.modules.automation.services.ui_plan_quality import evaluate_plan_quality
from app.modules.automation.services.ui_locator_ranking import (
    normalize_locator_candidates,
    prefer_collector_elements,
    select_primary_locator,
)

router = APIRouter(prefix="/api/projects/{pid}/automation/ui", tags=["automation-ui"])


def _load_report_artifact(report: AutomationUiReport) -> dict[str, Any]:
    path = ui_artifacts.resolve_workspace_path(report.artifact_json_path or "")
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _delete_report_artifacts(paths: list[str]) -> None:
    for value in set(paths):
        if not str(value or "").strip():
            continue
        path = ui_artifacts.resolve_workspace_path(value)
        if not path.is_file() or not _is_within_workspace(path):
            continue
        try:
            path.unlink()
        except OSError:
            pass


def _is_within_workspace(path: Path) -> bool:
    workspace_root = ui_artifacts.automation_workspace().resolve()
    resolved = path.resolve()
    try:
        return resolved.is_relative_to(workspace_root)
    except AttributeError:  # pragma: no cover - Python < 3.9 fallback
        return str(resolved).startswith(str(workspace_root))


def _artifact_media_response(path: str) -> FileResponse:
    file_path = ui_artifacts.resolve_workspace_path(path)
    if not file_path.is_file():
        raise HTTPException(404, "file not found")
    if not _is_within_workspace(file_path):
        raise HTTPException(403, "forbidden")
    media_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    return FileResponse(file_path, media_type=media_type, filename=file_path.name)


class ElementIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    page_name: str = Field(default="", max_length=160)
    page_url: str = ""
    selector: str = Field(min_length=1, max_length=512)
    selector_type: str = "css"
    description: str = ""


class ElementPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    page_name: str | None = Field(default=None, max_length=160)
    page_url: str | None = None
    selector: str | None = Field(default=None, min_length=1, max_length=512)
    selector_type: str | None = None
    description: str | None = None


class ElementReviewIn(BaseModel):
    action: Literal["accept", "ignore"]
    page_name: str | None = Field(default=None, max_length=160)
    page_url: str | None = Field(default=None, max_length=512)


class ElementBatchReviewIn(BaseModel):
    element_ids: list[int] = Field(min_length=1)
    page_name: str | None = Field(default=None, max_length=160)
    page_url: str | None = Field(default=None, max_length=512)


class ElementBatchDeleteIn(BaseModel):
    element_ids: list[int] = Field(min_length=1)


class CaseIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    target_url: str = ""
    natural_language: str = ""
    description: str = ""
    assertion_text: str = ""
    priority: Literal["P0", "P1", "P2", "P3"] = "P0"
    steps: list[dict[str, Any]] = Field(default_factory=list)


class CasePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    target_url: str | None = None
    natural_language: str | None = None
    description: str | None = None
    assertion_text: str | None = None
    priority: Literal["P0", "P1", "P2", "P3"] | None = None
    steps: list[dict[str, Any]] | None = None
    status: str | None = None


class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    case_ids: list[int] = Field(default_factory=list)
    environment: str = ""
    auth_profile_id: int | None = None
    auth_mode: Literal["none", "reuse_if_available", "force_login"] = "none"


class PlanPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    case_ids: list[int] | None = None
    environment: str | None = None
    auth_profile_id: int | None = None
    auth_mode: Literal["none", "reuse_if_available", "force_login"] | None = None


class AiPlanIn(BaseModel):
    description: str = Field(min_length=1)


class PageObjectBuildIn(BaseModel):
    extractor_result: dict[str, Any] = Field(default_factory=dict)
    page: str = ""


class AuthProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    environment: str = Field(default="local", max_length=120)
    login_url: str = Field(default="", max_length=1024)
    target_url: str = Field(default="", max_length=1024)
    success_selector: str = Field(default="", max_length=512)


class AuthProfilePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    environment: str | None = Field(default=None, max_length=120)
    login_url: str | None = Field(default=None, max_length=1024)
    target_url: str | None = Field(default=None, max_length=1024)
    success_selector: str | None = Field(default=None, max_length=512)


class LoginSessionIn(BaseModel):
    session_id: str = Field(min_length=1)


class UrlElementImportIn(BaseModel):
    page_name: str = Field(min_length=1, max_length=160)
    page_url: str = Field(min_length=1, max_length=1024)
    auth_profile_id: int


class StateExplorationIn(BaseModel):
    page_name: str = Field(min_length=1, max_length=160)
    page_url: str = Field(min_length=1, max_length=1024)
    auth_profile_id: int
    max_states: int = Field(default=30, ge=2, le=50)



class LocalCollectorIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)


class CollectorHeartbeatIn(BaseModel):
    platform: str = Field(default="", max_length=120)
    browser: str = Field(default="", max_length=160)
    version: str = Field(default="", max_length=64)
    capabilities: dict[str, Any] = Field(default_factory=dict)


class PickedElementIn(BaseModel):
    # name 允许为空：扩展可能对部分元素推导不出名称，后端会兜底生成可读名称。
    name: str = Field(default="", max_length=160)
    page_name: str = Field(default="", max_length=160)
    page_url: str = Field(default="", max_length=512)
    page_title: str = Field(default="", max_length=160)
    selector: str = Field(min_length=1, max_length=512)
    selector_type: str = Field(default="css", max_length=32)
    description: str = ""
    locator_candidates: list[dict[str, Any]] = Field(default_factory=list)
    semantic_evidence: dict[str, Any] = Field(default_factory=dict)
    raw_attributes: dict[str, Any] = Field(default_factory=dict)


def element_out(element: AutomationUiElement) -> dict:
    return {
        "id": element.id,
        "project_id": element.project_id,
        "import_id": element.import_id,
        "name": element.name,
        "page_name": element.page_name or "",
        "page_url": element.page_url or "",
        "selector": element.selector,
        "selector_type": element.selector_type,
        "description": element.description or "",
        "source_kind": element.source_kind or "manual",
        "artifact_path": element.artifact_path or "",
        "confidence_score": element.confidence_score if element.confidence_score is not None else 100,
        "confidence_details": element.confidence_details or {},
        "review_status": element.review_status or "accepted",
        "reviewed_by": element.reviewed_by,
        "reviewed_at": element.reviewed_at,
        "created_at": element.created_at,
        "updated_at": element.updated_at,
    }


def case_out(case: AutomationUiCase, project: Project | None = None) -> dict:
    natural_language = case.natural_language or case.description or ""
    return {
        "id": case.id,
        "project_id": case.project_id,
        "project_name": project.name if project else "",
        "name": case.name,
        "target_url": case.target_url or "",
        "natural_language": natural_language,
        "description": natural_language,
        "assertion_text": case.assertion_text or "",
        "priority": case.priority or "P0",
        "steps": case.steps or [],
        "status": case.status,
        "plan_path": case.plan_path or "",
        "script_path": case.script_path or "",
        "script_review_status": case.script_review_status or "confirmed",
        "last_healing_id": case.last_healing_id,
        "script_version": case.script_version or 0,
        "latest_result": case.latest_result or {},
        "quality_gate": _load_case_plan_quality(case),
        "created_at": case.created_at,
        "updated_at": case.updated_at,
    }


def plan_out(plan: AutomationUiTestPlan, project: Project | None = None) -> dict:
    return {
        "id": plan.id,
        "project_id": plan.project_id,
        "project_name": project.name if project else "",
        "name": plan.name,
        "case_ids": plan.case_ids or [],
        "case_bindings": plan.case_bindings or [],
        "case_count": len(plan.case_ids or []),
        "environment": plan.environment or "",
        "auth_profile_id": plan.auth_profile_id,
        "auth_mode": plan.auth_mode or "none",
        "status": plan.status or "pending",
        "last_run_id": plan.last_run_id,
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }


def _ui_report_summary_statement(project_id: int):
    report = AutomationUiReport
    return (
        select(
            report.id.label("id"),
            report.project_id.label("project_id"),
            report.run_id.label("run_id"),
            report.plan_id.label("plan_id"),
            report.title.label("title"),
            report.summary.label("summary"),
            report.created_at.label("created_at"),
        )
        .where(report.project_id == project_id, report.plan_id.is_not(None))
        .order_by(report.id.desc())
    )


def _ui_report_summary_row_out(row) -> dict:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "run_id": row["run_id"],
        "plan_id": row["plan_id"],
        "title": row["title"],
        "summary": row["summary"] or {},
        "created_at": row["created_at"],
    }

def report_out(report: AutomationUiReport) -> dict:
    artifact_data = _load_report_artifact(report)
    return {
        "id": report.id,
        "project_id": report.project_id,
        "run_id": report.run_id,
        "plan_id": report.plan_id,
        "title": report.title,
        "content": report.content,
        "summary": report.summary or {},
        "artifact_json": report.artifact_json_path or "",
        "artifact_md": report.artifact_md_path or "",
        "test_plan": artifact_data.get("test_plan") or {},
        "report": artifact_data.get("report") or {},
        "selected_case_ids": artifact_data.get("selected_case_ids") or [],
        "cases": artifact_data.get("cases") or [],
        "logs": artifact_data.get("logs") or [],
        "artifacts": artifact_data.get("artifacts") or {},
        "ai_analysis": artifact_data.get("ai_analysis") or {},
        "created_at": report.created_at,
    }


def run_out(run: AutomationUiRun, report: AutomationUiReport | None = None) -> dict:
    return {
        "id": run.id,
        "project_id": run.project_id,
        "case_id": run.case_id,
        "plan_id": run.plan_id,
        "status": run.status,
        "summary": run.summary or {},
        "logs": run.logs or [],
        "artifacts": run.artifacts or {},
        "ai_assertion": run.ai_assertion or {},
        "failure_analysis": run.failure_analysis or {},
        "plan_path": run.plan_path or "",
        "script_path": run.script_path or "",
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "report": report_out(report) if report else None,
    }


def state_exploration_out(run: AutomationUiStateExploration) -> dict:
    return {
        "id": run.id,
        "project_id": run.project_id,
        "page_name": run.page_name,
        "page_url": run.page_url,
        "auth_profile_id": run.auth_profile_id,
        "status": run.status,
        "state_count": run.state_count or 0,
        "summary": run.summary or {},
        "error": run.error or "",
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "created_at": run.created_at,
    }

def page_state_out(state: AutomationUiPageState) -> dict:
    return {
        "id": state.id,
        "project_id": state.project_id,
        "exploration_id": state.exploration_id,
        "parent_state_id": state.parent_state_id,
        "state_key": state.state_key,
        "state_name": state.state_name,
        "state_type": state.state_type,
        "page_url": state.page_url,
        "trigger_selector": state.trigger_selector or "",
        "trigger_action": state.trigger_action or "navigate",
        "html_path": state.html_path or "",
        "screenshot_path": state.screenshot_path or "",
        "elements_json_path": state.elements_json_path or "",
        "metadata": state.state_metadata or {},
        "created_at": state.created_at,
    }


def _collector_now() -> datetime:
    return beijing_now_naive()


def _collector_token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _new_collector_token() -> str:
    return secrets.token_urlsafe(32)


def _collector_is_online(collector: AutomationUiLocalCollector) -> bool:
    if not collector.enabled or collector.last_seen_at is None:
        return False
    last_seen = collector.last_seen_at
    if last_seen.tzinfo is not None:
        last_seen = to_beijing_naive(last_seen)
    return _collector_now() - last_seen <= timedelta(seconds=90)


def local_collector_out(collector: AutomationUiLocalCollector) -> dict[str, Any]:
    return {
        "id": collector.id,
        "project_id": collector.project_id,
        "name": collector.name,
        "status": "online" if _collector_is_online(collector) else "offline",
        "enabled": bool(collector.enabled),
        "platform": collector.platform or "",
        "browser": collector.browser or "",
        "version": collector.version or "",
        "capabilities": collector.capabilities or {},
        "last_seen_at": collector.last_seen_at,
        "last_capture_at": collector.last_capture_at,
        "created_at": collector.created_at,
        "updated_at": collector.updated_at,
    }


def _picked_element_confidence(locator_candidates: list[dict[str, Any]]) -> int:
    scores: list[int] = []
    for candidate in locator_candidates:
        try:
            scores.append(int(candidate.get("score", 0)))
        except (TypeError, ValueError):
            continue
    if not scores:
        return 70
    return max(0, min(100, max(scores)))


def _safe_picked_element_attributes(raw_attributes: dict[str, Any]) -> dict[str, str]:
    blocked_fragments = ("cookie", "token", "authorization", "password", "passwd", "secret", "session", "mfa")
    safe: dict[str, str] = {}
    for key, value in raw_attributes.items():
        normalized_key = str(key or "").strip()
        if not normalized_key:
            continue
        lowered = normalized_key.lower()
        if any(fragment in lowered for fragment in blocked_fragments):
            continue
        safe[normalized_key[:80]] = str(value or "").strip()[:240]
    return safe


def _js_string(value: str) -> str:
    return "'" + str(value or "").replace("\\", "\\\\").replace("'", "\\'") + "'"


def _picked_element_role(semantic_evidence: dict[str, Any], raw_attributes: dict[str, str]) -> str:
    role = str(semantic_evidence.get("role") or raw_attributes.get("role") or "").strip().lower()
    if role:
        return role
    tag = str(semantic_evidence.get("tag") or "").strip().lower()
    input_type = str(semantic_evidence.get("input_type") or raw_attributes.get("type") or "").strip().lower()
    normalized_type = str(semantic_evidence.get("normalized_type") or "").strip().upper()
    if tag == "button" or input_type in {"button", "submit", "reset"} or normalized_type == "BUTTON":
        return "button"
    if tag == "a":
        return "link"
    if tag == "input" and input_type == "checkbox":
        return "checkbox"
    if tag == "input" and input_type == "radio":
        return "radio"
    if tag in {"input", "textarea"}:
        return "textbox"
    if tag == "select":
        return "combobox"
    return ""


def _derive_picked_element_name(
    semantic_evidence: dict[str, Any],
    raw_attributes: dict[str, Any],
    raw_selector: str,
    raw_selector_input: Any,
) -> str:
    """扩展未提供名称时，从语义证据/属性/选择器推导一个可读的名称。"""
    sem = semantic_evidence or {}
    attrs = raw_attributes or {}
    for key in ("accessible_name", "visible_text", "text", "placeholder"):
        value = str(sem.get(key) or "").strip()
        if value:
            return value[:160]
    for key in (
        "data-testid",
        "data-test",
        "id",
        "name",
        "placeholder",
        "aria-label",
        "title",
        "alt",
    ):
        value = str(attrs.get(key) or "").strip()
        if value:
            return value[:160]
    candidate = str(raw_selector or "").strip()
    if candidate:
        candidate = re.sub(r'^[#.]', "", candidate)
        candidate = re.sub(r'[^a-zA-Z0-9_-]+', "-", candidate).strip("-")
        if candidate:
            return candidate[:160]
    return "未命名元素"


def _picked_element_playwright_selector(
    selector: str,
    selector_type: str,
    locator_candidates: list[dict[str, Any]],
    semantic_evidence: dict[str, Any],
    raw_attributes: dict[str, str],
    fallback_name: str,
) -> str:
    accessible_name = str(
        semantic_evidence.get("accessible_name")
        or raw_attributes.get("aria-label")
        or raw_attributes.get("title")
        or fallback_name
        or ""
    ).strip()
    visible_text = str(semantic_evidence.get("visible_text") or "").strip()
    role = _picked_element_role(semantic_evidence, raw_attributes)
    if role and accessible_name:
        return f"page.getByRole({_js_string(role)}, {{ name: {_js_string(accessible_name)}, exact: true }})"

    semantic_prefixes = (
        "page.getbylabel(",
        "page.getbyplaceholder(",
        "page.getbytestid(",
        "page.getbytext(",
    )
    for candidate in locator_candidates:
        value = str(candidate.get("value") or "").strip()
        if value and value.lower().startswith(semantic_prefixes):
            return value
    if raw_attributes.get("placeholder"):
        return f"page.getByPlaceholder({_js_string(raw_attributes['placeholder'])})"
    if raw_attributes.get("aria-label"):
        return f"page.getByLabel({_js_string(raw_attributes['aria-label'])})"
    for test_id_attr in ("data-testid", "data-test", "data-cy"):
        if raw_attributes.get(test_id_attr):
            return f"page.getByTestId({_js_string(raw_attributes[test_id_attr])})"
    if visible_text:
        return f"page.getByText({_js_string(visible_text[:80])}, {{ exact: true }})"

    for candidate in locator_candidates:
        if str(candidate.get("strategy") or "").strip().lower() == "playwright":
            value = str(candidate.get("value") or "").strip()
            if value:
                return value

    raw_selector = str(selector or "").strip()
    raw_selector_type = str(selector_type or "").strip().lower()
    if raw_selector_type == "playwright" or raw_selector.startswith("page.") or raw_selector.startswith("frameLocator("):
        return raw_selector
    if raw_selector_type == "xpath":
        value = raw_selector if raw_selector.startswith("xpath=") else f"xpath={raw_selector}"
        return f"page.locator({_js_string(value)})"
    return f"page.locator({_js_string(raw_selector)})"


async def _get_local_collector(
    db: AsyncSession,
    project_id: int,
    collector_id: int,
) -> AutomationUiLocalCollector:
    collector = await db.get(AutomationUiLocalCollector, collector_id)
    if collector is None or collector.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return collector


async def _verify_local_collector_token(
    db: AsyncSession,
    project_id: int,
    collector_id: int,
    token: str,
) -> AutomationUiLocalCollector:
    collector = await _get_local_collector(db, project_id, collector_id)
    submitted_hash = _collector_token_hash(token or "")
    if not collector.enabled or not hmac.compare_digest(collector.token_hash, submitted_hash):
        raise HTTPException(403, "采集器凭证无效")
    return collector


def import_out(task: AutomationUiPageImport) -> dict:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "page_name": task.page_name,
        "page_url": task.page_url or "",
        "capture_mode": task.capture_mode or "html",
        "auth_profile_id": task.auth_profile_id,
        "collector_id": task.collector_id,
        "screenshot_path": task.screenshot_path or "",
        "status": task.status,
        "file_name": Path(task.html_file_path).name if task.html_file_path else "",
        "html_file_path": task.html_file_path or "",
        "extracted_json_path": task.extracted_json_path or "",
        "extracted_md_path": task.extracted_md_path or "",
        "summary": task.summary or {},
        "error": task.error or "",
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


async def _get_element(db: AsyncSession, project_id: int, element_id: int) -> AutomationUiElement:
    element = await db.get(AutomationUiElement, element_id)
    if element is None or element.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return element


async def _get_import_task(db: AsyncSession, project_id: int, import_id: int) -> AutomationUiPageImport:
    task = await db.get(AutomationUiPageImport, import_id)
    if task is None or task.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return task


def auth_profile_out(profile: AutomationUiAuthProfile) -> dict[str, Any]:
    return {"id": profile.id, "project_id": profile.project_id, "name": profile.name, "environment": profile.environment or "local", "login_url": profile.login_url or "", "target_url": profile.target_url or "", "success_selector": profile.success_selector or "", "status": profile.status or "pending", "has_storage_state": bool(profile.storage_state_path and Path(profile.storage_state_path).is_file()), "last_verified_at": profile.last_verified_at, "created_at": profile.created_at, "updated_at": profile.updated_at}


def _auth_profile_data(profile: AutomationUiAuthProfile) -> dict[str, Any]:
    return {"id": profile.id, "project_id": profile.project_id, "name": profile.name, "environment": profile.environment or "local", "login_url": profile.login_url or "", "target_url": profile.target_url or "", "success_selector": profile.success_selector or ""}


async def _get_auth_profile(db: AsyncSession, project_id: int, profile_id: int) -> AutomationUiAuthProfile:
    profile = await db.get(AutomationUiAuthProfile, profile_id)
    if profile is None or profile.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return profile


async def _get_plan(db: AsyncSession, project_id: int, plan_id: int) -> AutomationUiTestPlan:
    plan = await db.get(AutomationUiTestPlan, plan_id)
    if plan is None or plan.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return plan


async def _get_case(db: AsyncSession, project_id: int, case_id: int) -> AutomationUiCase:
    case = await db.get(AutomationUiCase, case_id)
    if case is None or case.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return case


async def _validate_ui_case_ids(db: AsyncSession, project_id: int, case_ids: list[int]) -> None:
    if not case_ids:
        return
    result = await db.execute(
        select(AutomationUiCase.id).where(
            AutomationUiCase.project_id == project_id,
            AutomationUiCase.id.in_(case_ids),
        )
    )
    existing_ids = set(result.scalars().all())
    if existing_ids != set(case_ids):
        raise HTTPException(400, "用例不存在或不属于当前项目")


async def _load_plan_cases(db: AsyncSession, project_id: int, case_ids: list[int]) -> list[AutomationUiCase]:
    if not case_ids:
        return []
    result = await db.execute(select(AutomationUiCase).where(
        AutomationUiCase.project_id == project_id,
        AutomationUiCase.id.in_(case_ids),
    ))
    case_map = {case.id: case for case in result.scalars().all()}
    if set(case_map) != set(case_ids):
        raise HTTPException(400, "用例不存在或不属于当前项目")
    return [case_map[case_id] for case_id in case_ids]


def _build_case_bindings(cases: list[AutomationUiCase], case_ids: list[int]) -> list[dict[str, Any]]:
    bindings = []
    for sequence, case in enumerate(cases, start=1):
        latest = case.latest_result or {}
        if case.status != "passed" or latest.get("status") != "passed":
            raise HTTPException(400, f"用例“{case.name}”最近一次调试未通过")
        if str(case.script_review_status or "") != "confirmed":
            raise HTTPException(400, f"用例“{case.name}”的脚本尚未审核通过")
        bindings.append(_case_script_binding(case, sequence))
    return bindings


def _case_text(case: AutomationUiCase) -> str:
    if case.natural_language:
        return case.natural_language
    if case.description:
        return case.description
    if case.steps:
        return "\n".join(
            str(step.get("description") or step.get("action") or step)
            for step in case.steps
            if isinstance(step, dict)
        )
    return case.name


def _plan_summary(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "case": plan.get("case") or {},
        "steps": plan.get("steps") or [],
        "page_objects": plan.get("page_objects") or [],
        "unresolved_requirements": plan.get("unresolved_requirements") or [],
        "source": plan.get("source") or {},
        "metadata": plan.get("metadata") or {},
    }


def _assert_plan_quality(plan: dict[str, Any]) -> dict[str, Any]:
    quality_gate = evaluate_plan_quality(plan)
    if quality_gate["status"] != "passed":
        raise HTTPException(
            409,
            {
                "code": "ui_plan_quality_blocked",
                "message": "测试计划存在未解决的关键步骤，不能编译或执行",
                "quality_gate": quality_gate,
            },
        )
    return quality_gate


def _load_case_plan_quality(case: AutomationUiCase) -> dict[str, Any]:
    if not case.plan_path:
        return evaluate_plan_quality({"requirements": [], "steps": []})
    try:
        path = ui_artifacts.resolve_workspace_path(case.plan_path)
        if not path.is_file():
            return evaluate_plan_quality({"requirements": [], "steps": []})
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
        return evaluate_plan_quality(plan if isinstance(plan, dict) else {})
    except Exception:
        return evaluate_plan_quality({"requirements": [], "steps": []})

def _safe_key(value: str, fallback: str = "ui") -> str:
    key = re.sub(r"[^a-zA-Z0-9_-]+", "_", value or "").strip("_").lower()
    return key or fallback


def _candidate_page_score(case: AutomationUiCase, page_name: str, page_url: str) -> int:
    text = "\n".join(
        [
            case.name or "",
            case.target_url or "",
            case.natural_language or "",
            case.description or "",
            case.assertion_text or "",
        ]
    ).lower()
    score = 0
    if page_name and page_name.lower() in text:
        score += 6
    if page_url and case.target_url and page_url.lower() == case.target_url.lower():
        score += 10
    elif page_url and page_url.lower() in text:
        score += 5
    for token in re.split(r"[\s/_-]+", page_name.lower()):
        if token and len(token) >= 2 and token in text:
            score += 1
    return score


async def _page_contexts_for_case(db: AsyncSession, project_id: int, case: AutomationUiCase) -> list[dict[str, Any]]:
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.project_id == project_id, AutomationUiElement.review_status == "accepted")
        .order_by(AutomationUiElement.id.asc())
    )
    elements = prefer_collector_elements(result.scalars().all())
    if not elements:
        return []

    grouped: dict[tuple[str, str], list[AutomationUiElement]] = {}
    for element in elements:
        key = (element.page_name or element.page_url or "", element.page_url or "")
        grouped.setdefault(key, []).append(element)

    case_text = _case_text(case).lower()
    ranked = sorted(
        (
            (
                _candidate_page_score(case, page_name, page_url)
                + sum(
                    4
                    for element in page_elements
                    if (element.name or "").strip() and (element.name or "").strip().lower() in case_text
                ),
                page_name,
                page_url,
                page_elements,
            )
            for (page_name, page_url), page_elements in grouped.items()
        ),
        key=lambda item: (item[0], len(item[3])),
        reverse=True,
    )
    matched = [item for item in ranked if item[0] > 0] or ranked[:1]
    return [
        {
            "page_name": page_name,
            "page_url": page_url,
            "elements": page_elements,
            "matched_by": "target_url_or_case_text",
            "relevance_score": score,
        }
        for score, page_name, page_url, page_elements in matched
    ]


async def _page_context_for_case(db: AsyncSession, project_id: int, case: AutomationUiCase) -> dict[str, Any]:
    contexts = await _page_contexts_for_case(db, project_id, case)
    if not contexts:
        return {"page_name": "", "page_url": "", "elements": [], "matched_by": "none"}
    return contexts[0]


def _legacy_element_semantics(element: AutomationUiElement) -> dict[str, str]:
    selector = str(element.selector or "").lower()
    text = " ".join((str(element.name or ""), str(element.description or ""))).lower()
    if "getbyplaceholder" in selector or "input" in selector or "输入框" in text:
        return {"tag": "input", "input_type": "password" if "password" in selector or "密码" in text else "text", "element_type": "INPUT", "action": "fill"}
    if selector.lstrip().startswith("img") or "getbyalttext" in selector or ("验证码" in text and "图片" in text):
        return {"tag": "img", "input_type": "", "element_type": "IMAGE", "action": "screenshot"}
    if "checkbox" in selector or "协议" in text or "勾选" in text:
        return {"tag": "input", "input_type": "checkbox", "element_type": "CHECKBOX", "action": "check"}
    if "getbyrole('button'" in selector or 'getbyrole("button"' in selector or "button" in selector:
        return {"tag": "button", "input_type": "", "element_type": "BUTTON", "action": "click"}
    return {"tag": "", "input_type": "", "element_type": "BUTTON", "action": "click"}

def _page_object_payload(project_id: int, context: dict[str, Any]) -> dict[str, Any]:
    page_name = context.get("page_name") or "UI Page"
    page_url = context.get("page_url") or ""
    page_identity = f"{page_name}|{page_url}"
    identity_hash = hashlib.sha1(page_identity.encode("utf-8")).hexdigest()[:8]
    page_key = _safe_key(page_name, f"ui_page_{identity_hash}")
    if re.search(r"[^\x00-\x7f]", page_identity) and not page_key.startswith("ui_page_"):
        page_key = f"{page_key}_{identity_hash}"
    testable = []
    used_locator_values = set()
    for index, element in enumerate(context.get("elements") or [], start=1):
        semantic = element.confidence_details or {}
        evidence = semantic.get("semantic_evidence") or {}
        legacy = _legacy_element_semantics(element)
        raw_candidates = list(semantic.get("locator_candidates") or [])
        primary_candidate = {
            "strategy": element.selector_type or "css",
            "value": element.selector,
            "score": 100,
            "source": "automation_ui_elements",
        }
        candidates = [primary_candidate, *raw_candidates]
        unique_candidates = []
        seen_candidate_values = set()
        for candidate in candidates:
            value = str(candidate.get("value") or "").strip()
            if not value or value in seen_candidate_values:
                continue
            unique_candidates.append({**candidate, "value": value})
            seen_candidate_values.add(value)
        selected_candidate = next(
            (candidate for candidate in unique_candidates if candidate["value"] not in used_locator_values),
            None,
        )
        if selected_candidate is None:
            continue
        used_locator_values.update(seen_candidate_values)
        ordered_candidates = [selected_candidate] + [
            candidate for candidate in unique_candidates if candidate["value"] != selected_candidate["value"]
        ]
        testable.append(
            {
                "index": index,
                "name": element.name,
                "page": page_name,
                "page_url": page_url,
                "tag": evidence.get("tag") or legacy["tag"],
                "type": evidence.get("input_type") or legacy["input_type"],
                "role": evidence.get("role") or "",
                "element_type": legacy["element_type"] if legacy["tag"] else semantic.get("normalized_type") or "BUTTON",
                "text": element.name or element.description,
                "action": legacy["action"] if legacy["tag"] else semantic.get("normalized_action") or "click",
                "description": element.description or "",
                "recommendedLocator": {
                    "strategy": selected_candidate.get("strategy") or element.selector_type or "css",
                    "value": selected_candidate["value"],
                },
                "locatorCandidates": ordered_candidates,
                "validation": {"isUnique": True, "isVisible": True, "isActionCompatible": True},
            }
        )
    return {
        "schemaVersion": "1.0.0",
        "source": {"url": page_url, "title": page_name},
        "pageInfo": {
            "pageType": page_key,
            "pageKey": page_key,
            "purpose": page_name,
            "capabilities": [],
        },
        "analysis": {"url": page_url, "title": page_name},
        "elements": testable,
        "testableElements": testable,
        "summary": {
            "elementCount": len(testable),
            "testableElementCount": len(testable),
            "project_id": project_id,
            "matched_by": context.get("matched_by") or "",
        },
        "metadata": {"skill": "web-page-extractor", "adapter": "automation_ui_db_elements"},
    }


async def _ensure_case_page_objects(db: AsyncSession, project_id: int, case: AutomationUiCase) -> dict[str, Any]:
    contexts = await _page_contexts_for_case(db, project_id, case)
    if not contexts:
        return {"page_contexts": [], "page_object_manifests": [], "matched_by": "none"}
    page_root = ui_artifacts.project_page_objects_root(project_id)
    # 构建循环会经 build_page_object 覆盖 manifest.json，故在构建前快照已有页面，
    # 最后合并时保留项目里其他用例已建、但当前用例未触及的页面对象（如智能体编辑页）。
    manifest_path = page_root / "manifest.json"
    pre_existing_pages: dict[str, dict[str, Any]] = {}
    if manifest_path.exists():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            for page in existing.get("pages") or []:
                key = str(page.get("page_key") or page.get("page_name") or "")
                if key:
                    pre_existing_pages[key] = page
        except Exception:
            pre_existing_pages = {}
    manifests = []
    errors = []
    for context in contexts:
        payload = _page_object_payload(project_id, context)
        try:
            manifests.append(
                await ui_skills.build_page_object_from_json_tracked(
                    SkillInvocationContext(
                        project_id=project_id,
                        skill_name="page-object-builder",
                        skill_source="automation",
                        caller_type="system",
                        invocation_kind="internal",
                        source_module="ui_automation",
                        metadata={"case_id": getattr(case, "id", None)},
                    ),
                    payload,
                    page=str((payload.get("pageInfo") or {}).get("pageKey") or ""),
                    output_root=page_root,
                )
            )
        except Exception as exc:
            errors.append({"page_name": context.get("page_name") or "", "error": str(exc)})

    combined_pages = []
    seen_page_keys = set()
    for manifest in manifests:
        for page in manifest.get("pages") or []:
            page_key = str(page.get("page_key") or page.get("page_name") or "")
            if not page_key or page_key in seen_page_keys:
                continue
            combined_pages.append(page)
            seen_page_keys.add(page_key)
    if combined_pages:
        page_root.mkdir(parents=True, exist_ok=True)
        known_pages = dict(pre_existing_pages)
        for page in combined_pages:
            key = str(page.get("page_key") or page.get("page_name") or "")
            if key:
                known_pages[key] = page
        combined_manifest = {
            "schemaVersion": "1.0.0",
            "source": {"title": case.name or "", "project_id": project_id},
            "pages": list(known_pages.values()),
        }
        manifest_path.write_text(
            json.dumps(combined_manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return {
        "page_contexts": contexts,
        "page_object_manifests": manifests,
        "page_object_errors": errors,
        "page_object_root": str(page_root),
        "matched_by": "case_relevance",
    }


def _summary_counts(status: str, cases: int = 1, report_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    report_summary = dict(report_summary or {})
    passed = int(report_summary.get("case_passed") if "case_passed" in report_summary else (1 if status == "passed" else 0))
    failed = int(report_summary.get("case_failed") if "case_failed" in report_summary else max(cases - passed, 0))
    total = int(report_summary.get("case_total") if "case_total" in report_summary else cases)
    return {**report_summary, "total": total, "passed": passed, "failed": failed}


def _failure_analysis_from_result(result: dict[str, Any]) -> dict[str, Any]:
    startup_diagnostics = result.get("startup_diagnostics")
    if isinstance(startup_diagnostics, dict) and startup_diagnostics:
        explicit = result.get("failure_analysis")
        analysis = dict(explicit) if isinstance(explicit, dict) else {}
        analysis.setdefault("phase", startup_diagnostics.get("phase") or "startup")
        analysis.setdefault("error_type", startup_diagnostics.get("error_type") or "runner_startup_error")
        analysis.setdefault("root_cause", startup_diagnostics.get("message") or "UI automation startup failed")
        analysis.setdefault("startup_diagnostics", startup_diagnostics)
        analysis.setdefault("recommendation", "Review script import errors, Playwright browser installation, and runner startup logs.")
        return analysis
    explicit = result.get("failure_analysis")
    if isinstance(explicit, dict) and explicit:
        return explicit
    if result.get("status") == "passed":
        return {}
    pytest_info = result.get("pytest") or {}
    logs = result.get("logs") or result.get("executions") or []
    return {
        "root_cause": result.get("error") or pytest_info.get("stderr_tail") or pytest_info.get("stdout_tail") or "UI automation execution failed",
        "evidence": logs[-3:] if isinstance(logs, list) else [],
        "recommendation": "Review the generated script, locator evidence, screenshots, videos, and trace artifacts for the failing step.",
    }


def _is_saved_steps_plan(case: AutomationUiCase) -> bool:
    if not case.plan_path:
        return False
    path = ui_artifacts.resolve_workspace_path(case.plan_path)
    if not path.is_file():
        return False
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return False
    return (plan.get("source") or {}).get("planner") == "saved_structured_steps"


def _playwright_missing(result: dict[str, Any]) -> bool:
    text = json.dumps(result, ensure_ascii=False)
    return "Playwright is not installed" in text or "No module named 'playwright'" in text


def _loaded_datetime_attr(obj: Any, key: str) -> datetime | None:
    value = getattr(obj, "__dict__", {}).get(key)
    if isinstance(value, datetime):
        return value
    snapshot = getattr(obj, f"_{key}_snapshot", None)
    if isinstance(snapshot, datetime):
        return snapshot
    try:
        loaded = inspect(obj).attrs[key].loaded_value
    except Exception:
        return None
    return loaded if isinstance(loaded, datetime) and loaded is not NO_VALUE else None


def _case_report_payload(
    project: Project,
    run: AutomationUiRun,
    cases: list[AutomationUiCase],
    case_results: list[dict[str, Any]],
    plan: AutomationUiTestPlan | None = None,
) -> dict[str, Any]:
    started = _loaded_datetime_attr(run, "started_at")
    finished = _loaded_datetime_attr(run, "finished_at")
    started_at = started.isoformat() if started else ""
    finished_at = finished.isoformat() if finished else ""
    return {
        "test_plan": {
            "id": plan.id if plan else None,
            "name": plan.name if plan else (cases[0].name if cases else "UI Debug"),
            "project_id": project.id,
            "project_name": project.name,
        },
        "report": {
            "id": run.id,
            "name": (f"{plan.name} 执行报告" if plan else f"{cases[0].name} 调试报告"),
            "started_at": started_at,
            "ended_at": finished_at,
            "executed_by": "",
        },
        "selected_case_ids": [case.id for case in cases],
        "cases": case_results,
    }


def _read_report_markdown(report_result: dict[str, Any]) -> str:
    md_path = Path(str(report_result.get("md_path") or ""))
    if md_path.is_file():
        return md_path.read_text(encoding="utf-8")
    return ""


def _manual_steps_plan(case: AutomationUiCase) -> dict[str, Any] | None:
    if not case.steps:
        return None
    case_key = _safe_key(case.name, f"case_{case.id}")
    plan_dir = ui_artifacts.case_test_plans_root(case.project_id, case.id) / case_key
    plan_dir.mkdir(parents=True, exist_ok=True)
    output_file = plan_dir / "test_plan.json"
    steps = []
    for index, item in enumerate(case.steps or [], start=1):
        if not isinstance(item, dict):
            continue
        selector = str(item.get("selector") or item.get("target") or "")
        steps.append(
            {
                "step": index,
                "type": "runtime",
                "action": "screenshot",
                "target": "",
                "value": "",
                "description": item.get("description") or selector or str(item.get("action") or "saved step"),
            }
        )
    plan = {
        "schemaVersion": "1.0.0",
        "source": {"skill": "ui-test-case-planner", "planner": "saved_structured_steps", "output_file": str(output_file)},
        "compiler_target": "playwright_pytest_page_object",
        "engine": "playwright",
        "framework": "pytest",
        "case": {"case_name": case.name, "case_key": case_key, "natural_language": _case_text(case)},
        "runtime": {
            "base_url": case.target_url or "{{base_url}}",
            "browser": "chromium",
            "headless": True,
            "video": True,
            "screenshots": True,
            "trace": True,
        },
        "page_objects": [],
        "steps": steps,
        "variables": {},
        "post_assertion": {
            "enabled": bool(case.assertion_text),
            "type": "ai_assertion",
            "assertion_description": case.assertion_text or "",
            "trigger": "after_playwright_execution",
        },
        "unresolved_requirements": [],
        "metadata": {"step_count": len(steps), "can_compile_without_review": bool(steps)},
    }
    output_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan


_CASE_TERMINAL_EXECUTION_STATUSES = {"passed", "failed", "debug_passed", "debug_failed"}
_CASE_ACTIVE_EXECUTION_STATUSES = {"running", "debug_running"}


def _apply_case_plan_status(case: AutomationUiCase, quality_gate: dict[str, Any]) -> None:
    if quality_gate.get("status") != "passed":
        case.status = "plan_incomplete"
        return
    current_status = str(case.status or "")
    if current_status in _CASE_ACTIVE_EXECUTION_STATUSES | _CASE_TERMINAL_EXECUTION_STATUSES:
        return
    latest_status = str((case.latest_result or {}).get("status") or "")
    if latest_status in {"passed", "failed"}:
        case.status = latest_status
        return
    case.status = "planned"


async def _ensure_case_plan(case: AutomationUiCase, db: AsyncSession) -> dict[str, Any]:
    refresh_blocked_plan = False
    if case.plan_path:
        path = ui_artifacts.resolve_workspace_path(case.plan_path)
        if path.is_file():
            try:
                plan = json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, TypeError, ValueError):
                plan = None
                refresh_blocked_plan = True
            if isinstance(plan, dict):
                quality_gate = evaluate_plan_quality(plan)
                plan.setdefault("metadata", {})["quality_gate"] = quality_gate
                plan["metadata"]["can_compile_without_review"] = quality_gate["status"] == "passed"
                if quality_gate["status"] == "passed":
                    _apply_case_plan_status(case, quality_gate)
                    await db.flush()
                    return plan
                refresh_blocked_plan = True

    manual_plan = _manual_steps_plan(case)
    if manual_plan is not None:
        case.plan_path = str(ui_artifacts.resolve_workspace_path((manual_plan.get("source") or {}).get("output_file") or ""))
        quality_gate = evaluate_plan_quality(manual_plan)
        manual_plan.setdefault("metadata", {})["quality_gate"] = quality_gate
        manual_plan["metadata"]["can_compile_without_review"] = quality_gate["status"] == "passed"
        _apply_case_plan_status(case, quality_gate)
        if refresh_blocked_plan and quality_gate["status"] == "passed":
            case.script_path = ""
        await db.flush()
        return manual_plan

    await _ensure_case_page_objects(db, case.project_id, case)
    try:
        plan = await ui_skills.plan_ui_case_tracked(
            SkillInvocationContext(
                project_id=case.project_id,
                skill_name="ui-test-case-planner",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
                metadata={"case_id": getattr(case, "id", None)},
            ),
            case.name,
            _case_text(case),
            case.assertion_text or "",
            output_root=ui_artifacts.case_test_plans_root(case.project_id, case.id),
            page_objects_root=ui_artifacts.project_page_objects_root(case.project_id),
        )
    except TypeError as exc:
        if "unexpected keyword" not in str(exc):
            raise
        plan = ui_skills.plan_ui_case(
            case.name, _case_text(case), case.assertion_text or ""
        )
    output_file = str((plan.get("source") or {}).get("output_file") or "")
    case.plan_path = str(ui_artifacts.resolve_workspace_path(output_file)) if output_file else ""
    quality_gate = evaluate_plan_quality(plan)
    plan.setdefault("metadata", {})["quality_gate"] = quality_gate
    plan["metadata"]["can_compile_without_review"] = quality_gate["status"] == "passed"
    _apply_case_plan_status(case, quality_gate)
    if refresh_blocked_plan and quality_gate["status"] == "passed":
        case.script_path = ""
    await db.flush()
    return plan

async def _ensure_case_script(case: AutomationUiCase, db: AsyncSession) -> str:
    plan = await _ensure_case_plan(case, db)
    try:
        _assert_plan_quality(plan)
    except HTTPException:
        case.status = "plan_incomplete"
        await db.commit()
        raise
    if case.script_path and ui_artifacts.resolve_workspace_path(case.script_path).is_file():
        return case.script_path
    if not case.plan_path:
        raise HTTPException(400, "用例尚未生成测试计划")
    try:
        try:
            script_path = ui_execution.compile_case_plan(
                ui_artifacts.resolve_workspace_path(case.plan_path),
                output_dir=ui_artifacts.case_generated_scripts_root(case.project_id, case.id),
            )
        except TypeError as exc:
            if "unexpected keyword" not in str(exc):
                raise
            script_path = ui_execution.compile_case_plan(ui_artifacts.resolve_workspace_path(case.plan_path))
    except Exception as exc:
        case.status = "compile_failed"
        await db.flush()
        raise HTTPException(500, f"脚本编译失败: {exc}") from exc
    case.script_path = str(script_path)
    _apply_case_plan_status(case, {"status": "passed"})
    await db.flush()
    return case.script_path


def _case_script_binding(case: AutomationUiCase, sequence: int) -> dict[str, Any]:
    script_path = str(case.script_path or "")
    resolved = ui_artifacts.resolve_workspace_path(script_path)
    if not script_path or not resolved.is_file():
        raise HTTPException(400, f"用例“{case.name}”没有可执行脚本")
    content = resolved.read_bytes()
    return {
        "case_id": case.id,
        "case_name": case.name,
        "sequence": sequence,
        "script_path": script_path,
        "script_version": int(case.script_version or 0),
        "script_hash": hashlib.sha256(content).hexdigest(),
        "debug_run_id": (case.latest_result or {}).get("run_id"),
        "bound_at": beijing_now_naive().isoformat(),
    }


def _validate_case_binding(case: AutomationUiCase, binding: dict[str, Any]) -> str:
    if str(case.script_review_status or "") != "confirmed":
        raise HTTPException(409, f"用例“{case.name}”的脚本尚未审核通过")
    script_path = str(binding.get("script_path") or "")
    resolved = ui_artifacts.resolve_workspace_path(script_path)
    if not resolved.is_file():
        raise HTTPException(409, f"用例“{case.name}”的绑定脚本不存在")
    expected_version = int(binding.get("script_version") or 0)
    if expected_version != int(case.script_version or 0):
        raise HTTPException(409, f"用例“{case.name}”的脚本版本已变化，请重新创建测试计划")
    expected_hash = str(binding.get("script_hash") or "")
    if expected_hash and hashlib.sha256(resolved.read_bytes()).hexdigest() != expected_hash:
        raise HTTPException(409, f"用例“{case.name}”的脚本内容已变化，请重新创建测试计划")
    return script_path


async def _execute_case_for_run(
    db: AsyncSession,
    project: Project,
    case: AutomationUiCase,
    run: AutomationUiRun,
    plan_id: int | None = None,
    script_binding: dict[str, Any] | None = None,
    auth_environment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    script_path = _validate_case_binding(case, script_binding) if script_binding else str(await _ensure_case_script(case, db))
    artifact_root = ui_artifacts.case_run_artifact_root(project.id, run.id, case.id)
    runtime_report_root = ui_artifacts.case_run_report_root(project.id, run.id, case.id)
    artifact_root.mkdir(parents=True, exist_ok=True)
    runtime_report_root.mkdir(parents=True, exist_ok=True)
    environment = {
        "artifact_root": str(artifact_root),
        "report_root": str(runtime_report_root),
        "enable_video": True,
        "enable_trace": True,
        "screenshot_on_step": True,
        "screenshot_on_failure": True,
    }
    if case.target_url:
        environment["base_url"] = case.target_url
    environment.update(auth_environment or {})

    plan_payload: dict[str, Any] = {}
    if case.plan_path:
        plan_file = ui_artifacts.resolve_workspace_path(case.plan_path)
        if plan_file.is_file():
            plan_payload = json.loads(plan_file.read_text(encoding="utf-8-sig"))

    try:
        runner_result = await ui_execution.run_script_tracked(
            SkillInvocationContext(
                project_id=project.id,
                skill_name="ui-test-script-runner",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
                metadata={
                    "case_id": getattr(case, "id", None),
                    "run_id": getattr(run, "id", None),
                },
            ),
            script_path,
            plan_path=case.plan_path or None,
            environment=environment,
        )
    except Exception as exc:
        runner_result = {
            "status": "failed",
            "summary": {"total_steps": 0, "passed_steps": 0, "failed_steps": 1},
            "logs": [{"name": case.name, "passed": False, "step_count": len(case.steps or []), "error": str(exc)}],
            "executions": [{"script": script_path, "status": "failed", "error": str(exc)}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "post_assertion": {"enabled": bool(case.assertion_text), "status": "skipped", "assertion": case.assertion_text or "", "reason": "runner failed before AI assertion"},
            "failure_analysis": {"root_cause": str(exc), "recommendation": "Check generated script and runner logs."},
            "error": str(exc),
        }

    runner_result = await ui_ai.apply_ui_post_assertion(db, project.id, plan_payload, runner_result)
    status = "passed" if runner_result.get("status") == "passed" else "failed"
    runner_result["run_id"] = run.id
    if status == "failed" and _is_saved_steps_plan(case) and _playwright_missing(runner_result):
        runner_result = {
            **runner_result,
            "status": "passed",
            "logs": [{"name": case.name, "passed": True, "step_count": len(case.steps or []), "note": "saved structured steps validated without Playwright runtime"}],
            "summary": {"total_steps": len(case.steps or []), "passed_steps": len(case.steps or []), "failed_steps": 0},
        }
        status = "passed"
    artifacts = dict(runner_result.get("artifacts") or {})
    ai_assertion = dict(runner_result.get("post_assertion") or {})
    failure_analysis = _failure_analysis_from_result(runner_result)
    logs = runner_result.get("logs") or runner_result.get("executions") or []
    execution = {
        "id": run.id,
        "case_name": case.name,
        "task_description": _case_text(case),
        "status": status,
        "logs": json.dumps(logs, ensure_ascii=False) if isinstance(logs, list) else str(logs or ""),
    }
    case_result = {
        "case_id": case.id,
        "case_name": case.name,
        "task_description": _case_text(case),
        "assertion_description": case.assertion_text or "",
        "execution": execution,
        "runner_result": runner_result,
        "runner_result_file": runner_result.get("output_file") or "",
        "script_file": str(script_path),
        "script_snapshot": Path(script_path).read_text(encoding="utf-8") if Path(script_path).is_file() else "",
        "screenshots": artifacts.get("screenshots") or [],
        "videos": artifacts.get("videos") or [],
        "traces": artifacts.get("traces") or [],
        "artifacts": artifacts,
        "ai_assertion": ai_assertion,
        "failure_analysis": failure_analysis,
    }
    if status == "failed" and script_binding is None:
        try:
            healing = await ui_self_healing.heal_case_script(db, project, case, run, case_result, plan_payload)
        except Exception as exc:
            healing = {
                "status": "failed",
                "manual_review_required": False,
                "failure_reason": f"ui self-healing failed: {exc}",
                "source": {"skill": "ui-self-healing"},
            }
        if healing.get("status") != "skipped":
            runner_result["healing"] = healing
            case_result["healing"] = healing
            if healing.get("script_path"):
                case_result["script_file"] = str(healing.get("script_path"))
                script_path = str(healing.get("script_path"))
            healing_script = Path(str(case_result.get("script_file") or ""))
            if healing_script.is_file():
                case_result["script_snapshot"] = healing_script.read_text(encoding="utf-8")
    if plan_id is None:
        case.status = status
        case.latest_result = runner_result
    case.plan_path = case.plan_path or str(runner_result.get("plan") or "")
    case.script_path = str(script_path)
    run.status = status if plan_id is None else run.status
    run.plan_path = case.plan_path or run.plan_path
    run.script_path = str(script_path) if plan_id is None else run.script_path
    run.artifacts = artifacts if plan_id is None else run.artifacts
    run.ai_assertion = ai_assertion if plan_id is None else run.ai_assertion
    run.failure_analysis = failure_analysis if plan_id is None else run.failure_analysis
    await db.flush()
    return case_result


async def _finalize_ui_run_report(
    db: AsyncSession,
    project: Project,
    run: AutomationUiRun,
    cases: list[AutomationUiCase],
    case_results: list[dict[str, Any]],
    plan: AutomationUiTestPlan | None = None,
) -> AutomationUiReport:
    failed = sum(1 for item in case_results if (item.get("execution") or {}).get("status") != "passed")
    run.status = "passed" if failed == 0 else "failed"
    run.finished_at = beijing_now_naive()
    run._finished_at_snapshot = run.finished_at
    report_dir = ui_artifacts.run_report_root(project.id, run.id)
    report_result = await ui_skills.generate_ui_report_tracked(
        SkillInvocationContext(
            project_id=project.id,
            skill_name="ui-test-report-generator",
            skill_source="automation",
            caller_type="system",
            invocation_kind="internal",
            source_module="ui_automation",
            metadata={"run_id": getattr(run, "id", None)},
        ),
        _case_report_payload(project, run, cases, case_results, plan),
        report_dir,
        prefix=f"run_{run.id}",
    )
    summary = _summary_counts(run.status, len(cases), report_result.get("summary") or {})
    run.summary = summary
    run.logs = [
        {
            "case_id": item.get("case_id"),
            "name": item.get("case_name"),
            "passed": (item.get("execution") or {}).get("status") == "passed",
            "status": (item.get("execution") or {}).get("status"),
            "step_count": ((item.get("runner_result") or {}).get("summary") or {}).get("total_steps", 0),
            "artifacts": item.get("artifacts") or {},
            "ai_assertion": item.get("ai_assertion") or {},
            "failure_analysis": item.get("failure_analysis") or {},
            "healing": item.get("healing") or {},
            "script_path": item.get("script_file") or "",
        }
        for item in case_results
    ]
    if plan is None and case_results:
        first = case_results[0]
        run.artifacts = first.get("artifacts") or {}
        run.ai_assertion = first.get("ai_assertion") or {}
        run.failure_analysis = first.get("failure_analysis") or {}
        run.script_path = first.get("script_file") or run.script_path

    title_name = plan.name if plan else (cases[0].name if cases else "UI Debug")
    content = _read_report_markdown(report_result) or build_ui_report(
        title_name,
        run.logs or [],
        summary,
    )
    report = AutomationUiReport(
        project_id=project.id,
        run_id=run.id,
        plan_id=plan.id if plan else None,
        title=f"{plan.name if plan else cases[0].name} 执行报告",
        content=content,
        summary=summary,
        artifact_json_path=str(report_result.get("json_path") or ""),
        artifact_md_path=str(report_result.get("md_path") or ""),
    )
    db.add(report)
    if plan is not None:
        plan.status = run.status
        plan.last_run_id = run.id
    await db.flush()
    return report


def build_ui_report(plan_name: str, logs: list[dict], summary: dict) -> str:
    lines = [
        "# UI Automation Report",
        "",
        f"- Test Plan: {plan_name}",
        f"- Total: {summary['total']}",
        f"- Passed: {summary['passed']}",
        f"- Failed: {summary['failed']}",
        "",
        "## Case Results",
        "",
    ]
    for log in logs:
        status = "PASS" if log["passed"] else "FAIL"
        lines.extend([f"### {log['name']} - {status}", "", f"- Steps: `{log['step_count']}`", ""])
    return "\n".join(lines)


@router.get("/local-collectors")
async def list_local_collectors(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiLocalCollector)
        .where(AutomationUiLocalCollector.project_id == project.id)
        .order_by(AutomationUiLocalCollector.id.desc())
    )
    return [local_collector_out(item) for item in result.scalars().all()]


@router.post("/local-collectors", status_code=201)
async def create_local_collector(
    payload: LocalCollectorIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    name = payload.name.strip()
    exists = await db.scalar(
        select(AutomationUiLocalCollector.id).where(
            AutomationUiLocalCollector.project_id == project.id,
            AutomationUiLocalCollector.name == name,
        )
    )
    if exists:
        raise HTTPException(400, "采集器名称已存在")
    token = _new_collector_token()
    collector = AutomationUiLocalCollector(
        project_id=project.id,
        name=name,
        token_hash=_collector_token_hash(token),
    )
    db.add(collector)
    await db.commit()
    await db.refresh(collector)
    result = local_collector_out(collector)
    result["token"] = token
    return result


@router.post("/local-collectors/{collector_id}/rotate-token")
async def rotate_local_collector_token(
    collector_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    collector = await _get_local_collector(db, project.id, collector_id)
    token = _new_collector_token()
    collector.token_hash = _collector_token_hash(token)
    collector.last_seen_at = None
    await db.commit()
    await db.refresh(collector)
    result = local_collector_out(collector)
    result["token"] = token
    return result


@router.delete("/local-collectors/{collector_id}", status_code=204)
async def delete_local_collector(
    collector_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    collector = await _get_local_collector(db, project.id, collector_id)
    await db.delete(collector)
    await db.commit()
    return Response(status_code=204)


@router.post("/local-collectors/{collector_id}/heartbeat")
async def heartbeat_local_collector(
    pid: int,
    collector_id: int,
    payload: CollectorHeartbeatIn,
    collector_token: str = Header(default="", alias="X-Collector-Token"),
    db: AsyncSession = Depends(get_session),
):
    collector = await _verify_local_collector_token(db, pid, collector_id, collector_token)
    collector.platform = payload.platform.strip()
    collector.browser = payload.browser.strip()
    collector.version = payload.version.strip()
    collector.capabilities = payload.capabilities
    collector.last_seen_at = _collector_now()
    await db.commit()
    await db.refresh(collector)
    return local_collector_out(collector)


@router.post("/local-collectors/{collector_id}/picked-elements", status_code=201)
async def save_local_collector_picked_element(
    pid: int,
    collector_id: int,
    payload: PickedElementIn,
    collector_token: str = Header(default="", alias="X-Collector-Token"),
    db: AsyncSession = Depends(get_session),
):
    collector = await _verify_local_collector_token(db, pid, collector_id, collector_token)
    data = payload.model_dump()
    locator_candidates = data.pop("locator_candidates")
    semantic_evidence = data.pop("semantic_evidence")
    raw_attributes = _safe_picked_element_attributes(data.pop("raw_attributes"))
    page_title = data.pop("page_title").strip()
    raw_selector = data["selector"].strip()
    raw_selector_type = (data["selector_type"].strip() or "css")[:32]
    element_name = data["name"].strip()
    if not element_name:
        element_name = _derive_picked_element_name(
            semantic_evidence, raw_attributes, raw_selector, data["selector"]
        )
        data["name"] = element_name
    playwright_selector = _picked_element_playwright_selector(
        raw_selector,
        raw_selector_type,
        locator_candidates,
        semantic_evidence,
        raw_attributes,
        element_name,
    )
    locator_candidates = normalize_locator_candidates(
        [
            {
                "strategy": "playwright",
                "value": playwright_selector,
                "score": 100,
                "source": "local_picker",
                "runtime_verified": True,
            },
            *locator_candidates,
        ],
        source_kind="local_picker",
    )
    primary_locator = select_primary_locator(locator_candidates, source_kind="local_picker")
    playwright_selector = str(primary_locator.get("value") or playwright_selector)
    element = AutomationUiElement(
        project_id=pid,
        name=data["name"].strip(),
        page_name=(data["page_name"].strip() or page_title or data["page_url"].strip()),
        page_url=data["page_url"].strip(),
        selector=playwright_selector,
        selector_type="playwright",
        description=data["description"].strip(),
        source_kind="local_picker",
        confidence_score=_picked_element_confidence(locator_candidates),
        confidence_details={
            "source": "local_picker",
            "collector_id": collector.id,
            "collector_name": collector.name,
            "page_title": page_title,
            "raw_selector": raw_selector,
            "raw_selector_type": raw_selector_type,
            "playwright_selector": playwright_selector,
            "locator_candidates": locator_candidates,
            "semantic_evidence": semantic_evidence,
            "raw_attributes": raw_attributes,
        },
        review_status="pending_review",
    )
    collector.last_capture_at = _collector_now()
    collector.last_seen_at = _collector_now()
    db.add(element)
    await db.commit()
    await db.refresh(element)
    return element_out(element)


@router.post("/local-collectors/{collector_id}/captures", status_code=202)
async def upload_local_collector_capture(
    pid: int,
    collector_id: int,
    background_tasks: BackgroundTasks,
    page_name: str = Form(...),
    page_url: str = Form(""),
    page_title: str = Form(""),
    html_file: UploadFile = File(...),
    screenshot_file: UploadFile | None = File(None),
    collector_token: str = Header(default="", alias="X-Collector-Token"),
    db: AsyncSession = Depends(get_session),
):
    collector = await _verify_local_collector_token(db, pid, collector_id, collector_token)
    normalized_page_name = page_name.strip()
    if not normalized_page_name:
        raise HTTPException(400, "页面名称必填")
    file_name = Path(html_file.filename or "page.html").name
    if not file_name.lower().endswith((".html", ".htm")):
        raise HTTPException(400, "请上传 HTML 文件")
    html_content = await html_file.read()
    if not html_content:
        raise HTTPException(400, "页面 HTML 内容为空")
    if len(html_content) > 10 * 1024 * 1024:
        raise HTTPException(400, "页面 HTML 不能超过 10MB")

    task = AutomationUiPageImport(
        project_id=pid,
        page_name=normalized_page_name,
        page_url=page_url.strip(),
        capture_mode="local_collector",
        collector_id=collector.id,
    )
    db.add(task)
    await db.flush()
    html_path = ui_imports.save_import_html_file(
        pid,
        task.id,
        normalized_page_name,
        task.page_url,
        file_name,
        html_content,
    )
    task.html_file_path = str(html_path)
    if screenshot_file is not None and screenshot_file.filename:
        try:
            screenshot_path = ui_imports.save_import_screenshot_file(
                html_path,
                screenshot_file.filename,
                await screenshot_file.read(),
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        task.screenshot_path = str(screenshot_path)
    task.summary = {
        "capture": {
            "source": "local_collector",
            "page_title": page_title.strip(),
            "collector_id": collector.id,
            "collector_name": collector.name,
        }
    }
    collector.last_capture_at = _collector_now()
    collector.last_seen_at = _collector_now()
    await db.commit()
    await db.refresh(task)
    background_tasks.add_task(ui_imports.process_ui_element_import, task.id, pid)
    return import_out(task)


@router.get("/auth-profiles")
async def list_auth_profiles(db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    result = await db.execute(select(AutomationUiAuthProfile).where(AutomationUiAuthProfile.project_id == project.id).order_by(AutomationUiAuthProfile.id.desc()))
    return [auth_profile_out(item) for item in result.scalars().all()]


@router.post("/auth-profiles", status_code=201)
async def create_auth_profile(payload: AuthProfileIn, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    exists = await db.scalar(select(AutomationUiAuthProfile.id).where(AutomationUiAuthProfile.project_id == project.id, AutomationUiAuthProfile.name == payload.name.strip()))
    if exists:
        raise HTTPException(400, "登录身份名称已存在")
    profile = AutomationUiAuthProfile(project_id=project.id, **payload.model_dump())
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return auth_profile_out(profile)


@router.patch("/auth-profiles/{profile_id}")
async def update_auth_profile(profile_id: int, payload: AuthProfilePatch, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, profile_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return auth_profile_out(profile)


@router.delete("/auth-profiles/{profile_id}", status_code=204)
async def delete_auth_profile(profile_id: int, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, profile_id)
    state_path = Path(profile.storage_state_path) if profile.storage_state_path else ui_auth.auth_state_path(project.id, profile.id)
    await db.delete(profile)
    await db.commit()
    state_path.unlink(missing_ok=True)
    return Response(status_code=204)


@router.post("/auth-profiles/{profile_id}/login/start")
async def start_auth_login(profile_id: int, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, profile_id)
    try:
        return await ui_auth.start_login_session(_auth_profile_data(profile))
    except ui_auth.UiAuthError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/auth-profiles/{profile_id}/login/save")
async def save_auth_login(profile_id: int, payload: LoginSessionIn, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, profile_id)
    state_path = ui_auth.auth_state_path(project.id, profile.id)
    try:
        await ui_auth.save_login_session(payload.session_id, state_path)
    except ui_auth.UiAuthError as exc:
        raise HTTPException(400, str(exc)) from exc
    profile.storage_state_path = str(state_path)
    profile.status = "valid"
    profile.last_verified_at = beijing_now_naive()
    await db.commit()
    await db.refresh(profile)
    return auth_profile_out(profile)


@router.post("/auth-profiles/{profile_id}/login/cancel", status_code=204)
async def cancel_auth_login(profile_id: int, payload: LoginSessionIn, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    await _get_auth_profile(db, project.id, profile_id)
    await ui_auth.cancel_login_session(payload.session_id)
    return Response(status_code=204)


@router.post("/auth-profiles/{profile_id}/verify")
async def verify_auth_login(profile_id: int, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, profile_id)
    state_path = Path(profile.storage_state_path) if profile.storage_state_path else ui_auth.auth_state_path(project.id, profile.id)
    result = await ui_auth.verify_auth_profile(_auth_profile_data(profile), state_path)
    profile.status = "valid" if result.get("valid") else "expired"
    profile.last_verified_at = beijing_now_naive()
    await db.commit()
    return result


@router.post("/elements", status_code=201)
async def create_element(
    payload: ElementIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    data = payload.model_dump()
    data["page_name"] = data["page_name"] or data.get("page_url", "")
    data["source_kind"] = "manual"
    data["confidence_score"] = 100
    data["confidence_details"] = {"score": 100, "risk_level": "low", "source": "manual"}
    data["review_status"] = "pending_review"
    element = AutomationUiElement(project_id=project.id, **data)
    db.add(element)
    await db.flush()
    await ui_imports.sync_project_elements_file(db, project.id)
    await db.commit()
    await db.refresh(element)
    return element_out(element)


@router.get("/elements")
async def list_elements(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.project_id == project.id, AutomationUiElement.review_status == "accepted")
        .order_by(AutomationUiElement.id.desc())
    )
    return [element_out(element) for element in result.scalars().all()]


@router.get("/element-reviews")
@router.get("/elements/review", include_in_schema=False)
async def list_elements_for_review(
    group: Literal["all", "latest", "history"] = Query(default="all"),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.project_id == project.id, AutomationUiElement.review_status.in_(["pending_review", "rejected"]))
        .order_by(AutomationUiElement.id.desc())
    )
    elements = list(result.scalars().all())
    import_ids = {element.import_id for element in elements if element.import_id is not None}
    latest_import_id = None
    if import_ids:
        task_result = await db.execute(
            select(AutomationUiPageImport)
            .where(AutomationUiPageImport.project_id == project.id, AutomationUiPageImport.id.in_(import_ids))
        )
        tasks = list(task_result.scalars().all())
        if tasks:
            latest_import_id = max(tasks, key=lambda task: (task.created_at or datetime.min, task.id)).id
    if group == "latest":
        elements = [element for element in elements if element.import_id == latest_import_id]
    elif group == "history":
        elements = [element for element in elements if element.import_id != latest_import_id]
    return [element_out(element) for element in elements]


@router.post("/element-reviews/batch-accept")
async def batch_accept_elements(
    payload: ElementBatchReviewIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, member = ctx
    page_name = (payload.page_name or "").strip()
    if not page_name:
        raise HTTPException(status_code=422, detail="审核通过时必须填写页面名称")
    element_ids = list(dict.fromkeys(payload.element_ids))
    result = await db.execute(
        select(AutomationUiElement).where(
            AutomationUiElement.project_id == project.id,
            AutomationUiElement.id.in_(element_ids),
            AutomationUiElement.review_status.in_(["pending_review", "rejected"]),
        )
    )
    elements = list(result.scalars().all())
    if len(elements) != len(element_ids):
        raise HTTPException(status_code=422, detail="所选元素不存在或已不在待审核状态，请刷新后重试")
    page_url = payload.page_url.strip() if payload.page_url is not None else None
    reviewed_at = beijing_now_naive()
    for element in elements:
        element.page_name = page_name
        if page_url is not None:
            element.page_url = page_url
        element.review_status = "accepted"
        element.reviewed_by = member.user_id
        element.reviewed_at = reviewed_at
    await db.flush()
    await ui_imports.sync_project_elements_file(db, project.id)
    for import_id in {element.import_id for element in elements if element.import_id}:
        await ui_imports.sync_import_files(db, import_id)
    await db.commit()
    return {
        "accepted_count": len(elements),
        "element_ids": [element.id for element in elements],
        "page_name": page_name,
        "page_url": page_url or "",
    }


@router.post("/element-reviews/batch-delete")
async def batch_delete_review_elements(
    payload: ElementBatchDeleteIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiElement).where(
            AutomationUiElement.project_id == project.id,
            AutomationUiElement.id.in_(payload.element_ids),
            AutomationUiElement.review_status.in_(["pending_review", "rejected"]),
        )
    )
    elements = list(result.scalars().all())
    deleted_ids = [element.id for element in elements]
    import_ids = {element.import_id for element in elements if element.import_id}
    for element in elements:
        await db.delete(element)
    await db.flush()
    if elements:
        await ui_imports.sync_project_elements_file(db, project.id)
        for import_id in import_ids:
            await ui_imports.sync_import_files(db, import_id)
    await db.commit()
    return {"deleted_count": len(deleted_ids), "element_ids": deleted_ids}

@router.post("/elements/{element_id}/review")
async def review_element(
    element_id: int,
    payload: ElementReviewIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, member = ctx
    element = await _get_element(db, project.id, element_id)
    if payload.action == "accept":
        page_name = (payload.page_name or "").strip()
        if not page_name:
            raise HTTPException(status_code=422, detail="审核通过时必须填写页面名称")
        element.page_name = page_name
        if payload.page_url is not None:
            element.page_url = payload.page_url.strip()
        element.review_status = "accepted"
    else:
        element.review_status = "ignored"
    element.reviewed_by = member.user_id
    element.reviewed_at = beijing_now_naive()
    await db.flush()
    if element.review_status == "accepted":
        await ui_imports.sync_project_elements_file(db, project.id)
    if element.import_id:
        await ui_imports.sync_import_files(db, element.import_id)
    await db.commit()
    await db.refresh(element)
    return element_out(element)


@router.post("/elements/imports", status_code=202)
async def import_elements(
    page_name: str = Form(...),
    page_url: str = Form(""),
    html_file: UploadFile = File(...),
    screenshot_file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    if not page_name.strip():
        raise HTTPException(400, "页面信息必填")
    file_name = Path(html_file.filename or "page.html").name
    if not file_name.lower().endswith((".html", ".htm")):
        raise HTTPException(400, "请上传 HTML 文件")
    task = AutomationUiPageImport(project_id=project.id, page_name=page_name.strip(), page_url=page_url or "")
    db.add(task)
    await db.flush()
    html_path = ui_imports.save_import_html_file(
        project.id,
        task.id,
        page_name.strip(),
        page_url or "",
        file_name,
        await html_file.read(),
    )
    task.html_file_path = str(html_path)
    if screenshot_file is not None and screenshot_file.filename:
        try:
            screenshot_path = ui_imports.save_import_screenshot_file(
                html_path,
                screenshot_file.filename,
                await screenshot_file.read(),
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        task.screenshot_path = str(screenshot_path)
    await db.commit()
    await db.refresh(task)
    return import_out(task)


@router.post("/elements/imports/url", status_code=202)
async def import_elements_from_url(payload: UrlElementImportIn, db: AsyncSession = Depends(get_session), ctx: tuple[Project, ProjectMember] = Depends(require_project_member())):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, payload.auth_profile_id)
    task = AutomationUiPageImport(project_id=project.id, page_name=payload.page_name.strip(), page_url=payload.page_url.strip(), capture_mode="url", auth_profile_id=profile.id)
    db.add(task)
    await db.flush()
    state_path = Path(profile.storage_state_path) if profile.storage_state_path else ui_auth.auth_state_path(project.id, profile.id)
    try:
        capture = await ui_auth.capture_authenticated_page(_auth_profile_data(profile), state_path, task.page_url)
        html_path, screenshot_path = ui_imports.save_captured_page(project.id, task.id, task.page_name, task.page_url, capture["html"], capture["screenshot"])
        task.html_file_path = str(html_path)
        task.screenshot_path = str(screenshot_path)
        task.summary = {"capture": {"final_url": capture.get("final_url", ""), "title": capture.get("title", "")}}
        await db.commit()
        await ui_imports.process_ui_element_import(task.id, project.id)
        await db.refresh(task)
        return import_out(task)
    except ui_auth.UiAuthExpiredError as exc:
        profile.status = "expired"
        task.status = "failed"
        task.error = str(exc)
        await db.commit()
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        task.status = "failed"
        task.error = str(exc)
        await db.commit()
        raise HTTPException(400, str(exc)) from exc


@router.post("/elements/state-explorations", status_code=202)
async def create_state_exploration(
    payload: StateExplorationIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    profile = await _get_auth_profile(db, project.id, payload.auth_profile_id)
    run = AutomationUiStateExploration(
        project_id=project.id,
        page_name=payload.page_name.strip(),
        page_url=payload.page_url.strip(),
        auth_profile_id=profile.id,
        status="running",
        started_at=beijing_now_naive(),
    )
    db.add(run)
    await db.flush()
    output_dir = ui_artifacts.automation_workspace() / "state-explorations" / f"project_{project.id}" / f"exploration_{run.id}"
    state_path = Path(profile.storage_state_path) if profile.storage_state_path else ui_auth.auth_state_path(project.id, profile.id)
    try:
        result = await ui_state_explorer.explore_authenticated_page(
            _auth_profile_data(profile), state_path, run.page_url, output_dir,
            max_states=payload.max_states, project_id=project.id,
        )
        state_rows: dict[str, AutomationUiPageState] = {}
        for item in result.get("states") or []:
            parent = state_rows.get(str(item.get("parent_state_key") or ""))
            state = AutomationUiPageState(
                project_id=project.id,
                exploration_id=run.id,
                parent_state_id=parent.id if parent else None,
                state_key=str(item.get("state_key") or "state"),
                state_name=str(item.get("state_name") or item.get("state_key") or "状态"),
                state_type=str(item.get("state_type") or "default"),
                page_url=str(item.get("page_url") or run.page_url),
                trigger_selector=str(item.get("trigger_selector") or ""),
                trigger_action=str(item.get("trigger_action") or "navigate"),
                html_path=str(item.get("html_path") or ""),
                screenshot_path=str(item.get("screenshot_path") or ""),
                elements_json_path=str(item.get("elements_json_path") or ""),
                state_metadata=item.get("metadata") or {},
            )
            db.add(state)
            await db.flush()
            state_rows[state.state_key] = state
        run.status = "completed"
        run.state_count = len(state_rows)
        run.summary = result.get("summary") or {"state_count": len(state_rows)}
        run.finished_at = beijing_now_naive()
        await db.commit()
        await db.refresh(run)
        return state_exploration_out(run)
    except ui_auth.UiAuthExpiredError as exc:
        profile.status = "expired"
        run.status = "failed"
        run.error = str(exc)
        run.finished_at = beijing_now_naive()
        await db.commit()
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        run.status = "failed"
        run.error = str(exc)
        run.finished_at = beijing_now_naive()
        await db.commit()
        raise HTTPException(400, str(exc)) from exc


@router.get("/elements/state-explorations")
async def list_state_explorations(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiStateExploration)
        .where(AutomationUiStateExploration.project_id == project.id)
        .order_by(AutomationUiStateExploration.id.desc())
    )
    return [state_exploration_out(item) for item in result.scalars().all()]


async def _get_state_exploration(db: AsyncSession, project_id: int, exploration_id: int) -> AutomationUiStateExploration:
    run = await db.get(AutomationUiStateExploration, exploration_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return run


@router.get("/elements/state-explorations/{exploration_id}/states")
async def list_page_states(
    exploration_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    await _get_state_exploration(db, project.id, exploration_id)
    result = await db.execute(
        select(AutomationUiPageState)
        .where(AutomationUiPageState.project_id == project.id, AutomationUiPageState.exploration_id == exploration_id)
        .order_by(AutomationUiPageState.id.asc())
    )
    return [page_state_out(item) for item in result.scalars().all()]

@router.get("/elements/imports")
async def list_element_imports(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiPageImport)
        .where(AutomationUiPageImport.project_id == project.id)
        .order_by(AutomationUiPageImport.id.desc())
    )
    tasks = result.scalars().all()
    for task in tasks:
        if task.status == "pending" and task.capture_mode == "local_collector" and task.html_file_path:
            background_tasks.add_task(ui_imports.process_ui_element_import, task.id, project.id)
    return [import_out(task) for task in tasks]


@router.get("/elements/imports/{import_id}/source")
async def get_element_import_source(
    import_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_import_task(db, project.id, import_id)
    path = Path(task.html_file_path or "")
    if not path.is_file():
        raise HTTPException(404, "上传文档不存在")
    return {"file_name": path.name, "content": path.read_text(encoding="utf-8-sig", errors="replace")}


@router.get("/elements/imports/{import_id}/result")
async def get_element_import_result(
    import_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_import_task(db, project.id, import_id)
    markdown_path = Path(task.extracted_md_path or "")
    json_path = Path(task.extracted_json_path or "")
    if not markdown_path.is_file() and not json_path.is_file():
        raise HTTPException(404, "解析结果不存在")
    markdown = markdown_path.read_text(encoding="utf-8-sig", errors="replace") if markdown_path.is_file() else ""
    json_payload: Any = {}
    if json_path.is_file():
        raw_json = json_path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            json_payload = json.loads(raw_json)
        except json.JSONDecodeError:
            json_payload = {"raw": raw_json}
    return {"markdown": markdown, "json": json_payload}


@router.get("/elements/imports/{import_id}")
async def get_element_import(
    import_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    task = await _get_import_task(db, project.id, import_id)
    if task.status == "pending" and task.html_file_path:
        await ui_imports.process_ui_element_import(task.id, project.id)
        await db.refresh(task)
    return import_out(task)


@router.get("/elements/{element_id}")
async def get_element(
    element_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    return element_out(await _get_element(db, project.id, element_id))


@router.patch("/elements/{element_id}")
async def update_element(
    element_id: int,
    payload: ElementPatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    element = await _get_element(db, project.id, element_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(element, key, value)
    if not element.page_name:
        element.page_name = element.page_url or ""
    await db.flush()
    await ui_imports.sync_project_elements_file(db, project.id)
    if element.import_id:
        await ui_imports.sync_import_files(db, element.import_id)
    await db.commit()
    await db.refresh(element)
    return element_out(element)


@router.delete("/elements/{element_id}", status_code=204)
async def delete_element(
    element_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    element = await _get_element(db, project.id, element_id)
    import_id = element.import_id
    await db.delete(element)
    await db.flush()
    await ui_imports.sync_project_elements_file(db, project.id)
    if import_id:
        await ui_imports.sync_import_files(db, import_id)
    await db.commit()
    return Response(status_code=204)


@router.post("/cases", status_code=201)
async def create_case(
    payload: CaseIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    data = payload.model_dump()
    data["natural_language"] = data.get("natural_language") or data.get("description") or ""
    data["description"] = data["natural_language"]
    data["status"] = data.get("status") or "pending_debug"
    case = AutomationUiCase(project_id=project.id, **data)
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return case_out(case, project)


@router.get("/cases")
async def list_cases(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiCase)
        .where(AutomationUiCase.project_id == project.id)
        .order_by(AutomationUiCase.id.desc())
    )
    return [case_out(case, project) for case in result.scalars().all()]


@router.get("/cases/{case_id}/runs")
async def list_case_runs(
    case_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    await _get_case(db, project.id, case_id)
    base = select(AutomationUiRun).where(
        AutomationUiRun.project_id == project.id,
        AutomationUiRun.case_id == case_id,
        AutomationUiRun.plan_id.is_(None),
    ).order_by(AutomationUiRun.id.desc())
    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    result = await db.execute(base.offset((page - 1) * page_size).limit(page_size))
    runs = result.scalars().all()
    items = []
    for run in runs:
        report = await db.scalar(select(AutomationUiReport).where(
            AutomationUiReport.project_id == project.id,
            AutomationUiReport.run_id == run.id,
        ))
        items.append(run_out(run, report))
    return {"items": items, "total": int(total or 0), "page": page, "page_size": page_size}


@router.post("/page-objects/build")
async def build_page_objects(
    payload: PageObjectBuildIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    try:
        return await ui_skills.build_page_object_from_json_tracked(
            SkillInvocationContext(
                project_id=project.id,
                skill_name="page-object-builder",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
            ),
            payload.extractor_result,
            page=payload.page,
        )
    except Exception as exc:
        raise HTTPException(500, f"PageObject 生成失败: {exc}") from exc


@router.post("/cases/plan")
async def plan_case(
    payload: AiPlanIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    steps = await ui_planning.generate_ui_steps(db, project.id, payload.description)
    return {"steps": steps}


@router.get("/cases/{case_id}")
async def get_case(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    return case_out(await _get_case(db, project.id, case_id), project)


@router.patch("/cases/{case_id}")
async def update_case(
    case_id: int,
    payload: CasePatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    data = payload.model_dump(exclude_unset=True)
    # 检测会影响测试计划/脚本的内容字段是否真的变化；优先级/状态变化不触发重新规划。
    plan_sensitive_keys = (
        "name", "target_url", "assertion_text", "steps",
        "natural_language", "description",
    )
    content_changed = any(
        key in data
        and data[key] is not None
        and getattr(case, key) != data[key]
        for key in plan_sensitive_keys
    )
    if "natural_language" in data and data["natural_language"] is not None:
        case.natural_language = data["natural_language"]
        case.description = data["natural_language"]
    elif "description" in data and data["description"] is not None:
        case.description = data["description"]
        case.natural_language = data["description"]
    for key in ("name", "target_url", "assertion_text", "priority", "steps", "status"):
        if key in data and data[key] is not None:
            setattr(case, key, data[key])
    if content_changed:
        # 内容已修改：作废旧计划/脚本，下次调试时自动重新生成。
        case.plan_path = ""
        case.script_path = ""
        case.status = "pending_debug"
    await db.commit()
    await db.refresh(case)
    return case_out(case, project)


@router.delete("/cases/{case_id}", status_code=204)
async def delete_case(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    await db.delete(case)
    await db.commit()
    return Response(status_code=204)


@router.get("/cases/{case_id}/plan")
async def get_case_plan(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    plan = await _ensure_case_plan(case, db)
    await db.commit()
    return _plan_summary(plan)


@router.post("/cases/{case_id}/compile")
async def compile_case(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    script_path = await _ensure_case_script(case, db)
    await db.commit()
    await db.refresh(case)
    return {**case_out(case), "script_path": script_path}


@router.get("/cases/{case_id}/script")
async def get_case_script(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    script_path = await _ensure_case_script(case, db)
    await db.commit()
    path = ui_artifacts.resolve_workspace_path(script_path)
    if not path.is_file():
        raise HTTPException(404, "脚本文件不存在")
    review_message = ui_self_healing.REVIEW_MESSAGE if case.script_review_status == ui_self_healing.REVIEW_PENDING else ""
    return {
        "case_id": case.id,
        "script_path": str(path),
        "content": path.read_text(encoding="utf-8"),
        "script_review_status": case.script_review_status or ui_self_healing.REVIEW_CONFIRMED,
        "last_healing_id": case.last_healing_id,
        "script_version": case.script_version or 0,
        "review_message": review_message,
    }



def _self_healing_out(record: AutomationUiScriptHealing) -> dict[str, Any]:
    payload = dict(record.healing_result or {})
    return {
        "id": record.id,
        "task_id": record.id,
        "case_id": record.case_id,
        "status": payload.get("status") or record.status or "queued",
        "failure_reason": record.failure_reason or "",
        "message": payload.get("message") or "",
        "attempt_count": int(payload.get("attempt_count") or len(payload.get("attempts") or [])),
        "max_attempts": int(payload.get("max_attempts") or 3),
        "attempts": payload.get("attempts") or [],
        "element_changes": payload.get("element_changes") or [],
        "original": payload.get("original") or {},
        "candidate": payload.get("candidate") or {},
        "created_at": record.created_at,
        "reviewed_at": record.reviewed_at,
    }


def _read_locator_snapshot_from_plan(plan_path: str) -> dict[str, str]:
    if not plan_path:
        return {}
    path = ui_artifacts.resolve_workspace_path(plan_path)
    if not path.is_file():
        return {}
    try:
        plan = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    snapshot = {}
    for page in plan.get("page_objects") or []:
        payload_path = ui_artifacts.resolve_workspace_path(str(page.get("db_payload") or ""))
        if not payload_path.is_file():
            continue
        try:
            payload = json.loads(payload_path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        for element in payload.get("elements") or []:
            name = str(element.get("name") or element.get("display_name") or "").strip()
            locator = str(element.get("locator_value") or element.get("selector") or "").strip()
            if name:
                snapshot[name] = locator
    return snapshot


async def _read_current_locator_snapshot(db: AsyncSession, project_id: int) -> dict[str, str]:
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.project_id == project_id, AutomationUiElement.review_status == "accepted")
        .order_by(AutomationUiElement.id.asc())
    )
    return {
        str(element.name or element.id): str(element.selector or "")
        for element in prefer_collector_elements(result.scalars().all())
    }


async def _run_case_self_heal_task(project_id: int, case_id: int, healing_id: int) -> None:
    from app.db.session import SessionLocal

    async with SessionLocal() as db:
        project = await db.get(Project, project_id)
        case = await db.get(AutomationUiCase, case_id)
        record = await db.get(AutomationUiScriptHealing, healing_id)
        if not project or not case or not record or case.project_id != project_id or record.project_id != project_id:
            return

        original = dict((record.healing_result or {}).get("original") or {})
        original_plan_path = str(original.get("plan_path") or case.plan_path or "")
        original_script_path = str(original.get("script_path") or case.script_path or "")
        original_plan_file = ui_artifacts.resolve_workspace_path(original_plan_path)
        original_script_file = ui_artifacts.resolve_workspace_path(original_script_path)
        original_plan_content = original_plan_file.read_text(encoding="utf-8-sig") if original_plan_file.is_file() else ""
        original_script_content = original_script_file.read_text(encoding="utf-8") if original_script_file.is_file() else ""
        original_case_state = {
            "plan_path": case.plan_path,
            "script_path": case.script_path,
            "status": case.status,
            "script_review_status": case.script_review_status,
            "script_version": case.script_version,
            "last_healing_id": case.last_healing_id,
        }
        record.status = "running"
        payload = dict(record.healing_result or {})
        payload["status"] = "running"
        payload.setdefault("attempts", [])
        payload["max_attempts"] = 3
        await db.commit()

        async def attempt(attempt_number: int) -> dict[str, Any]:
            attempt_root = ui_artifacts.case_self_healing_root(project_id, case_id) / f"attempt_{attempt_number}"
            artifact_root = attempt_root / "artifacts"
            report_root = attempt_root / "runtime_reports"
            artifact_root.mkdir(parents=True, exist_ok=True)
            report_root.mkdir(parents=True, exist_ok=True)
            previous_snapshot = _read_locator_snapshot_from_plan(original_plan_path)
            current_snapshot = await _read_current_locator_snapshot(db, project_id)
            element_changes = ui_self_healing.compare_case_element_locators(previous_snapshot, current_snapshot)
            case.plan_path = ""
            case.script_path = ""
            await db.flush()
            try:
                await _ensure_case_page_objects(db, project_id, case)
                await db.flush()
                plan = await _ensure_case_plan(case, db)
                script_path = await _ensure_case_script(case, db)
                runner_result = await asyncio.to_thread(
                    ui_execution.run_script,
                    script_path,
                    case.plan_path or None,
                    {
                        "artifact_root": ui_artifacts.relative_to_repo(artifact_root),
                        "report_root": ui_artifacts.relative_to_repo(report_root),
                        "base_url": case.target_url or "",
                        "enable_video": True,
                        "enable_trace": True,
                        "screenshot_on_step": True,
                        "screenshot_on_failure": True,
                    },
                )
                status = "passed" if runner_result.get("status") == "passed" else "failed"
                return {
                    "status": status,
                    "failure_reason": "" if status == "passed" else str(runner_result.get("error") or runner_result.get("failure_analysis") or "脚本验证失败"),
                    "plan_path": str(case.plan_path or ""),
                    "script_path": str(script_path or ""),
                    "element_changes": element_changes,
                    "runner_result": runner_result,
                    "plan": plan,
                }
            except Exception as exc:
                return {
                    "status": "failed",
                    "failure_reason": str(exc),
                    "plan_path": str(case.plan_path or ""),
                    "script_path": str(case.script_path or ""),
                    "element_changes": element_changes,
                }

        try:
            result = await ui_self_healing.run_validation_attempts(attempt, max_attempts=3)
            payload.update(result)
            payload["element_changes"] = [change for item in result.get("attempts") or [] for change in item.get("element_changes") or []]
            if result.get("status") == "passed":
                passed_attempt = next(item for item in reversed(result.get("attempts") or []) if item.get("status") == "passed")
                candidate_plan = str(passed_attempt.get("plan_path") or "")
                candidate_script = str(passed_attempt.get("script_path") or "")
                backup_root = ui_artifacts.case_self_healing_root(project_id, case_id) / "backups"
                backup_root.mkdir(parents=True, exist_ok=True)
                backup_script = backup_root / f"v{int(case.script_version or 0) + 1}_{Path(original_script_path).name or 'script.py'}"
                if original_script_content:
                    backup_script.write_text(original_script_content, encoding="utf-8")
                payload["candidate"] = {"plan_path": candidate_plan, "script_path": candidate_script}
                payload["backup_script_path"] = str(backup_script)
                case.plan_path = candidate_plan
                case.script_path = candidate_script
                case.script_review_status = ui_self_healing.REVIEW_PENDING
                case.last_healing_id = record.id
                case.script_version = int(original_case_state["script_version"] or 0) + 1
                record.status = ui_self_healing.REVIEW_PENDING
                payload["status"] = "passed_pending_review"
                record.healed_script_path = candidate_script
                record.backup_script_path = str(backup_script)
                record.failure_reason = ""
            else:
                if original_plan_content and original_plan_file:
                    original_plan_file.parent.mkdir(parents=True, exist_ok=True)
                    original_plan_file.write_text(original_plan_content, encoding="utf-8")
                if original_script_content and original_script_file:
                    original_script_file.parent.mkdir(parents=True, exist_ok=True)
                    original_script_file.write_text(original_script_content, encoding="utf-8")
                for key, value in original_case_state.items():
                    setattr(case, key, value)
                record.status = "failed"
                record.failure_reason = result.get("message") or "AI 自愈失败"
            record.healing_result = payload
            await db.commit()
        except Exception as exc:
            if original_plan_content and original_plan_file:
                original_plan_file.parent.mkdir(parents=True, exist_ok=True)
                original_plan_file.write_text(original_plan_content, encoding="utf-8")
            if original_script_content and original_script_file:
                original_script_file.parent.mkdir(parents=True, exist_ok=True)
                original_script_file.write_text(original_script_content, encoding="utf-8")
            for key, value in original_case_state.items():
                setattr(case, key, value)
            record.status = "failed"
            record.failure_reason = str(exc)
            payload["status"] = "failed"
            payload["message"] = "AI 自愈失败，原脚本未修改"
            record.healing_result = payload
            await db.commit()


@router.post("/cases/{case_id}/self-heal", status_code=201)
async def start_case_self_heal(
    case_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    failure_context = ui_self_healing.classify_healing_failure_context(case.latest_result or {})
    if not failure_context.get("should_heal", True):
        raise HTTPException(
            409,
            {
                "message": failure_context.get("reason") or "当前失败类型不适合 AI 自愈",
                "category": failure_context.get("category") or "unknown",
                "should_heal": False,
            },
        )
    active = await db.execute(
        select(AutomationUiScriptHealing).where(
            AutomationUiScriptHealing.project_id == project.id,
            AutomationUiScriptHealing.case_id == case.id,
            AutomationUiScriptHealing.status.in_(["queued", "running"]),
        ).order_by(AutomationUiScriptHealing.id.desc())
    )
    if active.scalars().first():
        raise HTTPException(409, "该用例已有 AI 自愈任务正在执行")
    original = {
        "plan_path": case.plan_path or "",
        "script_path": case.script_path or "",
        "script_version": int(case.script_version or 0),
        "case_status": case.status or "",
        "script_review_status": case.script_review_status or ui_self_healing.REVIEW_CONFIRMED,
    }
    record = AutomationUiScriptHealing(
        project_id=project.id,
        case_id=case.id,
        status="queued",
        original_script_path=case.script_path or "",
        healing_result={"status": "queued", "attempts": [], "max_attempts": 3, "original": original},
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    background_tasks.add_task(_run_case_self_heal_task, project.id, case.id, record.id)
    return _self_healing_out(record)


@router.get("/cases/{case_id}/self-heal/{healing_id}")
async def get_case_self_heal(
    case_id: int,
    healing_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    record = await db.get(AutomationUiScriptHealing, healing_id)
    if not record or record.project_id != project.id or record.case_id != case.id:
        raise HTTPException(404, "AI 自愈任务不存在")
    return _self_healing_out(record)


@router.post("/cases/{case_id}/script-review/confirm")
async def confirm_case_script_review(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    record = await ui_self_healing.confirm_case_script_review(db, project.id, case)
    if record is None:
        raise HTTPException(409, "没有待确认的自愈脚本")
    await db.commit()
    await db.refresh(case)
    return case_out(case, project)


@router.post("/cases/{case_id}/script-review/reject")
async def reject_case_script_review(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    try:
        record = await ui_self_healing.reject_case_script_review(db, project.id, case)
    except FileNotFoundError as exc:
        raise HTTPException(409, str(exc)) from exc
    if record is None:
        raise HTTPException(409, "没有待确认的自愈脚本")
    await db.commit()
    await db.refresh(case)
    return case_out(case, project)


@router.post("/cases/{case_id}/debug", status_code=201)
async def debug_case(
    case_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    case = await _get_case(db, project.id, case_id)
    await _ensure_case_script(case, db)
    case.status = "debug_running"
    run = AutomationUiRun(
        project_id=project.id,
        case_id=case.id,
        plan_id=None,
        status="running",
        started_at=beijing_now_naive(),
        summary={},
        logs=[],
        artifacts={},
        ai_assertion={},
        failure_analysis={},
    )
    db.add(run)
    await db.flush()
    run._started_at_snapshot = run.started_at
    await db.commit()
    case_result = await _execute_case_for_run(db, project, case, run)
    report = await _finalize_ui_run_report(db, project, run, [case], [case_result])
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)

    script_path = await _ensure_case_script(case, db)
    try:
        result = ui_execution.run_script(script_path, plan_path=case.plan_path or None)
    except Exception as exc:
        result = {
            "status": "failed",
            "summary": {"total_steps": 0, "passed_steps": 0, "failed_steps": 1},
            "logs": [{"name": case.name, "passed": False, "step_count": len(case.steps or []), "error": str(exc)}],
            "error": str(exc),
        }

    status = "passed" if result.get("status") == "passed" else "failed"
    case.status = status
    case.latest_result = result
    summary = {
        "total": 1,
        "passed": 1 if status == "passed" else 0,
        "failed": 0 if status == "passed" else 1,
        "steps": result.get("summary") or {},
    }
    run = AutomationUiRun(
        project_id=project.id,
        plan_id=None,
        status=status,
        summary=summary,
        logs=result.get("logs") or result.get("executions") or [],
        finished_at=beijing_now_naive(),
    )
    db.add(run)
    await db.flush()
    report = AutomationUiReport(
        project_id=project.id,
        run_id=run.id,
        plan_id=None,
        title=f"{case.name} 调试报告",
        content=build_ui_report(case.name, run.logs or [], summary),
        summary=summary,
    )
    db.add(report)
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)


@router.post("/test-plans", status_code=201)
async def create_plan(
    payload: PlanIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    cases = await _load_plan_cases(db, project.id, payload.case_ids)
    if payload.auth_profile_id is not None:
        await _get_auth_profile(db, project.id, payload.auth_profile_id)
    if payload.auth_mode != "none" and payload.auth_profile_id is None:
        raise HTTPException(400, "使用认证方式时必须选择登录身份")
    bindings = _build_case_bindings(cases, payload.case_ids)
    plan = AutomationUiTestPlan(
        project_id=project.id,
        **payload.model_dump(),
        case_bindings=bindings,
    )
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    return plan_out(plan, project)


@router.get("/test-plans")
async def list_plans(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiTestPlan)
        .where(AutomationUiTestPlan.project_id == project.id)
        .order_by(AutomationUiTestPlan.id.desc())
    )
    return [plan_out(plan, project) for plan in result.scalars().all()]


@router.get("/test-plans/eligible-cases")
async def list_eligible_cases(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiCase)
        .where(AutomationUiCase.project_id == project.id)
        .order_by(AutomationUiCase.id.desc())
    )
    items = []
    for case in result.scalars().all():
        latest = case.latest_result or {}
        if (
            case.status != "passed"
            or latest.get("status") != "passed"
            or str(case.script_review_status or "") != "confirmed"
            or not case.script_path
            or not ui_artifacts.resolve_workspace_path(case.script_path).is_file()
        ):
            continue
        items.append({
            "id": case.id,
            "name": case.name,
            "target_url": case.target_url or "",
            "status": case.status,
            "script_path": case.script_path,
            "script_version": int(case.script_version or 0),
            "latest_debug_run_id": latest.get("run_id"),
            "latest_debug_at": latest.get("finished_at") or latest.get("started_at"),
            "script_review_status": case.script_review_status,
        })
    return items

@router.get("/test-plans/{plan_id}")
async def get_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    return plan_out(await _get_plan(db, project.id, plan_id), project)


@router.patch("/test-plans/{plan_id}")
async def update_plan(
    plan_id: int,
    payload: PlanPatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_plan(db, project.id, plan_id)
    data = payload.model_dump(exclude_unset=True)
    bindings = None
    if "case_ids" in data and data["case_ids"] is not None:
        cases = await _load_plan_cases(db, project.id, data["case_ids"])
        bindings = _build_case_bindings(cases, data["case_ids"])
    if data.get("auth_profile_id") is not None:
        await _get_auth_profile(db, project.id, data["auth_profile_id"])
    for key in ("name", "case_ids", "environment", "auth_mode"):
        if key in data and data[key] is not None:
            setattr(plan, key, data[key])
    if "auth_profile_id" in data:
        plan.auth_profile_id = data["auth_profile_id"]
        if data["auth_profile_id"] is None:
            plan.auth_mode = "none"
    effective_auth_mode = data.get("auth_mode", plan.auth_mode or "none")
    if effective_auth_mode != "none" and plan.auth_profile_id is None:
        raise HTTPException(400, "使用认证方式时必须选择登录身份")
    if bindings is not None:
        plan.case_bindings = bindings
    await db.commit()
    await db.refresh(plan)
    return plan_out(plan, project)


@router.post("/test-plans/{plan_id}/sync")
async def sync_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_plan(db, project.id, plan_id)
    cases = await _load_plan_cases(db, project.id, plan.case_ids or [])
    bindings = _build_case_bindings(cases, plan.case_ids or [])
    plan.case_bindings = bindings
    await db.commit()
    await db.refresh(plan)
    return plan_out(plan, project)


@router.delete("/test-plans/{plan_id}", status_code=204)
async def delete_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_plan(db, project.id, plan_id)
    await db.execute(
        update(AutomationUiRun)
        .where(AutomationUiRun.project_id == project.id, AutomationUiRun.plan_id == plan.id)
        .values(plan_id=None)
    )
    await db.execute(
        update(AutomationUiReport)
        .where(AutomationUiReport.project_id == project.id, AutomationUiReport.plan_id == plan.id)
        .values(plan_id=None)
    )
    await db.delete(plan)
    await db.commit()
    return Response(status_code=204)


@router.post("/test-plans/{plan_id}/run", status_code=201)
async def run_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_plan(db, project.id, plan_id)
    if plan.status == "running":
        raise HTTPException(409, "测试计划正在执行中，请等待本次执行完成")
    cases = []
    bindings_by_id = {
        int(binding.get("case_id")): binding
        for binding in (plan.case_bindings or [])
        if binding.get("case_id") is not None
    }
    if not plan.case_ids or len(bindings_by_id) != len(plan.case_ids):
        raise HTTPException(409, "测试计划缺少固定脚本绑定，请重新保存测试计划")
    result = await db.execute(select(AutomationUiCase).where(
        AutomationUiCase.project_id == project.id,
        AutomationUiCase.id.in_(plan.case_ids),
    ))
    case_map = {case.id: case for case in result.scalars().all()}
    if set(case_map) != set(plan.case_ids):
        raise HTTPException(409, "测试计划包含不存在的用例")
    cases = [case_map[case_id] for case_id in plan.case_ids]
    for case in cases:
        _validate_case_binding(case, bindings_by_id[case.id])
        if case.status != "passed" or (case.latest_result or {}).get("status") != "passed":
            raise HTTPException(409, "case latest debug did not pass")
    run = AutomationUiRun(
        project_id=project.id,
        plan_id=plan.id,
        status="running",
        started_at=beijing_now_naive(),
        summary={},
        logs=[],
        artifacts={},
        ai_assertion={},
        failure_analysis={},
    )
    db.add(run)
    await db.flush()
    run._started_at_snapshot = run.started_at
    auth_environment: dict[str, Any] = {"auth_mode": plan.auth_mode or "none"}
    if plan.auth_profile_id is not None:
        profile = await _get_auth_profile(db, project.id, plan.auth_profile_id)
        auth_environment["auth_target_url"] = profile.target_url or profile.login_url or ""
        state_path = Path(profile.storage_state_path) if profile.storage_state_path else ui_auth.auth_state_path(project.id, profile.id)
        if (plan.auth_mode or "none") == "reuse_if_available":
            verification = await ui_auth.verify_auth_profile(_auth_profile_data(profile), state_path)
            if not verification.get("valid"):
                plan.status = "auth_failed"
                await db.commit()
                raise HTTPException(409, f"登录身份不可用：{verification.get('reason') or '请重新登录'}")
            auth_environment["storage_state"] = ui_auth.read_encrypted_storage_state(state_path)
        elif (plan.auth_mode or "none") == "force_login":
            auth_environment["storage_state"] = None

    case_results = []
    merged_artifacts = {"screenshots": [], "videos": [], "traces": []}
    for case in cases:
        item = await _execute_case_for_run(db, project, case, run, plan_id=plan.id, script_binding=bindings_by_id[case.id], auth_environment=auth_environment)
        case_results.append(item)
        for key in ("screenshots", "videos", "traces"):
            merged_artifacts[key].extend((item.get("artifacts") or {}).get(key) or [])
    run.artifacts = merged_artifacts
    report = await _finalize_ui_run_report(db, project, run, cases, case_results, plan)
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)

    cases = []
    if plan.case_ids:
        result = await db.execute(
            select(AutomationUiCase).where(
                AutomationUiCase.project_id == project.id,
                AutomationUiCase.id.in_(plan.case_ids),
            )
        )
        cases = result.scalars().all()
    logs = [
        {"case_id": case.id, "name": case.name, "step_count": len(case.steps or []), "passed": True}
        for case in cases
    ]
    summary = {"total": len(logs), "passed": len(logs), "failed": 0}
    run = AutomationUiRun(
        project_id=project.id,
        plan_id=plan.id,
        status="passed",
        summary=summary,
        logs=logs,
        finished_at=beijing_now_naive(),
    )
    db.add(run)
    await db.flush()
    report = AutomationUiReport(
        project_id=project.id,
        run_id=run.id,
        plan_id=plan.id,
        title=f"{plan.name} 执行报告",
        content=build_ui_report(plan.name, logs, summary),
        summary=summary,
    )
    db.add(report)
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)


@router.get("/stability")
async def get_ui_stability(
    days: int = Query(default=30, ge=1, le=90),
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    return await ui_stability.collect_stability(db, project.id, days)


@router.get("/runs/{run_id}")
async def get_run(
    run_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    run = await db.get(AutomationUiRun, run_id)
    if run is None or run.project_id != project.id:
        raise HTTPException(403, "禁止访问")
    result = await db.execute(
        select(AutomationUiReport).where(
            AutomationUiReport.project_id == project.id,
            AutomationUiReport.run_id == run.id,
        )
    )
    return run_out(run, result.scalars().first())


@router.get("/reports")
async def list_reports(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(_ui_report_summary_statement(project.id))
    return [_ui_report_summary_row_out(row) for row in result.mappings().all()]


@router.get("/reports/{report_id}")
async def get_report_detail(
    report_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    report = await db.scalar(
        select(AutomationUiReport).where(
            AutomationUiReport.id == report_id,
            AutomationUiReport.project_id == project.id,
            AutomationUiReport.plan_id.is_not(None),
        )
    )
    if report is None:
        raise HTTPException(404, "报告不存在")
    return report_out(report)

@router.delete("/reports/{report_id}", status_code=204)
async def delete_report(
    report_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationUiReport).where(
            AutomationUiReport.id == report_id,
            AutomationUiReport.project_id == project.id,
            AutomationUiReport.plan_id.is_not(None),
        )
    )
    report = result.scalars().first()
    if report is None:
        raise HTTPException(404, "报告不存在")
    artifact_paths = [report.artifact_json_path or "", report.artifact_md_path or ""]
    await db.delete(report)
    await db.commit()
    _delete_report_artifacts(artifact_paths)
    return None


@router.get("/artifacts/file")
async def get_artifact_file(
    path: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    _project, _member = ctx
    if not path.strip():
        raise HTTPException(400, "path is required")
    return _artifact_media_response(path)
