"""智能体/对话流 + 上传文件 HTTP 验证流程（自源项目 upload_image_runner.py 异步移植）。"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

from ..context import RegressionDataContext
from .common.logging import log_request_response
from .constants import (
    DEFAULT_TENANT_NAME,
    DEFAULT_USERNAME,
    FILE_UPLOAD_PATH,
    HTTP_REQUEST_TIMEOUT,
    OFFLINE_TASK_START_PATH,
    OFFLINE_TASK_STATUS_PATH,
    OFFLINE_TASK_STATUS_FIRST_WAIT_SECONDS,
    OFFLINE_TASK_STATUS_MAX_WAIT_SECONDS,
    OFFLINE_TASK_STATUS_POLL_INTERVAL_SECONDS,
    OFFLINE_TASK_SUCCESS_STATUS,
    SUCCESS_CODE,
)
from .file_info import UploadFileInfo, get_upload_directory, pick_upload_file_by_format

logger = logging.getLogger(__name__)


def normalize_http_url(http_address: str, path: str = '') -> str:
    """规范化 HTTP 基础地址并拼接 API 路径。"""
    base = (http_address or '').strip().rstrip('/')
    if not base:
        return ''
    if not base.startswith(('http://', 'https://')):
        base = f'https://{base.lstrip("/")}'
    if not path:
        return base
    api_path = path if path.startswith('/') else f'/{path}'
    return f'{base}{api_path}'


def build_robot_headers(robot_key: str, robot_token: str, auth_token: str = '') -> dict[str, str]:
    headers = {
        'Content-Type': 'application/json',
        'cybertron-robot-key': robot_key,
        'cybertron-robot-token': robot_token,
    }
    return headers


def build_file_upload_form_fields(file_info: UploadFileInfo) -> dict[str, str]:
    """从文件信息构建上传表单字段（图片/音频相同）。"""
    return {
        'file_hash': file_info.md5_hash,
        'file_name': file_info.file_name,
        'file_short_hash': file_info.short_hash,
        'file_size': str(file_info.size),
        'mime_type': file_info.mime_type,
    }


def _check_response_code(response_data: dict[str, Any], step: str) -> tuple[bool, str]:
    code = str(response_data.get('code', '')).strip()
    if code != SUCCESS_CODE:
        message = response_data.get('message') or response_data.get('msg') or ''
        return False, f'{step}失败: code 期望 {SUCCESS_CODE}，实际 {code or "空"}' + (f'，{message}' if message else '')
    return True, ''


async def upload_file(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    file_info: UploadFileInfo,
    auth_token: str = '',
    *,
    file_format: str = '',
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """
    POST /openapi/v1/file/upload

    请求头：cybertron-robot-key、cybertron-robot-token（来自回归数据）
    请求体：multipart/form-data
      - file_hash / file_name / file_short_hash / file_size / mime_type（文本字段）
      - file_data（文件字段，图片来自 pictures/，音频来自 video/）
    成功：code=000000，提取 data.file_uid 为 file_uuid
    """
    url = normalize_http_url(http_base_url, FILE_UPLOAD_PATH)
    file_path = Path(file_info.path)
    if not file_path.is_file():
        return False, f'上传文件不存在: {file_path}', {}

    robot_key = (robot_key or '').strip()
    robot_token = (robot_token or '').strip()
    if not robot_key or not robot_token:
        return False, '缺少 robot_key 或 robot_token', {}

    form_fields = build_file_upload_form_fields(file_info)
    # 表单字段同时作为 URL 查询参数（与源项目 curl 一致）
    query_string = urlencode({**form_fields, 'file_data': ''})
    url = f'{url}?{query_string}'
    request_meta = {
        'url': url,
        'method': 'POST',
        'headers': build_robot_headers(robot_key, robot_token, auth_token),
        'form_fields': form_fields,
        'file_format': (file_format or '').strip(),
        'file_data': {
            'field_name': 'file_data',
            'type': 'file',
            'file_name': file_info.file_name,
            'local_path': str(file_path),
        },
    }

    try:
        log_request_response(stage="regression.offline.upload.send", request=request_meta)
        with file_path.open('rb') as fp:
            files = {'file_data': (file_info.file_name, fp, file_info.mime_type)}
            headers = {
                'cybertron-robot-key': robot_key,
                'cybertron-robot-token': robot_token,
            }
            # 不手动设置 Content-Type，让 httpx 根据 files= 参数自动生成
            # multipart/form-data; boundary=...，否则服务端无法解析 multipart body
            if client is not None:
                response = await client.post(url, data=form_fields, files=files, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                    response = await async_client.post(url, data=form_fields, files=files, headers=headers)
        response.raise_for_status()
        response_data = response.json()
        log_request_response(stage="regression.offline.upload.recv", response=response_data, extra={"url": url})
    except httpx.HTTPError as exc:
        reason = f'文件上传请求失败: {exc}'
        logger.error('%s url=%s', reason, url)
        return False, reason, {'request': request_meta}
    except ValueError as exc:
        reason = f'文件上传响应非 JSON: {exc}'
        return False, reason, {'request': request_meta}

    result_payload = {'request': request_meta, 'response': response_data}
    passed, reason = _check_response_code(response_data, '文件上传')
    if not passed:
        return False, reason, result_payload

    file_uuid, extract_reason = _extract_file_uuid(response_data)
    if not file_uuid:
        return False, extract_reason, result_payload

    result_payload['file_uuid'] = file_uuid
    return True, '', result_payload


def _extract_file_uuid(response_data: dict[str, Any]) -> tuple[str | None, str]:
    data = response_data.get('data')
    if not isinstance(data, dict):
        return None, '上传响应缺少 data 字段'
    file_uuid = data.get('file_uid') or data.get('file_uuid')
    if not file_uuid:
        return None, '上传响应缺少 data.file_uid'
    return str(file_uuid), ''


def _extract_task_id(response_data: dict[str, Any]) -> tuple[int | None, str]:
    data = response_data.get('data')
    if not isinstance(data, dict):
        return None, '离线任务启动响应缺少 data 字段'
    task_id = data.get('task_id')
    if task_id is None:
        return None, '离线任务启动响应缺少 data.task_id'
    try:
        return int(task_id), ''
    except (TypeError, ValueError):
        return None, f'离线任务 task_id 无效: {task_id}'


def build_offline_start_payload(
    data_row: RegressionDataContext,
    workflow_row: RegressionDataContext,
    file_uuid: str,
    file_name: str,
) -> dict[str, Any]:
    username = (data_row.username or '').strip() or DEFAULT_USERNAME
    flow_uuid = (workflow_row.flow_uuid or '').strip()
    tenant_name = (workflow_row.tenant_name or '').strip() or DEFAULT_TENANT_NAME
    return {
        'username': username,
        'flow_uuid': flow_uuid,
        'tenant_name': tenant_name,
        'mode': 1,
        'inputs': {},
        'files': [
            [
                {
                    'file_list_info': [
                        {
                            'file_uuid': file_uuid,
                            'file_name': file_name,
                        }
                    ]
                }
            ]
        ],
    }


async def start_offline_task(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    payload: dict[str, Any],
    auth_token: str = '',
    *,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """调用 /openapi/v1/chatflow/offline_task/start/ 启动离线任务。"""
    url = normalize_http_url(http_base_url, OFFLINE_TASK_START_PATH)
    headers = build_robot_headers(robot_key, robot_token, auth_token)
    request_meta = {'url': url, 'payload': payload, 'headers': headers}

    try:
        log_request_response(stage="regression.offline.start.send", request=request_meta)
        if client is not None:
            response = await client.post(url, json=payload, headers=headers)
        else:
            async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                response = await async_client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        response_data = response.json()
        log_request_response(stage="regression.offline.start.recv", response=response_data, extra={"url": url})
    except httpx.HTTPError as exc:
        reason = f'离线任务启动请求失败: {exc}'
        logger.error('%s url=%s', reason, url)
        return False, reason, {'request': request_meta}
    except ValueError as exc:
        reason = f'离线任务启动响应非 JSON: {exc}'
        return False, reason, {'request': request_meta}

    result_payload = {'request': request_meta, 'response': response_data}
    passed, reason = _check_response_code(response_data, '离线任务启动')
    if not passed:
        return False, reason, result_payload

    task_id, extract_reason = _extract_task_id(response_data)
    if task_id is None:
        return False, extract_reason, result_payload

    result_payload['task_id'] = task_id
    return True, '', result_payload


async def _fetch_offline_task_status_once(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    task_id: int,
    username: str,
    auth_token: str = '',
    *,
    attempt: int | None = None,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any], int | None]:
    """单次查询离线任务状态，返回 (是否成功, 失败原因, 结果载荷, task_status)。"""
    base_url = normalize_http_url(http_base_url, OFFLINE_TASK_STATUS_PATH)
    query = urlencode({'task_id': task_id})
    url = f'{base_url}?{query}'
    headers = build_robot_headers(robot_key, robot_token, auth_token)
    headers['username'] = username
    request_meta = {
        'url': url,
        'method': 'GET',
        'headers': headers,
        'task_id': task_id,
        'username': username,
    }
    if attempt is not None:
        request_meta['attempt'] = attempt

    logger.info(
        '离线任务状态查询请求: task_id=%s attempt=%s url=%s',
        task_id,
        attempt if attempt is not None else '-',
        url,
    )

    try:
        log_request_response(stage="regression.offline.status.send", request=request_meta)
        if client is not None:
            response = await client.get(url, headers=headers)
        else:
            async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                response = await async_client.get(url, headers=headers)
        response.raise_for_status()
        response_data = response.json()
        log_request_response(stage="regression.offline.status.recv", response=response_data, extra={"url": url, "attempt": attempt})
    except httpx.HTTPError as exc:
        reason = f'离线任务状态查询失败: {exc}'
        logger.error('%s url=%s', reason, url)
        return False, reason, {'request': request_meta}, None
    except ValueError as exc:
        reason = f'离线任务状态响应非 JSON: {exc}'
        return False, reason, {'request': request_meta}, None

    result_payload = {'request': request_meta, 'response': response_data}
    passed, reason = _check_response_code(response_data, '离线任务状态查询')
    if not passed:
        return False, reason, result_payload, None

    data = response_data.get('data')
    if not isinstance(data, dict):
        return False, '离线任务状态响应缺少 data 字段', result_payload, None

    task_status = data.get('task_status')
    result_payload['task_status'] = task_status
    # 离线任务状态断言：task_status=7 且外层 status=5
    outer_status = response_data.get('status')
    if outer_status is not None and int(outer_status) != 5:
        return False, (
            f'离线任务状态未通过: status 期望 5，实际 {outer_status}'
        ), result_payload, task_status
    # task_status=8: 解析失败，终止轮询
    if task_status == 8:
        return False, '离线任务解析失败（task_status=8）', result_payload, task_status
    if task_status == OFFLINE_TASK_SUCCESS_STATUS:
        return True, '', result_payload, task_status

    return False, (
        f'离线任务状态未通过: task_status 期望 {OFFLINE_TASK_SUCCESS_STATUS}，'
        f'实际 {task_status if task_status is not None else "空"}'
    ), result_payload, task_status


def _build_offline_status_result(
    *,
    task_id: int,
    task_status: int | None,
    attempts: list[dict[str, Any]],
    final_attempt: int,
    final_payload: dict[str, Any],
) -> dict[str, Any]:
    """汇总离线任务状态查询结果，始终附带最后一次查询的请求/响应。"""
    result: dict[str, Any] = {
        'task_id': task_id,
        'task_status': task_status,
        'attempts': attempts,
        'final_attempt': final_attempt,
        'final_result': final_payload,
    }
    if final_payload.get('request') is not None:
        result['request'] = final_payload['request']
    if final_payload.get('response') is not None:
        result['response'] = final_payload['response']
    return result


async def query_offline_task_status(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    task_id: int,
    username: str,
    auth_token: str = '',
    *,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """
    查询离线任务状态：先等待 10s 查一次，之后每 5s 轮询；
    总耗时超过 5 分钟且 task_status 仍不为 7 则判定失败。
    """
    attempts: list[dict[str, Any]] = []
    last_reason = ''
    last_payload: dict[str, Any] = {}
    last_status: int | None = None

    logger.info(
        '离线任务状态查询首次等待: task_id=%s wait=%ss',
        task_id,
        OFFLINE_TASK_STATUS_FIRST_WAIT_SECONDS,
    )
    started_at = asyncio.get_running_loop().time()
    await asyncio.sleep(OFFLINE_TASK_STATUS_FIRST_WAIT_SECONDS)

    attempt_no = 0
    while True:
        attempt_no += 1
        elapsed_seconds = asyncio.get_running_loop().time() - started_at

        passed, reason, attempt_payload, task_status = await _fetch_offline_task_status_once(
            http_base_url,
            robot_key,
            robot_token,
            task_id,
            username,
            auth_token,
            attempt=attempt_no,
            client=client,
        )
        attempts.append({
            'attempt': attempt_no,
            'elapsed_seconds': round(elapsed_seconds, 2),
            'passed': passed,
            'task_status': task_status,
            'reason': reason,
            'result': attempt_payload,
        })
        last_payload = attempt_payload
        last_status = task_status

        if passed:
            return True, '', _build_offline_status_result(
                task_id=task_id,
                task_status=task_status,
                attempts=attempts,
                final_attempt=attempt_no,
                final_payload=attempt_payload,
            )

        # task_status=8: 解析失败，终止轮询
        if task_status == 8:
            return False, reason, _build_offline_status_result(
                task_id=task_id,
                task_status=task_status,
                attempts=attempts,
                final_attempt=attempt_no,
                final_payload=attempt_payload,
            )

        last_reason = reason

        elapsed_seconds = asyncio.get_running_loop().time() - started_at
        if elapsed_seconds >= OFFLINE_TASK_STATUS_MAX_WAIT_SECONDS:
            break

        wait_seconds = min(
            OFFLINE_TASK_STATUS_POLL_INTERVAL_SECONDS,
            OFFLINE_TASK_STATUS_MAX_WAIT_SECONDS - elapsed_seconds,
        )
        if wait_seconds <= 0:
            break

        logger.info(
            '离线任务状态查询轮询等待: task_id=%s next_attempt=%s wait=%ss elapsed=%ss',
            task_id,
            attempt_no + 1,
            round(wait_seconds, 2),
            round(elapsed_seconds, 2),
        )
        await asyncio.sleep(wait_seconds)

    return False, last_reason or (
        f'离线任务状态未通过: 超过 {OFFLINE_TASK_STATUS_MAX_WAIT_SECONDS}s 仍未达到 '
        f'task_status={OFFLINE_TASK_SUCCESS_STATUS}，'
        f'最后为 {last_status if last_status is not None else "空"}'
    ), _build_offline_status_result(
        task_id=task_id,
        task_status=last_status,
        attempts=attempts,
        final_attempt=attempt_no,
        final_payload=last_payload,
    )


def resolve_workflow_upload_row(
    data_row: RegressionDataContext,
    workflow_upload_rows: list[RegressionDataContext],
) -> RegressionDataContext | None:
    """查找 flow_uuid 配置；对话流+上传文件数据直接使用自身，智能体+上传文件则匹配同环境配置。"""
    if (
        data_row.data_type == 'workflow'
        and data_row.verification_method == 'upload_image'
    ):
        return data_row

    if not workflow_upload_rows:
        return None

    agent_name = (data_row.agent or '').strip()
    for row in workflow_upload_rows:
        if row.agent == agent_name:
            return row
    return workflow_upload_rows[0]


def pick_upload_file_info(file_format: str = '') -> tuple[UploadFileInfo | None, str]:
    file_info = pick_upload_file_by_format(file_format)
    if file_info:
        return file_info, ''
    format_label = {'image': '图片', 'audio': '音频'}.get(file_format, file_format or '任意')
    dir_label = {'image': 'pictures', 'audio': 'video'}.get((file_format or '').strip(), 'pictures')
    return None, f'{dir_label} 目录下没有可上传的{format_label}文件'


async def execute_upload_image_verification(
    http_base_url: str,
    data_row: RegressionDataContext,
    workflow_upload_rows: list[RegressionDataContext],
    *,
    auth_token: str = '',
) -> tuple[bool, str, dict[str, Any]]:
    """
    上传文件验证（智能体/对话流 + 上传文件）：
    1. 上传文件
    2. 启动离线任务
    3. 查询任务状态，校验 task_status=7
    """
    raw_url = (http_base_url or '').strip()
    if not raw_url:
        return False, '环境未配置 HTTP 地址', {}

    robot_key = (data_row.robot_key or '').strip()
    robot_token = (data_row.robot_token or '').strip()
    if not robot_key or not robot_token:
        return False, '回归数据缺少 robot_key 或 robot_token', {}

    workflow_row = resolve_workflow_upload_row(data_row, workflow_upload_rows)
    if not workflow_row:
        return False, '未找到同环境下类型=对话流、验证方式=上传文件的 flow_uuid 配置', {}
    if not (workflow_row.flow_uuid or '').strip():
        return False, '对话流+上传文件配置缺少 flow_uuid', {}

    file_format = (data_row.file_format or '').strip()
    file_info, file_reason = pick_upload_file_info(file_format)
    if not file_info:
        return False, file_reason, {}

    username = (data_row.username or '').strip() or DEFAULT_USERNAME
    result_data: dict[str, Any] = {
        'file_format': file_format,
        'upload_directory': str(get_upload_directory(file_format)),
        'file_info': file_info.to_dict(),
        'workflow_config': {
            'id': workflow_row.id,
            'agent': workflow_row.agent,
            'workflow_name': workflow_row.workflow_name,
            'flow_uuid': workflow_row.flow_uuid,
            'tenant_name': workflow_row.tenant_name or DEFAULT_TENANT_NAME,
        },
    }

    async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as client:
        passed, reason, upload_result = await upload_file(
            raw_url,
            robot_key,
            robot_token,
            file_info,
            auth_token,
            file_format=file_format,
            client=client,
        )
        result_data['upload'] = upload_result
        if not passed:
            return False, reason, result_data

        file_uuid = upload_result['file_uuid']
        start_payload = build_offline_start_payload(data_row, workflow_row, file_uuid, file_info.file_name)
        passed, reason, start_result = await start_offline_task(
            raw_url, robot_key, robot_token, start_payload, auth_token, client=client,
        )
        result_data['offline_start'] = start_result
        if not passed:
            return False, reason, result_data

        task_id = start_result['task_id']
        passed, reason, status_result = await query_offline_task_status(
            raw_url, robot_key, robot_token, task_id, username, auth_token, client=client,
        )
        result_data['offline_status'] = status_result
        if not passed:
            return False, reason, result_data

    result_data['file_uuid'] = file_uuid
    result_data['task_id'] = task_id
    return True, '', result_data
