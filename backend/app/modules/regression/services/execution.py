"""回归任务明细执行：从数据快照构建上下文、按接口类型分发、超时与网络重试。

任务执行遵循「使用创建任务时的数据快照」原则：快照只保存配置与 Secret ID，
凭据在执行前 JIT 解密，结果落库前脱敏。
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionTaskItem
from ..context import RegressionDataContext
from ..runners.cancellation import RegressionCancelledError
from ..runners import retry as retry_policy
from . import credential_service, debug_service, redaction
from .storage import strip_raw_messages

logger = logging.getLogger(__name__)

_RETRYABLE_KEYWORDS = (
    "502", "503", "504",
    "connection reset", "connectionrefused", "econnrefused", "econnreset",
    "connectionclosed", "connection aborted", "connect call failed",
    "连接重置", "连接失败", "连接被关闭", "连接异常", "网络异常", "网络错误",
    "暂时不可用", "服务不可用", "无法连接", "远程主机",
    "ws 连接或请求失败", "ws 握手失败", "ws 流式响应空闲超时",
)


def is_retryable_error(reason: str) -> bool:
    """网络类错误可重试；断言/校验/业务失败不重试。"""
    return retry_policy.is_retryable_error(reason)


def classify_error(reason: str) -> str:
    return retry_policy.classify_error(reason)


async def build_context_from_snapshot(
    db: AsyncSession, snapshot: dict[str, Any]
) -> RegressionDataContext:
    """从任务明细快照构建上下文；robot 凭据在此 JIT 解密，仅存内存。"""
    return RegressionDataContext(
        id=int(snapshot.get("regression_data_id") or 0),
        project_id=int(snapshot.get("project_id") or 0),
        environment_id=int(snapshot.get("environment_id") or 0),
        environment_name=snapshot.get("environment_name") or "",
        data_type=snapshot.get("data_type") or "",
        verification_method=snapshot.get("verification_method") or "",
        file_format=snapshot.get("file_format") or "",
        agent=snapshot.get("agent") or "",
        workflow_name=snapshot.get("workflow_name") or "",
        username=snapshot.get("username") or "",
        robot_id=snapshot.get("robot_id") or "",
        flow_uuid=snapshot.get("flow_uuid") or "",
        tenant_name=snapshot.get("tenant_name") or "",
        questions=list(snapshot.get("questions") or []),
        expected_answers=list(snapshot.get("expected_answers") or []),
        robot_key=await credential_service.decrypt(db, snapshot.get("robot_key_secret_id")),
        robot_token=await credential_service.decrypt(db, snapshot.get("robot_token_secret_id")),
    )


async def execute_task_item(
    db: AsyncSession,
    item: AutomationRegressionTaskItem,
    workflow_upload_rows: list[RegressionDataContext],
    *,
    cancel_check: Callable[[], Awaitable[None]] | None = None,
    max_attempts_override: int | None = None,
) -> tuple[bool, str, str, dict[str, Any]]:
    """执行单条任务明细，返回 (是否通过, 失败原因, 错误分类, 脱敏后的结果数据)。"""
    snapshot = item.data_snapshot or {}
    api_type = item.api_type or "openapi"
    max_attempts = max(1, int(
        max_attempts_override if max_attempts_override is not None else item.max_attempts or 1
    ))

    ctx = await build_context_from_snapshot(db, snapshot)
    ws_url = (snapshot.get("ws_address") or "").strip()
    http_url = (snapshot.get("http_address") or "").strip()
    auth_token = await credential_service.decrypt(db, snapshot.get("env_secret_id"))

    handler = debug_service.get_execution_handler(ctx, api_type)
    handler_name = handler.__name__ if handler else "unsupported"
    logger.info(
        "回归任务明细开始: item_id=%s api_type=%s handler=%s attempts=%s",
        item.id,
        api_type,
        handler_name,
        max_attempts,
    )

    last_reason = ""
    result_data: dict[str, Any] = {}
    passed = False
    actual_attempt = 0
    for attempt in range(1, max_attempts + 1):
        if cancel_check is not None:
            try:
                await cancel_check()
            except RegressionCancelledError as exc:
                exc.attempt_no = actual_attempt
                raise
        actual_attempt = attempt
        try:
            if handler is None:
                passed, reason, result_data = False, debug_service.unsupported_execution_reason(ctx, api_type), {}
            else:
                passed, reason, result_data = await debug_service.run_handler_with_timeout(
                    handler, ctx, ws_url, http_url, workflow_upload_rows, auth_token,
                    api_type=api_type,
                )
        except asyncio.TimeoutError:
            logger.warning("回归任务明细执行超时: item_id=%s api_type=%s", item.id, api_type)
            passed, reason, result_data = False, "执行超时", {}
        except Exception as exc:
            logger.exception("回归任务明细执行异常: item_id=%s api_type=%s", item.id, api_type)
            passed, reason, result_data = False, f"执行异常: {exc}", {}

        last_reason = reason
        if passed:
            break
        if not is_retryable_error(reason) or attempt >= max_attempts:
            break
        logger.info("回归任务明细网络重试: item_id=%s attempt=%s/%s reason=%s",
                    item.id, attempt + 1, max_attempts, reason)

    result_data = strip_raw_messages(redaction.redact_sensitive(result_data or {}))
    if isinstance(result_data, dict):
        result_data.setdefault("regression_data_id", snapshot.get("regression_data_id"))
        result_data.setdefault("api_type", api_type)
        result_data.setdefault("execution_handler", handler_name)
        result_data.setdefault("attempt_no", actual_attempt)
    logger.info(
        "回归任务明细结束: item_id=%s api_type=%s status=%s reason=%s",
        item.id,
        api_type,
        "passed" if passed else "failed",
        last_reason,
    )
    return passed, last_reason, classify_error(last_reason), result_data
