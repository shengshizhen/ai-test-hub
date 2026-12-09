"""HTTP upload client for the internal chatflow runner."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import httpx

from app.modules.regression.runners.auth_headers import normalize_auth_token
from app.modules.regression.runners.common.logging import log_request_response
from app.modules.regression.runners.constants import (
    HTTP_REQUEST_TIMEOUT,
    INTERNAL_API_CHATFLOW_UPLOAD_PATH,
    INTERNAL_API_UPLOAD_AUDIO_CATEGORY,
    INTERNAL_API_UPLOAD_AUDIO_CATEGORY_ID,
    INTERNAL_API_UPLOAD_IMAGE_CATEGORY,
    INTERNAL_API_UPLOAD_IMAGE_CATEGORY_ID,
    SUCCESS_CODE,
)
from app.modules.regression.runners.file_info import UploadFileInfo
from app.modules.regression.runners.offline_upload_runner import normalize_http_url

logger = logging.getLogger(__name__)


def _check_http_response_code(response_data: dict[str, Any], step: str) -> tuple[bool, str]:
    code = str(response_data.get("code", "")).strip()
    if code != SUCCESS_CODE:
        message = response_data.get("message") or response_data.get("msg") or ""
        reason = f'{step}失败: code 期望 {SUCCESS_CODE}，实际 {code or "空"}'
        return False, reason + (f"，{message}" if message else "")
    return True, ""


def get_chatflow_upload_category(file_format: str) -> tuple[str, str]:
    if (file_format or "").strip() == "audio":
        return INTERNAL_API_UPLOAD_AUDIO_CATEGORY, INTERNAL_API_UPLOAD_AUDIO_CATEGORY_ID
    return INTERNAL_API_UPLOAD_IMAGE_CATEGORY, INTERNAL_API_UPLOAD_IMAGE_CATEGORY_ID


def extract_upload_file_id(response_data: dict[str, Any]) -> int | None:
    data = response_data.get("data")
    if not isinstance(data, dict):
        return None
    file_id = data.get("id")
    if file_id is None:
        return None
    try:
        return int(file_id)
    except (TypeError, ValueError):
        return None


async def upload_chatflow_file(
    http_base_url: str,
    *,
    robot_key: str = "",
    robot_token: str = "",
    file_info: UploadFileInfo,
    flow_uuid: str,
    node_id: str,
    session_id: str,
    file_format: str = "image",
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    url = normalize_http_url(http_base_url, INTERNAL_API_CHATFLOW_UPLOAD_PATH)
    robot_key = (robot_key or "").strip()
    robot_token = (robot_token or "").strip()
    if not robot_key or not robot_token:
        return False, "缺少 robot_key 或 robot_token", {}

    file_path = Path(file_info.path)
    if not file_path.is_file():
        return False, f"上传文件不存在: {file_path}", {}

    category, category_id = get_chatflow_upload_category(file_format)
    form_fields = {
        "flow_uuid": flow_uuid,
        "node_id": node_id,
        "session_id": session_id,
        "category": category,
        "category_id": category_id,
        "file_name": file_info.file_name,
    }
    request_meta = {
        "url": url,
        "method": "POST",
        "headers": {
            "cybertron-robot-key": robot_key,
            "cybertron-robot-token": robot_token,
        },
        "form_fields": form_fields,
        "file_format": (file_format or "").strip(),
        "file": {
            "field_name": "file",
            "file_name": file_info.file_name,
            "local_path": str(file_path),
        },
    }

    try:
        log_request_response(stage="regression.internal_upload.chatflow.send", request=request_meta)
        with file_path.open("rb") as file_stream:
            files = {"file": (file_info.file_name, file_stream, file_info.mime_type)}
            headers = {
                "cybertron-robot-key": robot_key,
                "cybertron-robot-token": robot_token,
            }
            if client is not None:
                response = await client.post(url, data=form_fields, files=files, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                    response = await async_client.post(
                        url, data=form_fields, files=files, headers=headers
                    )
        response.raise_for_status()
        response_data = response.json()
        log_request_response(stage="regression.internal_upload.chatflow.recv", response=response_data, extra={"url": url})
    except httpx.HTTPError as exc:
        reason = f"内网 chatflow 文件上传请求失败: {exc}"
        logger.error("%s url=%s", reason, url)
        return False, reason, {"request": request_meta}
    except ValueError as exc:
        reason = f"内网 chatflow 文件上传响应非 JSON: {exc}"
        return False, reason, {"request": request_meta}

    result_payload = {"request": request_meta, "response": response_data}
    passed, reason = _check_http_response_code(response_data, "内网 chatflow 文件上传")
    if not passed:
        return False, reason, result_payload
    file_id = extract_upload_file_id(response_data)
    if file_id is not None:
        result_payload["file_id"] = file_id
    return True, "", result_payload
