"""回归报告服务：失败分析 + Markdown 报告生成（经 Skill 调用审计）。

原则：先保存原始任务/明细结果，再调用 Skill；Skill 失败不改变任务通过/失败状态。
"""
from __future__ import annotations

import json
import logging
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import (
    AutomationRegressionEnvironment,
    AutomationRegressionReport,
    AutomationRegressionTask,
    AutomationRegressionTaskItem,
)
from app.modules.regression.repositories import environment_repository
from app.modules.regression.services import artifact_service
from app.services.skill_usage_service import SkillInvocationContext, run_tracked_internal_skill

logger = logging.getLogger(__name__)

_MAX_ANALYZED_FAILURES = 20


def module_skill_dir(domain: str, name: str) -> Path:
    return Path(__file__).resolve().parents[1] / "skills" / domain / name


def _run_script(skill_dir: Path, script: str, *args) -> None:
    subprocess.run(
        [sys.executable, str(skill_dir / "scripts" / script), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def report_storage_dir(project_id: int, report_id: int) -> Path:
    return artifact_service.ensure_directory(
        artifact_service.report_storage_dir(settings.workspace_dir, project_id, report_id)
    )


def _item_summary(item: AutomationRegressionTaskItem) -> dict[str, Any]:
    snapshot = item.data_snapshot or {}
    return {
        "id": item.id,
        "agent": snapshot.get("agent") or "",
        "data_type": item.data_type,
        "verification_method": item.verification_method,
        "api_type": item.api_type,
        "status": item.status,
        "error_type": item.error_type or "",
        "error_message": item.error_message or "",
        "duration_ms": item.duration_ms,
    }


async def _analyze_failures(
    db: AsyncSession, *, project_id: int, task_id: int, failed_items: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """调用 regression-failure-analyzer Skill，对失败明细生成结构化分析。"""
    if not failed_items:
        return []
    with tempfile.TemporaryDirectory() as tmp:
        input_path = Path(tmp) / "items.json"
        input_path.write_text(
            json.dumps(failed_items, ensure_ascii=False), encoding="utf-8"
        )
        out_path = Path(tmp) / "analyses.json"
        skill_dir = module_skill_dir("regression", "regression-failure-analyzer")
        context = SkillInvocationContext(
            project_id=project_id,
            skill_name="regression-failure-analyzer",
            skill_source="regression",
            caller_type="system",
            invocation_kind="internal",
            source_module="regression-report",
            business_key=f"regression:analyze:{task_id}",
            metadata={"failed_count": len(failed_items)},
        )
        await run_tracked_internal_skill(
            context,
            lambda: _run_script(
                skill_dir,
                "analyze_failure.py",
                f"--input={input_path}",
                f"--out={out_path}",
            ),
        )
        return json.loads(out_path.read_text(encoding="utf-8"))


async def generate_regression_report(
    db: AsyncSession, task: AutomationRegressionTask
) -> AutomationRegressionReport | None:
    """为已结束任务生成回归报告（Markdown + JSON 摘要），并保存报告行与文件。"""
    if task.status not in {"passed", "failed", "cancelled"}:
        return None

    environment = (
        await environment_repository.get_by_id(db, task.project_id, task.environment_id)
        if task.environment_id
        else None
    )
    items = (
        await db.execute(
            select(AutomationRegressionTaskItem)
            .where(AutomationRegressionTaskItem.task_id == task.id)
            .order_by(AutomationRegressionTaskItem.id)
        )
    ).scalars().all()

    total = len(items)
    passed = sum(1 for item in items if item.status == "passed")
    failed = sum(1 for item in items if item.status == "failed")
    skipped = total - passed - failed
    pass_rate = f"{passed / total * 100:.1f}%" if total else "-"

    failure_types: dict[str, int] = {}
    failed_item_summaries: list[dict[str, Any]] = []
    for item in items:
        if item.status == "failed":
            error_type = item.error_type or "unknown"
            failure_types[error_type] = failure_types.get(error_type, 0) + 1
            failed_item_summaries.append({
                "item_id": item.id,
                "agent": (item.data_snapshot or {}).get("agent") or "",
                "api_type": item.api_type,
                "error_type": item.error_type or "",
                "error_message": item.error_message or "",
                "duration_ms": item.duration_ms,
            })

    # 释放当前会话的读事务，避免 skill_usage_service 用独立 SessionLocal 写入时
    # 触发 SQLite 写锁冲突（database is locked）。
    await db.commit()

    analysis_error = ""
    try:
        analyses = await _analyze_failures(
            db,
            project_id=task.project_id,
            task_id=task.id,
            failed_items=failed_item_summaries[:_MAX_ANALYZED_FAILURES],
        )
    except Exception as exc:
        logger.exception("回归失败分析生成失败，继续生成基础报告: task_id=%s", task.id)
        analyses = []
        analysis_error = str(exc)

    report_input: dict[str, Any] = {
        "task": {
            "id": task.id,
            "name": task.name or "",
            "execution_no": task.execution_no or "",
            "version": task.version or "",
            "status": task.status,
        },
        "environment": {"name": environment.name if environment else ""},
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "pass_rate": pass_rate,
            "failure_types": failure_types,
        },
        "items": [_item_summary(item) for item in items],
        "analyses": analyses,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
    }
    if analysis_error:
        report_input["summary"]["analysis_error"] = analysis_error

    report = AutomationRegressionReport(
        project_id=task.project_id,
        task_id=task.id,
        title=f"{task.name or '回归任务'} 报告",
        status="generating",
    )
    db.add(report)
    await db.flush()

    storage = report_storage_dir(task.project_id, report.id)
    input_path = storage / "report_input.json"
    artifact_service.write_json(input_path, report_input)

    # 先提交 report 行（status=generating），再运行报告生成 Skill。
    await db.commit()

    skill_dir = module_skill_dir("regression", "regression-report-generator")
    context = SkillInvocationContext(
        project_id=task.project_id,
        skill_name="regression-report-generator",
        skill_source="regression",
        caller_type="system",
        invocation_kind="internal",
        source_module="regression-report",
        business_key=f"regression:report:{task.id}",
        metadata={"task_id": task.id, "total": total, "failed": failed},
    )
    try:
        await run_tracked_internal_skill(
            context,
            lambda: _run_script(
                skill_dir,
                "generate_regression_report.py",
                f"--input={input_path}",
                f"--out-dir={storage}",
            ),
        )
        md_path = storage / "report.md"
        json_path = storage / "report.json"
        report.content = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
        report.summary = (
            json.loads(json_path.read_text(encoding="utf-8"))
            if json_path.exists()
            else report_input["summary"]
        )
        if analysis_error:
            report.summary = {**report.summary, "analysis_error": analysis_error}
        report.artifact_md_path = str(md_path)
        report.artifact_json_path = str(json_path)
        report.status = "done"
    except Exception as exc:
        logger.exception("回归报告生成失败: task_id=%s", task.id)
        report.status = "failed"
        report.summary = {**report_input["summary"], "error": str(exc)}
        report.content = f"# 报告生成失败\n\n{exc}"

    await db.commit()
    await db.refresh(report)
    return report


def report_summary_out(report: AutomationRegressionReport) -> dict[str, Any]:
    return {
        "id": report.id,
        "project_id": report.project_id,
        "task_id": report.task_id,
        "title": report.title or "",
        "status": report.status,
        "summary": report.summary or {},
        "created_at": report.created_at,
        "updated_at": report.updated_at,
    }


def report_detail_out(report: AutomationRegressionReport) -> dict[str, Any]:
    return {
        **report_summary_out(report),
        "content": report.content or "",
        "artifact_json_path": report.artifact_json_path or "",
        "artifact_md_path": report.artifact_md_path or "",
    }
