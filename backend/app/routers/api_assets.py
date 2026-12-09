from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Literal
from urllib.parse import parse_qsl, urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.services.time_utils import beijing_now_naive

from app.db.models import (
    ApiAsset,
    ApiAssetChangeTask,
    ApiAssetVersion,
    ApiScenario,
    ApiScenarioStep,
    AutomationApiEnvironment,
    AutomationApiInterface,
    AutomationApiScenario,
    AutomationApiTestPlan,
    Project,
    ProjectMember,
)
from app.db.session import get_session
from app.deps import require_project_member
from app.modules.automation.services.api_maintenance import (
    generate_repair_suggestions,
    impacted_automation_interfaces,
)
from app.modules.automation.services import artifact_paths
from app.modules.automation.services.api_request_schema import normalize_api_request
from app.modules.automation.services.api_variableization import (
    apply_asset_variableization,
    preview_asset_variableization,
)

router = APIRouter(prefix="/api/projects/{pid}/api-assets", tags=["api-assets"])


def _member_dep(_: tuple[Project, ProjectMember] = Depends(require_project_member())):
    return _


def _normalize_method(value: str) -> str:
    method = value.strip().upper()
    if not method:
        raise HTTPException(400, "请求方法不能为空")
    return method


def _normalize_path(value: str) -> str:
    text = value.strip()
    if not text:
        raise HTTPException(400, "接口路径不能为空")
    return text


def _normalize_asset_request(method: str, path: str, url: str, request_schema: dict[str, Any]):
    try:
        return normalize_api_request(method, path, url, request_schema)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


def _response_status(response: dict[str, Any]) -> int | None:
    status = response.get("status")
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _header_dict(headers: Any) -> dict[str, str]:
    if isinstance(headers, dict):
        return {str(key): str(value) for key, value in headers.items()}
    if not isinstance(headers, list):
        return {}
    result: dict[str, str] = {}
    for item in headers:
        if isinstance(item, dict) and item.get("name"):
            result[str(item["name"])] = str(item.get("value", ""))
    return result


def _json_text(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _body_from_har(post_data: dict[str, Any] | None) -> dict[str, Any]:
    if not post_data:
        return {"type": "none"}
    mime_type = str(post_data.get("mimeType") or "").lower()
    params = post_data.get("params")
    if isinstance(params, list) and params:
        body_type = (
            "x-www-form-urlencoded"
            if "application/x-www-form-urlencoded" in mime_type
            else "form-data"
        )
        fields = []
        for item in params:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            field = {
                "name": str(item.get("name") or ""),
                "value": str(item.get("value") or ""),
                "enabled": True,
            }
            if body_type == "form-data":
                field["value_type"] = "file" if item.get("fileName") else "text"
            fields.append(field)
        return {"type": body_type, "fields": fields}
    text = post_data.get("text")
    if text in (None, ""):
        return {"type": "none"}
    if "application/json" in mime_type or "+json" in mime_type:
        return {"type": "json", "content": _json_text(text)}
    if "application/octet-stream" in mime_type:
        return {
            "type": "binary",
            "file": "",
            "content_type": mime_type or "application/octet-stream",
            "migration_review_required": True,
        }
    return {
        "type": "raw",
        "content_type": mime_type or "text/plain",
        "content": str(text),
    }

def _response_body_from_har(content: dict[str, Any] | None) -> Any:
    if not content:
        return None
    text = content.get("text")
    if not text:
        return None
    return _json_text(text)


def _extract_har_entries(payload: dict[str, Any]) -> list[dict[str, Any]]:
    entries = payload.get("log", {}).get("entries")
    if not isinstance(entries, list):
        raise HTTPException(400, "HAR 文件格式无效，未找到 log.entries")
    extracted: list[dict[str, Any]] = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            continue
        request = entry.get("request") or {}
        response = entry.get("response") or {}
        url = str(request.get("url") or "")
        parsed = urlsplit(url)
        path = parsed.path or "/"
        query_pairs = [
            {"name": key, "value": value}
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        ]
        har_query = request.get("queryString")
        if isinstance(har_query, list) and har_query:
            query_pairs.extend(
                {"name": str(item.get("name", "")), "value": str(item.get("value", ""))}
                for item in har_query
                if isinstance(item, dict) and item.get("name")
            )
        method = _normalize_method(str(request.get("method") or "GET"))
        normalized = _normalize_asset_request(
            method,
            path,
            url,
            {
                "headers": _header_dict(request.get("headers")),
                "query": query_pairs,
                "body": _body_from_har(request.get("postData")),
            },
        )
        extracted.append(
            {
                "name": f"{normalized.method} {normalized.path}",
                "method": normalized.method,
                "path": normalized.path,
                "url": normalized.url,
                "request_schema": normalized.request_schema,
                "response_schema": {
                    "status": _response_status(response),
                    "headers": _header_dict(response.get("headers")),
                    "body": _response_body_from_har(response.get("content")),
                },
                "position": index,
            }
        )
    return extracted

def _har_import_markdown(scenario_name: str, entries: list[dict[str, Any]]) -> str:
    lines = [f"# {scenario_name}", "", "## 接口列表"]
    for item in entries:
        request_schema = item.get("request_schema") or {}
        response_schema = item.get("response_schema") or {}
        lines.extend([
            "",
            f"### {item.get('position')}. {item.get('name')}",
            f"- 请求方法：`{item.get('method')}`",
            f"- 请求地址：`{item.get('url') or item.get('path')}`",
            f"- 响应状态：`{response_schema.get('status') or 200}`",
            "",
            "#### 请求参数",
            "```json",
            json.dumps({
                "headers": request_schema.get("headers") or {},
                "query": request_schema.get("query") or [],
                "body": request_schema.get("body") or {},
            }, ensure_ascii=False, indent=2),
            "```",
            "",
            "#### 响应结构",
            "```json",
            json.dumps(response_schema, ensure_ascii=False, indent=2),
            "```",
        ])
    return "\n".join(lines) + "\n"


class ApiAssetIn(BaseModel):
    module: str = Field(default="", max_length=120)
    name: str = Field(min_length=1, max_length=200)
    method: str = Field(min_length=1, max_length=12)
    path: str = Field(min_length=1, max_length=512)
    url: str = Field(default="", max_length=2048)
    description: str = ""
    status: str = Field(default="active", max_length=16)
    request_schema: dict[str, Any] = Field(default_factory=dict)
    response_schema: dict[str, Any] = Field(default_factory=dict)
    change_summary: str = ""

    @field_validator("method")
    @classmethod
    def validate_method(cls, value: str) -> str:
        return _normalize_method(value)

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        return _normalize_path(value)


class ApiAssetPatch(BaseModel):
    module: str | None = Field(default=None, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    method: str | None = Field(default=None, min_length=1, max_length=12)
    path: str | None = Field(default=None, min_length=1, max_length=512)
    url: str | None = Field(default=None, max_length=2048)
    description: str | None = None
    status: str | None = Field(default=None, max_length=16)
    request_schema: dict[str, Any] | None = None
    response_schema: dict[str, Any] | None = None
    change_summary: str = ""

    @field_validator("method")
    @classmethod
    def validate_method(cls, value: str | None) -> str | None:
        return _normalize_method(value) if value is not None else value

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str | None) -> str | None:
        return _normalize_path(value) if value is not None else value


class ApiAssetVariableizeIn(BaseModel):
    environment_id: int
    apply: bool = False


class ApiAssetBatchIn(BaseModel):
    ids: list[int] = Field(default_factory=list, min_length=1)
    action: Literal["enable", "disable", "delete", "variableize", "add_to_plan"]
    environment_id: int | None = None
    target_plan_id: int | None = None


class ApiAssetBatchFailure(BaseModel):
    id: int
    code: str
    message: str


class ApiAssetBatchOut(BaseModel):
    succeeded_ids: list[int] = Field(default_factory=list)
    failed: list[ApiAssetBatchFailure] = Field(default_factory=list)


class ApiAssetOut(BaseModel):
    id: int
    project_id: int
    module: str
    name: str
    method: str
    path: str
    url: str
    description: str
    status: str
    latest_version: int
    request_schema: dict[str, Any]
    response_schema: dict[str, Any]
    scenario_count: int = 0
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, asset: ApiAsset, scenario_count: int = 0) -> "ApiAssetOut":
        return cls(
            id=asset.id,
            project_id=asset.project_id,
            module=asset.module,
            name=asset.name,
            method=asset.method,
            path=asset.path,
            url=asset.url,
            description=asset.description,
            status=asset.status,
            latest_version=asset.latest_version,
            request_schema=asset.request_schema or {},
            response_schema=asset.response_schema or {},
            scenario_count=scenario_count,
            created_at=asset.created_at,
            updated_at=asset.updated_at,
        )


class ApiAssetVersionOut(BaseModel):
    id: int
    asset_id: int
    version: int
    change_type: str
    change_summary: str
    request_schema: dict[str, Any]
    response_schema: dict[str, Any]
    created_at: datetime

    @classmethod
    def from_model(cls, version: ApiAssetVersion) -> "ApiAssetVersionOut":
        return cls(
            id=version.id,
            asset_id=version.asset_id,
            version=version.version,
            change_type=version.change_type,
            change_summary=version.change_summary,
            request_schema=version.request_schema or {},
            response_schema=version.response_schema or {},
            created_at=version.created_at,
        )


class ScenarioStepIn(BaseModel):
    asset_id: int
    overrides: dict[str, Any] = Field(default_factory=dict)


class ScenarioIn(BaseModel):
    module: str = Field(default="", max_length=120)
    name: str = Field(min_length=1, max_length=200)
    status: str = Field(default="draft", max_length=16)
    steps: list[ScenarioStepIn] = Field(default_factory=list)


class ScenarioStepOut(BaseModel):
    id: int
    asset_id: int
    position: int
    name_snapshot: str
    method_snapshot: str
    path_snapshot: str
    overrides: dict[str, Any]
    asset: ApiAssetOut


class ScenarioOut(BaseModel):
    id: int
    project_id: int
    module: str
    name: str
    status: str
    step_count: int
    steps: list[ScenarioStepOut] = Field(default_factory=list)
    asset_ids: list[int] = Field(default_factory=list)
    source: str = "asset"
    created_at: datetime
    updated_at: datetime


class ChangeTaskOut(BaseModel):
    id: int
    project_id: int
    asset_id: int
    title: str
    detail: str
    analysis: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime
    resolved_at: datetime | None


class ChangeTaskPageOut(BaseModel):
    items: list[ChangeTaskOut] = Field(default_factory=list)
    total: int
    page: int
    page_size: int
    pages: int


class ChangeTaskPatch(BaseModel):
    status: str = Field(max_length=16)


class ChangeTaskBatchIn(BaseModel):
    task_ids: list[int] = Field(default_factory=list)
    action: str = Field(max_length=16)


class ChangeTaskBatchOut(BaseModel):
    updated: int
    tasks: list[ChangeTaskOut] = Field(default_factory=list)


class ApplyRepairIn(BaseModel):
    suggestion_ids: list[str] = Field(default_factory=list)


class HarImportOut(BaseModel):
    imported: int
    created: int
    updated: int
    scenario_id: int | None = None


class StatsOut(BaseModel):
    total_assets: int
    active_assets: int
    scenario_refs: int
    open_tasks: int


async def _get_asset(db: AsyncSession, pid: int, asset_id: int) -> ApiAsset:
    asset = await db.scalar(
        select(ApiAsset).where(ApiAsset.id == asset_id, ApiAsset.project_id == pid)
    )
    if asset is None:
        raise HTTPException(404, "接口不存在")
    return asset


def _batch_missing(ids: list[int], found_ids: set[int]) -> list[ApiAssetBatchFailure]:
    return [
        ApiAssetBatchFailure(id=item_id, code="not_found", message="Resource no longer exists.")
        for item_id in ids
        if item_id not in found_ids
    ]


async def _batch_environment(
    db: AsyncSession, pid: int, environment_id: int | None
) -> AutomationApiEnvironment:
    if environment_id is None:
        raise HTTPException(422, "environment_id is required")
    environment = await db.scalar(
        select(AutomationApiEnvironment).where(
            AutomationApiEnvironment.id == environment_id,
            AutomationApiEnvironment.project_id == pid,
        )
    )
    if environment is None:
        raise HTTPException(422, "environment_id is required")
    return environment


async def _batch_target_plan(
    db: AsyncSession, pid: int, target_plan_id: int | None
) -> AutomationApiTestPlan:
    if target_plan_id is None:
        raise HTTPException(422, "target_plan_id is required")
    plan = await db.scalar(
        select(AutomationApiTestPlan).where(
            AutomationApiTestPlan.id == target_plan_id,
            AutomationApiTestPlan.project_id == pid,
        )
    )
    if plan is None:
        raise HTTPException(422, "target_plan_id is invalid")
    return plan


async def _plan_has_asset(db: AsyncSession, plan: AutomationApiTestPlan, asset_id: int) -> bool:
    scenario_ids = [int(value) for value in (plan.scenario_ids or [])]
    if not scenario_ids:
        return False
    count = await db.scalar(
        select(func.count()).select_from(AutomationApiInterface).where(
            AutomationApiInterface.scenario_id.in_(scenario_ids),
            AutomationApiInterface.asset_id == asset_id,
        )
    )
    return bool(count)


async def _add_asset_to_plan(
    db: AsyncSession, pid: int, plan: AutomationApiTestPlan, asset: ApiAsset
) -> None:
    scenario_ids = [int(value) for value in (plan.scenario_ids or [])]
    if await _plan_has_asset(db, plan, asset.id):
        return
    scenario = AutomationApiScenario(
        project_id=pid,
        name=asset.name,
        module=asset.module or "",
        description=f"Generated from API asset #{asset.id}",
        status="pending_debug",
    )
    db.add(scenario)
    await db.flush()
    request_schema = asset.request_schema or {}
    interface = AutomationApiInterface(
        scenario_id=scenario.id,
        asset_id=asset.id,
        asset_version=asset.latest_version,
        name=asset.name,
        method=asset.method,
        path=asset.path,
        url=asset.url or "",
        headers=request_schema.get("headers") or {},
        request_params=request_schema.get("query") or {},
        body=request_schema.get("body"),
        assertions=[],
        position=0,
    )
    db.add(interface)
    scenario_ids.append(scenario.id)
    plan.scenario_ids = scenario_ids


def _make_version(asset: ApiAsset, change_type: str, summary: str) -> ApiAssetVersion:
    return ApiAssetVersion(
        asset_id=asset.id,
        version=asset.latest_version,
        change_type=change_type,
        change_summary=summary,
        request_schema=asset.request_schema or {},
        response_schema=asset.response_schema or {},
    )


async def _automation_ref_count(db: AsyncSession, pid: int, asset_id: int | None = None) -> int:
    stmt = (
        select(func.count()).select_from(AutomationApiInterface)
        .join(AutomationApiScenario, AutomationApiScenario.id == AutomationApiInterface.scenario_id)
        .where(AutomationApiScenario.project_id == pid, AutomationApiInterface.asset_id.is_not(None))
    )
    if asset_id is not None:
        stmt = stmt.where(AutomationApiInterface.asset_id == asset_id)
    return int(await db.scalar(stmt) or 0)


async def _asset_ref_count(db: AsyncSession, pid: int, asset_id: int) -> int:
    scenario_refs = await db.scalar(
        select(func.count())
        .select_from(ApiScenarioStep)
        .join(ApiScenario, ApiScenario.id == ApiScenarioStep.scenario_id)
        .where(ApiScenario.project_id == pid, ApiScenarioStep.asset_id == asset_id)
    )
    return int(scenario_refs or 0) + await _automation_ref_count(db, pid, asset_id)


async def _cleanup_orphan_asset_steps(db: AsyncSession, asset_id: int) -> None:
    await db.execute(
        delete(ApiScenarioStep).where(
            ApiScenarioStep.asset_id == asset_id,
            ~select(ApiScenario.id)
            .where(ApiScenario.id == ApiScenarioStep.scenario_id)
            .exists(),
        )
    )


def _flatten_schema(value: Any, prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    if isinstance(value, dict):
        for key, item in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            result.update(_flatten_schema(item, next_prefix))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, dict) and item.get("name"):
                next_prefix = f"{prefix}.{item['name']}" if prefix else str(item["name"])
            else:
                next_prefix = f"{prefix}[{index}]" if prefix else f"[{index}]"
            result.update(_flatten_schema(item, next_prefix))
    else:
        result[prefix or "$"] = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    return result


def _schema_diff(before: Any, after: Any) -> dict[str, list[str]]:
    before_map = _flatten_schema(before or {})
    after_map = _flatten_schema(after or {})
    before_keys = set(before_map)
    after_keys = set(after_map)
    return {
        "added": sorted(after_keys - before_keys),
        "removed": sorted(before_keys - after_keys),
        "modified": sorted(key for key in before_keys & after_keys if before_map[key] != after_map[key]),
    }


def _parse_task_analysis(detail: str) -> dict[str, Any]:
    try:
        data = json.loads(detail or "{}")
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def _task_out(row: ApiAssetChangeTask) -> ChangeTaskOut:
    return ChangeTaskOut(
        id=row.id,
        project_id=row.project_id,
        asset_id=row.asset_id,
        title=row.title,
        detail=row.detail,
        analysis=_parse_task_analysis(row.detail),
        status=row.status,
        created_at=row.created_at,
        resolved_at=row.resolved_at,
    )


def _set_task_analysis(task: ApiAssetChangeTask, analysis: dict[str, Any]) -> None:
    task.detail = json.dumps(analysis, ensure_ascii=False, default=str)


def _append_analysis_history(analysis: dict[str, Any], action: str, **details: Any) -> dict[str, Any]:
    history = analysis.get("history") if isinstance(analysis.get("history"), list) else []
    history.append({"action": action, "at": beijing_now_naive().isoformat(), **details})
    analysis["history"] = history
    return analysis


def _append_task_history(task: ApiAssetChangeTask, action: str, **details: Any) -> dict[str, Any]:
    analysis = _append_analysis_history(_parse_task_analysis(task.detail), action, **details)
    _set_task_analysis(task, analysis)
    return analysis


def _set_task_status(task: ApiAssetChangeTask, status: str, source: str = "single") -> None:
    previous = task.status
    task.status = status
    task.resolved_at = beijing_now_naive() if status in {"resolved", "ignored"} else None
    _append_task_history(task, "status_changed", from_status=previous, to_status=status, source=source)


def _path_values(rows: Any) -> list[str]:
    if not isinstance(rows, list):
        return []
    paths: list[str] = []
    for item in rows:
        if isinstance(item, dict):
            value = item.get("json_path") or item.get("path")
            if value:
                paths.append(str(value))
    return paths


async def _build_asset_impact_analysis(
    db: AsyncSession,
    pid: int,
    asset: ApiAsset,
    before: dict[str, Any] | None = None,
    change_type: str = "update",
) -> dict[str, Any]:
    before = before or {}
    request_diff = _schema_diff(before.get("request_schema"), asset.request_schema)
    response_diff = _schema_diff(before.get("response_schema"), asset.response_schema)
    identity_changes = {
        key: {"before": before.get(key), "after": getattr(asset, key)}
        for key in ("method", "path", "url", "status")
        if before.get(key) is not None and before.get(key) != getattr(asset, key)
    }

    asset_scenario_rows = (
        await db.execute(
            select(ApiScenario, ApiScenarioStep)
            .join(ApiScenarioStep, ApiScenarioStep.scenario_id == ApiScenario.id)
            .where(ApiScenario.project_id == pid, ApiScenarioStep.asset_id == asset.id)
            .order_by(ApiScenario.updated_at.desc(), ApiScenarioStep.position)
        )
    ).all()
    automation_rows = (
        await db.execute(
            select(AutomationApiScenario, AutomationApiInterface)
            .join(AutomationApiInterface, AutomationApiInterface.scenario_id == AutomationApiScenario.id)
            .where(AutomationApiScenario.project_id == pid, AutomationApiInterface.asset_id == asset.id)
            .order_by(AutomationApiScenario.updated_at.desc(), AutomationApiInterface.position)
        )
    ).all()
    automation_scenario_ids = {scenario.id for scenario, _interface in automation_rows}
    plans = (
        await db.scalars(
            select(AutomationApiTestPlan)
            .where(AutomationApiTestPlan.project_id == pid)
            .order_by(AutomationApiTestPlan.updated_at.desc(), AutomationApiTestPlan.id.desc())
        )
    ).all()
    impacted_plans = [
        {
            "id": plan.id,
            "name": plan.name,
            "status": plan.status,
            "scenario_ids": plan.scenario_ids or [],
        }
        for plan in plans
        if automation_scenario_ids.intersection(set(plan.scenario_ids or []))
    ]

    risky_rules: list[dict[str, Any]] = []
    response_changed = any(response_diff.values()) or bool(identity_changes)
    request_changed = any(request_diff.values()) or bool(identity_changes)
    for scenario, interface in automation_rows:
        assertion_paths = _path_values(interface.assertions or [])
        extractor_paths = _path_values(interface.parameter_extractors or [])
        ai_path = []
        if isinstance(interface.ai_assertion_params, dict):
            path = interface.ai_assertion_params.get("json_path") or interface.ai_assertion_params.get("path")
            if path:
                ai_path = [str(path)]
        if response_changed and (assertion_paths or extractor_paths or ai_path):
            risky_rules.append({
                "scenario_id": scenario.id,
                "scenario_name": scenario.name,
                "interface_id": interface.id,
                "interface_name": interface.name,
                "type": "response_rules",
                "message": "响应结构变化，断言/参数提取/AI断言参数可能失效",
                "assertion_paths": assertion_paths,
                "extractor_paths": extractor_paths,
                "ai_assertion_paths": ai_path,
            })
        if request_changed and (interface.headers or interface.request_params or interface.body not in (None, {}, [], "")):
            risky_rules.append({
                "scenario_id": scenario.id,
                "scenario_name": scenario.name,
                "interface_id": interface.id,
                "interface_name": interface.name,
                "type": "request_overrides",
                "message": "请求结构变化，场景赋值覆盖可能需要同步检查",
                "fields": [
                    field
                    for field, value in {
                        "headers": interface.headers,
                        "request_params": interface.request_params,
                        "body": interface.body,
                    }.items()
                    if value not in (None, {}, [], "")
                ],
            })

    return {
        "change_type": change_type,
        "asset": {
            "id": asset.id,
            "name": asset.name,
            "method": asset.method,
            "path": asset.path,
            "version": asset.latest_version,
        },
        "diff": {
            "identity": identity_changes,
            "request_schema": request_diff,
            "response_schema": response_diff,
        },
        "impacts": {
            "asset_scenarios": [
                {
                    "id": scenario.id,
                    "name": scenario.name,
                    "module": scenario.module,
                    "status": scenario.status,
                    "step_position": step.position,
                }
                for scenario, step in asset_scenario_rows
            ],
            "automation_scenarios": [
                {
                    "id": scenario.id,
                    "name": scenario.name,
                    "module": scenario.module,
                    "status": scenario.status,
                    "interface_id": interface.id,
                    "interface_name": interface.name,
                    "debug_status": interface.debug_status,
                }
                for scenario, interface in automation_rows
            ],
            "test_plans": impacted_plans,
            "risky_rules": risky_rules,
        },
    }


async def _add_change_task(
    db: AsyncSession,
    pid: int,
    asset: ApiAsset,
    analysis: dict[str, Any],
) -> ApiAssetChangeTask | None:
    impacts = analysis.get("impacts") or {}
    has_impact = any(impacts.get(key) for key in ("asset_scenarios", "automation_scenarios", "test_plans", "risky_rules"))
    if not has_impact:
        return None
    refs = len(impacts.get("asset_scenarios") or []) + len(impacts.get("automation_scenarios") or [])
    _append_analysis_history(analysis, "created", to_status="open")
    task = ApiAssetChangeTask(
        project_id=pid,
        asset_id=asset.id,
        title=f"{asset.name} 发生变更，影响 {refs} 个场景",
        detail=json.dumps(analysis, ensure_ascii=False, default=str),
        status="open",
    )
    db.add(task)
    return task


async def _scenario_out(scenario: ApiScenario) -> ScenarioOut:
    steps: list[ScenarioStepOut] = []
    for step in scenario.steps:
        steps.append(
            ScenarioStepOut(
                id=step.id,
                asset_id=step.asset_id,
                position=step.position,
                name_snapshot=step.name_snapshot,
                method_snapshot=step.method_snapshot,
                path_snapshot=step.path_snapshot,
                overrides=step.overrides or {},
                asset=ApiAssetOut.from_model(step.asset),
            )
        )
    return ScenarioOut(
        id=scenario.id,
        project_id=scenario.project_id,
        module=scenario.module,
        name=scenario.name,
        status=scenario.status,
        step_count=len(scenario.steps),
        steps=steps,
        asset_ids=[step.asset_id for step in scenario.steps],
        source="asset",
        created_at=scenario.created_at,
        updated_at=scenario.updated_at,
    )


@router.get("/stats", response_model=StatsOut)
async def stats(
    pid: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    total_assets = await db.scalar(select(func.count()).select_from(ApiAsset).where(ApiAsset.project_id == pid))
    active_assets = await db.scalar(
        select(func.count()).select_from(ApiAsset).where(ApiAsset.project_id == pid, ApiAsset.status == "active")
    )
    scenario_refs = await db.scalar(
        select(func.count()).select_from(ApiScenarioStep)
        .join(ApiScenario, ApiScenario.id == ApiScenarioStep.scenario_id)
        .where(ApiScenario.project_id == pid)
    )
    automation_refs = await _automation_ref_count(db, pid)
    open_tasks = await db.scalar(
        select(func.count()).select_from(ApiAssetChangeTask).where(
            ApiAssetChangeTask.project_id == pid,
            ApiAssetChangeTask.status.in_({"open", "processing", "pending"}),
        )
    )
    return StatsOut(
        total_assets=total_assets or 0,
        active_assets=active_assets or 0,
        scenario_refs=int(scenario_refs or 0) + automation_refs,
        open_tasks=open_tasks or 0,
    )


@router.get("/modules", response_model=list[str])
async def modules(
    pid: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    rows = await db.execute(
        select(ApiAsset.module)
        .where(ApiAsset.project_id == pid, ApiAsset.module != "")
        .distinct()
        .order_by(ApiAsset.module)
    )
    return [row[0] for row in rows]


@router.get("", response_model=list[ApiAssetOut])
async def list_assets(
    pid: int,
    q: str = Query(default=""),
    module: str = Query(default=""),
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    usage_subq = (
        select(ApiScenarioStep.asset_id, func.count(ApiScenarioStep.id).label("scenario_count"))
        .join(ApiScenario, ApiScenario.id == ApiScenarioStep.scenario_id)
        .where(ApiScenario.project_id == pid)
        .group_by(ApiScenarioStep.asset_id)
        .subquery()
    )
    automation_usage_subq = (
        select(AutomationApiInterface.asset_id, func.count(AutomationApiInterface.id).label("scenario_count"))
        .join(AutomationApiScenario, AutomationApiScenario.id == AutomationApiInterface.scenario_id)
        .where(AutomationApiScenario.project_id == pid, AutomationApiInterface.asset_id.is_not(None))
        .group_by(AutomationApiInterface.asset_id)
        .subquery()
    )
    stmt = (
        select(
            ApiAsset,
            func.coalesce(usage_subq.c.scenario_count, 0)
            + func.coalesce(automation_usage_subq.c.scenario_count, 0),
        )
        .outerjoin(usage_subq, usage_subq.c.asset_id == ApiAsset.id)
        .outerjoin(automation_usage_subq, automation_usage_subq.c.asset_id == ApiAsset.id)
        .where(ApiAsset.project_id == pid)
        .order_by(ApiAsset.updated_at.desc(), ApiAsset.id.desc())
    )
    if q:
        keyword = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                ApiAsset.name.ilike(keyword),
                ApiAsset.path.ilike(keyword),
                ApiAsset.module.ilike(keyword),
            )
        )
    if module:
        stmt = stmt.where(ApiAsset.module == module)
    rows = (await db.execute(stmt)).all()
    return [ApiAssetOut.from_model(asset, int(count or 0)) for asset, count in rows]


@router.post("", status_code=201, response_model=ApiAssetOut)
async def create_asset(
    pid: int,
    payload: ApiAssetIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    normalized = _normalize_asset_request(
        payload.method, payload.path, payload.url, payload.request_schema
    )
    duplicate = await db.scalar(
        select(ApiAsset).where(
            ApiAsset.project_id == pid,
            ApiAsset.method == normalized.method,
            ApiAsset.path == normalized.path,
        )
    )
    if duplicate is not None:
        raise HTTPException(409, "同项目下请求方法和路径已存在")
    asset = ApiAsset(
        project_id=pid,
        module=payload.module.strip(),
        name=payload.name.strip(),
        method=normalized.method,
        path=normalized.path,
        url=normalized.url,
        description=payload.description,
        status=payload.status,
        request_schema=normalized.request_schema,
        response_schema=payload.response_schema,
    )
    db.add(asset)
    await db.flush()
    db.add(_make_version(asset, "created", payload.change_summary or "创建接口资产"))
    await db.commit()
    await db.refresh(asset)
    return ApiAssetOut.from_model(asset)

@router.post("/assets/batch", response_model=ApiAssetBatchOut)
async def batch_assets(
    pid: int,
    payload: ApiAssetBatchIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    rows = (
        await db.execute(
            select(ApiAsset).where(
                ApiAsset.project_id == pid,
                ApiAsset.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = _batch_missing(payload.ids, set(row_map))
    succeeded_ids: list[int] = []

    if payload.action in {"enable", "disable"}:
        next_status = "active" if payload.action == "enable" else "inactive"
        for item_id in payload.ids:
            asset = row_map.get(item_id)
            if asset is None:
                continue
            asset.status = next_status
            succeeded_ids.append(item_id)
    elif payload.action == "variableize":
        environment = await _batch_environment(db, pid, payload.environment_id)
        for item_id in payload.ids:
            asset = row_map.get(item_id)
            if asset is None:
                continue
            before = {
                "method": asset.method,
                "path": asset.path,
                "url": asset.url,
                "status": asset.status,
                "request_schema": asset.request_schema or {},
                "response_schema": asset.response_schema or {},
            }
            _patch, replacements = apply_asset_variableization(asset, environment)
            if replacements:
                asset.latest_version += 1
                db.add(_make_version(asset, "variableized", "Batch applied environment variables"))
                analysis = await _build_asset_impact_analysis(
                    db, pid, asset, before, change_type="variableize"
                )
                await _add_change_task(db, pid, asset, analysis)
            succeeded_ids.append(item_id)
    elif payload.action == "add_to_plan":
        target_plan = await _batch_target_plan(db, pid, payload.target_plan_id)
        for item_id in payload.ids:
            asset = row_map.get(item_id)
            if asset is None:
                continue
            await _add_asset_to_plan(db, pid, target_plan, asset)
            succeeded_ids.append(item_id)
    elif payload.action == "delete":
        for item_id in payload.ids:
            asset = row_map.get(item_id)
            if asset is None:
                continue
            refs = await _asset_ref_count(db, pid, asset.id)
            if refs:
                analysis = await _build_asset_impact_analysis(db, pid, asset, change_type="delete_blocked")
                task = await _add_change_task(db, pid, asset, analysis)
                if task is not None:
                    task.title = f"{asset.name} delete blocked by {refs} references"
                failed.append(
                    ApiAssetBatchFailure(
                        id=item_id,
                        code="referenced",
                        message="Asset is referenced by scenarios.",
                    )
                )
                continue
            await _cleanup_orphan_asset_steps(db, asset.id)
            await db.delete(asset)
            succeeded_ids.append(item_id)
    else:
        raise HTTPException(422, "Unsupported asset batch action")

    await db.commit()
    return ApiAssetBatchOut(succeeded_ids=succeeded_ids, failed=failed)


@router.get("/assets/{asset_id}", response_model=ApiAssetOut)
async def get_asset(
    pid: int,
    asset_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    asset = await _get_asset(db, pid, asset_id)
    return ApiAssetOut.from_model(asset, await _asset_ref_count(db, pid, asset.id))


@router.post("/assets/{asset_id}/variableize")
async def variableize_asset(
    pid: int,
    asset_id: int,
    payload: ApiAssetVariableizeIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    asset = await _get_asset(db, pid, asset_id)
    environment = await db.scalar(
        select(AutomationApiEnvironment).where(
            AutomationApiEnvironment.id == payload.environment_id,
            AutomationApiEnvironment.project_id == pid,
        )
    )
    if environment is None:
        raise HTTPException(404, "环境不存在")

    if payload.apply:
        before = {
            "method": asset.method,
            "path": asset.path,
            "url": asset.url,
            "status": asset.status,
            "request_schema": asset.request_schema or {},
            "response_schema": asset.response_schema or {},
        }
        patch, replacements = apply_asset_variableization(asset, environment)
        if replacements:
            asset.latest_version += 1
            db.add(_make_version(asset, "variableized", "应用环境变量模板"))
            analysis = await _build_asset_impact_analysis(
                db, pid, asset, before, change_type="variableize"
            )
            await _add_change_task(db, pid, asset, analysis)
            await db.commit()
            await db.refresh(asset)
    else:
        patch, replacements = preview_asset_variableization(asset, environment)

    return {
        "applied": payload.apply,
        "replacement_count": len(replacements),
        "replacements": [item.as_dict() for item in replacements],
        "asset": patch,
    }

@router.patch("/assets/{asset_id}", response_model=ApiAssetOut)
async def update_asset(
    pid: int,
    asset_id: int,
    payload: ApiAssetPatch,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    asset = await _get_asset(db, pid, asset_id)
    fields = payload.model_dump(exclude_unset=True)
    normalized = _normalize_asset_request(
        fields.get("method", asset.method),
        fields.get("path", asset.path),
        fields.get("url", asset.url),
        fields.get("request_schema", asset.request_schema or {}),
    )
    if normalized.method != asset.method or normalized.path != asset.path:
        duplicate = await db.scalar(
            select(ApiAsset).where(
                ApiAsset.project_id == pid,
                ApiAsset.method == normalized.method,
                ApiAsset.path == normalized.path,
                ApiAsset.id != asset.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(409, "同项目下请求方法和路径已存在")
    before = {
        "method": asset.method,
        "path": asset.path,
        "url": asset.url,
        "status": asset.status,
        "request_schema": asset.request_schema or {},
        "response_schema": asset.response_schema or {},
    }
    impact_fields = {"method", "path", "url", "status", "request_schema", "response_schema"}
    normalized_fields = {
        "method": normalized.method,
        "path": normalized.path,
        "url": normalized.url,
        "request_schema": normalized.request_schema,
    }
    changed_impact = any(getattr(asset, key) != value for key, value in normalized_fields.items())
    for key, value in fields.items():
        if key in {"change_summary", "method", "path", "url", "request_schema"}:
            continue
        if key in {"module", "name"} and isinstance(value, str):
            value = value.strip()
        if key in impact_fields and getattr(asset, key) != value:
            changed_impact = True
        setattr(asset, key, value)
    for key, value in normalized_fields.items():
        setattr(asset, key, value)
    asset.latest_version += 1
    db.add(_make_version(asset, "updated", payload.change_summary or "更新接口资产"))
    if changed_impact:
        analysis = await _build_asset_impact_analysis(db, pid, asset, before, change_type="update")
        await _add_change_task(db, pid, asset, analysis)
    await db.commit()
    await db.refresh(asset)
    return ApiAssetOut.from_model(asset, await _asset_ref_count(db, pid, asset.id))

@router.delete("/assets/{asset_id}", status_code=204)
async def delete_asset(
    pid: int,
    asset_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    asset = await _get_asset(db, pid, asset_id)
    refs = await _asset_ref_count(db, pid, asset.id)
    if refs:
        analysis = await _build_asset_impact_analysis(db, pid, asset, change_type="delete_blocked")
        task = await _add_change_task(db, pid, asset, analysis)
        if task is not None:
            task.title = f"{asset.name} delete blocked by {refs} references"
        await db.commit()
        raise HTTPException(409, "接口已被场景引用，请先移除引用后再删除")
    await _cleanup_orphan_asset_steps(db, asset.id)
    await db.delete(asset)
    await db.commit()


@router.get("/assets/{asset_id}/versions", response_model=list[ApiAssetVersionOut])
async def list_versions(
    pid: int,
    asset_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    asset = await _get_asset(db, pid, asset_id)
    rows = await db.scalars(
        select(ApiAssetVersion)
        .where(ApiAssetVersion.asset_id == asset.id)
        .order_by(ApiAssetVersion.version.desc())
    )
    return [ApiAssetVersionOut.from_model(row) for row in rows]


@router.post("/import-har", response_model=HarImportOut)
async def import_har(
    pid: int,
    scenario_name: str = Query(..., min_length=1),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    scenario_name = scenario_name.strip()
    if not scenario_name:
        raise HTTPException(400, "场景名称必填")
    if not file.filename.lower().endswith(".har"):
        raise HTTPException(400, "请上传 .har 文件")
    try:
        payload = json.loads((await file.read()).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(400, "HAR 文件内容不是有效 JSON") from exc
    entries = _extract_har_entries(payload)
    if not entries:
        raise HTTPException(400, "HAR 文件中没有可导入的接口")
    created = 0
    updated = 0
    imported_assets: list[ApiAsset] = []
    for item in entries:
        asset = await db.scalar(
            select(ApiAsset).where(
                ApiAsset.project_id == pid,
                ApiAsset.method == item["method"],
                ApiAsset.path == item["path"],
            )
        )
        if asset is None:
            asset = ApiAsset(
                project_id=pid,
                module=scenario_name,
                name=item["name"],
                method=item["method"],
                path=item["path"],
                url=item["url"],
                request_schema=item["request_schema"],
                response_schema=item["response_schema"],
            )
            db.add(asset)
            await db.flush()
            db.add(_make_version(asset, "har_import", "HAR 导入创建"))
            created += 1
        else:
            asset.module = scenario_name or asset.module
            asset.name = item["name"]
            asset.url = item["url"]
            asset.request_schema = item["request_schema"]
            asset.response_schema = item["response_schema"]
            asset.latest_version += 1
            db.add(_make_version(asset, "har_import", "HAR 导入更新"))
            updated += 1
        imported_assets.append(asset)
    scenario = AutomationApiScenario(
        project_id=pid,
        module=scenario_name,
        name=scenario_name,
        status="pending_debug",
        variables={},
    )
    db.add(scenario)
    await db.flush()

    storage = artifact_paths.api_artifacts_root() / f"project-{pid}" / f"scenario-{scenario.id}"
    storage.mkdir(parents=True, exist_ok=True)
    json_path = storage / "interfaces.json"
    md_path = storage / "interfaces.md"
    json_path.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(_har_import_markdown(scenario_name, entries), encoding="utf-8")
    scenario.parsed_json_path = str(json_path)
    scenario.parsed_md_path = str(md_path)

    for position, (asset, item) in enumerate(zip(imported_assets, entries), start=1):
        parsed_url = urlsplit(item["url"])
        path_with_query = parsed_url.path or asset.path
        if parsed_url.query:
            path_with_query = f"{path_with_query}?{parsed_url.query}"
        db.add(
            AutomationApiInterface(
                scenario_id=scenario.id,
                asset_id=asset.id,
                asset_version=asset.latest_version,
                name=asset.name,
                method=asset.method,
                path=asset.path,
                url=asset.url,
                scheme=parsed_url.scheme,
                host=parsed_url.netloc,
                path_with_query=path_with_query,
                headers=item["request_schema"].get("headers") or {},
                request_params=item["request_schema"].get("query") or [],
                body=item["request_schema"].get("body") or {},
                assertions=[{
                    "type": "status_code",
                    "op": "eq",
                    "value": item["response_schema"].get("status") or 200,
                }],
                wait_assertion={"enabled": False},
                parameter_extractors=[],
                ai_assertion_params={"enabled": False},
                position=position,
            )
        )
    await db.commit()
    return HarImportOut(imported=len(entries), created=created, updated=updated, scenario_id=scenario.id)


@router.get("/scenarios", response_model=list[ScenarioOut])
async def list_scenarios(
    pid: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    rows = await db.scalars(
        select(ApiScenario)
        .options(selectinload(ApiScenario.steps).selectinload(ApiScenarioStep.asset))
        .where(ApiScenario.project_id == pid)
        .order_by(ApiScenario.updated_at.desc(), ApiScenario.id.desc())
    )
    scenario_rows = [await _scenario_out(row) for row in rows]
    automation_rows = (
        await db.execute(
            select(AutomationApiScenario, AutomationApiInterface.asset_id)
            .join(AutomationApiInterface, AutomationApiInterface.scenario_id == AutomationApiScenario.id)
            .where(
                AutomationApiScenario.project_id == pid,
                AutomationApiInterface.asset_id.is_not(None),
            )
            .order_by(AutomationApiScenario.updated_at.desc(), AutomationApiScenario.id.desc())
        )
    ).all()
    automation_by_id: dict[int, dict[str, Any]] = {}
    for scenario, asset_id in automation_rows:
        data = automation_by_id.setdefault(
            scenario.id,
            {
                "scenario": scenario,
                "asset_ids": [],
                "step_count": 0,
            },
        )
        data["step_count"] += 1
        if asset_id not in data["asset_ids"]:
            data["asset_ids"].append(asset_id)
    for data in automation_by_id.values():
        scenario = data["scenario"]
        scenario_rows.append(
            ScenarioOut(
                id=scenario.id,
                project_id=scenario.project_id,
                module=scenario.module or "",
                name=scenario.name,
                status=scenario.status,
                step_count=data["step_count"],
                steps=[],
                asset_ids=data["asset_ids"],
                source="automation",
                created_at=scenario.created_at,
                updated_at=scenario.updated_at,
            )
        )
    return scenario_rows


@router.post("/scenarios", status_code=201, response_model=ScenarioOut)
async def create_scenario(
    pid: int,
    payload: ScenarioIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    scenario = ApiScenario(
        project_id=pid,
        module=payload.module.strip(),
        name=payload.name.strip(),
        status=payload.status,
    )
    db.add(scenario)
    await db.flush()
    for position, step_in in enumerate(payload.steps, start=1):
        asset = await _get_asset(db, pid, step_in.asset_id)
        db.add(
            ApiScenarioStep(
                scenario_id=scenario.id,
                asset_id=asset.id,
                position=position,
                name_snapshot=asset.name,
                method_snapshot=asset.method,
                path_snapshot=asset.path,
                overrides=step_in.overrides,
            )
        )
    await db.commit()
    scenario = await db.scalar(
        select(ApiScenario)
        .options(selectinload(ApiScenario.steps).selectinload(ApiScenarioStep.asset))
        .where(ApiScenario.id == scenario.id, ApiScenario.project_id == pid)
    )
    return await _scenario_out(scenario)


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
async def get_scenario(
    pid: int,
    scenario_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    scenario = await db.scalar(
        select(ApiScenario)
        .options(selectinload(ApiScenario.steps).selectinload(ApiScenarioStep.asset))
        .where(ApiScenario.id == scenario_id, ApiScenario.project_id == pid)
    )
    if scenario is None:
        raise HTTPException(404, "场景不存在")
    return await _scenario_out(scenario)


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioOut)
async def update_scenario(
    pid: int,
    scenario_id: int,
    payload: ScenarioIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    scenario = await db.scalar(
        select(ApiScenario).where(ApiScenario.id == scenario_id, ApiScenario.project_id == pid)
    )
    if scenario is None:
        raise HTTPException(404, "场景不存在")
    scenario.module = payload.module.strip()
    scenario.name = payload.name.strip()
    scenario.status = payload.status
    await db.execute(delete(ApiScenarioStep).where(ApiScenarioStep.scenario_id == scenario.id))
    for position, step_in in enumerate(payload.steps, start=1):
        asset = await _get_asset(db, pid, step_in.asset_id)
        db.add(
            ApiScenarioStep(
                scenario_id=scenario.id,
                asset_id=asset.id,
                position=position,
                name_snapshot=asset.name,
                method_snapshot=asset.method,
                path_snapshot=asset.path,
                overrides=step_in.overrides,
            )
        )
    await db.commit()
    scenario = await db.scalar(
        select(ApiScenario)
        .options(selectinload(ApiScenario.steps).selectinload(ApiScenarioStep.asset))
        .where(ApiScenario.id == scenario_id, ApiScenario.project_id == pid)
    )
    return await _scenario_out(scenario)


@router.delete("/scenarios/{scenario_id}", status_code=204)
async def delete_scenario(
    pid: int,
    scenario_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    scenario = await db.scalar(
        select(ApiScenario).where(ApiScenario.id == scenario_id, ApiScenario.project_id == pid)
    )
    if scenario is None:
        raise HTTPException(404, "场景不存在")
    await db.delete(scenario)
    await db.commit()


async def _reanalyze_task(db: AsyncSession, pid: int, task: ApiAssetChangeTask, source: str = "single") -> None:
    asset = await _get_asset(db, pid, task.asset_id)
    versions = (
        await db.scalars(
            select(ApiAssetVersion)
            .where(ApiAssetVersion.asset_id == asset.id)
            .order_by(ApiAssetVersion.version.desc())
        )
    ).all()
    before_version = versions[1] if len(versions) > 1 else None
    before = {
        "method": asset.method,
        "path": asset.path,
        "url": asset.url,
        "status": asset.status,
        "request_schema": before_version.request_schema if before_version else {},
        "response_schema": before_version.response_schema if before_version else {},
    }
    previous = _parse_task_analysis(task.detail)
    analysis = await _build_asset_impact_analysis(db, pid, asset, before, change_type="reanalyze")
    analysis["history"] = list(previous.get("history") or [])
    _append_analysis_history(analysis, "reanalyzed", source=source)
    _set_task_analysis(task, analysis)
    task.status = "open"
    task.resolved_at = None


@router.get("/change-tasks", response_model=list[ChangeTaskOut] | ChangeTaskPageOut)
async def list_change_tasks(
    pid: int,
    q: str = Query(default="", max_length=200),
    status: str = Query(default="all", max_length=16),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    paged: bool = Query(default=False),
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    filters = [ApiAssetChangeTask.project_id == pid]
    if status and status != "all":
        filters.append(ApiAssetChangeTask.status == status)
    query = q.strip()
    if query:
        pattern = f"%{query}%"
        filters.append(or_(ApiAssetChangeTask.title.ilike(pattern), ApiAsset.name.ilike(pattern), ApiAsset.path.ilike(pattern)))
    base = select(ApiAssetChangeTask).join(ApiAsset, ApiAsset.id == ApiAssetChangeTask.asset_id).where(*filters)
    total = int(await db.scalar(select(func.count()).select_from(ApiAssetChangeTask).join(ApiAsset, ApiAsset.id == ApiAssetChangeTask.asset_id).where(*filters)) or 0)
    stmt = base.order_by(ApiAssetChangeTask.created_at.desc(), ApiAssetChangeTask.id.desc())
    if paged:
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.scalars(stmt)).all()
    items = [_task_out(row) for row in rows]
    if not paged:
        return items
    return ChangeTaskPageOut(items=items, total=total, page=page, page_size=page_size, pages=max(1, (total + page_size - 1) // page_size))


@router.post("/change-tasks/batch", response_model=ChangeTaskBatchOut)
async def batch_change_tasks(
    pid: int,
    payload: ChangeTaskBatchIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    action = payload.action.strip()
    if action not in {"resolved", "ignored", "reanalyze"}:
        raise HTTPException(422, "批量操作仅支持 resolved/ignored/reanalyze")
    task_ids = list(dict.fromkeys(payload.task_ids))
    if not task_ids:
        return ChangeTaskBatchOut(updated=0, tasks=[])
    tasks = (
        await db.scalars(
            select(ApiAssetChangeTask).where(
                ApiAssetChangeTask.project_id == pid,
                ApiAssetChangeTask.id.in_(task_ids),
            )
        )
    ).all()
    for task in tasks:
        if action == "reanalyze":
            await _reanalyze_task(db, pid, task, source="batch")
        else:
            _set_task_status(task, action, source="batch")
    await db.commit()
    for task in tasks:
        await db.refresh(task)
    return ChangeTaskBatchOut(updated=len(tasks), tasks=[_task_out(task) for task in tasks])


@router.patch("/change-tasks/{task_id}", response_model=ChangeTaskOut)
async def update_change_task(
    pid: int,
    task_id: int,
    payload: ChangeTaskPatch,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    task = await db.scalar(select(ApiAssetChangeTask).where(ApiAssetChangeTask.id == task_id, ApiAssetChangeTask.project_id == pid))
    if task is None:
        raise HTTPException(404, "维护任务不存在")
    status = payload.status.strip()
    if status not in {"open", "processing", "pending", "resolved", "ignored"}:
        raise HTTPException(422, "任务状态仅支持 open/processing/pending/resolved/ignored")
    _set_task_status(task, status)
    await db.commit()
    await db.refresh(task)
    return _task_out(task)


@router.post("/change-tasks/{task_id}/reanalyze", response_model=ChangeTaskOut)
async def reanalyze_change_task(
    pid: int,
    task_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    task = await db.scalar(select(ApiAssetChangeTask).where(ApiAssetChangeTask.id == task_id, ApiAssetChangeTask.project_id == pid))
    if task is None:
        raise HTTPException(404, "维护任务不存在")
    await _reanalyze_task(db, pid, task)
    await db.commit()
    await db.refresh(task)
    return _task_out(task)


@router.post("/change-tasks/{task_id}/ai-repair", response_model=ChangeTaskOut)
async def generate_change_task_ai_repair(
    pid: int,
    task_id: int,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    task = await db.scalar(
        select(ApiAssetChangeTask).where(
            ApiAssetChangeTask.id == task_id,
            ApiAssetChangeTask.project_id == pid,
        )
    )
    if task is None:
        raise HTTPException(404, "维护任务不存在")
    asset = await _get_asset(db, pid, task.asset_id)
    analysis = _parse_task_analysis(task.detail)
    interfaces = await impacted_automation_interfaces(db, pid, asset.id)
    repair = await generate_repair_suggestions(db, pid, asset, analysis, interfaces)
    analysis["repair_suggestions"] = repair.get("suggestions") or []
    analysis["repair_source"] = repair.get("source") or "deterministic"
    if repair.get("model"):
        analysis["repair_model"] = repair["model"]
    _append_analysis_history(analysis, "ai_repair_generated", source=analysis["repair_source"], suggestion_count=len(analysis["repair_suggestions"]))
    _set_task_analysis(task, analysis)
    task.status = "open"
    task.resolved_at = None
    await db.commit()
    await db.refresh(task)
    return _task_out(task)


@router.post("/change-tasks/{task_id}/ai-repair/apply", response_model=ChangeTaskOut)
async def apply_change_task_ai_repair(
    pid: int,
    task_id: int,
    payload: ApplyRepairIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    task = await db.scalar(
        select(ApiAssetChangeTask).where(
            ApiAssetChangeTask.id == task_id,
            ApiAssetChangeTask.project_id == pid,
        )
    )
    if task is None:
        raise HTTPException(404, "维护任务不存在")
    analysis = _parse_task_analysis(task.detail)
    suggestions = analysis.get("repair_suggestions") if isinstance(analysis.get("repair_suggestions"), list) else []
    selected_ids = set(payload.suggestion_ids or [])
    applied: list[dict[str, Any]] = []
    for suggestion in suggestions:
        if not isinstance(suggestion, dict):
            continue
        suggestion_id = str(suggestion.get("id") or "")
        if selected_ids and suggestion_id not in selected_ids:
            continue
        interface_id = suggestion.get("interface_id")
        patch = suggestion.get("patch") if isinstance(suggestion.get("patch"), dict) else {}
        interface = await db.get(AutomationApiInterface, interface_id)
        if interface is None:
            continue
        scenario = await db.get(AutomationApiScenario, interface.scenario_id)
        if scenario is None or scenario.project_id != pid or interface.asset_id != task.asset_id:
            continue
        for field in (
            "headers",
            "request_params",
            "body",
            "assertions",
            "parameter_extractors",
            "ai_assertion_params",
        ):
            if field in patch:
                setattr(interface, field, patch[field])
        applied.append({"suggestion_id": suggestion_id, "interface_id": interface.id})
    analysis["repair_applied"] = applied
    _append_analysis_history(analysis, "ai_repair_applied", applied_count=len(applied))
    _set_task_analysis(task, analysis)
    task.status = "pending"
    task.resolved_at = None
    await db.commit()
    await db.refresh(task)
    return _task_out(task)
