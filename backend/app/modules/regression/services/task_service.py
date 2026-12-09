"""回归任务服务：任务创建（含数据快照）、取消、重试、序列化与查询。"""
from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import (
    AutomationRegressionData,
    AutomationRegressionEnvironment,
    AutomationRegressionTask,
    AutomationRegressionTaskItem,
)
from app.modules.regression.repositories import environment_repository
from ..enums import (
    api_type_display,
    data_type_display,
    resolve_api_types,
    verification_method_display,
)


class TaskServiceError(ValueError):
    """回归任务服务校验失败（路由层映射 400）。"""


DEBUG_STATUS_DISPLAY = {
    "": "--",
    "running": "调试中",
    "passed": "调试通过",
    "failed": "调试失败",
}


def debug_status_display(status: str) -> str:
    return DEBUG_STATUS_DISPLAY.get(status or "", status or "--")


async def build_snapshot(
    db: AsyncSession,
    data_row: AutomationRegressionData,
    environment: AutomationRegressionEnvironment,
) -> dict[str, Any]:
    """构建任务明细数据快照：完整配置 + Secret ID（不含解密后的明文 Token）。"""
    return {
        "regression_data_id": data_row.id,
        "environment_id": environment.id,
        "environment_name": environment.name or "",
        "data_type": data_row.data_type,
        "verification_method": data_row.verification_method,
        "file_format": data_row.file_format or "",
        "agent": data_row.agent,
        "workflow_name": data_row.workflow_name or "",
        "username": data_row.username or "",
        "robot_id": data_row.robot_id or "",
        "flow_uuid": data_row.flow_uuid or "",
        "tenant_name": data_row.tenant_name or "",
        "questions": list(data_row.questions or []),
        "expected_answers": list(data_row.expected_answers or []),
        "robot_key_secret_id": data_row.robot_key_secret_id,
        "robot_token_secret_id": data_row.robot_token_secret_id,
        "env_secret_id": environment.secret_id,
        "http_address": environment.http_address or "",
        "ws_address": environment.ws_address or "",
    }


async def _selected_data_rows(
    db: AsyncSession,
    project_id: int,
    environment_id: int,
    data_ids: list[int] | None,
) -> list[AutomationRegressionData]:
    query = select(AutomationRegressionData).where(
        AutomationRegressionData.project_id == project_id,
        AutomationRegressionData.environment_id == environment_id,
        AutomationRegressionData.is_enabled.is_(True),
    )
    if data_ids:
        query = query.where(AutomationRegressionData.id.in_(data_ids))
    return (await db.execute(query.order_by(AutomationRegressionData.id))).scalars().all()


async def _generate_items(
    db: AsyncSession,
    project_id: int,
    task_id: int,
    rows: list[AutomationRegressionData],
    environment: AutomationRegressionEnvironment,
) -> list[AutomationRegressionTaskItem]:
    items: list[AutomationRegressionTaskItem] = []
    for row in rows:
        snapshot = await build_snapshot(db, row, environment)
        for api_type in resolve_api_types(
            data_type=row.data_type,
            verification_method=row.verification_method,
        ):
            item = AutomationRegressionTaskItem(
                project_id=project_id,
                task_id=task_id,
                regression_data_id=row.id,
                data_snapshot=snapshot,
                data_type=row.data_type,
                verification_method=row.verification_method,
                api_type=api_type,
                status="pending",
                max_attempts=max(1, int(settings.regression_max_retries) + 1),
            )
            db.add(item)
            items.append(item)
    return items


async def create_task(
    db: AsyncSession,
    *,
    project_id: int,
    environment_id: int,
    name: str,
    version: str,
    data_ids: list[int] | None,
    created_by: int | None,
) -> AutomationRegressionTask:
    """创建回归任务并生成明细（数据快照）；任务状态为 pending，由 Worker 认领执行。"""
    environment = await environment_repository.get_by_id(db, project_id, environment_id)
    if environment is None:
        raise TaskServiceError("环境不存在或不属于当前项目")

    rows = await _selected_data_rows(db, project_id, environment_id, data_ids)
    if not rows:
        raise TaskServiceError("所选环境没有可执行的启用数据")
    # 兜底守卫：若所选行全部无法解析出执行项，直接拒绝，避免建出空任务
    if not any(
        resolve_api_types(
            data_type=row.data_type,
            verification_method=row.verification_method,
        )
        for row in rows
    ):
        raise TaskServiceError("所选数据没有可执行的接口类型")

    task = AutomationRegressionTask(
        project_id=project_id,
        environment_id=environment_id,
        name=(name or "").strip() or f"{environment.name or '回归'}任务",
        version=(version or "").strip(),
        status="pending",
        execution_count=0,
        created_by=created_by,
    )
    db.add(task)
    await db.flush()
    task.execution_no = f"RG{task.id:05d}-{int(time.time())}"

    items = await _generate_items(db, project_id, task.id, rows, environment)
    task.total_count = len(items)
    task.pending_count = len(items)
    task.execution_count = len(items)
    await db.commit()
    await db.refresh(task)
    return task


async def cancel_task(db: AsyncSession, task: AutomationRegressionTask) -> AutomationRegressionTask:
    """取消任务：pending 立即取消；running 置 cancel_requested 由 Worker 协作停止。"""
    task.cancel_requested = True
    if task.status == "pending":
        task.status = "cancelled"
        task.finished_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(task)
    return task


async def create_retry_task(
    db: AsyncSession,
    *,
    project_id: int,
    source_task: AutomationRegressionTask,
    created_by: int | None,
) -> AutomationRegressionTask:
    """重试：基于原任务环境重新生成明细，并通过 source_task_id 关联原任务。"""
    rows = await _selected_data_rows(
        db, project_id, source_task.environment_id, None
    )
    if not rows:
        raise TaskServiceError("所选环境没有可执行的启用数据")
    environment = await environment_repository.get_by_id(
        db, project_id, source_task.environment_id
    )
    if environment is None:
        raise TaskServiceError("环境不存在或不属于当前项目")
    # 兜底守卫：若环境启用行全部无法解析出执行项，直接拒绝，避免建出空任务
    if not any(
        resolve_api_types(
            data_type=row.data_type,
            verification_method=row.verification_method,
        )
        for row in rows
    ):
        raise TaskServiceError("所选数据没有可执行的接口类型")

    task = AutomationRegressionTask(
        project_id=project_id,
        environment_id=source_task.environment_id,
        name=(source_task.name or "回归任务") + "（重试）",
        version=source_task.version or "",
        status="pending",
        execution_count=0,
        source_task_id=source_task.id,
        created_by=created_by,
    )
    db.add(task)
    await db.flush()
    task.execution_no = f"RG{task.id:05d}-{int(time.time())}"

    items = await _generate_items(db, project_id, task.id, rows, environment)
    task.total_count = len(items)
    task.pending_count = len(items)
    task.execution_count = len(items)
    await db.commit()
    await db.refresh(task)
    return task


async def task_out(
    db: AsyncSession,
    task: AutomationRegressionTask,
    *,
    environment_name: str = "",
) -> dict[str, Any]:
    del db
    return {
        "id": task.id,
        "project_id": task.project_id,
        "environment_id": task.environment_id,
        "environment_name": environment_name,
        "name": task.name or "",
        "version": task.version or "",
        "status": task.status,
        "execution_count": task.execution_count,
        "total_count": task.total_count,
        "pending_count": task.pending_count,
        "running_count": task.running_count,
        "passed_count": task.passed_count,
        "failed_count": task.failed_count,
        "skipped_count": task.skipped_count,
        "progress": task.progress,
        "cancel_requested": bool(task.cancel_requested),
        "worker_id": task.worker_id or "",
        "source_task_id": task.source_task_id,
        "execution_no": task.execution_no or "",
        "started_at": task.started_at,
        "finished_at": task.finished_at,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


async def task_item_out(
    item: AutomationRegressionTaskItem,
    *,
    include_result_data: bool = True,
) -> dict[str, Any]:
    return {
        "id": item.id,
        "task_id": item.task_id,
        "regression_data_id": item.regression_data_id,
        "data_type": item.data_type,
        "data_type_display": data_type_display(item.data_type),
        "verification_method": item.verification_method,
        "verification_method_display": verification_method_display(item.verification_method),
        "api_type": item.api_type,
        "api_type_display": api_type_display(item.api_type),
        "agent": (item.data_snapshot or {}).get("agent") or "",
        "workflow_name": (item.data_snapshot or {}).get("workflow_name") or "",
        "status": item.status,
        "error_type": item.error_type or "",
        "error_message": item.error_message or "",
        "attempt_no": item.attempt_no,
        "max_attempts": item.max_attempts,
        "duration_ms": item.duration_ms,
        "started_at": item.started_at,
        "finished_at": item.finished_at,
        "result_data": item.result_data or {} if include_result_data else {},
        "debug_status": item.debug_status or "",
        "debug_status_display": debug_status_display(item.debug_status),
        "debug_error_type": item.debug_error_type or "",
        "debug_error_message": item.debug_error_message or "",
        "debug_result_data": item.debug_result_data or {} if include_result_data else {},
        "debug_started_at": item.debug_started_at,
        "debugged_at": item.debugged_at,
        "debug_duration_ms": item.debug_duration_ms or 0,
        "has_debug_result": item.debugged_at is not None,
    }


async def progress_out(task: AutomationRegressionTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "status": task.status,
        "progress": task.progress,
        "total_count": task.total_count,
        "pending_count": task.pending_count,
        "running_count": task.running_count,
        "passed_count": task.passed_count,
        "failed_count": task.failed_count,
        "skipped_count": task.skipped_count,
        "cancel_requested": bool(task.cancel_requested),
        "finished_at": task.finished_at,
    }
