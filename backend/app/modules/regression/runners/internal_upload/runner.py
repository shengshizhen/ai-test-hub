"""Public orchestration entrypoint for the internal upload runner."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse, urlunparse

from app.modules.regression.context import RegressionDataContext
from app.modules.regression.runners.auth_headers import normalize_auth_token
from app.modules.regression.runners.constants import INTERNAL_API_MESSAGE_SOURCE
from app.modules.regression.runners.file_info import UploadFileInfo
from app.modules.regression.runners.jwt_auth import get_jwt_authorization
from app.modules.regression.runners.offline_upload_runner import normalize_http_url, pick_upload_file_info
from app.modules.regression.runners.segment_code import generate_random_segment_code
from app.modules.regression.runners.ws_query_runner import format_ws_error

logger = logging.getLogger(__name__)
DEFAULT_INTERNAL_DIALOG_PATH = "/api/ws/dialog_v1/"


def build_internal_dialog_ws_url(ws_address: str) -> str:
    raw = (ws_address or "").strip()
    if not raw:
        return ""
    if raw.startswith("https://"):
        raw = f"wss://{raw[8:]}"
    elif raw.startswith("http://"):
        raw = f"ws://{raw[7:]}"
    elif not raw.startswith(("ws://", "wss://")):
        raw = f"wss://{raw.lstrip('/') }"
    parsed = urlparse(raw)
    return urlunparse((parsed.scheme or "wss", parsed.netloc, DEFAULT_INTERNAL_DIALOG_PATH, "", parsed.query, ""))


def build_init_payload(data_row: RegressionDataContext, auth_token: str) -> dict[str, Any]:
    return {
        "HTTP_AUTHORIZATION": normalize_auth_token(auth_token),
        "sessionId": None,
        "X-Auth-Provider": "",
        "question": "",
        "robot_id": (data_row.robot_id or "").strip(),
        "flow_uuid": (data_row.flow_uuid or "").strip(),
        "segment_code": generate_random_segment_code(),
        "session_id": "",
        "node_debug": True,
        "node_id": "",
        "node_inputs": {},
        "message_source": INTERNAL_API_MESSAGE_SOURCE,
        "language": "zh_CN",
    }


def build_upload_payload(
    data_row: RegressionDataContext,
    auth_token: str,
    *,
    dialog_id: str,
    session_id: str,
    flow_uuid: str,
) -> dict[str, Any]:
    return {
        "robot_id": (data_row.robot_id or "").strip(),
        "flow_uuid": (flow_uuid or "").strip(),
        "session_id": session_id,
        "HTTP_AUTHORIZATION": normalize_auth_token(auth_token),
        "sessionId": None,
        "X-Auth-Provider": "",
        "question": "",
        "type": "upload",
        "upload_payload": {"upload_flag": 2},
        "node_debug": True,
        "dialog_id": dialog_id,
        "language": "zh_CN",
    }


async def execute_internal_api_upload_verification(
    ws_url: str,
    http_url: str,
    data_row: RegressionDataContext,
    *,
    auth_token: str = "",
) -> tuple[bool, str, dict[str, Any]]:
    raw_ws_url = (ws_url or "").strip()
    raw_http_url = (http_url or "").strip()
    if not raw_ws_url:
        return False, "环境未配置 WS 地址", {}
    if not raw_http_url:
        return False, "环境未配置 HTTP 地址", {}
    if not (data_row.robot_id or "").strip():
        return False, "回归数据缺少 robot_id", {}
    if not (data_row.flow_uuid or "").strip():
        return False, "回归数据缺少 flow_uuid", {}
    token = normalize_auth_token(auth_token)
    # 优先使用 JWT 动态 Token（内网 API dialog_v1 需要 daily refresh 的 JWT）
    jwt_token = get_jwt_authorization(data_row.environment_name)
    if jwt_token:
        token = jwt_token
    if not token:
        return False, "环境未配置鉴权 Token", {}
    file_format = (data_row.file_format or "").strip()
    file_info = None
    if file_format:
        file_info, file_reason = pick_upload_file_info(file_format)
        if not file_info:
            return False, file_reason, {}

    url = build_internal_dialog_ws_url(raw_ws_url)
    try:
        from app.modules.regression.runners import internal_upload_runner as legacy

        if file_info:
            flow_result = await legacy._run_internal_upload_flow(
                url,
                raw_http_url,
                data_row,
                token,
                file_info,
                file_format=file_format,
            )
        else:
            # query-only 模式：dialog_v1 连接 + init 验证，不上传文件
            flow_result = await legacy._run_internal_query_flow(
                url,
                data_row,
                token,
            )
    except Exception as exc:
        reason = format_ws_error(exc, url)
        logger.error("内网 API 执行失败: agent=%s url=%s reason=%s", data_row.agent, url, reason)
        return False, reason, {"ws_url": url}
    passed = bool(flow_result.pop("passed", False))
    reason = flow_result.pop("reason", "")
    flow_result.update({
        "ws_url": url,
        "file_info": file_info.to_dict() if file_info else {},
        "file_format": file_format,
    })
    return passed, reason, flow_result
