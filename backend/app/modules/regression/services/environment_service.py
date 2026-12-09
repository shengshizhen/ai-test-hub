"""回归环境服务：连接检查与序列化。"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
import websockets

from app.db.models import AutomationRegressionEnvironment
from sqlalchemy.ext.asyncio import AsyncSession

from ..runners.auth_headers import build_authorization_header
from ..runners.ws_query_runner import normalize_ws_url
from . import credential_service

logger = logging.getLogger(__name__)


async def environment_out(
    db: AsyncSession, environment: AutomationRegressionEnvironment
) -> dict[str, Any]:
    return {
        "id": environment.id,
        "project_id": environment.project_id,
        "name": environment.name,
        "description": environment.description or "",
        "http_address": environment.http_address or "",
        "ws_address": environment.ws_address or "",
        "has_secret": bool(environment.secret_id),
        "auth_token_masked": await credential_service.secret_mask(db, environment.secret_id),
        "status": environment.status,
        "last_check_status": environment.last_check_status or "",
        "last_check_message": environment.last_check_message or "",
        "last_checked_at": environment.last_checked_at,
        "created_at": environment.created_at,
        "updated_at": environment.updated_at,
    }


async def check_environment_connection(
    db: AsyncSession, environment: AutomationRegressionEnvironment
) -> dict[str, Any]:
    """测试 HTTP 与 WS 地址连通性，返回 {status, message, duration_ms}。"""
    token = await credential_service.decrypt(db, environment.secret_id)
    http_address = (environment.http_address or "").strip()
    ws_address = (environment.ws_address or "").strip()
    messages: list[str] = []
    started = asyncio.get_running_loop().time()

    if http_address:
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                resp = await client.get(http_address)
            messages.append(f"HTTP {resp.status_code}")
        except Exception as exc:
            messages.append(f"HTTP 失败: {exc}")

    if ws_address:
        try:
            url = normalize_ws_url(ws_address)
            extra = build_authorization_header(token) or {}
            async with websockets.connect(
                url, open_timeout=10, close_timeout=5, max_size=10 * 1024 * 1024,
                additional_headers=extra,
            ) as _ws:
                pass
            messages.append("WS 连接成功")
        except Exception as exc:
            messages.append(f"WS 失败: {exc}")

    duration_ms = int((asyncio.get_running_loop().time() - started) * 1000)
    if not http_address and not ws_address:
        return {"status": "failed", "message": "环境未配置 HTTP/WS 地址", "duration_ms": 0}

    failed = [msg for msg in messages if "失败" in msg]
    status = "failed" if failed else "ok"
    return {"status": status, "message": "；".join(messages) or "连接成功", "duration_ms": duration_ms}
