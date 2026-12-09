"""HTTP file parsing status queries for the internal upload runner."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from app.modules.regression.runners.auth_headers import normalize_auth_token
from app.modules.regression.runners.common.logging import log_request_response
from app.modules.regression.runners.constants import (
    HTTP_REQUEST_TIMEOUT,
    INTERNAL_API_CHATFLOW_GET_FILE_CONTENT_PATH,
    INTERNAL_API_FILE_PARSE_FAILED_STATUS,
    INTERNAL_API_FILE_PARSE_FINISH_STATUS,
    INTERNAL_API_FILE_PARSE_FIRST_WAIT_SECONDS,
    INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS,
    INTERNAL_API_FILE_PARSE_POLL_INTERVAL_SECONDS,
    INTERNAL_API_FILE_UPLOAD_FAILED_STATUS,
    INTERNAL_API_FILE_UPLOAD_FINISH_STATUS,
    SUCCESS_CODE,
)
from app.modules.regression.runners.offline_upload_runner import normalize_http_url

logger = logging.getLogger(__name__)


def classify_file_status(status: int | None) -> str:
    if status == INTERNAL_API_FILE_PARSE_FINISH_STATUS:
        return "ready"
    if status == INTERNAL_API_FILE_UPLOAD_FINISH_STATUS:
        return "uploading"
    if status == INTERNAL_API_FILE_UPLOAD_FAILED_STATUS:
        return "upload_failed"
    if status == INTERNAL_API_FILE_PARSE_FAILED_STATUS:
        return "parse_failed"
    return "processing"


def build_file_content_poll_result(
    *,
    file_id: int,
    status: int | None,
    response: dict[str, Any],
    attempts: int,
    elapsed_seconds: float,
) -> dict[str, Any]:
    return {
        "file_id": file_id,
        "status": status,
        "response": response,
        "attempts": attempts,
        "elapsed_seconds": elapsed_seconds,
        "state": classify_file_status(status),
    }


def _check_http_response_code(response_data: dict[str, Any], step: str) -> tuple[bool, str]:
    code = str(response_data.get("code", "")).strip()
    if code != SUCCESS_CODE:
        message = response_data.get("message") or response_data.get("msg") or ""
        reason = f'{step}失败: code 期望 {SUCCESS_CODE}，实际 {code or "空"}'
        return False, reason + (f"，{message}" if message else "")
    return True, ""


def _get_file_content_first_item(response_data: dict[str, Any]) -> dict[str, Any] | None:
    data = response_data.get("data")
    if not isinstance(data, list) or not data:
        return None
    first_item = data[0]
    return first_item if isinstance(first_item, dict) else None


def _is_file_ready_for_submit(file_item: dict[str, Any]) -> bool:
    status = file_item.get("status")
    if file_item.get("is_parse"):
        return status == INTERNAL_API_FILE_PARSE_FINISH_STATUS
    return status == INTERNAL_API_FILE_UPLOAD_FINISH_STATUS


def _is_file_terminal_failure(file_item: dict[str, Any]) -> bool:
    return file_item.get("status") in (
        INTERNAL_API_FILE_UPLOAD_FAILED_STATUS,
        INTERNAL_API_FILE_PARSE_FAILED_STATUS,
    )


def _build_legacy_poll_result(
    *,
    file_id: int,
    file_status: int | None,
    is_parse: bool | None,
    attempts: list[dict[str, Any]],
    final_attempt: int,
    final_payload: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "file_id": file_id,
        "file_status": file_status,
        "is_parse": is_parse,
        "attempts": attempts,
        "final_attempt": final_attempt,
        "final_result": final_payload,
    }
    if final_payload.get("request") is not None:
        result["request"] = final_payload["request"]
    if final_payload.get("response") is not None:
        result["response"] = final_payload["response"]
    return result


async def query_chatflow_file_content_once(
    http_base_url: str,
    auth_token: str,
    file_id: int,
    *,
    attempt: int = 1,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any], int | None, bool | None]:
    url = normalize_http_url(http_base_url, INTERNAL_API_CHATFLOW_GET_FILE_CONTENT_PATH)
    token = normalize_auth_token(auth_token)
    if not token:
        return False, "环境未配置鉴权 Token", {}, None, None
    payload = {"file_ids": [file_id]}
    request_meta = {
        "url": url,
        "method": "POST",
        "headers": {"Authorization": token},
        "body": payload,
        "attempt": attempt,
    }
    try:
        log_request_response(stage="regression.internal_upload.file_content.send", request=request_meta)
        if client is not None:
            response = await client.post(url, json=payload, headers={"Authorization": token})
        else:
            async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                response = await async_client.post(
                    url, json=payload, headers={"Authorization": token}
                )
        response.raise_for_status()
        response_data = response.json()
        log_request_response(stage="regression.internal_upload.file_content.recv", response=response_data, extra={"url": url, "attempt": attempt})
    except httpx.HTTPError as exc:
        reason = f"查询文件解析状态请求失败: {exc}"
        logger.error("%s url=%s file_id=%s", reason, url, file_id)
        return False, reason, {"request": request_meta}, None, None
    except ValueError as exc:
        reason = f"查询文件解析状态响应非 JSON: {exc}"
        return False, reason, {"request": request_meta}, None, None
    attempt_payload = {"request": request_meta, "response": response_data, "file_id": file_id}
    passed, reason = _check_http_response_code(response_data, "查询文件解析状态")
    if not passed:
        return False, reason, attempt_payload, None, None
    file_item = _get_file_content_first_item(response_data)
    if not file_item:
        return False, "查询文件解析状态响应 data 列表为空", attempt_payload, None, None
    file_status = file_item.get("status")
    is_parse = bool(file_item.get("is_parse"))
    if _is_file_terminal_failure(file_item):
        error_msg = file_item.get("error_msg") or ""
        reason = f"文件处理失败: status={file_status}"
        return False, reason + (f"，{error_msg}" if error_msg else ""), attempt_payload, file_status, is_parse
    if _is_file_ready_for_submit(file_item):
        return True, "", attempt_payload, file_status, is_parse
    expected = INTERNAL_API_FILE_PARSE_FINISH_STATUS if is_parse else INTERNAL_API_FILE_UPLOAD_FINISH_STATUS
    return False, f"文件未就绪: status={file_status}，期望 {expected}", attempt_payload, file_status, is_parse


async def wait_chatflow_file_ready(
    http_base_url: str,
    auth_token: str,
    file_id: int,
    *,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    attempts: list[dict[str, Any]] = []
    last_reason = ""
    last_payload: dict[str, Any] = {}
    last_status: int | None = None
    last_is_parse: bool | None = None
    logger.info(
        "文件解析状态查询首次等待: file_id=%s wait=%ss",
        file_id,
        INTERNAL_API_FILE_PARSE_FIRST_WAIT_SECONDS,
    )
    started_at = asyncio.get_running_loop().time()
    await asyncio.sleep(INTERNAL_API_FILE_PARSE_FIRST_WAIT_SECONDS)
    attempt_no = 0
    while True:
        attempt_no += 1
        elapsed_seconds = asyncio.get_running_loop().time() - started_at
        passed, reason, attempt_payload, file_status, is_parse = await query_chatflow_file_content_once(
            http_base_url, auth_token, file_id, attempt=attempt_no, client=client
        )
        attempts.append({
            "attempt": attempt_no,
            "elapsed_seconds": round(elapsed_seconds, 2),
            "passed": passed,
            "file_status": file_status,
            "is_parse": is_parse,
            "reason": reason,
            "result": attempt_payload,
        })
        last_payload = attempt_payload
        last_status = file_status
        last_is_parse = is_parse
        if passed:
            return True, "", _build_legacy_poll_result(
                file_id=file_id,
                file_status=file_status,
                is_parse=is_parse,
                attempts=attempts,
                final_attempt=attempt_no,
                final_payload=attempt_payload,
            )
        last_reason = reason
        elapsed_seconds = asyncio.get_running_loop().time() - started_at
        if elapsed_seconds >= INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS:
            break
        wait_seconds = min(
            INTERNAL_API_FILE_PARSE_POLL_INTERVAL_SECONDS,
            INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS - elapsed_seconds,
        )
        if wait_seconds <= 0:
            break
        logger.info(
            "文件解析状态查询轮询等待: file_id=%s next_attempt=%s wait=%ss elapsed=%ss",
            file_id,
            attempt_no + 1,
            round(wait_seconds, 2),
            round(elapsed_seconds, 2),
        )
        await asyncio.sleep(wait_seconds)
    expected = INTERNAL_API_FILE_PARSE_FINISH_STATUS if last_is_parse else INTERNAL_API_FILE_UPLOAD_FINISH_STATUS
    reason = (
        f"文件解析状态未通过: 超过 {INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS}s 仍未达到 "
        f'status={expected}，最后为 {last_status if last_status is not None else "空"}'
        + (f"（{last_reason}）" if last_reason else "")
    )
    return False, reason, _build_legacy_poll_result(
        file_id=file_id,
        file_status=last_status,
        is_parse=last_is_parse,
        attempts=attempts,
        final_attempt=attempt_no,
        final_payload=last_payload,
    )
