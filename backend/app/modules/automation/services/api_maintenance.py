from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApiAsset,
    AutomationApiInterface,
    AutomationApiScenario,
    ModelConfig,
)
from app.modules.automation.services.har_parser import module_skill_path
from app.services.provider import ProviderError, get_client
from app.services.skill_usage_service import SkillInvocationContext, finish_failure, finish_success, start_invocation


def parse_json_object(content: str) -> dict[str, Any]:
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
        raise ValueError("AI repair response must be a JSON object")
    return parsed


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _path_leaf(path: str) -> str:
    return str(path or "").replace("[", ".").replace("]", "").split(".")[-1]


def _jsonpath_from_flat_path(path: str) -> str:
    parts = [part for part in str(path or "").split(".") if part and part not in {"body", "content"}]
    return "$." + ".".join(parts) if parts else "$"


def _choose_replacement(removed_path: str, added_paths: list[str]) -> str | None:
    if not added_paths:
        return None
    removed_parent = ".".join(str(removed_path).split(".")[:-1])
    same_parent = [path for path in added_paths if ".".join(str(path).split(".")[:-1]) == removed_parent]
    if same_parent:
        return same_parent[0]
    removed_leaf = _path_leaf(removed_path).lower()
    for path in added_paths:
        if _path_leaf(path).lower() == removed_leaf:
            return path
    return added_paths[0]


def _replace_json_path(value: str, replacements: dict[str, str]) -> str:
    next_value = str(value or "")
    for old_path, new_path in replacements.items():
        old_json_path = _jsonpath_from_flat_path(old_path)
        new_json_path = _jsonpath_from_flat_path(new_path)
        next_value = next_value.replace(old_json_path, new_json_path)
    return next_value


def _patch_paths(rows: Any, replacements: dict[str, str]) -> list[dict[str, Any]]:
    patched: list[dict[str, Any]] = []
    changed = False
    for row in _as_list(rows):
        if not isinstance(row, dict):
            continue
        next_row = dict(row)
        for key in ("path", "json_path"):
            if next_row.get(key):
                next_value = _replace_json_path(str(next_row[key]), replacements)
                if next_value != next_row[key]:
                    next_row[key] = next_value
                    changed = True
        patched.append(next_row)
    return patched if changed else _as_list(rows)


def _request_query_defaults(request_schema: dict[str, Any]) -> dict[str, Any]:
    query = request_schema.get("query")
    defaults: dict[str, Any] = {}
    if isinstance(query, dict):
        for key, value in query.items():
            defaults[str(key)] = value.get("default", "") if isinstance(value, dict) else value
    elif isinstance(query, list):
        for item in query:
            if isinstance(item, dict) and item.get("name"):
                defaults[str(item["name"])] = item.get("default", item.get("value", ""))
    return defaults


def deterministic_repair_suggestions(
    asset: ApiAsset,
    analysis: dict[str, Any],
    interfaces: list[AutomationApiInterface],
) -> list[dict[str, Any]]:
    diff = analysis.get("diff") or {}
    response_diff = diff.get("response_schema") or {}
    request_schema = asset.request_schema or {}
    replacements = {
        removed: added
        for removed in response_diff.get("removed", []) or []
        for added in [_choose_replacement(removed, response_diff.get("added", []) or [])]
        if added
    }
    request_defaults = _request_query_defaults(request_schema)
    suggestions: list[dict[str, Any]] = []
    for interface in interfaces:
        patch: dict[str, Any] = {}
        reasons: list[str] = []
        assertions = _patch_paths(interface.assertions or [], replacements)
        extractors = _patch_paths(interface.parameter_extractors or [], replacements)
        ai_params = dict(interface.ai_assertion_params or {})
        if ai_params:
            for key in ("path", "json_path"):
                if ai_params.get(key):
                    ai_params[key] = _replace_json_path(str(ai_params[key]), replacements)
        if assertions != (interface.assertions or []):
            patch["assertions"] = assertions
            reasons.append("响应字段变化，已调整断言 JSONPath")
        if extractors != (interface.parameter_extractors or []):
            patch["parameter_extractors"] = extractors
            reasons.append("响应字段变化，已调整参数提取 JSONPath")
        if ai_params != (interface.ai_assertion_params or {}):
            patch["ai_assertion_params"] = ai_params
            reasons.append("响应字段变化，已调整 AI 断言参数路径")
        if request_defaults:
            merged_params = {**request_defaults, **(interface.request_params or {})}
            if merged_params != (interface.request_params or {}):
                patch["request_params"] = merged_params
                reasons.append("请求参数定义变化，已补充新增参数默认值")
        if not patch:
            continue
        suggestions.append(
            {
                "id": f"interface-{interface.id}",
                "scenario_id": interface.scenario_id,
                "interface_id": interface.id,
                "interface_name": interface.name,
                "reason": "；".join(reasons),
                "before": {
                    "request_params": interface.request_params or {},
                    "assertions": interface.assertions or [],
                    "parameter_extractors": interface.parameter_extractors or [],
                    "ai_assertion_params": interface.ai_assertion_params or {},
                },
                "patch": patch,
            }
        )
    return suggestions


async def _default_model_config(db: AsyncSession, project_id: int) -> ModelConfig | None:
    return (
        await db.execute(
            select(ModelConfig)
            .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
            .order_by(ModelConfig.id.desc())
        )
    ).scalars().first()


def _skill_text(name: str) -> str:
    path = module_skill_path(name, domain="api")
    return path.read_text(encoding="utf-8") if path.exists() else ""


async def _complete_with_tracked_skills(
    project_id: int,
    skill_names: list[str],
    asset_id: int | None,
    operation,
) -> str:
    invocation_ids = []
    for skill_name in skill_names:
        invocation_ids.append(
            await start_invocation(
                SkillInvocationContext(
                    project_id=project_id,
                    skill_name=skill_name,
                    skill_source="automation",
                    caller_type="system",
                    invocation_kind="internal",
                    source_module="api_automation",
                    business_key=f"api:maintenance:{asset_id or 0}:{skill_name}",
                    metadata={"asset_id": asset_id, "skill_group": "api_maintenance"},
                )
            )
        )
    try:
        content = await operation()
    except Exception as exc:
        for invocation_id in invocation_ids:
            await finish_failure(invocation_id, exc)
        raise
    for invocation_id in invocation_ids:
        await finish_success(invocation_id, {"skill_group": "api_maintenance"})
    return content


async def generate_repair_suggestions(
    db: AsyncSession,
    project_id: int,
    asset: ApiAsset,
    analysis: dict[str, Any],
    interfaces: list[AutomationApiInterface],
) -> dict[str, Any]:
    fallback = deterministic_repair_suggestions(asset, analysis, interfaces)
    config = await _default_model_config(db, project_id)
    if config is None:
        return {"source": "deterministic", "suggestions": fallback}
    context = {
        "asset": {
            "id": asset.id,
            "name": asset.name,
            "method": asset.method,
            "path": asset.path,
            "request_schema": asset.request_schema or {},
            "response_schema": asset.response_schema or {},
        },
        "analysis": analysis,
        "interfaces": [
            {
                "id": interface.id,
                "scenario_id": interface.scenario_id,
                "name": interface.name,
                "request_params": interface.request_params or {},
                "headers": interface.headers or {},
                "body": interface.body,
                "assertions": interface.assertions or [],
                "parameter_extractors": interface.parameter_extractors or [],
                "ai_assertion_params": interface.ai_assertion_params or {},
            }
            for interface in interfaces
        ],
        "fallback_suggestions": fallback,
    }
    messages = [
        {
            "role": "system",
            "content": (
                _skill_text("api-asset-diff-analyzer")
                + "\n"
                + _skill_text("api-scenario-impact-analyzer")
                + "\n"
                + _skill_text("api-scenario-repair-assistant")
                + "\nReturn only JSON: {\"suggestions\": [{\"id\":\"...\", \"interface_id\": 1, "
                "\"reason\":\"...\", \"patch\": {}}]}."
            ),
        },
        {"role": "user", "content": json.dumps(context, ensure_ascii=False, default=str)},
    ]
    try:
        content = await _complete_with_tracked_skills(
            project_id,
            ["api-asset-diff-analyzer", "api-scenario-impact-analyzer", "api-scenario-repair-assistant"],
            getattr(asset, "id", None),
            lambda: get_client(config).complete(messages, max_tokens=2500),
        )
        parsed = parse_json_object(content)
        suggestions = parsed.get("suggestions")
        if not isinstance(suggestions, list):
            return {"source": "deterministic", "suggestions": fallback}
        return {"source": "ai", "model": config.model, "suggestions": suggestions}
    except (ProviderError, json.JSONDecodeError, TypeError, ValueError):
        return {"source": "deterministic", "suggestions": fallback}


async def impacted_automation_interfaces(
    db: AsyncSession,
    project_id: int,
    asset_id: int,
) -> list[AutomationApiInterface]:
    rows = await db.scalars(
        select(AutomationApiInterface)
        .join(AutomationApiScenario, AutomationApiScenario.id == AutomationApiInterface.scenario_id)
        .where(
            AutomationApiScenario.project_id == project_id,
            AutomationApiInterface.asset_id == asset_id,
        )
        .order_by(AutomationApiScenario.id, AutomationApiInterface.position, AutomationApiInterface.id)
    )
    return rows.all()
