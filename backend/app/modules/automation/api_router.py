from __future__ import annotations

import shutil
import time

import httpx
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from app.db import session as db_session
from app.db.models import (
    ApiAsset,
    ApiAssetVersion,
    AutomationApiEnvironment,
    AutomationApiInterface,
    AutomationApiReport,
    AutomationApiRun,
    AutomationApiScenario,
    AutomationApiTestPlan,
    Project,
    ProjectMember,
)
from app.db.session import get_session
from app.services.time_utils import beijing_now_naive
from app.deps import require_project_member
from app.modules.automation.services.api_reports import (
    build_report_input,
    generate_api_test_plan_report_tracked,
    scenario_report_payload,
)
from app.modules.automation.services.api_execution import (
    build_api_report,
    execute_interface,
    execute_interface_with_retry,
    generate_ai_error_analysis,
    preflight_interfaces,
    redact_sensitive,
    template_variables_for,
)
from app.modules.automation.services.api_request_schema import normalize_api_request
from app.modules.automation.services.api_variableization import (
    apply_variableization,
    preview_variableization,
    variableization_response,
)
from app.modules.automation.services import artifact_paths
from app.modules.automation.services.har_parser import (
    interface_from_skill_item,
    module_skill_path,
    parse_har_file_tracked,
)
from app.services.skill_usage_service import SkillInvocationContext

router = APIRouter(prefix="/api/projects/{pid}/automation/api", tags=["automation-api"])
MAX_ACTIVE_API_RUNS_PER_PROJECT = 5


class ScenarioIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    module: str = ""
    description: str = ""


class EnvironmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    base_url: str = ""
    description: str = ""
    variables: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class EnvironmentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    base_url: str | None = None
    description: str | None = None
    variables: dict[str, Any] | None = None
    is_default: bool | None = None


class TestPlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    scenario_ids: list[int] = Field(default_factory=list)


class TestPlanPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    scenario_ids: list[int] | None = None


class InterfaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    method: str = "GET"
    path: str = Field(min_length=1, max_length=512)
    url: str = Field(default="", max_length=2048)
    scheme: str = Field(default="", max_length=16)
    host: str = Field(default="", max_length=512)
    path_with_query: str = Field(default="", max_length=1024)
    headers: dict[str, Any] = Field(default_factory=dict)
    request_params: dict[str, Any] = Field(default_factory=dict)
    body: dict | list | str | None = None
    assertions: list[dict] = Field(default_factory=list)
    wait_assertion: dict[str, Any] = Field(default_factory=dict)
    parameter_extractors: list[dict] = Field(default_factory=list)
    ai_assertion_params: dict[str, Any] = Field(default_factory=dict)


class InterfacePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    method: str | None = None
    path: str | None = Field(default=None, min_length=1, max_length=512)
    url: str | None = Field(default=None, max_length=2048)
    scheme: str | None = Field(default=None, max_length=16)
    host: str | None = Field(default=None, max_length=512)
    path_with_query: str | None = Field(default=None, max_length=1024)
    headers: dict[str, Any] | None = None
    request_params: dict[str, Any] | None = None
    body: dict | list | str | None = None
    assertions: list[dict] | None = None
    wait_assertion: dict[str, Any] | None = None
    parameter_extractors: list[dict] | None = None
    ai_assertion_params: dict[str, Any] | None = None


class DebugIn(BaseModel):
    environment_id: int | None = None
    async_execute: bool = False
    retry_count: int = Field(default=0, ge=0, le=3)
    rerun_run_id: int | None = None
    failed_only: bool = False


class VariableizeIn(BaseModel):
    environment_id: int
    apply: bool = False


class AutomationBatchIn(BaseModel):
    ids: list[int] = Field(default_factory=list, min_length=1)
    action: Literal["enable", "disable", "delete", "variableize", "add_to_plan"]
    target_plan_id: int | None = None
    environment_id: int | None = None


class AutomationBatchFailure(BaseModel):
    id: int
    code: str
    message: str


class AutomationBatchOut(BaseModel):
    succeeded_ids: list[int] = Field(default_factory=list)
    failed: list[AutomationBatchFailure] = Field(default_factory=list)


def scenario_out(scenario: AutomationApiScenario, interface_count: int = 0) -> dict:
    return {
        "id": scenario.id,
        "project_id": scenario.project_id,
        "name": scenario.name,
        "module": scenario.module or "",
        "description": scenario.description or "",
        "status": scenario.status,
        "variables": scenario.variables or {},
        "har_file_path": scenario.har_file_path or "",
        "parsed_json_path": scenario.parsed_json_path or "",
        "parsed_md_path": scenario.parsed_md_path or "",
        "parse_error": scenario.parse_error or "",
        "interface_count": interface_count,
        "created_at": scenario.created_at,
        "updated_at": scenario.updated_at,
    }


def interface_out(
    interface: AutomationApiInterface,
    asset: ApiAsset | None = None,
    *,
    include_debug: bool = True,
) -> dict:
    data = {
        "id": interface.id,
        "scenario_id": interface.scenario_id,
        "asset_id": interface.asset_id,
        "asset_version": interface.asset_version,
        "asset_name": asset.name if asset else "",
        "asset_method": asset.method if asset else "",
        "asset_path": asset.path if asset else "",
        "asset_status": asset.status if asset else "",
        "asset_latest_version": asset.latest_version if asset else None,
        "asset_outdated": bool(asset and interface.asset_version and interface.asset_version < asset.latest_version),
        "name": interface.name,
        "method": interface.method,
        "path": interface.path,
        "url": interface.url or "",
        "scheme": interface.scheme or "",
        "host": interface.host or "",
        "path_with_query": interface.path_with_query or "",
        "headers": interface.headers or {},
        "request_params": interface.request_params or {},
        "body": interface.body,
        "assertions": interface.assertions or [],
        "wait_assertion": interface.wait_assertion or {},
        "parameter_extractors": interface.parameter_extractors or [],
        "ai_assertion_params": interface.ai_assertion_params or {},
        "debug_status": interface.debug_status,
        "debug_result": {},
        "ai_error_analysis": "",
        "position": interface.position,
        "created_at": interface.created_at,
    }
    if include_debug:
        data["debug_result"] = interface.debug_result or {}
        data["ai_error_analysis"] = interface.ai_error_analysis or ""
    return data


def interface_summary_out(interface: AutomationApiInterface, asset: ApiAsset | None = None) -> dict:
    return {
        "id": interface.id,
        "scenario_id": interface.scenario_id,
        "asset_id": interface.asset_id,
        "asset_version": interface.asset_version,
        "asset_name": asset.name if asset else "",
        "asset_method": asset.method if asset else "",
        "asset_path": asset.path if asset else "",
        "asset_status": asset.status if asset else "",
        "asset_latest_version": asset.latest_version if asset else None,
        "asset_outdated": bool(
            asset and interface.asset_version and interface.asset_version < asset.latest_version
        ),
        "name": interface.name,
        "method": interface.method,
        "path": interface.path,
        "url": interface.url or "",
        "debug_status": interface.debug_status,
        "position": interface.position,
        "created_at": interface.created_at,
    }


def environment_out(environment: AutomationApiEnvironment) -> dict:
    return {
        "id": environment.id,
        "project_id": environment.project_id,
        "name": environment.name,
        "base_url": environment.base_url or "",
        "description": getattr(environment, "description", "") or "",
        "variables": environment.variables or {},
        "is_default": environment.is_default,
        "created_at": environment.created_at,
        "updated_at": environment.updated_at,
    }


def _environment_variables_with_base_url(variables: dict[str, Any] | None, base_url: str) -> dict[str, Any]:
    data = dict(variables or {})
    if base_url:
        existing = data.get("base_url")
        if isinstance(existing, dict):
            data["base_url"] = {**existing, "value": base_url}
        else:
            data["base_url"] = base_url
    elif "base_url" not in data:
        data["base_url"] = ""
    return data


def report_out(
    report: AutomationApiReport,
    run: AutomationApiRun | None = None,
    *,
    include_logs: bool = True,
) -> dict:
    data = {
        "id": report.id,
        "project_id": report.project_id,
        "run_id": report.run_id,
        "scenario_id": report.scenario_id,
        "plan_id": report.plan_id,
        "title": report.title,
        "content": report.content,
        "summary": report.summary or {},
        "logs": [],
        "created_at": report.created_at,
    }
    if include_logs and run is not None:
        data["logs"] = run.logs or []
    return data


def _api_report_summary_statement(project_id: int):
    report = AutomationApiReport
    return (
        select(
            report.id.label("id"),
            report.project_id.label("project_id"),
            report.run_id.label("run_id"),
            report.scenario_id.label("scenario_id"),
            report.plan_id.label("plan_id"),
            report.title.label("title"),
            report.summary.label("summary"),
            report.created_at.label("created_at"),
        )
        .where(report.project_id == project_id)
        .order_by(report.id.desc())
    )


def _api_report_summary_row_out(row) -> dict:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "run_id": row["run_id"],
        "scenario_id": row["scenario_id"],
        "plan_id": row["plan_id"],
        "title": row["title"],
        "summary": row["summary"] or {},
        "created_at": row["created_at"],
    }

def run_out(
    run: AutomationApiRun,
    report: AutomationApiReport | None = None,
    *,
    include_logs: bool = True,
) -> dict:
    data = {
        "id": run.id,
        "project_id": run.project_id,
        "scenario_id": run.scenario_id,
        "plan_id": run.plan_id,
        "environment_id": run.environment_id,
        "status": run.status,
        "summary": run.summary or {},
        "logs": [],
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "report": report_out(report, run, include_logs=include_logs) if report else None,
    }
    if include_logs:
        data["logs"] = run.logs or []
    return data

def run_summary_out(run: AutomationApiRun, report: AutomationApiReport | None = None) -> dict:
    data = {
        "id": run.id,
        "project_id": run.project_id,
        "scenario_id": run.scenario_id,
        "plan_id": run.plan_id,
        "environment_id": run.environment_id,
        "status": run.status,
        "summary": run.summary or {},
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "report": None,
    }
    if report is not None:
        data["report"] = {
            "id": report.id,
            "project_id": report.project_id,
            "run_id": report.run_id,
            "scenario_id": report.scenario_id,
            "plan_id": report.plan_id,
            "title": report.title,
            "summary": report.summary or {},
            "created_at": report.created_at,
        }
    return data


async def _scenario_count(db: AsyncSession, scenario_id: int) -> int:
    return int(await db.scalar(
        select(func.count(AutomationApiInterface.id)).where(AutomationApiInterface.scenario_id == scenario_id)
    ) or 0)
async def _scenario_counts(db: AsyncSession, scenario_ids: list[int]) -> dict[int, int]:
    if not scenario_ids:
        return {}
    result = await db.execute(
        select(
            AutomationApiInterface.scenario_id,
            func.count(AutomationApiInterface.id).label("interface_count"),
        )
        .where(AutomationApiInterface.scenario_id.in_(scenario_ids))
        .group_by(AutomationApiInterface.scenario_id)
    )
    return {
        row.scenario_id: int(row.interface_count or 0)
        for row in result
    }


def test_plan_out(
    plan: AutomationApiTestPlan,
    scenarios: list[dict] | None = None,
    last_report: AutomationApiReport | None = None,
) -> dict:
    return {
        "id": plan.id,
        "project_id": plan.project_id,
        "name": plan.name,
        "scenario_ids": plan.scenario_ids or [],
        "scenario_count": len(plan.scenario_ids or []),
        "status": plan.status,
        "last_run_id": plan.last_run_id,
        "last_report": report_out(last_report) if last_report else None,
        "scenarios": scenarios or [],
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }


async def _get_scenario(db: AsyncSession, project_id: int, scenario_id: int) -> AutomationApiScenario:
    scenario = await db.get(AutomationApiScenario, scenario_id)
    if scenario is None or scenario.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return scenario


async def _get_interface(db: AsyncSession, project_id: int, interface_id: int) -> AutomationApiInterface:
    interface = await db.get(AutomationApiInterface, interface_id)
    if interface is None:
        raise HTTPException(403, "禁止访问")
    scenario = await db.get(AutomationApiScenario, interface.scenario_id)
    if scenario is None or scenario.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return interface


async def _get_environment(
    db: AsyncSession, project_id: int, environment_id: int | None
) -> AutomationApiEnvironment | None:
    if environment_id is None:
        result = await db.execute(
            select(AutomationApiEnvironment)
            .where(
                AutomationApiEnvironment.project_id == project_id,
                AutomationApiEnvironment.is_default == True,  # noqa: E712
            )
            .order_by(AutomationApiEnvironment.id.desc())
        )
        return result.scalars().first()
    environment = await db.get(AutomationApiEnvironment, environment_id)
    if environment is None or environment.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return environment


async def _get_scenario_environment(
    db: AsyncSession,
    project_id: int,
    scenario_id: int,
    environment_id: int | None,
) -> AutomationApiEnvironment | None:
    """Resolve an explicit environment, then the best project environment.

    Older projects may have environments but no ``is_default`` flag.  In that
    case a scenario using ``{{base_url}}`` must still be executable without
    forcing the user to rediscover the environment selector on every page.
    Prefer the last used/default environment, then match the first interface
    host, and finally fall back to the oldest project environment.
    """
    if environment_id is not None:
        return await _get_environment(db, project_id, environment_id)
    last_environment_id = await db.scalar(
        select(AutomationApiRun.environment_id)
        .where(
            AutomationApiRun.project_id == project_id,
            AutomationApiRun.scenario_id == scenario_id,
            AutomationApiRun.environment_id.is_not(None),
        )
        .order_by(AutomationApiRun.id.desc())
        .limit(1)
    )
    if last_environment_id is not None:
        return await _get_environment(db, project_id, int(last_environment_id))
    default_environment = await _get_environment(db, project_id, None)
    if default_environment is not None:
        return default_environment

    interface_host = await db.scalar(
        select(AutomationApiInterface.host)
        .where(
            AutomationApiInterface.scenario_id == scenario_id,
            AutomationApiInterface.host.is_not(None),
            AutomationApiInterface.host != "",
        )
        .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
        .limit(1)
    )
    environments = (
        await db.execute(
            select(AutomationApiEnvironment)
            .where(AutomationApiEnvironment.project_id == project_id)
            .order_by(AutomationApiEnvironment.id)
        )
    ).scalars().all()
    if not environments:
        return None
    if interface_host:
        expected_host = str(interface_host).strip().lower()
        for environment in environments:
            candidate_host = (urlsplit(environment.base_url or "").hostname or "").lower()
            if candidate_host and candidate_host == expected_host:
                return environment
    return environments[0]


async def _get_test_plan(db: AsyncSession, project_id: int, plan_id: int) -> AutomationApiTestPlan:
    plan = await db.get(AutomationApiTestPlan, plan_id)
    if plan is None or plan.project_id != project_id:
        raise HTTPException(403, "禁止访问")
    return plan


async def _batch_environment(
    db: AsyncSession, project_id: int, environment_id: int | None
) -> AutomationApiEnvironment:
    if environment_id is None:
        raise HTTPException(422, "environment_id is required")
    environment = await _get_environment(db, project_id, environment_id)
    if environment is None:
        raise HTTPException(422, "environment_id is required")
    return environment


async def _batch_target_plan(
    db: AsyncSession, project_id: int, target_plan_id: int | None
) -> AutomationApiTestPlan:
    if target_plan_id is None:
        raise HTTPException(422, "target_plan_id is required")
    return await _get_test_plan(db, project_id, target_plan_id)


def _batch_missing(ids: list[int], found_ids: set[int]) -> list[AutomationBatchFailure]:
    return [
        AutomationBatchFailure(id=item_id, code="not_found", message="Resource no longer exists.")
        for item_id in ids
        if item_id not in found_ids
    ]


def _batch_status(action: str) -> str:
    if action == "enable":
        return "pending"
    if action == "disable":
        return "offline"
    raise HTTPException(422, "Unsupported batch status action")


async def _load_plan_scenarios(
    db: AsyncSession, project_id: int, scenario_ids: list[int]
) -> list[AutomationApiScenario]:
    if not scenario_ids:
        return []
    result = await db.execute(
        select(AutomationApiScenario).where(
            AutomationApiScenario.project_id == project_id,
            AutomationApiScenario.id.in_(scenario_ids),
        )
    )
    by_id = {scenario.id: scenario for scenario in result.scalars().all()}
    missing = [scenario_id for scenario_id in scenario_ids if scenario_id not in by_id]
    if missing:
        raise HTTPException(400, "场景不存在或不属于当前项目")
    return [by_id[scenario_id] for scenario_id in scenario_ids]


async def _latest_report_for_plan(
    db: AsyncSession, project_id: int, plan: AutomationApiTestPlan
) -> AutomationApiReport | None:
    if not plan.last_run_id:
        return None
    return (
        await db.execute(
            select(AutomationApiReport)
            .where(
                AutomationApiReport.project_id == project_id,
                AutomationApiReport.plan_id == plan.id,
                AutomationApiReport.run_id == plan.last_run_id,
            )
        )
    ).scalars().first()
async def _latest_reports_for_plans(
    db: AsyncSession,
    project_id: int,
    plans: list[AutomationApiTestPlan],
) -> dict[int, AutomationApiReport | None]:
    plans_with_runs = [plan for plan in plans if plan.last_run_id]
    if not plans_with_runs:
        return {plan.id: None for plan in plans}
    plan_ids = [plan.id for plan in plans_with_runs]
    run_ids = [plan.last_run_id for plan in plans_with_runs]
    result = await db.execute(
        select(AutomationApiReport).where(
            AutomationApiReport.project_id == project_id,
            AutomationApiReport.plan_id.in_(plan_ids),
            AutomationApiReport.run_id.in_(run_ids),
        )
    )
    report_by_key = {
        (report.plan_id, report.run_id): report
        for report in result.scalars().all()
    }
    return {
        plan.id: report_by_key.get((plan.id, plan.last_run_id))
        for plan in plans
    }


def _automation_storage_dir(project_id: int, scenario_id: int) -> Path:
    base = artifact_paths.api_artifacts_root() / f"project-{project_id}" / f"scenario-{scenario_id}"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _normalize_asset_method(value: str | None) -> str:
    return str(value or "GET").strip().upper() or "GET"


def _normalize_asset_path(path: str | None, url: str | None = None) -> str:
    text = str(path or "").strip()
    if "://" in text:
        return text
    if not text and url:
        text = urlsplit(str(url)).path or "/"
    if not text:
        text = "/"
    if not text.startswith("/"):
        text = f"/{text}"
    return text


def _merge_parameters(base: Any, override: Any) -> Any:
    if override in (None, "", [], {}):
        return base or []
    if isinstance(base, dict) and isinstance(override, dict):
        return {**base, **override}
    if isinstance(base, list):
        if isinstance(override, dict):
            override_rows = [
                {"name": str(name), "value": value, "enabled": True}
                for name, value in override.items()
            ]
        elif isinstance(override, list):
            override_rows = [item for item in override if isinstance(item, dict) and item.get("name")]
        else:
            return override
        override_names = {str(item["name"]) for item in override_rows}
        return [
            item for item in base
            if not isinstance(item, dict) or str(item.get("name") or "") not in override_names
        ] + override_rows
    return override


def _merge_body(base: Any, override: Any) -> Any:
    if override in (None, "", [], {}):
        return base
    if isinstance(base, dict) and base.get("type") == "json" and isinstance(override, dict) and "type" not in override:
        content = base.get("content")
        if isinstance(content, dict):
            return {**base, "content": {**content, **override}}
    if isinstance(base, dict) and isinstance(override, dict) and "type" not in base:
        return {**base, **override}
    return override


def _interface_request_schema(data: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_api_request(
        data.get("method") or "GET",
        data.get("path") or "/",
        data.get("url") or "",
        {
            "headers": data.get("headers") or {},
            "query": data.get("request_params") or {},
            "body": data.get("body"),
        },
    )
    return normalized.request_schema


def _interface_response_schema(raw_item: dict[str, Any] | None = None) -> dict[str, Any]:
    response = (raw_item or {}).get("response") or {}
    return {
        "status": response.get("status") or (raw_item or {}).get("status"),
        "headers": response.get("headers") or {},
        "body": response.get("body"),
    }


def _make_asset_version(asset: ApiAsset, change_type: str, summary: str) -> ApiAssetVersion:
    return ApiAssetVersion(
        asset_id=asset.id,
        version=asset.latest_version,
        change_type=change_type,
        change_summary=summary,
        request_schema=asset.request_schema or {},
        response_schema=asset.response_schema or {},
    )


async def _bind_interface_asset(
    db: AsyncSession,
    project_id: int,
    module: str,
    data: dict[str, Any],
    raw_item: dict[str, Any] | None = None,
) -> ApiAsset:
    method = _normalize_asset_method(data.get("method"))
    normalized = normalize_api_request(
        method,
        data.get("path") or "/",
        data.get("url") or "",
        _interface_request_schema(data),
    )
    asset = await db.scalar(
        select(ApiAsset).where(
            ApiAsset.project_id == project_id,
            ApiAsset.method == normalized.method,
            ApiAsset.path == normalized.path,
        )
    )
    if asset is not None:
        return asset
    asset = ApiAsset(
        project_id=project_id,
        module=(module or "").strip(),
        name=data.get("name") or f"{normalized.method} {normalized.path}",
        method=normalized.method,
        path=normalized.path,
        url=normalized.url,
        request_schema=normalized.request_schema,
        response_schema=_interface_response_schema(raw_item),
    )
    db.add(asset)
    await db.flush()
    db.add(_make_asset_version(asset, "automation_import", "场景管理自动创建接口资产"))
    return asset

def _interface_summary_statement(project_id: int, scenario_id: int):
    """Select only fields needed by the scenario interface table."""
    interface = AutomationApiInterface
    scenario = AutomationApiScenario
    asset = ApiAsset
    return (
        select(
            interface.id.label("id"),
            interface.scenario_id.label("scenario_id"),
            interface.asset_id.label("asset_id"),
            interface.asset_version.label("asset_version"),
            interface.name.label("name"),
            interface.method.label("method"),
            interface.path.label("path"),
            interface.url.label("url"),
            interface.debug_status.label("debug_status"),
            interface.position.label("position"),
            interface.created_at.label("created_at"),
            asset.name.label("asset_name"),
            asset.method.label("asset_method"),
            asset.path.label("asset_path"),
            asset.status.label("asset_status"),
            asset.latest_version.label("asset_latest_version"),
        )
        .select_from(interface)
        .join(scenario, scenario.id == interface.scenario_id)
        .outerjoin(
            asset,
            and_(asset.id == interface.asset_id, asset.project_id == project_id),
        )
        .where(
            interface.scenario_id == scenario_id,
            scenario.project_id == project_id,
        )
        .order_by(interface.position, interface.id)
    )


def _interface_summary_row_out(row, *, latest_run: AutomationApiRun | None = None, latest_log: dict | None = None) -> dict:
    asset_version = row["asset_version"]
    latest_version = row["asset_latest_version"]
    run_status = latest_run.status if latest_run is not None else None
    if latest_log is not None and isinstance(latest_log, dict):
        last_result = "passed" if latest_log.get("passed") is True else "failed" if latest_log.get("passed") is False else "pending"
    elif run_status in {"queued", "running"}:
        last_result = "running"
    else:
        last_result = None
    return {
        "id": row["id"],
        "scenario_id": row["scenario_id"],
        "asset_id": row["asset_id"],
        "asset_version": asset_version,
        "asset_name": row["asset_name"] or "",
        "asset_method": row["asset_method"] or "",
        "asset_path": row["asset_path"] or "",
        "asset_status": row["asset_status"] or "",
        "asset_latest_version": latest_version,
        "asset_outdated": bool(
            latest_version is not None
            and asset_version is not None
            and asset_version < latest_version
        ),
        "name": row["name"],
        "method": row["method"],
        "path": row["path"],
        "url": row["url"] or "",
        "debug_status": row["debug_status"],
        "position": row["position"],
        "created_at": row["created_at"],
        "last_run_id": latest_run.id if latest_run is not None else None,
        "last_run_status": run_status,
        "last_executed_at": (
            latest_run.finished_at or latest_run.started_at
            if latest_run is not None else None
        ),
        "last_result": last_result,
    }


async def _asset_map_for_interfaces(
    db: AsyncSession, interfaces: list[AutomationApiInterface]
) -> dict[int, ApiAsset]:
    asset_ids = {interface.asset_id for interface in interfaces if interface.asset_id}
    if not asset_ids:
        return {}
    rows = await db.scalars(select(ApiAsset).where(ApiAsset.id.in_(asset_ids)))
    return {asset.id: asset for asset in rows.all()}


async def _ensure_interface_asset_bound(
    db: AsyncSession,
    project_id: int,
    module: str,
    interface: AutomationApiInterface,
) -> ApiAsset | None:
    if interface.asset_id:
        asset = await db.get(ApiAsset, interface.asset_id)
        if asset is not None and asset.project_id == project_id:
            return asset
    data = {
        "name": interface.name,
        "method": interface.method,
        "path": interface.path,
        "url": interface.url or "",
        "headers": interface.headers or {},
        "request_params": interface.request_params or {},
        "body": interface.body,
    }
    asset = await _bind_interface_asset(db, project_id, module, data)
    interface.asset_id = asset.id
    interface.asset_version = asset.latest_version
    await db.flush()
    return asset


def _effective_interface_from_asset(
    interface: AutomationApiInterface,
    asset: ApiAsset | None,
) -> Any:
    if asset is None:
        return interface
    normalized = normalize_api_request(
        asset.method or interface.method,
        asset.path or interface.path,
        asset.url or interface.url or "",
        asset.request_schema or {},
    )
    request_schema = normalized.request_schema
    path = interface.path if "{{" in (interface.path or "") else normalized.path
    return SimpleNamespace(
        id=interface.id,
        name=interface.name or asset.name,
        method=normalized.method,
        path=path,
        url=normalized.url or interface.url or "",
        scheme=interface.scheme or "",
        host=interface.host or "",
        path_with_query=path,
        path_params=request_schema.get("path") or [],
        headers=_merge_parameters(request_schema.get("headers"), interface.headers),
        request_params=_merge_parameters(request_schema.get("query"), interface.request_params),
        body=_merge_body(request_schema.get("body"), interface.body),
        assertions=interface.assertions or [],
        wait_assertion=interface.wait_assertion or {},
        parameter_extractors=interface.parameter_extractors or [],
        ai_assertion_params=interface.ai_assertion_params or {},
    )


async def _prepare_execution_assets(
    db: AsyncSession,
    project_id: int,
    module: str,
    interfaces: list[AutomationApiInterface],
) -> dict[int, ApiAsset]:
    assets = {
        asset_id: asset
        for asset_id, asset in (await _asset_map_for_interfaces(db, interfaces)).items()
        if asset.project_id == project_id
    }
    for interface in interfaces:
        if interface.asset_id and interface.asset_id in assets:
            continue
        asset = await _ensure_interface_asset_bound(db, project_id, module, interface)
        if asset is not None and asset.project_id == project_id:
            assets[asset.id] = asset
    return assets


async def _execute_prepared_interfaces(
    db: AsyncSession,
    project_id: int,
    interfaces: list[AutomationApiInterface],
    assets: dict[int, ApiAsset],
    environment: AutomationApiEnvironment | None,
    scenario_variables: dict[str, Any],
    retry_count: int = 0,
    interface_ids: set[int] | None = None,
    progress_run: AutomationApiRun | None = None,
) -> list[dict]:
    results: list[dict] = []
    async with httpx.AsyncClient(timeout=30) as client:
        for interface in interfaces:
            if interface_ids is not None and interface.id not in interface_ids:
                continue
            if progress_run is not None:
                await db.refresh(progress_run, attribute_names=["status"])
                if progress_run.status == "cancelled":
                    break
            asset = assets.get(interface.asset_id)
            effective_interface = _effective_interface_from_asset(interface, asset)
            result = await execute_interface_with_retry(
                effective_interface,
                environment,
                scenario_variables,
                client=client,
                max_retries=retry_count,
                retry_delay_ms=200,
            )
            if asset is not None:
                result.update({
                    "asset_id": asset.id,
                    "asset_version": interface.asset_version,
                    "asset_latest_version": asset.latest_version,
                    # 只存轻量标识，避免把完整 request/response schema（可达数百 KB）写进
                    # debug_result 与 run.logs；schema 仍可通过资产接口按需获取。
                    "asset_definition": {
                        "name": asset.name,
                        "method": asset.method,
                        "path": asset.path,
                        "url": asset.url,
                    },
                })
            if not result["passed"]:
                result["ai_error_analysis"] = await generate_ai_error_analysis(
                    db, project_id, result
                )
            scenario_variables.update(result.get("extracted_variables") or {})
            interface.debug_status = "passed" if result["passed"] else "failed"
            interface.debug_result = result
            interface.ai_error_analysis = result.get("ai_error_analysis") or ""
            results.append(result)
            if progress_run is not None:
                passed_count = sum(1 for item in results if item.get("passed"))
                total = len([item for item in interfaces if interface_ids is None or item.id in interface_ids])
                progress_run.logs = list(results)
                progress_run.summary = {
                    **(progress_run.summary or {}),
                    "stage": "executing",
                    "completed": len(results),
                    "total": total,
                    "progress": round((len(results) / total) * 100) if total else 100,
                    "passed": passed_count,
                    "failed": len(results) - passed_count,
                    "current_interface": result.get("name") or "",
                }
                await db.commit()
    return results

async def _ensure_project_run_capacity(db: AsyncSession, project_id: int) -> None:
    active_count = await db.scalar(
        select(func.count(AutomationApiRun.id)).where(
            AutomationApiRun.project_id == project_id,
            AutomationApiRun.status.in_(["queued", "running"]),
        )
    )
    if int(active_count or 0) >= MAX_ACTIVE_API_RUNS_PER_PROJECT:
        raise HTTPException(
            429,
            detail={
                "code": "api_run_capacity_exceeded",
                "message": "当前项目运行中的接口自动化任务过多",
                "limit": MAX_ACTIVE_API_RUNS_PER_PROJECT,
            },
        )

async def _active_automation_run(
    db: AsyncSession,
    project_id: int,
    *,
    scenario_id: int | None = None,
    plan_id: int | None = None,
) -> AutomationApiRun | None:
    filters = [
        AutomationApiRun.project_id == project_id,
        AutomationApiRun.status.in_(["queued", "running"]),
    ]
    if scenario_id is not None:
        filters.append(AutomationApiRun.scenario_id == scenario_id)
    if plan_id is not None:
        filters.append(AutomationApiRun.plan_id == plan_id)
    return await db.scalar(
        select(AutomationApiRun).where(*filters).order_by(AutomationApiRun.id.desc())
    )


def _run_conflict_detail(run: AutomationApiRun) -> dict:
    return {
        "code": "api_run_conflict",
        "message": "当前对象已有运行中的任务",
        "run_id": run.id,
        "status": run.status,
    }

async def _failed_interface_ids_for_run(
    db: AsyncSession,
    project_id: int,
    scenario_id: int,
    run_id: int | None,
) -> set[int] | None:
    if not run_id:
        return None
    previous = await db.scalar(
        select(AutomationApiRun).where(
            AutomationApiRun.id == run_id,
            AutomationApiRun.project_id == project_id,
            AutomationApiRun.scenario_id == scenario_id,
        )
    )
    if previous is None:
        raise HTTPException(404, "鎺ュ畾鐨勮繍琛岃褰曚笉瀛樺湪")
    failed_ids = {
        int(item["interface_id"])
        for item in (previous.logs or [])
        if isinstance(item, dict) and item.get("passed") is False and item.get("interface_id") is not None
    }
    return failed_ids


async def _run_debug_task(run_id: int) -> None:
    async with db_session.SessionLocal() as db:
        run = await db.get(AutomationApiRun, run_id)
        if run is None or run.scenario_id is None:
            return
        scenario = await db.get(AutomationApiScenario, run.scenario_id)
        if scenario is None:
            run.status = "failed"
            run.summary = {**(run.summary or {}), "stage": "failed", "error": "scenario_not_found"}
            await db.commit()
            return
        environment = await _get_environment(db, run.project_id, run.environment_id)
        interfaces = (
            await db.execute(
                select(AutomationApiInterface)
                .where(AutomationApiInterface.scenario_id == scenario.id)
                .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
            )
        ).scalars().all()
        interface_ids = set(run.summary.get("interface_ids") or []) or None
        retry_count = int(run.summary.get("retry_count") or 0)
        scenario.status = "debug_running"
        for interface in interfaces:
            if interface_ids is None or interface.id in interface_ids:
                interface.debug_status = "running"
                interface.debug_result = {}
                interface.ai_error_analysis = ""
        run.status = "running"
        run.summary = {**(run.summary or {}), "stage": "executing", "current_interface": ""}
        await db.commit()
        started = time.perf_counter()
        try:
            assets = await _prepare_execution_assets(db, run.project_id, scenario.module or "", interfaces)
            scenario_variables = dict(scenario.variables or {})
            results = await _execute_prepared_interfaces(
                db,
                run.project_id,
                interfaces,
                assets,
                environment,
                scenario_variables,
                retry_count=retry_count,
                interface_ids=interface_ids,
                progress_run=run,
            )
            await db.refresh(run, attribute_names=["status"])
            if run.status == "cancelled":
                scenario.status = "cancelled"
                for interface in interfaces:
                    if interface.debug_status == "running":
                        interface.debug_status = "pending_debug"
                await db.commit()
                return
            passed = sum(1 for result in results if result["passed"])
            # 每接口轻量状态：供场景接口列表(summary)快速读取，避免每次加载完整 logs。
            interface_status = {
                str(result.get("interface_id")): {
                    "passed": bool(result.get("passed")),
                    "status_code": result.get("status_code"),
                }
                for result in results
                if result.get("interface_id") is not None
            }
            summary = {
                **(run.summary or {}),
                "stage": "completed",
                "total": len(results),
                "completed": len(results),
                "progress": 100,
                "passed": passed,
                "failed": len(results) - passed,
                "request_ms": sum(int(result.get("elapsed_ms") or 0) for result in results),
                "total_ms": int((time.perf_counter() - started) * 1000),
                "environment_id": environment.id if environment else None,
                "variable_snapshot": redact_sensitive(template_variables_for(environment, scenario_variables)),
                "interface_status": interface_status,
            }
            status = "passed" if summary["failed"] == 0 else "failed"
            scenario.status = "debug_passed" if status == "passed" else "debug_failed"
            scenario.variables = scenario_variables
            run.status = status
            run.summary = summary
            run.logs = results
            run.finished_at = beijing_now_naive()
            report = AutomationApiReport(
                project_id=run.project_id,
                run_id=run.id,
                scenario_id=scenario.id,
                title=f"{scenario.name} 璋冭瘯鎶ュ憡",
                content=build_api_report(scenario.name, results, summary),
                summary=summary,
            )
            db.add(report)
            await db.commit()
        except Exception as exc:
            scenario.status = "debug_failed"
            run.status = "failed"
            run.summary = {**(run.summary or {}), "stage": "failed", "error": str(exc), "total_ms": int((time.perf_counter() - started) * 1000)}
            run.finished_at = beijing_now_naive()
            await db.commit()

async def _resolve_effective_interface(
    db: AsyncSession,
    project_id: int,
    interface: AutomationApiInterface,
) -> tuple[Any, ApiAsset | None]:
    asset = await db.get(ApiAsset, interface.asset_id) if interface.asset_id else None
    if asset is not None and asset.project_id != project_id:
        asset = None
    return _effective_interface_from_asset(interface, asset), asset

async def _parse_scenario_har(db: AsyncSession, scenario: AutomationApiScenario) -> None:
    try:
        skill = module_skill_path("har-interface-parser")
        if not skill.exists():
            raise RuntimeError("har-interface-parser skill not found")
        har_path = artifact_paths.resolve_artifact_path(scenario.har_file_path)
        storage = _automation_storage_dir(scenario.project_id, scenario.id)
        raw_interfaces, _markdown, raw_json_path, raw_md_path = await parse_har_file_tracked(
            SkillInvocationContext(
                project_id=scenario.project_id,
                skill_name="har-interface-parser",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="har",
                business_key=f"har:scenario:{scenario.id}",
                metadata={"scenario_id": scenario.id},
            ),
            har_path,
            storage,
            prefix="parsed",
        )
        json_path = storage / "interfaces.json"
        md_path = storage / "interfaces.md"
        raw_json_path.replace(json_path)
        raw_md_path.replace(md_path)
        interfaces = [
            (interface_from_skill_item(item, index), item)
            for index, item in enumerate(raw_interfaces)
        ]

        result = await db.execute(
            select(AutomationApiInterface).where(AutomationApiInterface.scenario_id == scenario.id)
        )
        for existing in result.scalars().all():
            await db.delete(existing)
        for item, raw_item in interfaces:
            asset = await _bind_interface_asset(db, scenario.project_id, scenario.module or "", item, raw_item)
            db.add(AutomationApiInterface(
                scenario_id=scenario.id,
                asset_id=asset.id,
                asset_version=asset.latest_version,
                name=item["name"],
                method=item["method"],
                path=_normalize_asset_path(item["path"], item.get("url")),
                url=item.get("url") or "",
                scheme=item.get("scheme") or "",
                host=item.get("host") or "",
                path_with_query=item.get("path_with_query") or item["path"],
                headers=item["headers"],
                request_params=item["request_params"],
                body=item["body"],
                assertions=item["assertions"],
                wait_assertion=item.get("wait_assertion") or {},
                parameter_extractors=item.get("parameter_extractors") or [],
                ai_assertion_params=item.get("ai_assertion_params") or {},
                position=item["position"],
            ))
        scenario.parsed_json_path = str(json_path)
        scenario.parsed_md_path = str(md_path)
        scenario.status = "pending_debug"
        scenario.parse_error = ""
        await db.commit()
    except Exception as exc:
        scenario.status = "parse_failed"
        scenario.parse_error = str(exc)
        await db.commit()


async def _parse_scenario_har_task(scenario_id: int) -> None:
    async with db_session.SessionLocal() as db:
        scenario = await db.get(AutomationApiScenario, scenario_id)
        if scenario is None:
            return
        await _parse_scenario_har(db, scenario)


async def _create_scenario_record(
    db: AsyncSession,
    project_id: int,
    name: str,
    module: str = "",
    description: str = "",
    har_file: UploadFile | None = None,
) -> AutomationApiScenario:
    scenario = AutomationApiScenario(
        project_id=project_id,
        name=name,
        module=module,
        description=description,
        status="parsing" if har_file else "draft",
        variables={},
    )
    db.add(scenario)
    await db.flush()
    if har_file is not None:
        storage = _automation_storage_dir(project_id, scenario.id)
        filename = har_file.filename or "upload.har"
        har_path = storage / filename
        har_path.write_bytes(await har_file.read())
        scenario.har_file_path = str(har_path)
    await db.commit()
    await db.refresh(scenario)
    return scenario


async def _execute_scenario_results(
    db: AsyncSession,
    project_id: int,
    scenario: AutomationApiScenario,
    environment: AutomationApiEnvironment | None,
) -> tuple[list[dict], dict, str]:
    interfaces = (
        await db.execute(
            select(AutomationApiInterface)
            .where(AutomationApiInterface.scenario_id == scenario.id)
            .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
        )
    ).scalars().all()
    scenario.status = "debug_running"
    scenario_variables = dict(scenario.variables or {})
    for interface in interfaces:
        interface.debug_status = "running"
        interface.debug_result = {}
        interface.ai_error_analysis = ""
    await db.flush()

    assets = await _prepare_execution_assets(
        db, project_id, scenario.module or "", interfaces
    )
    results = await _execute_prepared_interfaces(
        db,
        project_id,
        interfaces,
        assets,
        environment,
        scenario_variables,
    )
    passed = sum(1 for result in results if result["passed"])
    summary = {"total": len(results), "passed": passed, "failed": len(results) - passed}
    status = "passed" if summary["failed"] == 0 else "failed"
    scenario.status = "debug_passed" if status == "passed" else "debug_failed"
    scenario.variables = scenario_variables
    await db.flush()
    return results, summary, status


@router.post("/scenarios", status_code=201)
async def create_scenario(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    _ = background_tasks
    content_type = request.headers.get("content-type", "")
    if "multipart/form-data" in content_type:
        form = await request.form()
        name = str(form.get("name") or "")
        module = str(form.get("module") or "")
        description = str(form.get("description") or "")
        har_file = form.get("har_file")
        if not name:
            raise HTTPException(422, "场景名称必填")
        scenario = await _create_scenario_record(
            db,
            project.id,
            name,
            module=module,
            description=description,
            har_file=har_file if hasattr(har_file, "read") else None,
        )
        if har_file is not None and hasattr(har_file, "read"):
            background_tasks.add_task(_parse_scenario_har_task, scenario.id)
    else:
        payload = ScenarioIn.model_validate(await request.json())
        scenario = await _create_scenario_record(
            db,
            project.id,
            payload.name,
            module=payload.module,
            description=payload.description,
        )
    return scenario_out(scenario)


@router.post("/scenarios/batch", response_model=AutomationBatchOut)
async def batch_scenarios(
    payload: AutomationBatchIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    rows = (
        await db.execute(
            select(AutomationApiScenario).where(
                AutomationApiScenario.project_id == project.id,
                AutomationApiScenario.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = _batch_missing(payload.ids, set(row_map))
    succeeded_ids: list[int] = []
    if payload.action in {"enable", "disable"}:
        next_status = _batch_status(payload.action)
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            row.status = next_status
            succeeded_ids.append(item_id)
    elif payload.action == "delete":
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            await db.delete(row)
            succeeded_ids.append(item_id)
    elif payload.action == "variableize":
        environment = await _batch_environment(db, project.id, payload.environment_id)
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            interfaces = (
                await db.execute(
                    select(AutomationApiInterface)
                    .where(AutomationApiInterface.scenario_id == row.id)
                    .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
                )
            ).scalars().all()
            apply_variableization(interfaces, environment)
            succeeded_ids.append(item_id)
    elif payload.action == "add_to_plan":
        target_plan = await _batch_target_plan(db, project.id, payload.target_plan_id)
        scenario_ids = [int(item) for item in (target_plan.scenario_ids or [])]
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            if item_id not in scenario_ids:
                scenario_ids.append(item_id)
            succeeded_ids.append(item_id)
        target_plan.scenario_ids = scenario_ids
    else:
        raise HTTPException(422, "Unsupported scenario batch action")
    await db.commit()
    return AutomationBatchOut(succeeded_ids=succeeded_ids, failed=failed)


@router.post("/test-plans", status_code=201)
async def create_test_plan(
    payload: TestPlanIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenarios = await _load_plan_scenarios(db, project.id, payload.scenario_ids)
    plan = AutomationApiTestPlan(
        project_id=project.id,
        name=payload.name,
        scenario_ids=payload.scenario_ids,
        status="pending",
    )
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    scenario_counts = await _scenario_counts(db, [scenario.id for scenario in scenarios])
    scenario_rows = [
        scenario_out(scenario, scenario_counts.get(scenario.id, 0))
        for scenario in scenarios
    ]
    return test_plan_out(plan, scenario_rows)


@router.post("/test-plans/batch", response_model=AutomationBatchOut)
async def batch_test_plans(
    payload: AutomationBatchIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    rows = (
        await db.execute(
            select(AutomationApiTestPlan).where(
                AutomationApiTestPlan.project_id == project.id,
                AutomationApiTestPlan.id.in_(payload.ids),
            )
        )
    ).scalars().all()
    row_map = {row.id: row for row in rows}
    failed = _batch_missing(payload.ids, set(row_map))
    succeeded_ids: list[int] = []
    if payload.action in {"enable", "disable"}:
        next_status = _batch_status(payload.action)
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            row.status = next_status
            succeeded_ids.append(item_id)
    elif payload.action == "delete":
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            await db.delete(row)
            succeeded_ids.append(item_id)
    elif payload.action == "variableize":
        environment = await _batch_environment(db, project.id, payload.environment_id)
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            scenario_ids = [int(value) for value in (row.scenario_ids or [])]
            scenarios = (
                await db.execute(
                    select(AutomationApiScenario).where(
                        AutomationApiScenario.project_id == project.id,
                        AutomationApiScenario.id.in_(scenario_ids),
                    )
                )
            ).scalars().all()
            found_scenario_ids = {scenario.id for scenario in scenarios}
            missing_scenarios = [scenario_id for scenario_id in scenario_ids if scenario_id not in found_scenario_ids]
            if missing_scenarios:
                failed.append(
                    AutomationBatchFailure(
                        id=item_id,
                        code="invalid_reference",
                        message="Plan contains scenarios that no longer exist.",
                    )
                )
                continue
            interfaces = (
                await db.execute(
                    select(AutomationApiInterface).where(
                        AutomationApiInterface.scenario_id.in_(scenario_ids)
                    )
                )
            ).scalars().all()
            apply_variableization(interfaces, environment)
            succeeded_ids.append(item_id)
    elif payload.action == "add_to_plan":
        target_plan = await _batch_target_plan(db, project.id, payload.target_plan_id)
        scenario_ids = [int(item) for item in (target_plan.scenario_ids or [])]
        for item_id in payload.ids:
            row = row_map.get(item_id)
            if row is None:
                continue
            if row.id == target_plan.id:
                failed.append(
                    AutomationBatchFailure(
                        id=item_id,
                        code="invalid_target",
                        message="Cannot add a test plan to itself.",
                    )
                )
                continue
            for scenario_id in [int(value) for value in (row.scenario_ids or [])]:
                if scenario_id not in scenario_ids:
                    scenario_ids.append(scenario_id)
            succeeded_ids.append(item_id)
        target_plan.scenario_ids = scenario_ids
    else:
        raise HTTPException(422, "Unsupported test plan batch action")
    await db.commit()
    return AutomationBatchOut(succeeded_ids=succeeded_ids, failed=failed)


@router.get("/test-plans")
async def list_test_plans(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plans = (
        await db.execute(
            select(AutomationApiTestPlan)
            .where(AutomationApiTestPlan.project_id == project.id)
            .order_by(AutomationApiTestPlan.id.desc())
        )
    ).scalars().all()
    latest_reports = await _latest_reports_for_plans(db, project.id, plans)
    return [
        test_plan_out(plan, last_report=latest_reports.get(plan.id))
        for plan in plans
    ]


@router.get("/test-plans/{plan_id}")
async def get_test_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_test_plan(db, project.id, plan_id)
    scenarios = await _load_plan_scenarios(db, project.id, plan.scenario_ids or [])
    scenario_counts = await _scenario_counts(db, [scenario.id for scenario in scenarios])
    scenario_rows = [
        scenario_out(scenario, scenario_counts.get(scenario.id, 0))
        for scenario in scenarios
    ]
    latest_reports = await _latest_reports_for_plans(db, project.id, [plan])
    return test_plan_out(plan, scenario_rows, latest_reports.get(plan.id))


@router.patch("/test-plans/{plan_id}")
async def patch_test_plan(
    plan_id: int,
    payload: TestPlanPatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_test_plan(db, project.id, plan_id)
    fields = payload.model_dump(exclude_unset=True)
    if "scenario_ids" in fields:
        await _load_plan_scenarios(db, project.id, fields["scenario_ids"] or [])
    for key, value in fields.items():
        setattr(plan, key, value)
    await db.commit()
    await db.refresh(plan)
    return await get_test_plan(plan.id, db, ctx)


@router.delete("/test-plans/{plan_id}", status_code=204)
async def delete_test_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    plan = await _get_test_plan(db, project.id, plan_id)
    await db.execute(
        delete(AutomationApiRun).where(
            AutomationApiRun.project_id == project.id,
            AutomationApiRun.plan_id == plan.id,
        )
    )
    await db.delete(plan)
    await db.commit()
    return None


async def _run_test_plan_task(run_id: int) -> None:
    async with db_session.SessionLocal() as db:
        run = await db.get(AutomationApiRun, run_id)
        if run is None or run.plan_id is None:
            return
        plan = await db.get(AutomationApiTestPlan, run.plan_id)
        if plan is None:
            run.status = "failed"
            run.summary = {**(run.summary or {}), "stage": "failed", "error": "plan_not_found"}
            await db.commit()
            return
        environment = await _get_environment(db, run.project_id, run.environment_id)
        scenarios = await _load_plan_scenarios(db, run.project_id, plan.scenario_ids or [])
        scenario_payloads: list[dict] = []
        started_at = run.started_at or beijing_now_naive()
        run.status = "running"
        run.summary = {**(run.summary or {}), "stage": "executing"}
        await db.commit()
        try:
            for scenario in scenarios:
                await db.refresh(run, attribute_names=["status"])
                if run.status == "cancelled":
                    plan.status = "cancelled"
                    await db.commit()
                    return
                results, scenario_summary, _status = await _execute_scenario_results(
                    db, run.project_id, scenario, environment
                )
                scenario_payloads.append(scenario_report_payload(scenario, results, scenario_summary))
                completed = len(scenario_payloads)
                passed_count = sum(1 for item in scenario_payloads if item.get("status") == "PASSED")
                run.logs = list(scenario_payloads)
                run.summary = {
                    **(run.summary or {}),
                    "stage": "executing",
                    "scenario_total": len(scenarios),
                    "scenario_completed": completed,
                    "scenario_passed": passed_count,
                    "scenario_failed": completed - passed_count,
                    "progress": round((completed / len(scenarios)) * 100) if scenarios else 100,
                    "current_scenario": scenario.name,
                }
                await db.commit()

            ended_at = beijing_now_naive()
            report_input = build_report_input(
                plan.id,
                plan.name,
                run.id,
                scenario_payloads,
                started_at,
                ended_at,
                executed_by=str((run.summary or {}).get("executed_by") or ""),
            )
            output_dir = artifact_paths.api_artifacts_root() / f"project-{run.project_id}" / "test-plan-reports" / f"run-{run.id}"
            generated = await generate_api_test_plan_report_tracked(
                SkillInvocationContext(
                    project_id=run.project_id,
                    skill_name="api-test-report-generator",
                    skill_source="automation",
                    caller_type="system",
                    invocation_kind="internal",
                    source_module="api_automation",
                    business_key=f"api:report:run:{run.id}",
                    metadata={"plan_id": plan.id, "run_id": run.id},
                ),
                report_input,
                output_dir,
                f"plan_{plan.id}_run_{run.id}",
            )
            generated_summary = generated.get("summary") or {}
            summary = {
                **generated_summary,
                "stage": "completed",
                "scenario_completed": len(scenarios),
                "progress": 100,
            }
            status = "passed" if generated_summary.get("status") == "PASSED" else "failed"
            run.status = status
            run.summary = summary
            run.logs = scenario_payloads
            run.finished_at = ended_at
            report = AutomationApiReport(
                project_id=run.project_id,
                run_id=run.id,
                scenario_id=None,
                plan_id=plan.id,
                title=f"{plan.name} 娴嬭瘯鎶ュ憡",
                content=generated.get("content") or "",
                summary=summary,
            )
            db.add(report)
            plan.status = status
            plan.last_run_id = run.id
            await db.commit()
        except Exception as exc:
            plan.status = "failed"
            run.status = "failed"
            run.summary = {**(run.summary or {}), "stage": "failed", "error": str(exc)}
            run.finished_at = beijing_now_naive()
            await db.commit()

@router.post("/test-plans/{plan_id}/run", status_code=201)
async def run_test_plan(
    plan_id: int,
    payload: DebugIn,
    background_tasks: BackgroundTasks,
    response: Response,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, member = ctx
    plan = await _get_test_plan(db, project.id, plan_id)
    scenarios = await _load_plan_scenarios(db, project.id, plan.scenario_ids or [])
    if not scenarios:
        raise HTTPException(400, "测试计划至少需要关联一个场景")
    await _ensure_project_run_capacity(db, project.id)
    active_run = await _active_automation_run(db, project.id, plan_id=plan.id)
    if active_run is not None:
        raise HTTPException(409, detail=_run_conflict_detail(active_run))
    environment = await _get_environment(db, project.id, payload.environment_id)
    if payload.async_execute:
        run = AutomationApiRun(
            project_id=project.id,
            plan_id=plan.id,
            scenario_id=None,
            environment_id=environment.id if environment else None,
            status="queued",
            summary={
                "stage": "queued",
                "scenario_total": len(scenarios),
                "scenario_completed": 0,
                "progress": 0,
                "retry_count": payload.retry_count,
                "executed_by": getattr(member, "role", "") or "",
            },
            logs=[],
        )
        db.add(run)
        plan.status = "running"
        await db.commit()
        await db.refresh(run)
        background_tasks.add_task(_run_test_plan_task, run.id)
        response.status_code = 202
        return run_out(run)
    started_at = beijing_now_naive()
    plan.status = "running"
    run = AutomationApiRun(
        project_id=project.id,
        plan_id=plan.id,
        scenario_id=None,
        environment_id=environment.id if environment else None,
        status="running",
        summary={},
        logs=[],
    )
    db.add(run)
    await db.flush()

    scenario_payloads = []
    for scenario in scenarios:
        results, scenario_summary, _status = await _execute_scenario_results(db, project.id, scenario, environment)
        scenario_payloads.append(scenario_report_payload(scenario, results, scenario_summary))

    ended_at = beijing_now_naive()
    report_input = build_report_input(
        plan.id,
        plan.name,
        run.id,
        scenario_payloads,
        started_at,
        ended_at,
        executed_by=getattr(member, "role", "") or "",
    )
    output_dir = artifact_paths.api_artifacts_root() / f"project-{project.id}" / "test-plan-reports" / f"run-{run.id}"
    generated = await generate_api_test_plan_report_tracked(
        SkillInvocationContext(
            project_id=project.id,
            skill_name="api-test-report-generator",
            skill_source="automation",
            caller_type="system",
            invocation_kind="internal",
            source_module="api_automation",
            business_key=f"api:report:run:{run.id}",
            metadata={"plan_id": plan.id, "run_id": run.id},
        ),
        report_input,
        output_dir,
        f"plan_{plan.id}_run_{run.id}",
    )
    summary = generated.get("summary") or {}
    status = "passed" if summary.get("status") == "PASSED" else "failed"
    run.status = status
    run.summary = summary
    run.logs = scenario_payloads
    run.finished_at = ended_at
    report = AutomationApiReport(
        project_id=project.id,
        run_id=run.id,
        scenario_id=None,
        plan_id=plan.id,
        title=f"{plan.name} 测试报告",
        content=generated.get("content") or "",
        summary=summary,
    )
    db.add(report)
    await db.flush()
    plan.status = status
    plan.last_run_id = run.id
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)


@router.get("/scenarios")
async def list_scenarios(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    rows = await db.execute(
        select(AutomationApiScenario, func.count(AutomationApiInterface.id))
        .outerjoin(AutomationApiInterface, AutomationApiInterface.scenario_id == AutomationApiScenario.id)
        .where(AutomationApiScenario.project_id == project.id)
        .group_by(AutomationApiScenario.id)
        .order_by(AutomationApiScenario.id.desc())
    )
    return [scenario_out(scenario, count) for scenario, count in rows.all()]


async def _latest_run_summary_for_scenario(db: AsyncSession, scenario_id: int) -> dict | None:
    row = (
        await db.execute(
            select(
                AutomationApiRun.id,
                AutomationApiRun.project_id,
                AutomationApiRun.scenario_id,
                AutomationApiRun.plan_id,
                AutomationApiRun.environment_id,
                AutomationApiRun.status,
                AutomationApiRun.summary,
                AutomationApiRun.started_at,
                AutomationApiRun.finished_at,
                AutomationApiReport.id.label("report_id"),
                AutomationApiReport.title.label("report_title"),
                AutomationApiReport.summary.label("report_summary"),
                AutomationApiReport.created_at.label("report_created_at"),
            )
            .outerjoin(AutomationApiReport, AutomationApiReport.run_id == AutomationApiRun.id)
            .where(AutomationApiRun.scenario_id == scenario_id)
            .order_by(AutomationApiRun.id.desc())
            .limit(1)
        )
    ).mappings().first()
    if row is None:
        return None
    data = {
        "id": row["id"],
        "project_id": row["project_id"],
        "scenario_id": row["scenario_id"],
        "plan_id": row["plan_id"],
        "environment_id": row["environment_id"],
        "status": row["status"],
        "summary": row["summary"] or {},
        "started_at": row["started_at"],
        "finished_at": row["finished_at"],
    }
    if row["report_id"] is not None:
        data["report"] = {
            "id": row["report_id"],
            "project_id": row["project_id"],
            "run_id": row["id"],
            "scenario_id": row["scenario_id"],
            "plan_id": row["plan_id"],
            "title": row["report_title"],
            "summary": row["report_summary"] or {},
            "created_at": row["report_created_at"],
        }
    return data


@router.get("/scenarios/{scenario_id}")
async def get_scenario_detail(
    scenario_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    interface_count = await db.scalar(
        select(func.count(AutomationApiInterface.id)).where(AutomationApiInterface.scenario_id == scenario.id)
    )
    data = scenario_out(scenario, int(interface_count or 0))
    data["latest_run_summary"] = await _latest_run_summary_for_scenario(db, scenario.id)
    return data


@router.get("/scenarios/{scenario_id}/runs")
async def list_scenario_runs(
    scenario_id: int,
    include_logs: bool = True,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    rows = (
        await db.execute(
            select(AutomationApiRun, AutomationApiReport)
            .outerjoin(AutomationApiReport, AutomationApiReport.run_id == AutomationApiRun.id)
            .where(AutomationApiRun.scenario_id == scenario.id)
            .order_by(AutomationApiRun.id.desc())
        )
    ).all()
    serializer = run_out if include_logs else run_summary_out
    return [serializer(run, report) for run, report in rows]


@router.get("/scenarios/{scenario_id}/runs/{run_id}")
async def get_scenario_run(
    scenario_id: int,
    run_id: int,
    include_logs: bool = False,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    await _get_scenario(db, project.id, scenario_id)
    query = select(AutomationApiRun, AutomationApiReport).outerjoin(
        AutomationApiReport, AutomationApiReport.run_id == AutomationApiRun.id
    )
    if not include_logs:
        query = query.options(defer(AutomationApiRun.logs))
    row = (
        await db.execute(
            query.where(
                AutomationApiRun.id == run_id,
                AutomationApiRun.project_id == project.id,
                AutomationApiRun.scenario_id == scenario_id,
            )
        )
    ).first()
    if row is None:
        raise HTTPException(404, "杩愯璁板綍涓嶅瓨鍦?")
    run, report = row
    return run_out(run, report, include_logs=include_logs)

@router.get("/runs/{run_id}")
async def get_automation_run(
    run_id: int,
    include_logs: bool = False,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    query = select(AutomationApiRun, AutomationApiReport).outerjoin(
        AutomationApiReport, AutomationApiReport.run_id == AutomationApiRun.id
    )
    if not include_logs:
        query = query.options(defer(AutomationApiRun.logs))
    row = (
        await db.execute(
            query.where(AutomationApiRun.id == run_id, AutomationApiRun.project_id == project.id)
        )
    ).first()
    if row is None:
        raise HTTPException(404, "杩愯璁板綍涓嶅瓨鍦?")
    run, report = row
    return run_out(run, report, include_logs=include_logs)

@router.post("/runs/{run_id}/cancel")
async def cancel_automation_run(
    run_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    run = await db.scalar(
        select(AutomationApiRun).where(
            AutomationApiRun.id == run_id,
            AutomationApiRun.project_id == project.id,
        )
    )
    if run is None:
        raise HTTPException(404, "杩愯璁板綍涓嶅瓨鍦?")
    if run.status not in {"queued", "running"}:
        raise HTTPException(409, detail={"code": "run_not_cancellable", "message": "当前运行已经结束"})
    run.status = "cancelled"
    run.finished_at = beijing_now_naive()
    run.summary = {**(run.summary or {}), "stage": "cancelled", "cancel_requested": True}
    if run.scenario_id is not None:
        scenario = await db.get(AutomationApiScenario, run.scenario_id)
        if scenario is not None and scenario.project_id == project.id:
            scenario.status = "cancelled"
    if run.plan_id is not None:
        plan = await db.get(AutomationApiTestPlan, run.plan_id)
        if plan is not None and plan.project_id == project.id:
            plan.status = "cancelled"
    await db.commit()
    report = await db.scalar(select(AutomationApiReport).where(AutomationApiReport.run_id == run.id))
    return run_out(run, report)

@router.delete("/scenarios/{scenario_id}", status_code=204)
async def delete_scenario(
    scenario_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    storage = _automation_storage_dir(project.id, scenario.id)
    runs = (
        await db.execute(select(AutomationApiRun).where(AutomationApiRun.scenario_id == scenario.id))
    ).scalars().all()
    for run in runs:
        await db.delete(run)
    reports = (
        await db.execute(select(AutomationApiReport).where(AutomationApiReport.scenario_id == scenario.id))
    ).scalars().all()
    for report in reports:
        await db.delete(report)
    await db.delete(scenario)
    await db.commit()
    if storage.exists():
        shutil.rmtree(storage, ignore_errors=True)
    return None


@router.post("/environments", status_code=201)
async def create_environment(
    payload: EnvironmentIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    if payload.is_default:
        existing = await db.execute(
            select(AutomationApiEnvironment).where(AutomationApiEnvironment.project_id == project.id)
        )
        for environment in existing.scalars().all():
            environment.is_default = False
    environment = AutomationApiEnvironment(
        project_id=project.id,
        name=payload.name,
        base_url=payload.base_url,
        description=payload.description,
        variables=_environment_variables_with_base_url(payload.variables, payload.base_url),
        is_default=payload.is_default,
    )
    db.add(environment)
    await db.commit()
    await db.refresh(environment)
    return environment_out(environment)


@router.get("/environments")
async def list_environments(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationApiEnvironment)
        .where(AutomationApiEnvironment.project_id == project.id)
        .order_by(AutomationApiEnvironment.id.desc())
    )
    return [environment_out(environment) for environment in result.scalars().all()]


@router.patch("/environments/{environment_id}")
async def patch_environment(
    environment_id: int,
    payload: EnvironmentPatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    environment = await _get_environment(db, project.id, environment_id)
    if environment is None:
        raise HTTPException(403, "禁止访问")
    fields = payload.model_dump(exclude_unset=True)
    if fields.get("is_default"):
        existing = await db.execute(
            select(AutomationApiEnvironment).where(AutomationApiEnvironment.project_id == project.id)
        )
        for row in existing.scalars().all():
            if row.id != environment.id:
                row.is_default = False
    for key in ("name", "base_url", "description", "is_default"):
        if key in fields:
            setattr(environment, key, fields[key])
    if "variables" in fields or "base_url" in fields:
        environment.variables = _environment_variables_with_base_url(
            fields.get("variables", environment.variables or {}),
            environment.base_url or "",
        )
    await db.commit()
    await db.refresh(environment)
    return environment_out(environment)


@router.delete("/environments/{environment_id}", status_code=204)
async def delete_environment(
    environment_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    environment = await _get_environment(db, project.id, environment_id)
    if environment is None:
        raise HTTPException(403, "禁止访问")
    await db.delete(environment)
    await db.commit()
    return None


@router.post("/scenarios/{scenario_id}/interfaces", status_code=201)
async def create_interface(
    scenario_id: int,
    payload: InterfaceIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    count = await db.scalar(
        select(func.count(AutomationApiInterface.id)).where(
            AutomationApiInterface.scenario_id == scenario.id
        )
    )
    data = payload.model_dump()
    data["method"] = _normalize_asset_method(data.get("method"))
    data["path"] = _normalize_asset_path(data.get("path"), data.get("url"))
    asset = await _bind_interface_asset(db, project.id, scenario.module or "", data)
    interface = AutomationApiInterface(
        scenario_id=scenario.id,
        asset_id=asset.id,
        asset_version=asset.latest_version,
        name=payload.name,
        method=data["method"],
        path=data["path"],
        url=payload.url,
        scheme=payload.scheme,
        host=payload.host,
        path_with_query=payload.path_with_query,
        headers=payload.headers,
        request_params=payload.request_params,
        body=payload.body,
        assertions=payload.assertions,
        wait_assertion=payload.wait_assertion,
        parameter_extractors=payload.parameter_extractors,
        ai_assertion_params=payload.ai_assertion_params,
        position=int(count or 0),
    )
    db.add(interface)
    await db.commit()
    await db.refresh(interface)
    return interface_out(interface, asset)


@router.get("/scenarios/{scenario_id}/interfaces")
async def list_interfaces(
    scenario_id: int,
    summary: bool = False,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    if summary:
        result = await db.execute(_interface_summary_statement(project.id, scenario_id))
        rows = result.mappings().all()
        if not rows:
            scenario_exists = await db.scalar(
                select(AutomationApiScenario.id).where(
                    AutomationApiScenario.id == scenario_id,
                    AutomationApiScenario.project_id == project.id,
                )
            )
            if scenario_exists is None:
                raise HTTPException(403, "禁止访问")
        # 只查轻量字段，避免加载完整 logs(可达数 MB)。
        latest_run = (
            await db.execute(
                select(
                    AutomationApiRun.id,
                    AutomationApiRun.status,
                    AutomationApiRun.summary,
                    AutomationApiRun.finished_at,
                    AutomationApiRun.started_at,
                )
                .where(
                    AutomationApiRun.project_id == project.id,
                    AutomationApiRun.scenario_id == scenario_id,
                )
                .order_by(AutomationApiRun.id.desc())
                .limit(1)
            )
        ).first()
        latest_run_status = latest_run.status if latest_run is not None else None
        logs_by_interface = (
            {
                int(interface_id): entry
                for interface_id, entry in ((latest_run.summary or {}).get("interface_status") or {}).items()
                if entry is not None
            }
            if latest_run is not None
            else {}
        )
        return [
            _interface_summary_row_out(
                row,
                latest_run=latest_run,
                latest_log=logs_by_interface.get(int(row["id"])),
            )
            for row in rows
        ]

    scenario = await _get_scenario(db, project.id, scenario_id)
    result = await db.execute(
        select(AutomationApiInterface)
        .where(AutomationApiInterface.scenario_id == scenario.id)
        .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
    )
    interfaces = result.scalars().all()
    assets = await _asset_map_for_interfaces(db, interfaces)
    return [interface_out(interface, assets.get(interface.asset_id)) for interface in interfaces]


@router.post("/scenarios/{scenario_id}/variableize")
async def variableize_scenario(
    scenario_id: int,
    payload: VariableizeIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    environment = await _get_environment(db, project.id, payload.environment_id)
    if environment is None:
        raise HTTPException(400, "请选择环境")
    interfaces = (
        await db.execute(
            select(AutomationApiInterface)
            .where(AutomationApiInterface.scenario_id == scenario.id)
            .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
        )
    ).scalars().all()
    if payload.apply:
        patches, replacements = apply_variableization(interfaces, environment)
        await db.commit()
    else:
        patches, replacements = preview_variableization(interfaces, environment)
    return variableization_response(patches, replacements, applied=payload.apply)


@router.get("/interfaces/{interface_id}")
async def get_interface_detail(
    interface_id: int,
    include_debug: bool = False,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    if include_debug:
        interface = await _get_interface(db, project.id, interface_id)
    else:
        # 默认不加载 debug_result / ai_error_analysis（可能达数百 KB），按需传 include_debug=1。
        interface = await db.scalar(
            select(AutomationApiInterface)
            .join(AutomationApiScenario, AutomationApiScenario.id == AutomationApiInterface.scenario_id)
            .where(
                AutomationApiInterface.id == interface_id,
                AutomationApiScenario.project_id == project.id,
            )
            .options(
                defer(AutomationApiInterface.debug_result),
                defer(AutomationApiInterface.ai_error_analysis),
            )
        )
        if interface is None:
            raise HTTPException(403, "禁止访问")
    # interface_out 只用到资产标识列，不必加载 request/response schema（可达数百 KB）。
    asset = None
    if interface.asset_id is not None:
        asset = await db.scalar(
            select(ApiAsset)
            .where(ApiAsset.id == interface.asset_id, ApiAsset.project_id == project.id)
            .options(
                defer(ApiAsset.request_schema),
                defer(ApiAsset.response_schema),
            )
        )
    return interface_out(interface, asset, include_debug=include_debug)


@router.post("/interfaces/{interface_id}/variableize")
async def variableize_interface(
    interface_id: int,
    payload: VariableizeIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    interface = await _get_interface(db, project.id, interface_id)
    environment = await _get_environment(db, project.id, payload.environment_id)
    if environment is None:
        raise HTTPException(400, "请选择环境")
    if payload.apply:
        patches, replacements = apply_variableization([interface], environment)
        await db.commit()
    else:
        patches, replacements = preview_variableization([interface], environment)
    return variableization_response(patches, replacements, applied=payload.apply)


@router.patch("/interfaces/{interface_id}")
async def patch_interface(
    interface_id: int,
    payload: InterfacePatch,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    interface = await _get_interface(db, project.id, interface_id)
    fields = payload.model_dump(exclude_unset=True)
    for key, value in fields.items():
        if key == "method" and value:
            value = _normalize_asset_method(value)
        if key == "path" and value:
            value = _normalize_asset_path(value, fields.get("url") or interface.url)
        setattr(interface, key, value)
    if ({"method", "path"} & set(fields)) or not interface.asset_id:
        scenario = await db.get(AutomationApiScenario, interface.scenario_id)
        data = {
            "name": interface.name,
            "method": interface.method,
            "path": interface.path,
            "url": interface.url or "",
            "headers": interface.headers or {},
            "request_params": interface.request_params or {},
            "body": interface.body,
        }
        asset = await _bind_interface_asset(db, project.id, scenario.module if scenario else "", data)
        interface.asset_id = asset.id
        interface.asset_version = asset.latest_version
    else:
        asset = await db.get(ApiAsset, interface.asset_id) if interface.asset_id else None
    await db.commit()
    await db.refresh(interface)
    return interface_out(interface, asset)


@router.delete("/interfaces/{interface_id}", status_code=204)
async def delete_interface(
    interface_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    interface = await _get_interface(db, project.id, interface_id)
    await db.delete(interface)
    await db.commit()
    return None


@router.get("/scenarios/{scenario_id}/artifacts/{kind}")
async def get_scenario_artifact(
    scenario_id: int,
    kind: str,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    if kind == "md":
        path = scenario.parsed_md_path
        if not path:
            raise HTTPException(404, "Markdown 文件不存在")
        return PlainTextResponse(artifact_paths.resolve_artifact_path(path).read_text(encoding="utf-8"))
    if kind == "json":
        path = scenario.parsed_json_path
        if not path:
            raise HTTPException(404, "JSON 文件不存在")
        return FileResponse(artifact_paths.resolve_artifact_path(path), media_type="application/json", filename="interfaces.json")
    raise HTTPException(404, "文件不存在")


@router.post("/scenarios/{scenario_id}/preflight")
async def preflight_scenario(
    scenario_id: int,
    payload: DebugIn,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    environment = await _get_scenario_environment(db, project.id, scenario_id, payload.environment_id)
    interfaces = (
        await db.execute(
            select(AutomationApiInterface)
            .where(AutomationApiInterface.scenario_id == scenario.id)
            .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
        )
    ).scalars().all()
    assets = await _asset_map_for_interfaces(db, interfaces)
    effective_interfaces = [
        _effective_interface_from_asset(interface, assets.get(interface.asset_id))
        for interface in interfaces
    ]
    result = preflight_interfaces(effective_interfaces, environment, scenario.variables or {})
    result["environment_id"] = environment.id if environment else None
    result["environment_name"] = environment.name if environment else ""
    return result

@router.post("/scenarios/{scenario_id}/debug", status_code=201)
async def debug_scenario(
    scenario_id: int,
    payload: DebugIn,
    background_tasks: BackgroundTasks,
    response: Response,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    started = time.perf_counter()
    project, _member = ctx
    scenario = await _get_scenario(db, project.id, scenario_id)
    await _ensure_project_run_capacity(db, project.id)
    active_run = await _active_automation_run(db, project.id, scenario_id=scenario.id)
    if active_run is not None:
        raise HTTPException(409, detail=_run_conflict_detail(active_run))
    environment = await _get_scenario_environment(db, project.id, scenario_id, payload.environment_id)
    interfaces = (
        await db.execute(
            select(AutomationApiInterface)
            .where(AutomationApiInterface.scenario_id == scenario.id)
            .order_by(AutomationApiInterface.position, AutomationApiInterface.id)
        )
    ).scalars().all()
    interface_ids = None
    if payload.failed_only:
        interface_ids = await _failed_interface_ids_for_run(
            db, project.id, scenario.id, payload.rerun_run_id
        )
        if not interface_ids:
            raise HTTPException(422, "娌℃湁鍙噸璺戠殑澶辫触鎺ュ彛")
    assets_for_preflight = await _asset_map_for_interfaces(db, interfaces)
    effective_interfaces = [
        _effective_interface_from_asset(interface, assets_for_preflight.get(interface.asset_id))
        for interface in interfaces
        if interface_ids is None or interface.id in interface_ids
    ]
    preflight = preflight_interfaces(effective_interfaces, environment, scenario.variables or {})
    if preflight["status"] == "blocked":
        raise HTTPException(
            status_code=422,
            detail={
                "code": "api_preflight_blocked",
                "message": "接口执行前检查未通过",
                "preflight": preflight,
            },
        )
    if payload.async_execute:
        selected_interfaces = [
            interface for interface in interfaces
            if interface_ids is None or interface.id in interface_ids
        ]
        run = AutomationApiRun(
            project_id=project.id,
            scenario_id=scenario.id,
            environment_id=environment.id if environment else None,
            status="queued",
            summary={
                "stage": "queued",
                "total": len(selected_interfaces),
                "completed": 0,
                "progress": 0,
                "passed": 0,
                "failed": 0,
                "retry_count": payload.retry_count,
                "rerun_of": payload.rerun_run_id,
                "failed_only": payload.failed_only,
                "interface_ids": sorted(interface_ids) if interface_ids is not None else [],
                "preflight": {
                    "status": preflight["status"],
                    "total": preflight["total"],
                    "blocking_count": len(preflight["blocking_issues"]),
                },
            },
            logs=[],
        )
        db.add(run)
        scenario.status = "debug_running"
        for interface in selected_interfaces:
            interface.debug_status = "running"
            interface.debug_result = {}
            interface.ai_error_analysis = ""
        await db.commit()
        await db.refresh(run)
        background_tasks.add_task(_run_debug_task, run.id)
        response.status_code = 202
        return run_out(run)
    scenario.status = "debug_running"
    scenario_variables = dict(scenario.variables or {})
    for interface in interfaces:
        if interface_ids is not None and interface.id not in interface_ids:
            continue
        interface.debug_status = "running"
        interface.debug_result = {}
        interface.ai_error_analysis = ""
    await db.commit()

    assets = await _prepare_execution_assets(
        db, project.id, scenario.module or "", interfaces
    )
    prepare_ms = int((time.perf_counter() - started) * 1000)
    results = await _execute_prepared_interfaces(
        db,
        project.id,
        interfaces,
        assets,
        environment,
        scenario_variables,
        retry_count=payload.retry_count,
        interface_ids=interface_ids,
    )
    passed = sum(1 for result in results if result["passed"])
    request_ms = sum(int(result.get("elapsed_ms") or 0) for result in results)
    # 每接口轻量状态：供场景接口列表(summary)快速读取，避免每次加载完整 logs。
    interface_status = {
        str(result.get("interface_id")): {
            "passed": bool(result.get("passed")),
            "status_code": result.get("status_code"),
        }
        for result in results
        if result.get("interface_id") is not None
    }
    summary = {
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "retry_count": payload.retry_count,
        "rerun_of": payload.rerun_run_id,
        "failed_only": payload.failed_only,
        "environment_id": environment.id if environment else None,
        "variable_snapshot": redact_sensitive(template_variables_for(environment, scenario_variables)),
        "preflight": {
            "status": preflight["status"],
            "total": preflight["total"],
            "blocking_count": len(preflight["blocking_issues"]),
        },
        "prepare_ms": prepare_ms,
        "request_ms": request_ms,
        "persist_ms": 0,
        "total_ms": int((time.perf_counter() - started) * 1000),
        "interface_status": interface_status,
    }
    status = "passed" if summary["failed"] == 0 else "failed"
    scenario.status = "debug_passed" if status == "passed" else "debug_failed"
    scenario.variables = scenario_variables
    run = AutomationApiRun(
        project_id=project.id,
        scenario_id=scenario.id,
        environment_id=environment.id if environment else None,
        status=status,
        summary=summary,
        logs=results,
        finished_at=beijing_now_naive(),
    )
    db.add(run)
    await db.flush()
    report = AutomationApiReport(
        project_id=project.id,
        run_id=run.id,
        scenario_id=scenario.id,
        title=f"{scenario.name} 调试报告",
        content=build_api_report(scenario.name, results, summary),
        summary=summary,
    )
    db.add(report)
    persist_started = time.perf_counter()
    await db.commit()
    persist_ms = int((time.perf_counter() - persist_started) * 1000)
    total_ms = int((time.perf_counter() - started) * 1000)
    summary = {**summary, "persist_ms": persist_ms, "total_ms": total_ms}
    run.summary = summary
    report.summary = summary
    await db.commit()
    await db.refresh(run)
    await db.refresh(report)
    return run_out(run, report)


@router.get("/reports")
async def list_reports(
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(_api_report_summary_statement(project.id))
    return [_api_report_summary_row_out(row) for row in result.mappings().all()]


@router.get("/reports/{report_id}")
async def get_report_detail(
    report_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    report = await db.scalar(
        select(AutomationApiReport).where(
            AutomationApiReport.id == report_id,
            AutomationApiReport.project_id == project.id,
        )
    )
    if report is None:
        raise HTTPException(404, "报告不存在")
    run = await db.scalar(
        select(AutomationApiRun).where(
            AutomationApiRun.id == report.run_id,
            AutomationApiRun.project_id == project.id,
        )
    )
    return report_out(report, run)

@router.delete("/reports/{report_id}", status_code=204)
async def delete_report(
    report_id: int,
    db: AsyncSession = Depends(get_session),
    ctx: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    project, _member = ctx
    result = await db.execute(
        select(AutomationApiReport).where(
            AutomationApiReport.id == report_id,
            AutomationApiReport.project_id == project.id,
        )
    )
    report = result.scalars().first()
    if report is None:
        raise HTTPException(404, "报告不存在")
    await db.delete(report)
    await db.commit()
    return None
