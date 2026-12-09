"""WebSocket message collection for the internal upload runner."""

from __future__ import annotations

import asyncio
from typing import Any

import websockets

from app.modules.regression.runners.common.logging import log_request_response
from app.modules.regression.runners.constants import (
    INTERNAL_API_STREAM_CODE,
    SUCCESS_CODE,
    WS_RECV_TIMEOUT,
    WS_STREAM_IDLE_TIMEOUT,
)
from app.modules.regression.runners.ws_query_runner import (
    is_flow_terminal_frame,
    parse_ws_message,
)


def validate_stream_message(message: dict[str, Any], step: str) -> tuple[bool, str]:
    if message.get("error"):
        return False, f'{step}失败: {message.get("error")}'
    code = str(message.get("code", "")).strip()
    if code and code not in (SUCCESS_CODE, INTERNAL_API_STREAM_CODE):
        detail = message.get("message") or message.get("msg") or ""
        reason = (
            f"{step}失败: code 非预期，允许 {SUCCESS_CODE}/{INTERNAL_API_STREAM_CODE}，"
            f"实际 {code}"
        )
        return False, reason + (f"，{detail}" if detail else "")
    return True, ""


async def collect_stream_messages(
    websocket,
    deadline: float,
    *,
    stream_idle_timeout: float | None = None,
    stage: str | None = None,
) -> list[dict[str, Any]]:
    idle_limit = (
        stream_idle_timeout
        if stream_idle_timeout is not None
        else WS_STREAM_IDLE_TIMEOUT
    )
    messages: list[dict[str, Any]] = []
    idle_deadline: float | None = None
    while True:
        now = asyncio.get_running_loop().time()
        remaining = deadline - now
        if remaining <= 0 or (idle_deadline is not None and now >= idle_deadline):
            break
        recv_timeout = min(WS_RECV_TIMEOUT, remaining)
        if idle_deadline is not None:
            recv_timeout = min(recv_timeout, idle_deadline - now)
        if recv_timeout <= 0:
            break
        try:
            raw = await asyncio.wait_for(websocket.recv(), timeout=recv_timeout)
        except (asyncio.TimeoutError, websockets.exceptions.ConnectionClosed):
            break
        parsed = parse_ws_message(raw)
        if not parsed:
            continue
        if stage:
            log_request_response(stage=stage, response=parsed)
        messages.append(parsed)
        # 对话流走到 flow_exit(002001) / 会话结束(002005) 就收完，不必再等空闲超时。
        # 注意：结束帧的顶层 code 可能是 400000（业务码在 data.code），所以终态判定
        # 不能只看顶层 code，否则会把 002005 当成中间态一直等到超时。
        if is_flow_terminal_frame(parsed):
            break
        idle_deadline = asyncio.get_running_loop().time() + idle_limit
    return messages


def find_first_error_message(
    messages: list[dict[str, Any]],
    step: str,
) -> tuple[dict[str, Any] | None, str]:
    for message in messages:
        passed, reason = validate_stream_message(message, step)
        if not passed:
            return message, reason
    return None, ""
