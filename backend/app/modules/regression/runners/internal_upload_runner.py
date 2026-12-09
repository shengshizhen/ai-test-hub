"""对话流 + 上传文件：内网 API WebSocket 验证（自源项目 internal_api_upload_runner.py 异步移植）。"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx
import websockets

from ..context import RegressionDataContext
from .auth_headers import normalize_auth_token
from .constants import (
    HTTP_REQUEST_TIMEOUT,
    INTERNAL_API_CHATFLOW_GET_FILE_CONTENT_PATH,
    INTERNAL_API_CHATFLOW_UPLOAD_PATH,
    INTERNAL_API_FILE_PARSE_FAILED_STATUS,
    INTERNAL_API_FILE_PARSE_FINISH_STATUS,
    INTERNAL_API_FILE_PARSE_FIRST_WAIT_SECONDS,
    INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS,
    INTERNAL_API_FILE_PARSE_POLL_INTERVAL_SECONDS,
    INTERNAL_API_FILE_UPLOAD_FAILED_STATUS,
    INTERNAL_API_FILE_UPLOAD_FINISH_STATUS,
    INTERNAL_API_FLOW_EXIT_ANSWER,
    INTERNAL_API_MESSAGE_SOURCE,
    INTERNAL_API_STREAM_CODE,
    INTERNAL_API_UPLOAD_AUDIO_CATEGORY,
    INTERNAL_API_UPLOAD_AUDIO_CATEGORY_ID,
    INTERNAL_API_UPLOAD_IMAGE_CATEGORY,
    INTERNAL_API_UPLOAD_IMAGE_CATEGORY_ID,
    INTERNAL_API_WS_UPLOAD_STREAM_IDLE_TIMEOUT,
    INTERNAL_API_WS_UPLOAD_TOTAL_TIMEOUT,
    SUCCESS_CODE,
    WS_CONNECT_TIMEOUT,
    WS_RECV_TIMEOUT,
    WS_STREAM_IDLE_TIMEOUT,
    WS_TOTAL_TIMEOUT,
)
from .file_info import UploadFileInfo
from .common.logging import log_request_response
from .internal_upload.upload_client import (
    extract_upload_file_id,
    get_chatflow_upload_category,
    upload_chatflow_file,
)
from .internal_upload import response_collector as _response_collector
from .internal_upload import file_parser as _file_parser
from .internal_upload import websocket_session as _websocket_session
from .offline_upload_runner import normalize_http_url, pick_upload_file_info
from .segment_code import generate_random_segment_code
from .ws_query_runner import format_ws_error, is_flow_terminal_frame, parse_ws_message

logger = logging.getLogger(__name__)

DEFAULT_INTERNAL_DIALOG_PATH = '/api/ws/dialog_v1/'


def build_internal_dialog_ws_url(ws_address: str) -> str:
    """根据环境 WS 地址构建内网 dialog_v1 WebSocket URL。"""
    raw = (ws_address or '').strip()
    if not raw:
        return ''

    if raw.startswith('https://'):
        raw = f'wss://{raw[8:]}'
    elif raw.startswith('http://'):
        raw = f'ws://{raw[7:]}'
    elif not raw.startswith(('ws://', 'wss://')):
        raw = f'wss://{raw.lstrip("/")}'

    parsed = urlparse(raw)
    scheme = parsed.scheme or 'wss'
    path = DEFAULT_INTERNAL_DIALOG_PATH
    if not path.endswith('/'):
        path = f'{path}/'
    return urlunparse((scheme, parsed.netloc, path, '', parsed.query, ''))


def build_init_payload(data_row: RegressionDataContext, auth_token: str) -> dict[str, Any]:
    token = normalize_auth_token(auth_token)
    return {
        'HTTP_AUTHORIZATION': token,
        'sessionId': None,
        'X-Auth-Provider': '',
        'question': '',
        'robot_id': (data_row.robot_id or '').strip(),
        'flow_uuid': (data_row.flow_uuid or '').strip(),
        'segment_code': generate_random_segment_code(),
        'session_id': '',
        'node_debug': True,
        'node_id': '',
        'node_inputs': {},
        'message_source': INTERNAL_API_MESSAGE_SOURCE,
        'language': 'zh_CN',
    }


def build_upload_payload(
    data_row: RegressionDataContext,
    auth_token: str,
    *,
    dialog_id: str,
    session_id: str,
    flow_uuid: str,
) -> dict[str, Any]:
    token = normalize_auth_token(auth_token)
    return {
        'robot_id': (data_row.robot_id or '').strip(),
        'flow_uuid': (flow_uuid or '').strip(),
        'session_id': session_id,
        'HTTP_AUTHORIZATION': token,
        'sessionId': None,
        'X-Auth-Provider': '',
        'question': '',
        'type': 'upload',
        'upload_payload': {
            'upload_flag': 2,
        },
        'node_debug': True,
        'dialog_id': dialog_id,
        'language': 'zh_CN',
    }


def extract_dialog_context(message: dict[str, Any]) -> tuple[str | None, str | None]:
    dialog_id = message.get('dialog_id')
    session_id = message.get('session_id')

    data = message.get('data')
    if isinstance(data, dict):
        if dialog_id is None:
            dialog_id = data.get('dialog_id')
        if session_id is None:
            session_id = data.get('session_id')

    file_upload = message.get('file_upload')
    if not isinstance(file_upload, dict) and isinstance(data, dict):
        file_upload = data.get('file_upload')
    if isinstance(file_upload, dict):
        session_id = session_id or file_upload.get('session_id')

    dialog_id_text = str(dialog_id).strip() if dialog_id not in (None, '') else None
    session_id_text = str(session_id).strip() if session_id not in (None, '') else None
    return dialog_id_text, session_id_text


def extract_node_id(message: dict[str, Any]) -> str | None:
    data = _get_response_data(message)
    cur_node_id = data.get('cur_node_id')
    if cur_node_id in (None, ''):
        return None
    return str(cur_node_id).strip()


def _get_file_upload_dict(message: dict[str, Any]) -> dict[str, Any]:
    file_upload = message.get('file_upload')
    if isinstance(file_upload, dict):
        return file_upload

    data = _get_response_data(message)
    nested = data.get('file_upload')
    return nested if isinstance(nested, dict) else {}


def extract_flow_uuid_from_message(message: dict[str, Any]) -> str | None:
    """从 WS 消息中提取 file_upload.flow_uuid。"""
    file_upload = _get_file_upload_dict(message)
    flow_uuid = file_upload.get('flow_uuid')
    if flow_uuid not in (None, ''):
        return str(flow_uuid).strip()

    data = _get_response_data(message)
    answer = data.get('answer')
    if isinstance(answer, dict):
        answer_data = answer.get('data')
        if isinstance(answer_data, dict):
            answer_flow_uuid = answer_data.get('flow_uuid')
            if answer_flow_uuid not in (None, ''):
                return str(answer_flow_uuid).strip()
    return None


def extract_flow_uuid_from_init_messages(messages: list[dict[str, Any]]) -> str | None:
    """从初始化 WS 流式响应中提取 file_upload.flow_uuid（从后往前找）。"""
    for message in reversed(messages):
        flow_uuid = extract_flow_uuid_from_message(message)
        if flow_uuid:
            return flow_uuid
    return None


def _get_response_data(message: dict[str, Any]) -> dict[str, Any]:
    data = message.get('data')
    return data if isinstance(data, dict) else {}


def _is_allowed_stream_code(code: str) -> bool:
    return code in ('', SUCCESS_CODE, INTERNAL_API_STREAM_CODE)


def _get_top_level_code(message: dict[str, Any]) -> str:
    return str(message.get('code', '')).strip()


def _is_success_ws_message(message: dict[str, Any]) -> bool:
    return _get_top_level_code(message) == SUCCESS_CODE


def _has_flow_terminal_payload(message: dict[str, Any]) -> bool:
    """对话流终态帧（flow_exit / 会话结束）。判定与 openapi 链路共用。"""
    return is_flow_terminal_frame(message)


def _pick_last_success_ws_response(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
    """取「最后一条成功帧」，优先落在真正的终态帧上。

    结束帧 data.code=002005（current_communication_complete）的顶层 code 可能是 400000，
    旧实现只认顶层 000000，会把它丢掉、退回倒数第二帧 —— 那通常是 002002「节点进入」，
    看起来像有结果，其实流程没走完。这里先找终态帧，找不到再退回最后一条 000000。
    """
    for message in reversed(messages):
        if _has_flow_terminal_payload(message):
            return message
    success_messages = [item for item in messages if _is_success_ws_message(item)]
    return success_messages[-1] if success_messages else None


def validate_internal_response(message: dict[str, Any], step: str) -> tuple[bool, str]:
    """流式阶段：仅判断顶层 code，允许 400000 中间态。"""
    if message.get('error'):
        return False, f'{step}失败: {message.get("error")}'

    code = _get_top_level_code(message)
    if code and not _is_allowed_stream_code(code):
        detail = message.get('message') or message.get('msg') or ''
        return False, (
            f'{step}失败: code 非预期，允许 {SUCCESS_CODE}/{INTERNAL_API_STREAM_CODE}，'
            f'实际 {code}' + (f'，{detail}' if detail else '')
        )
    return True, ''


def _resolve_ws_stream_result(
    messages: list[dict[str, Any]],
    step: str,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str]:
    """解析 WS 流式结果：拦截明确错误帧，必须收到至少一条 code=000000。

    对话流还要求真的走到终态（flow_exit / 会话结束）。只收到 flow_enter/flow_running
    就结束（例如流程卡在「收集用户输入」等待输入、服务端直接关连接）不算通过 ——
    旧实现会把「节点进入」帧当成结果，产出一个看似成功、实则没有业务答案的 passed。
    """
    if not messages:
        return None, None, f'{step}未返回有效 JSON 消息'

    error_message, error_reason = _find_first_error_message(messages, step)
    if error_message is not None:
        return error_message, None, error_reason

    final_success = _pick_last_success_ws_response(messages)
    if final_success is None:
        seen_codes = sorted({
            _get_top_level_code(message)
            for message in messages
            if _get_top_level_code(message)
        })
        codes_text = '、'.join(seen_codes) if seen_codes else '空'
        return None, None, (
            f'{step}未收到 code={SUCCESS_CODE} 的 WS 响应，'
            f'已收到 code: {codes_text}'
        )

    if not is_flow_terminal_frame(final_success):
        payload = final_success.get('data') if isinstance(final_success.get('data'), dict) else final_success
        stage = str((payload or {}).get('flow_stage') or '').strip() or '未知'
        return None, None, (
            f'{step}未走到终态：flow_stage={stage}，'
            '需等到 flow_exit(002001) 或会话结束(002005)'
        )

    # 走到终态还不够：流程可能是「收集用户输入」这类需要用户输入的节点，
    # 没有任何业务输入时会在 flow_enter 后直接收到会话结束。此时整轮没有产出
    # 任何业务答案，属于未完成，不能算通过。
    answer_message, answer_source = _response_collector.resolve_upload_answer_source(
        final_success, messages
    )
    if answer_source == 'final_flow_exit_no_previous':
        return None, None, (
            f'{step}已走到终态但未产出业务答案：'
            '流程在等待用户输入（如「收集用户输入赋值变量」）后直接结束'
        )
    return None, final_success, ''


def _get_message_answer(message: dict[str, Any]) -> Any:
    data = _get_response_data(message)
    if 'answer' in data:
        return data.get('answer')
    return message.get('answer')


def _get_data_code(message: dict[str, Any]) -> str:
    return str(_get_response_data(message).get('code', '')).strip()


def _normalize_answer_text(answer: Any) -> str:
    if answer is None:
        return ''
    if isinstance(answer, str):
        return answer.strip()
    return str(answer).strip()


def _is_flow_exit_answer(answer: Any) -> bool:
    return _normalize_answer_text(answer).lower() == INTERNAL_API_FLOW_EXIT_ANSWER


def _find_previous_ws_message(
    messages: list[dict[str, Any]],
    current: dict[str, Any],
) -> dict[str, Any] | None:
    """取 current 在 WS 消息列表中的上一条响应。"""
    if not messages:
        return None

    for index, item in enumerate(messages):
        if item is current:
            return messages[index - 1] if index > 0 else None

    if len(messages) >= 2 and messages[-1] is current:
        return messages[-2]

    success_indices = [index for index, item in enumerate(messages) if _is_success_ws_message(item)]
    if success_indices:
        last_index = success_indices[-1]
        if last_index > 0:
            return messages[last_index - 1]

    return messages[-2] if len(messages) >= 2 else None


def resolve_upload_answer_source(
    final_message: dict[str, Any],
    messages: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], str]:
    """解析用于 answer 判定的 WS 消息；终态 data.answer 为 flow_exit 时回退上一条。

    统一委托给 response_collector：它按「终态帧往前找最后一个含业务答案的帧」
    选取，既能处理 answer='flow_exit'，也能处理「答完才发终态标记」的流程
    （否则会只拿到终态标记帧、answer 为空）。
    """
    return _response_collector.resolve_upload_answer_source(final_message, messages)


def validate_upload_pass_response(
    message: dict[str, Any],
    *,
    messages: list[dict[str, Any]] | None = None,
) -> tuple[bool, str]:
    """
    上传响应通过条件（同时满足）：
    - 顶层 code == 000000
    - data.node_answer_finish == y（终态帧）
    - 用于判定的 WS 响应 data.code == 000000 且 data.answer 非空
    - 若终态 data.answer 为 flow_exit，则改用上一条 WS 响应做 data.code / data.answer 判断
    """
    code = _get_top_level_code(message)
    if code != SUCCESS_CODE:
        return False, f'code 期望 {SUCCESS_CODE}，实际 {code or "空"}'

    data = _get_response_data(message)
    if not data:
        return False, '响应缺少 data 字段'

    finish = str(data.get('node_answer_finish', '')).strip().lower()
    if finish != 'y':
        return False, f'data.node_answer_finish 期望 y，实际 {finish or "空"}'

    answer_message, answer_source = resolve_upload_answer_source(message, messages)
    if answer_source == 'final_flow_exit_no_previous':
        return False, 'data.answer 为 flow_exit，但无上一条 WS 响应可参考'

    source_label = '上一条 WS 响应' if answer_source == 'previous_on_flow_exit' else '当前响应'

    data_code = _get_data_code(answer_message)
    if data_code != SUCCESS_CODE:
        return False, f'{source_label} data.code 期望 {SUCCESS_CODE}，实际 {data_code or "空"}'

    answer = _get_message_answer(answer_message)

    if answer is None:
        return False, f'{source_label} data.answer 为空'
    if isinstance(answer, str) and not answer.strip():
        return False, f'{source_label} data.answer 为空字符串'
    if isinstance(answer, (list, dict, tuple, set)) and not answer:
        return False, f'{source_label} data.answer 为空'
    if _is_flow_exit_answer(answer):
        return False, f'{source_label} data.answer 仍为 {INTERNAL_API_FLOW_EXIT_ANSWER}'

    return True, ''


def extract_upload_validation_result(
    final_message: dict[str, Any],
    messages: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """记录第四步实际用于判定的 WS 响应（可能与终态帧不同）。"""
    answer_message, answer_source = resolve_upload_answer_source(final_message, messages)
    return {
        'answer_source': answer_source,
        'final_response': final_message,
        'validated_response': answer_message,
        'validated_answer': _get_message_answer(answer_message),
        'validated_data_code': _get_data_code(answer_message),
    }


def extract_init_context_from_message(message: dict[str, Any] | None) -> dict[str, str]:
    """从单条 WS 消息中提取 dialog_id / session_id / node_id。"""
    if not message:
        return {}

    context: dict[str, str] = {}
    dialog_id, session_id = extract_dialog_context(message)
    if dialog_id:
        context['dialog_id'] = dialog_id
    if session_id:
        context['session_id'] = session_id
    node_id = extract_node_id(message)
    if node_id:
        context['node_id'] = node_id
    return context


def extract_init_context_from_messages(messages: list[dict[str, Any]]) -> dict[str, str]:
    """优先从 code=000000 的最终响应提取上下文，缺字段再从后往前补全。"""
    success_messages = [item for item in messages if _is_success_ws_message(item)]
    scan_messages = success_messages if success_messages else messages

    final_message = scan_messages[-1] if scan_messages else None
    context = extract_init_context_from_message(final_message)
    required = ('dialog_id', 'session_id', 'node_id')
    if all(context.get(key) for key in required):
        return context

    for message in reversed(scan_messages):
        partial = extract_init_context_from_message(message)
        for key, value in partial.items():
            if value and not context.get(key):
                context[key] = value
        if all(context.get(key) for key in required):
            break
    return context


# Compatibility facade: keep historical import names while moving response
# parsing and validation to the dedicated component module.
extract_dialog_context = _response_collector.extract_dialog_context
extract_node_id = _response_collector.extract_node_id
extract_flow_uuid_from_message = _response_collector.extract_flow_uuid_from_message
extract_flow_uuid_from_init_messages = _response_collector.extract_flow_uuid_from_init_messages
resolve_upload_answer_source = _response_collector.resolve_upload_answer_source
validate_upload_pass_response = _response_collector.validate_upload_pass_response
extract_upload_validation_result = _response_collector.extract_upload_validation_result
extract_init_context_from_message = _response_collector.extract_init_context_from_message
extract_init_context_from_messages = _response_collector.extract_init_context_from_messages


def _check_http_response_code(response_data: dict[str, Any], step: str) -> tuple[bool, str]:
    code = str(response_data.get('code', '')).strip()
    if code != SUCCESS_CODE:
        message = response_data.get('message') or response_data.get('msg') or ''
        return False, f'{step}失败: code 期望 {SUCCESS_CODE}，实际 {code or "空"}' + (f'，{message}' if message else '')
    return True, ''


def _get_file_content_first_item(response_data: dict[str, Any]) -> dict[str, Any] | None:
    data = response_data.get('data')
    if not isinstance(data, list) or not data:
        return None
    first_item = data[0]
    return first_item if isinstance(first_item, dict) else None


def _is_file_ready_for_submit(file_item: dict[str, Any]) -> bool:
    """需解析：status=5；不需解析：status=2。"""
    status = file_item.get('status')
    if file_item.get('is_parse'):
        return status == INTERNAL_API_FILE_PARSE_FINISH_STATUS
    return status == INTERNAL_API_FILE_UPLOAD_FINISH_STATUS


def _is_file_terminal_failure(file_item: dict[str, Any]) -> bool:
    status = file_item.get('status')
    return status in (
        INTERNAL_API_FILE_UPLOAD_FAILED_STATUS,
        INTERNAL_API_FILE_PARSE_FAILED_STATUS,
    )


def _build_file_content_poll_result(
    *,
    file_id: int,
    file_status: int | None,
    is_parse: bool | None,
    attempts: list[dict[str, Any]],
    final_attempt: int,
    final_payload: dict[str, Any],
) -> dict[str, Any]:
    result: dict[str, Any] = {
        'file_id': file_id,
        'file_status': file_status,
        'is_parse': is_parse,
        'attempts': attempts,
        'final_attempt': final_attempt,
        'final_result': final_payload,
    }
    if final_payload.get('request') is not None:
        result['request'] = final_payload['request']
    if final_payload.get('response') is not None:
        result['response'] = final_payload['response']
    return result


async def query_chatflow_file_content_once(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    file_id: int,
    *,
    attempt: int = 1,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any], int | None, bool | None]:
    """查询一次文件解析状态，返回 (是否就绪, 原因, 请求明细, status, is_parse)。"""
    url = normalize_http_url(http_base_url, INTERNAL_API_CHATFLOW_GET_FILE_CONTENT_PATH)
    robot_key = (robot_key or "").strip()
    robot_token = (robot_token or "").strip()
    if not robot_key or not robot_token:
        return False, '缺少 robot_key 或 robot_token', {}, None, None

    payload = {'file_ids': [file_id]}
    headers = {
        'cybertron-robot-key': robot_key,
        'cybertron-robot-token': robot_token,
    }
    request_meta = {
        'url': url,
        'method': 'POST',
        'headers': headers,
        'body': payload,
        'attempt': attempt,
    }

    try:
        if client is not None:
            response = await client.post(url, json=payload, headers=headers)
        else:
            async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as async_client:
                response = await async_client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        response_data = response.json()
    except httpx.HTTPError as exc:
        reason = f'查询文件解析状态请求失败: {exc}'
        logger.error('%s url=%s file_id=%s', reason, url, file_id)
        return False, reason, {'request': request_meta}, None, None
    except ValueError as exc:
        reason = f'查询文件解析状态响应非 JSON: {exc}'
        return False, reason, {'request': request_meta}, None, None

    attempt_payload = {'request': request_meta, 'response': response_data, 'file_id': file_id}
    passed, reason = _check_http_response_code(response_data, '查询文件解析状态')
    if not passed:
        return False, reason, attempt_payload, None, None

    file_item = _get_file_content_first_item(response_data)
    if not file_item:
        return False, '查询文件解析状态响应 data 列表为空', attempt_payload, None, None

    file_status = file_item.get('status')
    is_parse = bool(file_item.get('is_parse'))
    if _is_file_terminal_failure(file_item):
        error_msg = file_item.get('error_msg') or ''
        return False, (
            f'文件处理失败: status={file_status}'
            + (f'，{error_msg}' if error_msg else '')
        ), attempt_payload, file_status, is_parse

    if _is_file_ready_for_submit(file_item):
        return True, '', attempt_payload, file_status, is_parse

    expected = (
        INTERNAL_API_FILE_PARSE_FINISH_STATUS
        if is_parse
        else INTERNAL_API_FILE_UPLOAD_FINISH_STATUS
    )
    return False, f'文件未就绪: status={file_status}，期望 {expected}', attempt_payload, file_status, is_parse


async def wait_chatflow_file_ready(
    http_base_url: str,
    robot_key: str,
    robot_token: str,
    file_id: int,
    *,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """HTTP 上传后轮询 get_file_content，直至 data[0].status 达到可提交状态。"""
    attempts: list[dict[str, Any]] = []
    last_reason = ''
    last_payload: dict[str, Any] = {}
    last_status: int | None = None
    last_is_parse: bool | None = None

    logger.info(
        '文件解析状态查询首次等待: file_id=%s wait=%ss',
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
            http_base_url,
            robot_key,
            robot_token,
            file_id,
            attempt=attempt_no,
            client=client,
        )
        attempts.append({
            'attempt': attempt_no,
            'elapsed_seconds': round(elapsed_seconds, 2),
            'passed': passed,
            'file_status': file_status,
            'is_parse': is_parse,
            'reason': reason,
            'result': attempt_payload,
        })
        last_payload = attempt_payload
        last_status = file_status
        last_is_parse = is_parse

        if passed:
            return True, '', _build_file_content_poll_result(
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
            '文件解析状态查询轮询等待: file_id=%s next_attempt=%s wait=%ss elapsed=%ss',
            file_id,
            attempt_no + 1,
            round(wait_seconds, 2),
            round(elapsed_seconds, 2),
        )
        await asyncio.sleep(wait_seconds)

    expected = (
        INTERNAL_API_FILE_PARSE_FINISH_STATUS
        if last_is_parse
        else INTERNAL_API_FILE_UPLOAD_FINISH_STATUS
    )
    return False, (
        f'文件解析状态未通过: 超过 {INTERNAL_API_FILE_PARSE_MAX_WAIT_SECONDS}s 仍未达到 '
        f'status={expected}，最后为 {last_status if last_status is not None else "空"}'
        + (f'（{last_reason}）' if last_reason else '')
    ), _build_file_content_poll_result(
        file_id=file_id,
        file_status=last_status,
        is_parse=last_is_parse,
        attempts=attempts,
        final_attempt=attempt_no,
        final_payload=last_payload,
    )


# Compatibility facade for extracted file parsing and polling behavior.
query_chatflow_file_content_once = _file_parser.query_chatflow_file_content_once
wait_chatflow_file_ready = _file_parser.wait_chatflow_file_ready


async def _collect_ws_stream_messages(
    ws,
    deadline: float,
    *,
    stream_idle_timeout: float | None = None,
) -> list[dict[str, Any]]:
    """持续接收 WS 消息，直到总超时或流式空闲超时，返回完整消息列表。"""
    idle_limit = stream_idle_timeout if stream_idle_timeout is not None else WS_STREAM_IDLE_TIMEOUT
    messages: list[dict[str, Any]] = []
    idle_deadline: float | None = None

    while True:
        now = asyncio.get_running_loop().time()
        remaining = deadline - now
        if remaining <= 0:
            break
        if idle_deadline is not None and now >= idle_deadline:
            break

        recv_timeout = min(WS_RECV_TIMEOUT, remaining)
        if idle_deadline is not None:
            recv_timeout = min(recv_timeout, idle_deadline - now)
        if recv_timeout <= 0:
            break

        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=recv_timeout)
        except asyncio.TimeoutError:
            break
        except websockets.exceptions.ConnectionClosed:
            break

        parsed = parse_ws_message(raw)
        if not parsed:
            continue
        messages.append(parsed)
        # 走到 flow_exit(002001) / 会话结束(002005) 即收完，不必再等空闲超时。
        # 结束帧顶层 code 可能是 400000，业务码在 data.code，所以不能只看顶层。
        if is_flow_terminal_frame(parsed):
            break
        idle_deadline = asyncio.get_running_loop().time() + idle_limit

    return messages


def _find_first_error_message(
    messages: list[dict[str, Any]],
    step: str,
) -> tuple[dict[str, Any] | None, str]:
    for message in messages:
        passed, reason = validate_internal_response(message, step)
        if not passed:
            return message, reason
    return None, ''


# Compatibility facade for extracted WebSocket collection behavior.
_collect_ws_stream_messages = _websocket_session.collect_stream_messages
_find_first_error_message = _websocket_session.find_first_error_message


async def _run_internal_query_flow(
    ws_url: str,
    data_row: RegressionDataContext,
    auth_token: str,
) -> dict[str, Any]:
    """对话流 + 业务接口 query-only 模式：dialog_v1 连接 + init 验证，不要求 questions。"""
    init_payload = build_init_payload(data_row, auth_token)

    init_messages: list[dict[str, Any]] = []
    init_final_response: dict[str, Any] | None = None

    async with websockets.connect(
        ws_url,
        open_timeout=WS_CONNECT_TIMEOUT,
        close_timeout=5,
        max_size=10 * 1024 * 1024,
    ) as ws:
        log_request_response(stage="regression.internal_query.init.send", request=init_payload, extra={"ws_url": ws_url})
        await ws.send(json.dumps(init_payload, ensure_ascii=False))
        deadline = asyncio.get_running_loop().time() + WS_TOTAL_TIMEOUT

        init_messages = await _collect_ws_stream_messages(
            ws,
            deadline,
        )
        error_message, init_final_response, error_reason = _resolve_ws_stream_result(
            init_messages,
            '初始化',
        )
        if error_message is not None or init_final_response is None:
            return {
                'ws_url': ws_url,
                'init_request': init_payload,
                'init_messages': init_messages,
                'init_final_response': error_message or init_final_response,
                'error_step': 'init',
                'passed': False,
                'reason': error_reason,
            }

    return {
        'ws_url': ws_url,
        'init_request': init_payload,
        'init_messages': init_messages,
        'init_final_response': init_final_response,
        'passed': True,
        'reason': '',
    }


async def _run_internal_upload_flow(
    ws_url: str,
    http_url: str,
    data_row: RegressionDataContext,
    auth_token: str,
    file_info: UploadFileInfo,
    *,
    file_format: str,
) -> dict[str, Any]:
    init_payload = build_init_payload(data_row, auth_token)
    init_context: dict[str, Any] = {}
    upload_payload: dict[str, Any] = {}
    chatflow_upload_result: dict[str, Any] = {}
    chatflow_file_content_result: dict[str, Any] = {}

    init_messages: list[dict[str, Any]] = []
    init_final_response: dict[str, Any] | None = None
    upload_messages: list[dict[str, Any]] = []

    async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT) as client:
        async with websockets.connect(
            ws_url,
            open_timeout=WS_CONNECT_TIMEOUT,
            close_timeout=5,
            max_size=10 * 1024 * 1024,
        ) as ws:
            log_request_response(stage="regression.internal_upload.init.send", request=init_payload, extra={"ws_url": ws_url})
            await ws.send(json.dumps(init_payload, ensure_ascii=False))
            deadline = asyncio.get_running_loop().time() + WS_TOTAL_TIMEOUT

            init_messages = await _collect_ws_stream_messages(
                ws,
                deadline,
                stage="regression.internal_upload.init.recv",
            )
            error_message, init_final_response, error_reason = _resolve_ws_stream_result(
                init_messages,
                '初始化',
            )
            if error_message is not None or init_final_response is None:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': error_message or init_final_response,
                    'error_step': 'init',
                    'passed': False,
                    'reason': error_reason,
                }

            init_context = extract_init_context_from_messages(init_messages)

            missing_fields = [
                key for key in ('dialog_id', 'session_id', 'node_id')
                if not init_context.get(key)
            ]
            runtime_flow_uuid = extract_flow_uuid_from_init_messages(init_messages)
            if runtime_flow_uuid:
                init_context['flow_uuid'] = runtime_flow_uuid
            if missing_fields:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'error_step': 'init',
                    'passed': False,
                    'reason': f'初始化最终响应缺少: {", ".join(missing_fields)}',
                }
            if not runtime_flow_uuid:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'error_step': 'init',
                    'passed': False,
                    'reason': '初始化响应缺少 file_upload.flow_uuid',
                }

            passed, reason, chatflow_upload_result = await upload_chatflow_file(
                http_url,
                robot_key=data_row.robot_key,
                robot_token=data_row.robot_token,
                file_info=file_info,
                flow_uuid=runtime_flow_uuid,
                node_id=init_context['node_id'],
                session_id=init_context['session_id'],
                file_format=file_format,
                client=client,
            )
            if not passed:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'chatflow_upload': chatflow_upload_result,
                    'error_step': 'chatflow_upload',
                    'passed': False,
                    'reason': reason,
                }

            upload_response = chatflow_upload_result.get('response') or {}
            file_id = chatflow_upload_result.get('file_id')
            if file_id is None:
                file_id = extract_upload_file_id(upload_response)
            if file_id is None:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'chatflow_upload': chatflow_upload_result,
                    'error_step': 'chatflow_upload',
                    'passed': False,
                    'reason': 'HTTP 上传响应缺少 data.id',
                }

            passed, reason, chatflow_file_content_result = await wait_chatflow_file_ready(
                http_url,
                data_row.robot_key,
                data_row.robot_token,
                file_id,
                client=client,
            )
            if not passed:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'chatflow_upload': chatflow_upload_result,
                    'chatflow_file_content': chatflow_file_content_result,
                    'error_step': 'file_parse',
                    'passed': False,
                    'reason': reason,
                }

            upload_payload = build_upload_payload(
                data_row,
                auth_token,
                dialog_id=init_context['dialog_id'],
                session_id=init_context['session_id'],
                flow_uuid=runtime_flow_uuid,
            )
            log_request_response(stage="regression.internal_upload.upload.send", request=upload_payload, extra={"ws_url": ws_url})
            await ws.send(json.dumps(upload_payload, ensure_ascii=False))

            # 第四步 WS 上传单独加长等待时间
            upload_deadline = asyncio.get_running_loop().time() + INTERNAL_API_WS_UPLOAD_TOTAL_TIMEOUT
            upload_messages = await _collect_ws_stream_messages(
                ws,
                upload_deadline,
                stream_idle_timeout=INTERNAL_API_WS_UPLOAD_STREAM_IDLE_TIMEOUT,
                stage="regression.internal_upload.upload.recv",
            )
            error_message, upload_final_response, error_reason = _resolve_ws_stream_result(
                upload_messages,
                '上传',
            )
            if error_message is not None or upload_final_response is None:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'chatflow_upload': chatflow_upload_result,
                    'chatflow_file_content': chatflow_file_content_result,
                    'upload_request': upload_payload,
                    'upload_messages': upload_messages,
                    'upload_final_response': error_message or upload_final_response,
                    'error_step': 'upload',
                    'passed': False,
                    'reason': error_reason,
                }

            passed, reason = validate_upload_pass_response(
                upload_final_response,
                messages=upload_messages,
            )
            upload_validation = extract_upload_validation_result(
                upload_final_response,
                upload_messages,
            )
            if not passed:
                return {
                    'ws_url': ws_url,
                    'init_request': init_payload,
                    'init_messages': init_messages,
                    'init_final_response': init_final_response,
                    'init_context': init_context,
                    'chatflow_upload': chatflow_upload_result,
                    'chatflow_file_content': chatflow_file_content_result,
                    'upload_request': upload_payload,
                    'upload_messages': upload_messages,
                    'upload_final_response': upload_final_response,
                    'upload_validation': upload_validation,
                    'error_step': 'upload',
                    'passed': False,
                    'reason': reason,
                }

            validated_response = upload_validation.get('validated_response') or upload_final_response

            return {
                'ws_url': ws_url,
                'init_request': init_payload,
                'init_messages': init_messages,
                'init_final_response': init_final_response,
                'init_context': init_context,
                'chatflow_upload': chatflow_upload_result,
                'chatflow_file_content': chatflow_file_content_result,
                'upload_request': upload_payload,
                'upload_messages': upload_messages,
                'upload_final_response': upload_final_response,
                'upload_validation': upload_validation,
                'final_response': validated_response,
                'passed': True,
                'reason': '',
            }


async def _legacy_execute_internal_api_upload_verification(
    ws_url: str,
    http_url: str,
    data_row: RegressionDataContext,
    *,
    auth_token: str = '',
) -> tuple[bool, str, dict[str, Any]]:
    raw_ws_url = (ws_url or '').strip()
    raw_http_url = (http_url or '').strip()
    if not raw_ws_url:
        return False, '环境未配置 WS 地址', {}
    if not raw_http_url:
        return False, '环境未配置 HTTP 地址', {}

    robot_id = (data_row.robot_id or '').strip()
    flow_uuid = (data_row.flow_uuid or '').strip()
    if not robot_id:
        return False, '回归数据缺少 robot_id', {}
    if not flow_uuid:
        return False, '回归数据缺少 flow_uuid', {}

    token = normalize_auth_token(auth_token)
    if not token:
        return False, '环境未配置鉴权 Token', {}

    file_format = (data_row.file_format or '').strip()
    if not file_format:
        return False, '回归数据缺少 file_format', {}

    file_info, file_reason = pick_upload_file_info(file_format)
    if not file_info:
        return False, file_reason, {}

    url = build_internal_dialog_ws_url(raw_ws_url)
    try:
        flow_result = await _run_internal_upload_flow(
            url,
            raw_http_url,
            data_row,
            auth_token,
            file_info,
            file_format=file_format,
        )
    except Exception as exc:
        reason = format_ws_error(exc, url)
        logger.error('内网 API 上传失败: agent=%s url=%s reason=%s', data_row.agent, url, reason)
        return False, reason, {'ws_url': url}

    passed = bool(flow_result.pop('passed', False))
    reason = flow_result.pop('reason', '')
    flow_result['ws_url'] = url
    flow_result['file_info'] = file_info.to_dict()
    flow_result['file_format'] = file_format
    return passed, reason, flow_result


# Public compatibility facade. The orchestration now lives in the dedicated
# runner module; this old module remains import-compatible for existing callers.
from .internal_upload import runner as _runner

build_internal_dialog_ws_url = _runner.build_internal_dialog_ws_url
build_init_payload = _runner.build_init_payload
build_upload_payload = _runner.build_upload_payload
execute_internal_api_upload_verification = _runner.execute_internal_api_upload_verification
