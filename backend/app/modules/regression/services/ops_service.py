"""回归运维服务：Worker 状态、定时调度、失败告警、概览趋势。"""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from croniter import croniter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import (
    AutomationRegressionAlert,
    AutomationRegressionEnvironment,
    AutomationRegressionSchedule,
    AutomationRegressionTask,
    AutomationRegressionTaskItem,
    AutomationRegressionWorkerState,
)
from app.modules.regression.repositories import environment_repository, operation_repository
from . import task_service

logger = logging.getLogger(__name__)


class OpsServiceError(ValueError):
    pass


def validate_cron(expr: str) -> None:
    if not croniter.is_valid(str(expr or "").strip()):
        raise OpsServiceError("无效的 cron 表达式")


def compute_next_run(expr: str, base: datetime | None = None) -> datetime:
    iterator = croniter(str(expr).strip(), base or datetime.now(UTC))
    return iterator.get_next(datetime)


def _ensure_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


# ── Worker 状态 ───────────────────────────────────────────────────────────────


async def upsert_worker_state(
    db: AsyncSession, *, worker_id: str, status: str, current_task_id: int | None
) -> None:
    state = await db.get(AutomationRegressionWorkerState, 1)
    if state is None:
        state = AutomationRegressionWorkerState(id=1, worker_id=worker_id, status=status)
        db.add(state)
    else:
        state.worker_id = worker_id
        state.status = status
        state.current_task_id = current_task_id
    state.heartbeat_at = datetime.now(UTC)
    await db.commit()


async def worker_status(db: AsyncSession) -> dict[str, Any]:
    state = await db.get(AutomationRegressionWorkerState, 1)
    heartbeat_at = _ensure_aware(state.heartbeat_at if state else None)
    threshold = timedelta(seconds=max(30, int(settings.regression_worker_heartbeat_seconds)))
    online = bool(heartbeat_at and datetime.now(UTC) - heartbeat_at <= threshold)
    pending = int(
        await db.scalar(
            select(func.count(AutomationRegressionTask.id)).where(
                AutomationRegressionTask.status == "pending"
            )
        ) or 0
    )
    running = int(
        await db.scalar(
            select(func.count(AutomationRegressionTask.id)).where(
                AutomationRegressionTask.status == "running"
            )
        ) or 0
    )
    return {
        "online": online,
        "worker_id": state.worker_id if state else "",
        "status": state.status if state else "stopped",
        "current_task_id": state.current_task_id if state else None,
        "heartbeat_at": heartbeat_at,
        "pending_tasks": pending,
        "running_tasks": running,
    }


# ── 定时调度 ──────────────────────────────────────────────────────────────────


async def list_schedules(db: AsyncSession, project_id: int) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(AutomationRegressionSchedule)
            .where(AutomationRegressionSchedule.project_id == project_id)
            .order_by(AutomationRegressionSchedule.id.desc())
        )
    ).scalars().all()
    return [await schedule_out(db, row) for row in rows]


async def schedule_out(db: AsyncSession, row: AutomationRegressionSchedule) -> dict[str, Any]:
    env = await environment_repository.get_by_id(db, row.project_id, row.environment_id)
    return {
        "id": row.id,
        "project_id": row.project_id,
        "environment_id": row.environment_id,
        "environment_name": env.name if env else "",
        "name": row.name or "",
        "cron": row.cron or "",
        "data_ids": row.data_ids or [],
        "is_enabled": bool(row.is_enabled),
        "last_run_at": row.last_run_at,
        "next_run_at": row.next_run_at,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


async def create_schedule(
    db: AsyncSession,
    *,
    project_id: int,
    environment_id: int,
    name: str,
    cron: str,
    data_ids: list[int],
    created_by: int | None,
) -> AutomationRegressionSchedule:
    validate_cron(cron)
    env = await environment_repository.get_by_id(db, project_id, environment_id)
    if env is None:
        raise OpsServiceError("环境不存在或不属于当前项目")
    row = AutomationRegressionSchedule(
        project_id=project_id,
        environment_id=environment_id,
        name=(name or "").strip() or f"{env.name or ''} 定时任务",
        cron=str(cron).strip(),
        data_ids=data_ids or [],
        is_enabled=True,
        next_run_at=compute_next_run(cron),
        created_by=created_by,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def update_schedule(
    db: AsyncSession, project_id: int, schedule_id: int, fields: dict[str, Any]
) -> AutomationRegressionSchedule:
    row = await operation_repository.get_schedule_by_id(db, project_id, schedule_id)
    if row is None:
        raise OpsServiceError("调度不存在")
    if "cron" in fields and fields["cron"]:
        validate_cron(fields["cron"])
        fields["cron"] = str(fields["cron"]).strip()
        row.next_run_at = compute_next_run(fields["cron"])
    if "environment_id" in fields:
        env = await environment_repository.get_by_id(db, project_id, fields["environment_id"])
        if env is None:
            raise OpsServiceError("环境不存在或不属于当前项目")
    for key in ("name", "cron", "data_ids", "is_enabled", "environment_id"):
        if key in fields:
            setattr(row, key, fields[key])
    await db.commit()
    await db.refresh(row)
    return row


async def delete_schedule(db: AsyncSession, project_id: int, schedule_id: int) -> None:
    row = await operation_repository.get_schedule_by_id(db, project_id, schedule_id)
    if row is None:
        raise OpsServiceError("调度不存在")
    await db.delete(row)
    await db.commit()


async def run_due_schedules(db: AsyncSession) -> int:
    """扫描到期定时任务并创建回归任务，返回本次创建数量。"""
    now = datetime.now(UTC)
    rows = (
        await db.execute(
            select(AutomationRegressionSchedule).where(
                AutomationRegressionSchedule.is_enabled.is_(True)
            )
        )
    ).scalars().all()
    created = 0
    for row in rows:
        await db.refresh(row)
        schedule_id = row.id
        next_run = _ensure_aware(row.next_run_at)
        if next_run is not None and next_run > now:
            continue
        try:
            await task_service.create_task(
                db,
                project_id=row.project_id,
                environment_id=row.environment_id,
                name=f"{row.name or '定时回归'}（定时）",
                version="",
                data_ids=row.data_ids or None,
                created_by=row.created_by,
            )
            created += 1
            row.last_run_at = now
            row.next_run_at = compute_next_run(row.cron, now)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("定时回归任务创建失败: schedule_id=%s", schedule_id)
    return created


# ── 失败告警 ──────────────────────────────────────────────────────────────────


async def create_alert(
    db: AsyncSession,
    *,
    project_id: int,
    task_id: int | None,
    title: str,
    message: str,
    severity: str = "warning",
) -> AutomationRegressionAlert:
    alert = AutomationRegressionAlert(
        project_id=project_id,
        task_id=task_id,
        title=title or "回归任务失败",
        severity=severity,
        message=message or "",
    )
    db.add(alert)
    await db.commit()
    await db.refresh(alert)

    webhook = settings.regression_alert_webhook_url
    if webhook:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(
                    webhook,
                    json={
                        "type": "regression_alert",
                        "severity": alert.severity,
                        "title": alert.title,
                        "message": alert.message,
                        "project_id": project_id,
                        "task_id": task_id,
                        "alert_id": alert.id,
                        "created_at": alert.created_at.isoformat() if alert.created_at else None,
                    },
                )
        except Exception:
            logger.exception("回归告警 Webhook 推送失败: alert_id=%s", alert.id)
    return alert


async def list_alerts(
    db: AsyncSession,
    project_id: int,
    *,
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    query = select(AutomationRegressionAlert).where(
        AutomationRegressionAlert.project_id == project_id
    )
    if unread_only:
        query = query.where(AutomationRegressionAlert.read_at.is_(None))
    rows = (
        await db.execute(query.order_by(AutomationRegressionAlert.id.desc()))
    ).scalars().all()
    total = len(rows)
    start = (max(1, page) - 1) * max(1, page_size)
    sliced = rows[start:start + page_size]
    return {
        "results": [
            {
                "id": alert.id,
                "project_id": alert.project_id,
                "task_id": alert.task_id,
                "title": alert.title or "",
                "severity": alert.severity or "warning",
                "message": alert.message or "",
                "read": alert.read_at is not None,
                "created_at": alert.created_at,
            }
            for alert in sliced
        ],
        "count": total,
    }


async def mark_alert_read(db: AsyncSession, project_id: int, alert_id: int) -> dict[str, Any]:
    alert = await operation_repository.get_alert_by_id(db, project_id, alert_id)
    if alert is None:
        raise OpsServiceError("告警不存在")
    alert.read_at = alert.read_at or datetime.now(UTC)
    await db.commit()
    return {"id": alert.id, "read": True}


# ── 概览趋势与失败分布 ────────────────────────────────────────────────────────


async def overview_trend(db: AsyncSession, project_id: int, days: int = 7) -> dict[str, Any]:
    """近 N 天任务趋势 + 失败分类分布（用于概览与稳定性分析）。"""
    since = datetime.now(UTC) - timedelta(days=max(1, days))
    tasks = (
        await db.execute(
            select(AutomationRegressionTask)
            .where(
                AutomationRegressionTask.project_id == project_id,
                AutomationRegressionTask.created_at >= since,
            )
            .order_by(AutomationRegressionTask.id)
        )
    ).scalars().all()

    trend: list[dict[str, Any]] = []
    for offset in range(max(1, days) - 1, -1, -1):
        day_start = datetime.now(UTC).date() - timedelta(days=offset)
        day_tasks = [task for task in tasks if task.created_at and task.created_at.date() == day_start]
        passed = sum(1 for task in day_tasks if task.status == "passed")
        trend.append({
            "date": day_start.isoformat(),
            "count": len(day_tasks),
            "passed": passed,
            "failed": len(day_tasks) - passed,
        })

    failed_items = (
        await db.execute(
            select(AutomationRegressionTaskItem.error_type).where(
                AutomationRegressionTaskItem.project_id == project_id,
                AutomationRegressionTaskItem.status == "failed",
                AutomationRegressionTaskItem.finished_at >= since,
            )
        )
    ).scalars().all()
    failure_distribution: dict[str, int] = {}
    for error_type in failed_items:
        key = error_type or "unknown"
        failure_distribution[key] = failure_distribution.get(key, 0) + 1

    return {"trend": trend, "failure_distribution": failure_distribution}
