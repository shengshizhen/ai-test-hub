from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationUiCase, AutomationUiElement, AutomationUiRun, AutomationUiScriptHealing
from app.services.time_utils import beijing_now_naive

FAILURE_CATEGORIES = (
    "locator_failure",
    "assertion_failure",
    "captcha_failure",
    "timeout_failure",
    "browser_environment",
    "plan_script_failure",
    "other",
)


def _as_dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _text(*values: Any) -> str:
    parts: list[str] = []
    for value in values:
        if isinstance(value, Mapping):
            parts.extend(str(item) for item in value.values())
        elif isinstance(value, list):
            parts.extend(_text(item) for item in value)
        elif value not in (None, ""):
            parts.append(str(value))
    return " ".join(parts).lower()


def classify_failure(run: AutomationUiRun) -> str:
    text = _text(_as_dict(run.failure_analysis), run.summary, run.logs, run.artifacts)
    if any(marker in text for marker in ("captcha", "验证码", "verification code")):
        return "captcha_failure"
    if any(marker in text for marker in ("locator", "selector", "element not found", "no node found", "not visible", "not attached")):
        return "locator_failure"
    if any(marker in text for marker in ("assertion", "expect(", "assert failed", "断言")):
        return "assertion_failure"
    if any(marker in text for marker in ("timeout", "timed out", "超时")):
        return "timeout_failure"
    if any(marker in text for marker in ("browser", "playwright", "target page", "browser has been closed", "启动失败")):
        return "browser_environment"
    if any(marker in text for marker in ("plan", "script", "pytest", "importerror", "syntaxerror", "计划", "脚本")):
        return "plan_script_failure"
    return "other"


def _score(value: float) -> int:
    return max(0, min(100, round(value)))


def _health_alert(dimension: str, identifier: str, name: str, score: int, reason: str) -> dict[str, Any] | None:
    if score >= 80:
        return None
    return {
        "dimension": dimension,
        "identifier": identifier,
        "name": name,
        "score": score,
        "level": "critical" if score < 60 else "warning",
        "reason": reason,
    }


async def collect_stability(db: AsyncSession, project_id: int, days: int = 30) -> dict[str, Any]:
    now = beijing_now_naive()
    since = now - timedelta(days=days - 1)
    runs = (await db.execute(select(AutomationUiRun).where(AutomationUiRun.project_id == project_id, AutomationUiRun.started_at >= since).order_by(AutomationUiRun.started_at.asc()))).scalars().all()
    cases = (await db.execute(select(AutomationUiCase).where(AutomationUiCase.project_id == project_id).order_by(AutomationUiCase.name.asc()))).scalars().all()
    elements = (await db.execute(select(AutomationUiElement).where(AutomationUiElement.project_id == project_id).order_by(AutomationUiElement.page_name.asc(), AutomationUiElement.name.asc()))).scalars().all()
    healings = (await db.execute(select(AutomationUiScriptHealing).where(AutomationUiScriptHealing.project_id == project_id, AutomationUiScriptHealing.created_at >= since))).scalars().all()

    passed = sum(1 for run in runs if str(run.status).lower() == "passed")
    failed = sum(1 for run in runs if str(run.status).lower() == "failed")
    pending_review = sum(1 for case in cases if str(case.script_review_status or "") == "pending_review") + sum(1 for element in elements if str(element.review_status or "") == "pending_review")
    pass_rate = round(passed * 100 / len(runs), 2) if runs else 0

    category_counts = Counter(classify_failure(run) for run in runs if str(run.status).lower() == "failed")
    failure_categories = [
        {
            "category": category,
            "count": category_counts.get(category, 0),
            "rate": round(category_counts.get(category, 0) * 100 / failed, 2) if failed else 0,
        }
        for category in FAILURE_CATEGORIES
        if category_counts.get(category, 0)
    ]

    by_day: dict[str, list[AutomationUiRun]] = defaultdict(list)
    for run in runs:
        by_day[run.started_at.date().isoformat()].append(run)
    trends = []
    for index in range(days):
        day = (since + timedelta(days=index)).date().isoformat()
        day_runs = by_day.get(day, [])
        day_passed = sum(1 for run in day_runs if str(run.status).lower() == "passed")
        day_failed = sum(1 for run in day_runs if str(run.status).lower() == "failed")
        trends.append({
            "date": day,
            "run_total": len(day_runs),
            "passed": day_passed,
            "failed": day_failed,
            "pass_rate": round(day_passed * 100 / len(day_runs), 2) if day_runs else 0,
        })

    runs_by_case: dict[int, list[AutomationUiRun]] = defaultdict(list)
    for run in runs:
        if run.case_id is not None:
            runs_by_case[run.case_id].append(run)
    failed_healings = Counter(healing.case_id for healing in healings if str(healing.status).lower() == "failed")
    case_health = []
    alerts: list[dict[str, Any]] = []
    for case in cases:
        case_runs = runs_by_case.get(case.id, [])
        case_passed = sum(1 for run in case_runs if str(run.status).lower() == "passed")
        case_failed = sum(1 for run in case_runs if str(run.status).lower() == "failed")
        case_pass_rate = case_passed * 100 / len(case_runs) if case_runs else 100
        score = _score(case_pass_rate * 0.7 + (15 if case.script_review_status != "pending_review" else 0) + (15 if not failed_healings[case.id] else 0))
        reason = "近期运行失败率较高" if case_pass_rate < 80 else "存在待审核脚本" if case.script_review_status == "pending_review" else "用例稳定性低"
        case_health.append({"id": case.id, "name": case.name, "target_url": case.target_url or "", "run_total": len(case_runs), "passed": case_passed, "failed": case_failed, "score": score, "status": "healthy" if score >= 80 else "risk" if score >= 60 else "critical"})
        alert = _health_alert("case", str(case.id), case.name, score, reason)
        if alert:
            alerts.append(alert)

    page_groups: dict[str, list[AutomationUiElement]] = defaultdict(list)
    for element in elements:
        page_groups[element.page_name or element.page_url or "未命名页面"].append(element)
    page_health = []
    for page_name, page_elements in page_groups.items():
        confidence = sum(float(element.confidence_score or 0) for element in page_elements) / len(page_elements)
        accepted_rate = sum(1 for element in page_elements if element.review_status != "pending_review") * 100 / len(page_elements)
        score = _score(confidence * 0.6 + accepted_rate * 0.4)
        page_health.append({"page_name": page_name, "page_url": page_elements[0].page_url or "", "element_total": len(page_elements), "pending_review": sum(1 for element in page_elements if element.review_status == "pending_review"), "score": score, "status": "healthy" if score >= 80 else "risk" if score >= 60 else "critical"})
        alert = _health_alert("page", page_name, page_name, score, "页面存在低置信度或待审核元素")
        if alert:
            alerts.append(alert)

    element_health = []
    element_scores: dict[int, int] = {}
    for element in elements:
        confidence = float(element.confidence_score if element.confidence_score is not None else 100)
        score = _score(confidence * 0.7 + (30 if element.review_status != "pending_review" else 0))
        element_scores[element.id] = score
        element_health.append({"id": element.id, "name": element.name, "page_name": element.page_name or "", "selector": element.selector, "selector_type": element.selector_type or "css", "confidence_score": confidence, "review_status": element.review_status or "accepted", "locator_changes": _as_dict(element.confidence_details).get("locator_changes", 0), "score": score, "status": "healthy" if score >= 80 else "risk" if score >= 60 else "critical"})
        alert = _health_alert("element", str(element.id), element.name, score, "元素置信度低或仍待审核")
        if alert:
            alerts.append(alert)

    case_trends = []
    for case in cases:
        points = []
        for day, day_runs in sorted(by_day.items()):
            matching = [run for run in day_runs if run.case_id == case.id]
            if matching:
                points.append({"date": day, "run_total": len(matching), "passed": sum(1 for run in matching if str(run.status).lower() == "passed"), "failed": sum(1 for run in matching if str(run.status).lower() == "failed")})
        if points:
            case_trends.append({"case_id": case.id, "name": case.name, "points": points})

    page_activity: dict[str, Counter[str]] = defaultdict(Counter)
    element_activity = []
    for element in elements:
        changed_at = element.updated_at or element.created_at
        if changed_at and changed_at >= since:
            day = changed_at.date().isoformat()
            page_name = element.page_name or element.page_url or "未命名页面"
            page_activity[page_name][day] += 1
            element_activity.append({"element_id": element.id, "name": element.name, "page_name": page_name, "date": day, "score": element_scores[element.id]})
    page_trends = [{"page_name": page_name, "points": [{"date": day, "changes": count} for day, count in sorted(points.items())]} for page_name, points in sorted(page_activity.items())]

    alerts.extend({"dimension": "failure_category", "identifier": category, "name": category, "score": 0, "level": "warning", "reason": f"近{days}天失败次数达到 {count} 次"} for category, count in category_counts.items() if count >= 3)
    alerts.sort(key=lambda item: (0 if item["level"] == "critical" else 1, item["dimension"], item["name"]))
    return {
        "summary": {"run_total": len(runs), "passed": passed, "failed": failed, "pass_rate": pass_rate, "pending_review": pending_review, "alert_count": len(alerts)},
        "trends": trends,
        "failure_categories": failure_categories,
        "case_health": case_health,
        "page_health": page_health,
        "element_health": element_health,
        "alerts": alerts,
        "dimension_trends": {"project": trends, "cases": case_trends, "pages": page_trends, "elements": element_activity},
        "window": {"days": days, "since": since.isoformat(), "until": now.isoformat()},
    }
