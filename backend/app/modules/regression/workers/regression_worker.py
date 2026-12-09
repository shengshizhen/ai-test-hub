"""回归任务 Worker：认领任务 → 并发执行明细 → 聚合状态。

每个明细使用独立数据库会话执行，避免 AsyncSession 并发复用；
执行结果先脱敏再落库。任务租约在每个明细完成后刷新。
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.config import settings
from app.db import session as db_session
from app.db.models import AutomationRegressionTask, AutomationRegressionTaskItem
from app.modules.regression import observability
from ..runners import cancellation
from ..services import execution, ops_service
from ..services.task_state_service import aggregate_task_counts
from . import task_lease

logger = logging.getLogger(__name__)


def _lease_seconds() -> int:
    return max(
        120,
        int(settings.regression_offline_item_timeout) + 60,
        int(settings.regression_item_timeout) + 60,
    )


def _item_concurrency() -> int:
    return max(
        1,
        min(
            int(settings.regression_task_concurrency),
            int(settings.regression_global_concurrency),
        ),
    )


async def _workflow_upload_contexts(db, items: list[AutomationRegressionTaskItem]):
    """从任务明细快照构建 workflow+upload 上下文列表（供上传类 Runner 匹配 flow_uuid）。"""
    contexts = []
    for item in items:
        snapshot = item.data_snapshot or {}
        if (
            snapshot.get("data_type") == "workflow"
            and snapshot.get("verification_method") == "upload_image"
        ):
            contexts.append(await execution.build_context_from_snapshot(db, snapshot))
    return contexts


async def process_task(task_id: int) -> None:
    """执行一个已认领的任务（含并发、取消协作、超时与网络重试），并聚合状态。"""
    lease_seconds = _lease_seconds()
    concurrency = _item_concurrency()

    async with db_session.SessionLocal() as db:
        task = await db.get(AutomationRegressionTask, task_id)
        if task is None:
            return
        items = (
            await db.execute(
                select(AutomationRegressionTaskItem)
                .where(AutomationRegressionTaskItem.task_id == task_id)
                .order_by(AutomationRegressionTaskItem.id)
            )
        ).scalars().all()
        if not items:
            task.status = "passed"
            task.progress = 100
            task.finished_at = datetime.now(UTC)
            task.worker_id = ""
            task.lease_expires_at = None
            await db.commit()
            return
        upload_rows = await _workflow_upload_contexts(db, items)

    semaphore = asyncio.Semaphore(concurrency)

    async def run_item(item: AutomationRegressionTaskItem) -> None:
        async with semaphore:
            async with db_session.SessionLocal() as db:
                fresh = await db.get(AutomationRegressionTaskItem, item.id)
                if fresh is None:
                    return
                task = await db.get(AutomationRegressionTask, fresh.task_id)
                if task is None:
                    return
                if task.cancel_requested:
                    if fresh.status == "pending":
                        fresh.status = "cancelled"
                        fresh.finished_at = datetime.now(UTC)
                        await db.commit()
                    return
                if fresh.status != "pending":
                    return

                fresh.status = "running"
                fresh.started_at = datetime.now(UTC)
                fresh.attempt_no = 0
                await db.commit()

                started = time.perf_counter()
                was_cancelled = False
                try:
                    passed, reason, error_type, result_data = await execution.execute_task_item(
                        db,
                        fresh,
                        upload_rows,
                        cancel_check=lambda: cancellation.raise_if_task_cancelled(fresh.task_id),
                    )
                except cancellation.RegressionCancelledError as exc:
                    passed = False
                    was_cancelled = True
                    reason = str(exc)
                    error_type = "cancelled"
                    result_data = {"attempt_no": exc.attempt_no}
                except Exception as exc:
                    logger.exception("回归任务明细执行异常: item_id=%s", fresh.id)
                    passed, reason, error_type, result_data = False, f"执行异常: {exc}", "business", {}

                fresh.attempt_no = int((result_data or {}).get("attempt_no") or 0)
                fresh.status = "cancelled" if was_cancelled else ("passed" if passed else "failed")
                fresh.error_type = "" if passed else error_type
                fresh.error_message = "" if passed else reason
                fresh.result_data = result_data
                fresh.finished_at = datetime.now(UTC)
                fresh.duration_ms = int((time.perf_counter() - started) * 1000)
                observability.metrics.increment(f"items_{fresh.status}")
                observability.metrics.observe_duration(
                    "item_duration_ms", fresh.duration_ms
                )
                if fresh.attempt_no > 1:
                    observability.metrics.increment("retries", fresh.attempt_no - 1)
                if fresh.error_type == "timeout":
                    observability.metrics.increment("timeouts")
                logger.info(
                    "回归任务明细执行完成",
                    extra=observability.log_context(
                        project_id=fresh.project_id,
                        task_id=fresh.task_id,
                        item_id=fresh.id,
                        worker_id=task.worker_id or "",
                        runner=fresh.api_type or "openapi",
                        attempt=fresh.attempt_no,
                        duration_ms=fresh.duration_ms,
                        error_code=fresh.error_type or "",
                    ),
                )

                now = datetime.now(UTC)
                task.heartbeat_at = now
                task.lease_expires_at = now + timedelta(seconds=lease_seconds)
                await db.commit()

    await asyncio.gather(*(run_item(item) for item in items))

    async with db_session.SessionLocal() as db:
        task = await db.get(AutomationRegressionTask, task_id)
        if task is None:
            return
        statuses = (
            await db.execute(
                select(AutomationRegressionTaskItem.status).where(
                    AutomationRegressionTaskItem.task_id == task_id
                )
            )
        ).scalars().all()
        aggregate = aggregate_task_counts(statuses)
        pending = aggregate["pending_count"]
        running = aggregate["running_count"]
        passed = aggregate["passed_count"]
        failed = aggregate["failed_count"]
        total = aggregate["total_count"]

        task.total_count = total
        task.pending_count = pending
        task.running_count = running
        task.passed_count = passed
        task.failed_count = failed
        task.skipped_count = aggregate["skipped_count"]
        task.progress = aggregate["progress"]
        task.finished_at = datetime.now(UTC)
        task.worker_id = ""
        task.lease_expires_at = None

        if task.cancel_requested:
            task.status = "cancelled"
        else:
            task.status = "passed" if failed == 0 else "failed"
        observability.metrics.increment(f"tasks_{task.status}")
        await db.commit()
        logger.info(
            "回归任务执行完成: task_id=%s total=%s passed=%s failed=%s status=%s",
            task_id, total, passed, failed, task.status,
        )

        # 任务结束后自动生成回归报告（best-effort，失败不影响任务结果）
        from ..services import report_service

        try:
            await report_service.generate_regression_report(db, task)
        except Exception:
            logger.exception("回归任务自动生成报告失败: task_id=%s", task_id)

        # 任务失败时写入告警（best-effort）
        if task.status == "failed" and not task.cancel_requested:
            try:
                await ops_service.create_alert(
                    db,
                    project_id=task.project_id,
                    task_id=task.id,
                    title=f"回归任务失败：{task.name or task.id}",
                    message=(
                        f"任务 {task.execution_no or task.id} 执行失败："
                        f"失败 {failed} 条 / 共 {total} 条。"
                    ),
                    severity="error",
                )
            except Exception:
                logger.exception("回归失败告警写入失败: task_id=%s", task_id)


async def worker_loop() -> None:
    """Worker 主循环：扫描 pending/interrupted 任务 → 认领 → 执行；随 FastAPI 启动。"""
    worker_id = f"worker-{secrets.token_hex(4)}"
    interval = max(1, int(settings.regression_worker_poll_interval_seconds))
    lease_seconds = _lease_seconds()
    logger.info("回归 Worker 启动: worker_id=%s poll_interval=%ss", worker_id, interval)
    project_max = max(0, int(settings.regression_project_max_running_tasks))

    async def _heartbeat(status: str, current_task_id: int | None) -> None:
        try:
            async with db_session.SessionLocal() as db:
                await ops_service.upsert_worker_state(
                    db, worker_id=worker_id, status=status, current_task_id=current_task_id
                )
        except Exception:
            logger.exception("回归 Worker 心跳写入失败: worker_id=%s", worker_id)

    while True:
        try:
            await _heartbeat("idle", None)
            async with db_session.SessionLocal() as db:
                await ops_service.run_due_schedules(db)
                await task_lease.recover_expired_leases(
                    db, now=datetime.now(UTC), lease_seconds=lease_seconds
                )
                task = await task_lease.claim_task(
                    db,
                    worker_id=worker_id,
                    now=datetime.now(UTC),
                    lease_seconds=lease_seconds,
                    project_max_running=project_max,
                )
            if task is not None:
                logger.info("回归 Worker 认领任务: task_id=%s worker=%s", task.id, worker_id)
                await _heartbeat("processing", task.id)
                await process_task(task.id)
        except asyncio.CancelledError:
            logger.info("回归 Worker 已停止: worker_id=%s", worker_id)
            await _heartbeat("stopped", None)
            raise
        except Exception:
            logger.exception("回归 Worker 循环异常: worker_id=%s", worker_id)
        await asyncio.sleep(interval)
