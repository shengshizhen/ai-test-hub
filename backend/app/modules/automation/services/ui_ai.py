from __future__ import annotations

import json
import re
from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelConfig
from app.services.provider import ProviderError, get_client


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
        raise ValueError("AI assertion response must be a JSON object")
    return parsed


def _latest_report(reports: list[Mapping[str, Any]]) -> Mapping[str, Any]:
    return reports[-1] if reports else {}


def _post_assertion_config(plan: Mapping[str, Any], runner_result: Mapping[str, Any]) -> dict[str, Any]:
    plan_config = dict(plan.get("post_assertion") or {})
    runner_config = dict(runner_result.get("post_assertion") or {})
    assertion = (
        plan_config.get("assertion_description")
        or runner_config.get("assertion")
        or runner_config.get("assertion_description")
        or ""
    )
    return {
        **runner_config,
        **plan_config,
        "enabled": bool(plan_config.get("enabled", runner_config.get("enabled"))),
        "assertion_description": str(assertion).strip(),
    }


def _assertion_context(
    assertion: str,
    plan: Mapping[str, Any],
    runner_result: Mapping[str, Any],
) -> dict[str, Any]:
    reports = runner_result.get("reports") if isinstance(runner_result.get("reports"), list) else []
    artifacts = runner_result.get("artifacts") if isinstance(runner_result.get("artifacts"), Mapping) else {}
    pytest_result = runner_result.get("pytest") if isinstance(runner_result.get("pytest"), Mapping) else {}
    report = _latest_report(reports)
    return {
        "assertion": assertion,
        "case": plan.get("case") or {},
        "pytest": {
            "returncode": pytest_result.get("returncode"),
            "duration_ms": pytest_result.get("duration_ms"),
        },
        "execution_report": {
            "case_name": report.get("case_name"),
            "status": report.get("status"),
            "summary": report.get("summary"),
            "steps": (report.get("steps") or [])[-20:],
            "final_url": report.get("final_url"),
            "final_title": report.get("final_title"),
            "final_page_text": report.get("final_page_text"),
        },
        "artifacts": {
            "screenshots": (artifacts.get("screenshots") or [])[-5:],
            "videos": (artifacts.get("videos") or [])[-3:],
            "traces": (artifacts.get("traces") or [])[-3:],
        },
    }


async def _default_model_config(db: AsyncSession, project_id: int) -> ModelConfig | None:
    result = await db.execute(
        select(ModelConfig)
        .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
        .order_by(ModelConfig.id.desc())
    )
    return result.scalars().first()


async def apply_ui_post_assertion(
    db: AsyncSession,
    project_id: int,
    plan: Mapping[str, Any],
    runner_result: dict[str, Any],
) -> dict[str, Any]:
    config = _post_assertion_config(plan, runner_result)
    assertion = str(config.get("assertion_description") or "").strip()
    existing = runner_result.get("post_assertion") if isinstance(runner_result.get("post_assertion"), Mapping) else {}
    if not config.get("enabled") or not assertion:
        return runner_result
    if not runner_result.get("reports"):
        runner_result["post_assertion"] = {
            "enabled": True,
            "status": "skipped",
            "assertion": assertion,
            "reason": "no runtime report found",
            "evidence": [],
        }
        return runner_result

    model_config = await _default_model_config(db, project_id)
    if model_config is None:
        if existing.get("status") in {"passed", "failed"}:
            return runner_result
        runner_result["post_assertion"] = {
            "enabled": True,
            "status": "skipped",
            "assertion": assertion,
            "reason": "no default model config found",
            "evidence": [],
        }
        return runner_result

    messages = [
        {
            "role": "system",
            "content": (
                "You are a post-execution UI automation assertion judge. "
                "Decide whether the natural-language assertion is satisfied using only the final page content, "
                "execution report, step logs, and artifact paths. Return only JSON: "
                "{\"passed\": true/false, \"reason\": \"short reason\", \"evidence\": [\"evidence\"]}."
            ),
        },
        {"role": "user", "content": json.dumps(_assertion_context(assertion, plan, runner_result), ensure_ascii=False)},
    ]
    try:
        content = await get_client(model_config).complete(messages, max_tokens=1200)
        parsed = _parse_json_object(content)
        passed = bool(parsed.get("passed"))
        runner_result["post_assertion"] = {
            "enabled": True,
            "status": "passed" if passed else "failed",
            "assertion": assertion,
            "reason": str(parsed.get("reason") or ""),
            "evidence": parsed.get("evidence") if isinstance(parsed.get("evidence"), list) else [],
            "model": model_config.model,
        }
        if not passed:
            runner_result["status"] = "failed"
    except (ProviderError, json.JSONDecodeError, TypeError, ValueError) as exc:
        runner_result["post_assertion"] = {
            "enabled": True,
            "status": "skipped",
            "assertion": assertion,
            "reason": f"model assertion failed: {exc}",
            "evidence": [],
            "model": model_config.model,
        }
    return runner_result
