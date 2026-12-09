"""WebSocket query 输入验证（自源项目 ws_query_runner.py 异步移植）。"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from urllib.parse import urlparse, urlunparse

import websockets
from websockets.exceptions import InvalidStatus

from ..context import RegressionDataContext
from .auth_headers import build_authorization_header
from .common.logging import log_request_response
from .common.websocket_client import build_websocket_kwargs
from .constants import (
    DEFAULT_WS_DIALOG_PATH,
    FLOW_ANSWER_CONVERSATION_CLOSED,
    FLOW_CODE_CONVERSATION_CLOSED,
    FLOW_CODE_NODE_EXIT,
    FLOW_STAGE_ENTER,
    FLOW_STAGE_EXIT,
    FLOW_STAGE_RUNNING,
    NON_TERMINAL_FLOW_STAGES,
    OPENAPI_YIZHUANG_FIRST_QUESTION_ANSWER_KEYWORD,
    SUCCESS_CODE,
    WS_CONNECT_TIMEOUT,
    WS_RECV_TIMEOUT,
    WS_STREAM_IDLE_TIMEOUT,
    WS_TOTAL_TIMEOUT,
)
from .openapi_env import build_openapi_extra_fields, is_yizhuang_first_multi_question
from .questions import normalize_questions
from .segment_code import generate_random_segment_code

logger = logging.getLogger(__name__)

_ALLOWED_WS_CODES = {SUCCESS_CODE, '400000'}

_PROGRESS_MARKERS = (
    '正在查询',
    '正在查找',
    '正在生成',
    '生成中',
    '查询中',
    '处理中',
    '加载中',
    '请稍候',
    '请稍等',
    '稍候',
)


def normalize_ws_url(ws_url: str, *, dialog_path: str | None = None) -> str:
    """规范化 WS 地址；仅域名时自动补全 dialog 路径。"""
    default_path = dialog_path or DEFAULT_WS_DIALOG_PATH
    url = (ws_url or '').strip()
    if not url:
        return url

    if url.startswith('https://'):
        url = f'wss://{url[8:]}'
    elif url.startswith('http://'):
        url = f'ws://{url[7:]}'
    elif not url.startswith(('ws://', 'wss://')):
        url = f'wss://{url.lstrip("/")}'

    parsed = urlparse(url)
    path = parsed.path or ''
    if not path or path == '/':
        path = default_path
    elif not path.endswith('/'):
        path = f'{path}/'

    return urlunparse((parsed.scheme, parsed.netloc, path, '', parsed.query, ''))


def format_ws_error(exc: Exception, ws_url: str) -> str:
    if isinstance(exc, InvalidStatus):
        status = getattr(exc, 'response', None)
        status_code = getattr(status, 'status_code', None) if status else None
        if status_code == 200:
            return (
                f'WS 握手失败（HTTP 200）：当前地址可能不是 WebSocket 端点，请检查环境 WS 地址是否包含完整路径，'
                f'例如 wss://host{DEFAULT_WS_DIALOG_PATH}，实际连接: {ws_url}'
            )
        return f'WS 握手失败: HTTP {status_code or exc}'
    return f'WS 连接或请求失败: {exc}'


def build_ws_request_payload(
    data_row: RegressionDataContext,
    question: str = '',
    *,
    segment_code: str | None = None,
) -> dict[str, Any]:
    from .constants import DEFAULT_USERNAME
    username = (data_row.username or '').strip() or DEFAULT_USERNAME
    query = (question or '').strip()
    if not query:
        query = (normalize_questions(getattr(data_row, 'questions', None)) or [''])[0]
    payload: dict[str, Any] = {
        'question': query,
        'username': username,
        'cybertron_robot_key': data_row.robot_key,
        'cybertron_robot_token': data_row.robot_token,
        'segment_code': segment_code or generate_random_segment_code(),
    }
    payload.update(build_openapi_extra_fields(data_row))
    return payload


def _get_effective_payload(data: dict[str, Any]) -> dict[str, Any]:
    """合并顶层与 data 内字段；无 data 嵌套时直接使用顶层（如 TTS 帧）。"""
    nested = data.get('data')
    if isinstance(nested, dict):
        merged = dict(nested)
        for key in ('finish', 'node_answer_finish', 'answer', 'audio_text'):
            if key in data:
                merged[key] = data[key]
        return merged
    return data


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict, tuple, set)):
        return bool(value)
    return bool(value)


def _is_progress_text(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = ' '.join(value.split()).strip().lower()
    return bool(normalized) and any(marker in normalized for marker in _PROGRESS_MARKERS)


def _has_meaningful_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and not _is_progress_text(value)


def _is_progress_ws_payload(payload: Any) -> bool:
    if isinstance(payload, str):
        return _is_progress_text(payload)
    if not isinstance(payload, dict):
        return False

    for key in ('answer', 'content', 'text'):
        if _is_progress_text(payload.get(key)):
            return True

    output = payload.get('output')
    variables = output.get('variables') if isinstance(output, dict) else {}
    if isinstance(variables, dict):
        for key in ('last_response', 'answer', 'content', 'text'):
            if _is_progress_text(variables.get(key)):
                return True
    return False


def _has_meaningful_ws_payload(payload: Any) -> bool:
    if isinstance(payload, str):
        return _has_meaningful_text(payload)
    if not isinstance(payload, dict):
        return False
    if _is_progress_ws_payload(payload):
        return False

    for key in ('answer', 'html', 'content', 'text'):
        if _has_meaningful_text(payload.get(key)):
            return True

    flow = payload.get('flow')
    if isinstance(flow, (list, tuple)):
        if any(_has_meaningful_ws_payload(item) for item in flow):
            return True
    elif _has_meaningful_ws_payload(flow):
        return True

    if _has_meaningful_ws_payload(payload.get('result')):
        return True

    output = payload.get('output')
    variables = output.get('variables') if isinstance(output, dict) else {}
    if isinstance(variables, dict):
        if _has_meaningful_text(variables.get('intent')):
            return True
        if _has_meaningful_ws_payload(variables.get('last_code_response')):
            return True
    return False


def _is_closed_ws_response(data: dict[str, Any]) -> bool:
    payload = _get_effective_payload(data)
    return (
        str(payload.get('code') or '').strip() == '002005'
        or str(payload.get('answer') or '').strip() == 'current_communication_complete'
    )


def _has_workflow_result(data: dict[str, Any]) -> bool:
    payload = _get_effective_payload(data)
    output = payload.get('output')
    variables = output.get('variables') if isinstance(output, dict) else {}
    last_code_response = variables.get('last_code_response') if isinstance(variables, dict) else None
    result = last_code_response.get('result') if isinstance(last_code_response, dict) else None
    return _is_non_empty(result)


def _get_flow_stage(payload: dict[str, Any]) -> str:
    """取对话流阶段标记（data.flow_stage）。"""
    return str(payload.get('flow_stage') or '').strip() if isinstance(payload, dict) else ''


def _get_data_code(payload: dict[str, Any]) -> str:
    """取帧内业务码（data.code）。顶层 code 恒为 000000，判流程必须看这一层。"""
    return str(payload.get('code') or '').strip() if isinstance(payload, dict) else ''


def is_flow_terminal_frame(data: dict[str, Any]) -> bool:
    """整轮对话流是否已走到终态（flow_exit 或会话结束）。

    对话流每帧都带 ``node_answer_finish=y``（含 flow_enter ），旧判据只看它就会在
    第一个节点误判终态、提前断开 WS。真正走完的标志只有两个：

    - ``data.flow_stage == 'flow_exit'`` 或 ``data.code == '002001'``（流程退出）
    - ``data.code == '002005'`` / ``answer == 'current_communication_complete'``（会话结束）

    ``flow_enter`` / ``flow_running`` 阶段一律不算终态，即使 code 是 000000。
    """
    payload = _get_effective_payload(data)
    if _is_closed_ws_response(data):
        return True
    stage = _get_flow_stage(payload)
    if stage in NON_TERMINAL_FLOW_STAGES:
        return False
    if stage == FLOW_STAGE_EXIT:
        return True
    if _get_data_code(payload) == FLOW_CODE_NODE_EXIT:
        return True
    return False


def _is_terminal_ws_response(
    data: dict[str, Any],
    *,
    allow_workflow_result: bool = False,
) -> bool:
    if str(data.get('code', '')).strip() != SUCCESS_CODE:
        return False
    payload = _get_effective_payload(data)
    # 对话流帧（带 flow_stage）：终态只看流程阶段，不看 node_answer_finish。
    if _get_flow_stage(payload):
        return is_flow_terminal_frame(data)
    if _get_finish_value(payload) != 'y':
        return False
    if _is_closed_ws_response(data) or _is_progress_ws_payload(payload):
        return False
    return _has_meaningful_ws_payload(payload) or (
        allow_workflow_result and _has_workflow_result(data)
    )


def _get_finish_value(payload: dict[str, Any]) -> str:
    for key in ('finish', 'node_answer_finish'):
        value = payload.get(key)
        if value not in (None, ''):
            return str(value).strip().lower()
    return ''


def validate_answer_finish_pass(data: dict[str, Any]) -> tuple[bool, str]:
    payload = _get_effective_payload(data)
    if _get_finish_value(payload) != 'y':
        return False, 'finish 期望 y'
    if not _is_non_empty(payload.get('answer')):
        return False, 'answer 为空'
    return True, ''


def validate_audio_text_finish_pass(data: dict[str, Any]) -> tuple[bool, str]:
    payload = _get_effective_payload(data)
    if _get_finish_value(payload) != 'y':
        return False, 'finish 期望 y'
    if not _is_non_empty(payload.get('audio_text')):
        return False, 'audio_text 为空'
    return True, ''


def validate_ws_response(data: dict[str, Any]) -> tuple[bool, str]:
    code = str(data.get('code', '')).strip()
    if code != SUCCESS_CODE:
        return False, f'code 期望 {SUCCESS_CODE}，实际 {code or "空"}'

    if _is_terminal_ws_response(data):
        return True, ''

    return False, (
        '未收到有效业务终态：code=000000、finish=y，且内容不能是进度或会话结束提示'
    )


def validate_yizhuang_first_question_ws_response(data: dict[str, Any]) -> tuple[bool, str]:
    """亦庄环境多 Question 首轮：最后一条 WS 响应 code=000000 且 data.answer 含 complete。"""
    code = str(data.get('code', '')).strip()
    if code != SUCCESS_CODE:
        return False, f'code 期望 {SUCCESS_CODE}，实际 {code or "空"}'

    payload = _get_effective_payload(data)
    answer = payload.get('answer')
    if answer is None:
        return False, 'data.answer 为空'
    answer_text = answer if isinstance(answer, str) else str(answer)
    if OPENAPI_YIZHUANG_FIRST_QUESTION_ANSWER_KEYWORD not in answer_text:
        return False, f'data.answer 期望包含 {OPENAPI_YIZHUANG_FIRST_QUESTION_ANSWER_KEYWORD}'
    return True, ''


def pick_validation_response(
    messages: list[dict[str, Any]],
    *,
    yizhuang_first_question: bool = False,
) -> dict[str, Any] | None:
    if not messages:
        return None
    if yizhuang_first_question:
        return messages[-1]
    return pick_final_response(messages)


def parse_ws_message(raw: str) -> dict[str, Any] | None:
    text = (raw or '').strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        logger.debug('忽略非 JSON WS 消息: %s', text[:200])
        return None
    return data if isinstance(data, dict) else None


def _has_business_answer(data: dict[str, Any]) -> bool:
    """帧内是否带业务答案（answer / output.variables.last_response，含 data.data 嵌套）。"""
    payload = _get_effective_payload(data)
    nested = payload.get('data')
    payloads = [nested, payload] if isinstance(nested, dict) else [payload]
    for item in payloads:
        if _is_non_empty(item.get('answer')):
            return True
        output = item.get('output')
        variables = output.get('variables') if isinstance(output, dict) else None
        if isinstance(variables, dict):
            if _is_non_empty(variables.get('last_response')):
                return True
            if _has_workflow_result({'data': item}):
                return True
    return False


def pick_final_response(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not messages:
        return None

    terminal = [item for item in messages if _is_terminal_ws_response(item)]
    if terminal:
        # 对话流终态帧（flow_exit）只带标记，真正的业务答案在上一个含答案的帧上。
        # 直接从终态帧开始往前找「有内容的帧」，避免只拿到 answer='flow_exit'。
        first_terminal_index = messages.index(terminal[0])
        for item in reversed(messages[: first_terminal_index + 1]):
            if _has_meaningful_ws_payload(_get_effective_payload(item)) or _has_business_answer(item):
                return item
        return terminal[-1]

    coded = [
        item
        for item in messages
        if str(item.get('code', '')).strip() == SUCCESS_CODE
        and not _is_closed_ws_response(item)
    ]
    if coded:
        return coded[-1]

    merged_answer_parts: list[str] = []
    last_data: dict[str, Any] | None = None
    for item in messages:
        data = item.get('data')
        if isinstance(data, dict):
            last_data = data
            answer = data.get('answer')
            if isinstance(answer, str) and answer:
                merged_answer_parts.append(answer)

    if merged_answer_parts or last_data is not None:
        return {
            'code': SUCCESS_CODE if merged_answer_parts else '',
            'data': {
                'answer': ''.join(merged_answer_parts) if merged_answer_parts else (last_data or {}).get('answer', ''),
            },
        }
    return messages[-1]


async def _stream_ws_dialog(
    ws_url: str,
    payload: dict[str, Any],
    auth_token: str = '',
    *,
    yizhuang_first_question: bool = False,
) -> list[dict[str, Any]]:
    parsed_messages: list[dict[str, Any]] = []
    extra_headers = build_authorization_header(auth_token)
    connect_kwargs = build_websocket_kwargs(extra_headers or None)
    async with websockets.connect(ws_url, **connect_kwargs) as ws:
        log_request_response(stage="regression.ws.query.send", request=payload, extra={"ws_url": ws_url})
        await ws.send(json.dumps(payload, ensure_ascii=False))
        deadline = asyncio.get_running_loop().time() + WS_TOTAL_TIMEOUT
        idle_deadline: float | None = None
        while True:
            now = asyncio.get_running_loop().time()
            remaining = deadline - now
            if remaining <= 0:
                break
            if idle_deadline is not None and now >= idle_deadline:
                logger.warning('WS 流式响应空闲超时: url=%s', ws_url)
                break
            try:
                recv_timeout = min(WS_RECV_TIMEOUT, remaining)
                if idle_deadline is not None:
                    recv_timeout = min(recv_timeout, idle_deadline - now)
                if recv_timeout <= 0:
                    break
                raw = await asyncio.wait_for(ws.recv(), timeout=recv_timeout)
            except asyncio.TimeoutError:
                break
            except websockets.exceptions.ConnectionClosed:
                break

            parsed = parse_ws_message(raw)
            if parsed:
                log_request_response(stage="regression.ws.query.recv", response=parsed, extra={"ws_url": ws_url})
                parsed_messages.append(parsed)
                code = str(parsed.get('code', '')).strip()
                if code and code not in _ALLOWED_WS_CODES:
                    break
                if code == SUCCESS_CODE:
                    if yizhuang_first_question:
                        idle_deadline = asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT
                        continue
                    if _is_closed_ws_response(parsed):
                        break
                    if _is_terminal_ws_response(parsed):
                        break
                    idle_deadline = asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT

    return parsed_messages


async def execute_query_input_verification(
    ws_url: str,
    data_row: RegressionDataContext,
    *,
    auth_token: str = '',
    question: str = '',
    segment_code: str | None = None,
    question_index: int = 1,
    question_count: int = 1,
) -> tuple[bool, str, dict[str, Any]]:
    """通过 WS 流式接口执行 query 验证，返回 (是否通过, 失败原因, 响应数据)。"""
    raw_url = (ws_url or '').strip()
    if not raw_url:
        return False, '环境未配置 WS 地址', {}

    yizhuang_first_question = is_yizhuang_first_multi_question(
        data_row,
        question_index=question_index,
        question_count=question_count,
    )

    url = normalize_ws_url(raw_url)
    if url != raw_url:
        logger.info('WS 地址已规范化: %s -> %s', raw_url, url)

    payload = build_ws_request_payload(data_row, question=question, segment_code=segment_code)
    log_request_response(stage="regression.ws.query.request", request=payload, extra={"ws_url": url, "agent": data_row.agent})
    messages: list[dict[str, Any]] = []
    try:
        messages = await _stream_ws_dialog(
            url,
            payload,
            auth_token,
            yizhuang_first_question=yizhuang_first_question,
        )
    except Exception as exc:
        reason = format_ws_error(exc, url)
        logger.error('WS 请求失败: agent=%s url=%s reason=%s', data_row.agent, url, reason)
        return False, reason, {'request': payload, 'raw_messages': messages}

    if not messages:
        return False, 'WS 未返回有效 JSON 消息', {'request': payload, 'raw_messages': []}

    final_response = pick_validation_response(
        messages,
        yizhuang_first_question=yizhuang_first_question,
    )
    result_payload = {
        'request': payload,
        'raw_messages': messages,
        'final_response': final_response,
    }
    if not final_response:
        return False, '无法解析 WS 最终响应', result_payload

    if yizhuang_first_question:
        passed, reason = validate_yizhuang_first_question_ws_response(final_response)
    else:
        passed, reason = validate_ws_response(final_response)
    return passed, reason, result_payload
