"""对话流 + query 输入 WebSocket v2 验证（自源项目 ws_workflow_query_runner.py 异步移植）。"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import websockets

from ..context import RegressionDataContext
from .auth_headers import build_authorization_header
from .common.websocket_client import build_websocket_kwargs
from .common.logging import log_request_response
from .constants import (
    DEFAULT_WS_V2_DIALOG_PATH,
    SUCCESS_CODE,
    WS_CONNECT_TIMEOUT,
    WS_RECV_TIMEOUT,
    WS_STREAM_IDLE_TIMEOUT,
    WS_TOTAL_TIMEOUT,
)
from .openapi_env import build_openapi_extra_fields, is_yizhuang_first_multi_question
from .questions import normalize_questions
from .segment_code import generate_random_segment_code
from .ws_query_runner import (
    format_ws_error,
    is_flow_terminal_frame,
    normalize_ws_url,
    parse_ws_message,
    pick_validation_response,
    validate_yizhuang_first_question_ws_response,
    _get_effective_payload,
    _get_finish_value,
    _get_flow_stage,
    _is_closed_ws_response,
    _is_terminal_ws_response,
    _is_non_empty,
)

logger = logging.getLogger(__name__)


def build_workflow_ws_request_payload(
    data_row: RegressionDataContext,
    question: str = '',
    *,
    segment_code: str | None = None,
) -> dict[str, Any]:
    from .constants import DEFAULT_USERNAME
    username = (data_row.username or '').strip() or DEFAULT_USERNAME
    flow_uuid = (data_row.flow_uuid or '').strip()
    query = (question or '').strip()
    if not query:
        query = (normalize_questions(getattr(data_row, 'questions', None)) or [''])[0]
    payload: dict[str, Any] = {
        'question': query,
        'username': username,
        'cybertron_robot_key': data_row.robot_key,
        'cybertron_robot_token': data_row.robot_token,
        'segment_code': segment_code or generate_random_segment_code(),
        'open_flow_uuid': flow_uuid,
    }
    payload.update(build_openapi_extra_fields(data_row))
    return payload


def _get_response_payload(data: dict[str, Any]) -> dict[str, Any]:
    payload = data.get('data')
    return payload if isinstance(payload, dict) else {}


def _response_data(data: dict[str, Any]) -> dict[str, Any]:
    """取对话流业务负载：兼容 data.data 双层嵌套与单层 data。"""
    payload = _get_response_payload(data)
    nested = payload.get('data')
    return nested if isinstance(nested, dict) else payload


def _get_records_from_response(data: dict[str, Any]) -> Any:
    payload = _response_data(data)
    output = payload.get('output')
    if not isinstance(output, dict):
        return None
    variables = output.get('variables')
    if not isinstance(variables, dict):
        return None
    last_code_response = variables.get('last_code_response')
    if not isinstance(last_code_response, dict):
        return None
    result = last_code_response.get('result')
    if not isinstance(result, dict):
        return None
    return result


def _validate_last_code_response_pass(data: dict[str, Any]) -> tuple[bool, str]:
    records = _get_records_from_response(data)
    if records is None:
        return False, '响应 data.output.variables.last_code_response.result 为空'

    if isinstance(records, str):
        if not records.strip():
            return False, '响应 data.output.variables.last_code_response.result 为空字符串'
        return True, ''

    if isinstance(records, (list, dict, tuple, set)):
        if not records:
            return False, '响应 data.output.variables.last_code_response.result 为空'
        return True, ''

    if _is_non_empty(records):
        return True, ''
    return False, '响应 data.output.variables.last_code_response.result 为空'


def validate_workflow_ws_response(data: dict[str, Any]) -> tuple[bool, str]:
    code = str(data.get('code', '')).strip()
    if code != SUCCESS_CODE:
        return False, f'code 期望 {SUCCESS_CODE}，实际 {code or "空"}'

    # 对话流必须真的走完：flow_enter / flow_running 的帧即使顶层 code=000000，
    # 也只是刚进起始节点或节点推进，不算业务成功。
    if not is_flow_terminal_frame(data):
        payload = _get_effective_payload(data)
        stage = _get_flow_stage(payload) or '未知'
        return False, (
            f'对话流未走到终态：flow_stage={stage}，'
            '需等到 flow_exit(002001) 或会话结束(002005)'
        )
    return True, ''


def _has_workflow_result_structure(data: dict[str, Any]) -> bool:
    """是否已收到带 last_code_response 的终态帧（区别于 task send success 等中间帧）。"""
    payload = _response_data(data)
    output = payload.get('output')
    if not isinstance(output, dict):
        return False
    variables = output.get('variables')
    if not isinstance(variables, dict):
        return False
    return 'last_code_response' in variables


def _has_workflow_terminal_structure(data: dict[str, Any]) -> bool:
    """是否已收到可用于终态判定的响应结构。"""
    return _is_terminal_ws_response(data, allow_workflow_result=True)


async def _stream_workflow_ws_dialog(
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
        log_request_response(stage="regression.ws.workflow.send", request=payload, extra={"ws_url": ws_url})
        await ws.send(json.dumps(payload, ensure_ascii=False))
        deadline = asyncio.get_running_loop().time() + WS_TOTAL_TIMEOUT
        idle_deadline: float | None = None
        while True:
            now = asyncio.get_running_loop().time()
            remaining = deadline - now
            if remaining <= 0:
                break
            if idle_deadline is not None and now >= idle_deadline:
                logger.warning('WS v2 流式响应空闲超时: url=%s', ws_url)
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
                log_request_response(stage="regression.ws.workflow.recv", response=parsed, extra={"ws_url": ws_url})
                parsed_messages.append(parsed)
                code = str(parsed.get('code', '')).strip()
                if code and code not in {'000000', '400000'}:
                    break
                if code == SUCCESS_CODE:
                    if yizhuang_first_question:
                        idle_deadline = asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT
                        continue
                    # 对话流只有走到 flow_exit / 会话结束才算整轮终态；
                    # flow_enter / flow_running 阶段即使 code=000000、node_answer_finish=y
                    # 也只是逐字输出或节点推进，提前 break 会只收到开头几帧。
                    if is_flow_terminal_frame(parsed):
                        break
                    idle_deadline = asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT

    return parsed_messages


async def execute_workflow_query_input_verification(
    ws_url: str,
    data_row: RegressionDataContext,
    *,
    auth_token: str = '',
    question: str = '',
    segment_code: str | None = None,
    question_index: int = 1,
    question_count: int = 1,
) -> tuple[bool, str, dict[str, Any]]:
    """对话流 + query 输入：连接 /openapi/v2/ws/dialog/ 流式验证。"""
    raw_url = (ws_url or '').strip()
    if not raw_url:
        return False, '环境未配置 WS 地址', {}

    yizhuang_first_question = is_yizhuang_first_multi_question(
        data_row,
        question_index=question_index,
        question_count=question_count,
    )

    flow_uuid = (data_row.flow_uuid or '').strip()
    if not flow_uuid:
        return False, '对话流数据缺少 flow_uuid', {}

    url = normalize_ws_url(raw_url, dialog_path=DEFAULT_WS_V2_DIALOG_PATH)
    if url != raw_url:
        logger.info('WS v2 地址已规范化: %s -> %s', raw_url, url)

    payload = build_workflow_ws_request_payload(
        data_row,
        question=question,
        segment_code=segment_code,
    )
    messages: list[dict[str, Any]] = []
    try:
        messages = await _stream_workflow_ws_dialog(
            url,
            payload,
            auth_token,
            yizhuang_first_question=yizhuang_first_question,
        )
    except Exception as exc:
        reason = format_ws_error(exc, url)
        logger.error(
            'WS v2 请求失败: agent=%s url=%s reason=%s',
            data_row.agent, url, reason,
        )
        return False, reason, {'request': payload, 'ws_url': url, 'raw_messages': messages}

    if not messages:
        return False, 'WS 未返回有效 JSON 消息', {
            'request': payload,
            'ws_url': url,
            'raw_messages': [],
        }

    final_response = pick_validation_response(
        messages,
        yizhuang_first_question=yizhuang_first_question,
    )
    result_payload = {
        'request': payload,
        'ws_url': url,
        'raw_messages': messages,
        'final_response': final_response,
    }
    if not final_response:
        return False, '无法解析 WS 最终响应', result_payload

    if yizhuang_first_question:
        passed, reason = validate_yizhuang_first_question_ws_response(final_response)
    else:
        passed, reason = validate_workflow_ws_response(final_response)
    return passed, reason, result_payload
