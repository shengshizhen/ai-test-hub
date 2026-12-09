"""回归任务数据库租约：认领、心跳过期恢复。

Worker 通过数据库事务认领任务（status -> running + worker_id + lease），
避免多实例重复执行；进程崩溃后租约过期，任务被标记 interrupted 后可重新认领。
"""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionTask

logger = logging.getLogger(__name__)


async def recover_expired_leases(
    db: AsyncSession, *, now: datetime, lease_seconds: int
) -> int:
    """将租约已过期的 running 任务标记为 interrupted（等待重新认领）。"""
    expired_at = now - timedelta(seconds=max(1, lease_seconds))
    rows = (
        await db.execute(
            select(AutomationRegressionTask).where(
                AutomationRegressionTask.status == "running",
                AutomationRegressionTask.lease_expires_at.is_not(None),
                AutomationRegressionTask.lease_expires_at < expired_at,
            )
        )
    ).scalars().all()
    for task in rows:
        logger.warning(
            "回归任务心跳过期，标记为中断: task_id=%s worker=%s",
            task.id, task.worker_id,
        )
        task.status = "interrupted"
        task.worker_id = ""
        task.lease_expires_at = None
    if rows:
        await db.commit()
    return len(rows)


async def claim_task(
    db: AsyncSession,
    *,
    worker_id: str,
    now: datetime,
    lease_seconds: int,
    project_max_running: int = 0,
) -> AutomationRegressionTask | None:
    """认领一个 pending / interrupted 任务并写入租约；无任务返回 None。

    项目级资源配额：若某项目运行中的任务数已达到上限，则跳过该项目下的候选任务。
    """
    candidates = (
        await db.execute(
            select(AutomationRegressionTask)
            .where(AutomationRegressionTask.status.in_(["pending", "interrupted"]))
            .order_by(AutomationRegressionTask.id)
            .limit(50)
        )
    ).scalars().all()
    if not candidates:
        return None

    project_max = max(0, int(project_max_running))
    running_by_project: dict[int, int] = {}
    for task in candidates:
        if project_max:
            if task.project_id not in running_by_project:
                running = int(
                    await db.scalar(
                        select(func.count(AutomationRegressionTask.id)).where(
                            AutomationRegressionTask.project_id == task.project_id,
                            AutomationRegressionTask.status == "running",
                        )
                    ) or 0
                )
                running_by_project[task.project_id] = running
            if running_by_project[task.project_id] >= project_max:
                logger.info(
                    "项目回归任务达到配额，跳过: project_id=%s max_running=%s",
                    task.project_id, project_max,
                )
                continue

        claim_result = await db.execute(
            update(AutomationRegressionTask)
            .where(
                AutomationRegressionTask.id == task.id,
                AutomationRegressionTask.status.in_(["pending", "interrupted"]),
            )
            .values(
                status="running",
                worker_id=worker_id,
                started_at=now,
                heartbeat_at=now,
                lease_expires_at=now + timedelta(seconds=max(1, lease_seconds)),
            )
            .execution_options(synchronize_session=False)
        )
        if claim_result.rowcount != 1:
            await db.rollback()
            continue
        await db.commit()
        await db.refresh(task)
        return task
    return None
