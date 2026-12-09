"""分享页 + query 输入验证：按百工 botWeb 分享页流程执行与断言。

流程（与页面真实行为一致）：
  1. 业务接口（HTTP）：get_robot_by_secret_id 取 owner_robot_id；get_conversation_segment_code_share 取
     segment_code/user_code；GET botWeb 分享页（200）。
  2. WS 接口：连 /openapi/v1/ws/dialog/，发 hello（message_source=web_share），逐 question 发问并断言。

断言 = 业务接口 + WS 两层：
  - 业务：HTTP 200 / code==000000 / 关键字段非空。
  - WS：帧可解析且 code∈{000000,400000}；收到"send question success"受理（question 一致 + dialog_id）；
    出现 finish=y 终态；内容帧 code==000000 且 answer 非空（或 flow 时 intent==当前问题 / last_code_response 非空）；
    未出现错误帧。
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlparse, urlunparse

import httpx
import websockets

from ..context import RegressionDataContext
from .auth_headers import normalize_auth_token
from .common.websocket_client import build_websocket_kwargs
from .common.logging import log_request_response
from .constants import (
    HTTP_REQUEST_TIMEOUT,
    SUCCESS_CODE,
    WS_RECV_TIMEOUT,
    WS_STREAM_IDLE_TIMEOUT,
)
from .ws_query_runner import _is_non_empty, format_ws_error, normalize_ws_url, parse_ws_message

logger = logging.getLogger(__name__)

SHARE_DIALOG_PATH = "/openapi/v1/ws/dialog/"
ROBOT_BY_SECRET_PATH = "/api/api-robot/robot/robots/get_robot_by_secret_id/"
SEGMENT_CODE_SHARE_PATH = "/api/api-conversation/segment_share/get_conversation_segment_code_share/"
SEGMENT_LIST_SHARE_PATH = "/api/api-conversation/segment_share/get_conversation_segment_list_share/"
BOTWEB_PAGE_PATH = "/botWeb"

_ALLOWED_WS_CODES = {SUCCESS_CODE, "400000"}
SHARE_PAGE_PROGRESS_TIMEOUT = 180


def build_share_page_url(http_url: str, ctx: RegressionDataContext) -> str:
    """构建分享页 URL：{http}/botWeb?id=..&token=..&key=..&docTitle=..。

    key 需双重 URL 编码（与页面 URL 中的 %252F 一致），否则网关按 500000 拒绝。
    """
    base = (http_url or "").strip().rstrip("/")
    encoded_key = quote(quote((ctx.robot_key or "").strip(), safe=""), safe="")
    query = urlencode({
        "id": (ctx.robot_id or "").strip(),
        "token": (ctx.robot_token or "").strip(),
        "docTitle": ctx.agent or "",
    })
    return f"{base}{BOTWEB_PAGE_PATH}?{query}&key={encoded_key}"


def _decode_repeated(value: str, times: int = 3) -> str:
    """循环 URL 解码（页面里 key 常为双重编码）。"""
    out = value or ""
    for _ in range(max(1, times)):
        next_out = unquote(out)
        if next_out == out:
            break
        out = next_out
    return out


def parse_share_link(url: str) -> dict[str, str]:
    """从分享链接解析出 id/token/key/docTitle（key 循环解码）。"""
    parsed = urlparse(url or "")
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    return {
        "robot_id": params.get("id") or "",
        "robot_token": params.get("token") or "",
        "robot_key": _decode_repeated(params.get("key") or ""),
        "doc_title": _decode_repeated(params.get("docTitle") or ""),
    }


async def resolve_share_link(share_link: str) -> tuple[bool, str, dict[str, Any]]:
    """解析分享链接并取机器人名称（agent 来自 get_robot_by_secret_id 的 data.robot_name）。"""
    parsed = parse_share_link(share_link)
    if not parsed["robot_id"] or not parsed["robot_key"] or not parsed["robot_token"]:
        return False, "分享链接缺少 id / token / key 参数", {}
    url_obj = urlparse(share_link or "")
    base = f"{url_obj.scheme}://{url_obj.netloc}" if url_obj.scheme and url_obj.netloc else ""
    if not base:
        return False, "分享链接无效", {}
    encoded_key = quote(quote(parsed["robot_key"], safe=""), safe="")
    robot_url = (
        f"{base}{ROBOT_BY_SECRET_PATH}?secret_id={quote(parsed['robot_id'], safe='')}"
        f"&secret_key={encoded_key}"
    )
    try:
        async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT, follow_redirects=True) as client:
            response = await client.get(robot_url)
            data = response.json()
    except Exception as exc:
        return False, f"get_robot_by_secret_id 请求失败: {exc}", {}
    if str(data.get("code", "")) != SUCCESS_CODE:
        return False, (
            f"get_robot_by_secret_id 业务失败: code={data.get('code')} message={data.get('message')}"
        ), {}
    robot_name = str((data.get("data") or {}).get("robot_name") or "").strip()
    return True, "", {"robot_id": parsed["robot_id"], "agent": robot_name}


def mask_share_page_url(url: str) -> str:
    """对分享页 URL 的 key/token 打码，避免明文凭据随结果落库。"""
    return mask_query_secrets(url)


_SECRET_QUERY_PARAMS = {"key", "token", "secret_key"}


def mask_query_secrets(url: str) -> str:
    """对 URL 查询参数中的 key/token/secret_key 打码，避免凭据随结果落库。"""
    parsed = urlparse(url or "")
    query = parse_qsl(parsed.query, keep_blank_values=True)
    masked = [(key, "******" if key in _SECRET_QUERY_PARAMS else value) for key, value in query]
    return urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(masked), parsed.fragment)
    )


def build_hello_payload(
    ctx: RegressionDataContext,
    *,
    segment_code: str,
    owner_robot_id: Any,
    username: str,
    headers: dict[str, str],
    auth_token: str = "",
) -> dict[str, Any]:
    return {
        "HTTP_AUTHORIZATION": normalize_auth_token(auth_token) or "Bearer null",
        "X-Auth-Provider": "",
        "username": (username or "").strip(),
        "cybertron_robot_key": ctx.robot_key or "",
        "cybertron_robot_token": ctx.robot_token or "",
        "segment_code": segment_code or "",
        "owner_robot_id": owner_robot_id,
        "question": "",
        "message_source": "web_share",
        "docTitle": ctx.agent or "",
        "language": "zh_CN",
        "headers": headers,
    }


def build_question_payload(
    ctx: RegressionDataContext,
    question: str,
    *,
    segment_code: str,
    owner_robot_id: Any,
    username: str,
    headers: dict[str, str],
    auth_token: str = "",
) -> dict[str, Any]:
    return {
        "question": (question or "").strip(),
        "username": (username or "").strip(),
        "cybertron_robot_key": ctx.robot_key or "",
        "cybertron_robot_token": ctx.robot_token or "",
        "segment_code": segment_code or "",
        "owner_robot_id": owner_robot_id,
        "message_source": "web_share",
        "headers": headers,
        "docTitle": ctx.agent or "",
        "language": "zh_CN",
        "HTTP_AUTHORIZATION": normalize_auth_token(auth_token) or "Bearer null",
    }


def _build_ws_headers(
    *,
    robot_id: str,
    segment_code: str,
    message_type: str,
    question: str = "",
    message_source: str = "web_share",
) -> dict[str, str]:
    import secrets

    trace_id = secrets.token_hex(16)
    span_id = secrets.token_hex(8)
    baggage_items = [
        f"ws.robot_id={robot_id}",
        f"ws.segment_code={segment_code}",
        f"ws.message_source={message_source}",
        f"ws.message_type={message_type}",
    ]
    if question:
        baggage_items.append(f"ws.question_length={len(question)}")
    return {
        "traceparent": f"00-{trace_id}-{span_id}-01",
        "x-b3-traceid": trace_id,
        "x-b3-spanid": span_id,
        "x-b3-sampled": "1",
        "baggage": ",".join(baggage_items),
    }


_PROGRESS_MARKERS = (
    "\u6b63\u5728\u67e5\u8be2",
    "\u6b63\u5728\u67e5\u627e",
    "\u6b63\u5728\u751f\u6210",
    "\u751f\u6210\u4e2d",
    "\u67e5\u8be2\u4e2d",
    "\u5904\u7406\u4e2d",
    "\u52a0\u8f7d\u4e2d",
    "\u8bf7\u7a0d\u5019",
    "\u8bf7\u7a0d\u7b49",
    "\u7a0d\u5019",
)


def _is_progress_text(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = " ".join(value.split()).strip().lower()
    return bool(normalized) and any(marker in normalized for marker in _PROGRESS_MARKERS)


def _has_meaningful_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and not _is_progress_text(value)


def _is_progress_share_page_payload(payload: Any) -> bool:
    if isinstance(payload, str):
        return _is_progress_text(payload)
    if not isinstance(payload, dict):
        return False

    for key in ("answer", "content", "text"):
        if _is_progress_text(payload.get(key)):
            return True

    output = payload.get("output")
    variables = output.get("variables") if isinstance(output, dict) else {}
    if isinstance(variables, dict):
        for key in ("last_response", "answer", "content", "text"):
            if _is_progress_text(variables.get(key)):
                return True
    return False


def _is_progress_share_page_frame(frame: dict[str, Any]) -> bool:
    return _is_progress_share_page_payload(frame) or _is_progress_share_page_payload(
        _content_payload(frame.get("data"))
    )


async def _collect_until_finish(
    ws,
    *,
    timeout: float = WS_RECV_TIMEOUT,
    progress_timeout: float = SHARE_PAGE_PROGRESS_TIMEOUT,
    recv_timeout: float = WS_RECV_TIMEOUT,
    expected_question: str | None = None,
    stale_dialog_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """读取 WS 帧直到出现 finish==y 或超时。"""
    frames: list[dict[str, Any]] = []
    deadline = asyncio.get_running_loop().time() + timeout
    idle_deadline: float | None = None
    progress_pending = False
    normalized_question = (
        (expected_question or "").strip()
        if expected_question is not None
        else None
    )
    question_ack_received = expected_question is None
    stale_dialog_ids = stale_dialog_ids or set()
    while True:
        now = asyncio.get_running_loop().time()
        remaining = deadline - now
        if remaining <= 0:
            break
        if idle_deadline is not None:
            remaining = min(remaining, idle_deadline - now)
            if remaining <= 0:
                break
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=min(recv_timeout, remaining))
        except asyncio.TimeoutError:
            if progress_pending and remaining > 0:
                continue
            break
        except websockets.exceptions.ConnectionClosed:
            break
        parsed = parse_ws_message(raw)
        if parsed:
            log_request_response(stage="regression.share_page.recv", response=parsed)
            frames.append(parsed)
            code = str(parsed.get("code", "")).strip()
            if code and code not in _ALLOWED_WS_CODES:
                break
            if (
                normalized_question is not None
                and parsed.get("message") == "send question success"
            ):
                ack_data = parsed.get("data")
                if isinstance(ack_data, dict):
                    question_ack_received = (
                        str(ack_data.get("question") or "").strip()
                        == normalized_question
                        and bool(str(ack_data.get("dialog_id") or "").strip())
                    )
            if str(parsed.get("finish", "")).strip().lower() == "y":
                if _is_flow_jump_frame(parsed):
                    progress_pending = False
                    idle_deadline = min(
                        deadline,
                        asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT,
                    )
                    continue
                if _is_closed_conversation_frame(parsed):
                    payload = _content_payload(parsed.get("data"))
                    frame_dialog_id = str(parsed.get("dialog_id") or "").strip()
                    if not frame_dialog_id and isinstance(payload, dict):
                        frame_dialog_id = str(payload.get("dialog_id") or "").strip()
                    if (
                        normalized_question is not None
                        and not question_ack_received
                        and frame_dialog_id in stale_dialog_ids
                    ):
                        continue
                    break
                if _is_progress_share_page_frame(parsed):
                    progress_pending = True
                    deadline = max(
                        deadline,
                        asyncio.get_running_loop().time() + progress_timeout,
                    )
                    idle_deadline = None
                    continue
                if _has_meaningful_share_page_frame(parsed):
                    break
                if _is_flow_progress_frame(parsed):
                    progress_pending = True
                    deadline = max(
                        deadline,
                        asyncio.get_running_loop().time() + progress_timeout,
                    )
                    idle_deadline = None
                    continue
                progress_pending = False
                idle_deadline = min(
                    deadline,
                    asyncio.get_running_loop().time() + WS_STREAM_IDLE_TIMEOUT,
                )
    return frames


def _dialog_ids_from_frames(frames: list[dict[str, Any]]) -> set[str]:
    dialog_ids: set[str] = set()
    for frame in frames:
        payload = _content_payload(frame.get("data"))
        dialog_id = str(frame.get("dialog_id") or "").strip()
        if not dialog_id and isinstance(payload, dict):
            dialog_id = str(payload.get("dialog_id") or "").strip()
        if dialog_id:
            dialog_ids.add(dialog_id)
    return dialog_ids


def _content_payload(data: Any) -> dict[str, Any] | str | None:
    if isinstance(data, dict):
        return data
    if isinstance(data, str) and data.strip():
        return data
    return None


def _has_meaningful_share_page_payload(payload: Any) -> bool:
    if isinstance(payload, str):
        return _has_meaningful_text(payload)
    if not isinstance(payload, dict):
        return False
    if _is_progress_share_page_payload(payload):
        return False

    for key in ("answer", "html", "content", "text"):
        if _has_meaningful_text(payload.get(key)):
            return True

    flow = payload.get("flow")
    if isinstance(flow, (list, tuple)):
        if any(_has_meaningful_share_page_payload(item) for item in flow):
            return True
    elif _has_meaningful_share_page_payload(flow):
        return True

    if _has_meaningful_share_page_payload(payload.get("result")):
        return True

    variables = ((payload.get("output") or {}).get("variables") or {})
    if _has_meaningful_text(variables.get("intent")):
        return True
    if _has_meaningful_share_page_payload(variables.get("last_code_response")):
        return True
    return False


def _has_meaningful_share_page_frame(frame: dict[str, Any]) -> bool:
    if _has_meaningful_share_page_payload(frame):
        return True
    return _has_meaningful_share_page_payload(_content_payload(frame.get("data")))


def _is_flow_progress_frame(frame: dict[str, Any]) -> bool:
    payload = _content_payload(frame.get("data"))
    if not isinstance(payload, dict):
        return False
    flow_stage = str(payload.get("flow_stage") or frame.get("flow_stage") or "").strip().lower()
    if flow_stage != "flow_running":
        return False
    return not _has_meaningful_share_page_payload(payload)


def _is_flow_jump_frame(frame: dict[str, Any]) -> bool:
    payload = _content_payload(frame.get("data"))
    if not isinstance(payload, dict):
        return False
    flow_stage = str(payload.get("flow_stage") or frame.get("flow_stage") or "").strip().lower()
    return flow_stage == "flow_jump" and str(payload.get("code") or "").strip() == "002007"


def _is_closed_conversation_frame(frame: dict[str, Any]) -> bool:
    payload = _content_payload(frame.get("data"))
    if not isinstance(payload, dict):
        return False
    return (
        str(payload.get("code") or "").strip() == "002005"
        or str(payload.get("answer") or "").strip() == "current_communication_complete"
    )


def _is_terminal_business_frame(frame: dict[str, Any]) -> bool:
    return (
        str(frame.get("code", "")).strip() == SUCCESS_CODE
        and not _is_closed_conversation_frame(frame)
        and not _is_flow_jump_frame(frame)
        and _has_meaningful_share_page_frame(frame)
    )


def _has_terminal_business_frame(frames: list[dict[str, Any]]) -> bool:
    return any(_is_terminal_business_frame(frame) for frame in frames)


def _is_truthy_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().lower() in {"1", "true", "yes", "y"}


def _resolve_flow_jump_auto_question(frames: list[dict[str, Any]]) -> str | None:
    for frame in reversed(frames):
        if not _is_flow_jump_frame(frame):
            continue
        payload = _content_payload(frame.get("data"))
        if not isinstance(payload, dict):
            continue
        flow_jump = payload.get("flow_jump")
        if not isinstance(flow_jump, dict):
            flow_jump = frame.get("flow_jump")
        if not isinstance(flow_jump, dict):
            return ""
        jump_type = str(flow_jump.get("jump_type") or "").strip()
        if jump_type == "flow":
            return ""
        if (
            jump_type == "robot_direct"
            and _is_truthy_flag(flow_jump.get("jump_robot_direct_with_user_input"))
        ):
            return "1"
    return None


def _closed_conversation_result() -> dict[str, Any]:
    return {
        "passed": False,
        "reason": "当前会话已结束，无法继续发送问题（code=002005）",
        "transport_status": "received",
        "request_status": "session_closed",
        "result_status": "session_closed",
        "result_available": False,
    }


def _completion_only_result() -> dict[str, Any]:
    return {
        "passed": True,
        "reason": "",
        "transport_status": "received",
        "request_status": "accepted",
        "result_status": "completed",
        "result_available": True,
    }


def _pick_completion_frame(frames: list[dict[str, Any]]) -> dict[str, Any] | None:
    for frame in reversed(frames):
        if _is_closed_conversation_frame(frame):
            return frame
    return None


def _pick_final_share_page_frame(frames: list[dict[str, Any]]) -> dict[str, Any] | None:
    success_frames = [
        frame
        for frame in frames
        if _is_terminal_business_frame(frame)
    ]
    if success_frames:
        return success_frames[-1]

    coded_frames = [
        frame
        for frame in frames
        if str(frame.get("code", "")).strip() == SUCCESS_CODE
        and not _is_closed_conversation_frame(frame)
        and not _is_flow_jump_frame(frame)
    ]
    if coded_frames:
        return coded_frames[-1]
    return frames[-1] if frames else None


def _can_accept_completion_only(
    frames: list[dict[str, Any]],
    question_index: int,
    previous_results: list[dict[str, Any]],
) -> bool:
    """Mirror botWeb: follow-up current_communication_complete is a flow terminal frame.

    The first question still treats 002005 as a broken/stale session. For later
    turns, once the previous turns have completed, Cybertron's share page frontend
    accepts a ``type=flow`` / ``current_communication_complete`` frame as the
    terminal response rather than surfacing it as an execution error.
    """
    if question_index <= 1 or not previous_results:
        return False
    if not all(bool(item.get("passed")) for item in previous_results):
        return False
    if not any(str(frame.get("finish", "")).strip().lower() == "y" for frame in frames):
        return False
    return any(_is_closed_conversation_frame(frame) for frame in frames)


def classify_ws_question_result(frames: list[dict[str, Any]], question: str) -> dict[str, Any]:
    if not frames:
        return {
            "passed": False,
            "reason": "WS 未返回有效 JSON 消息",
            "transport_status": "no_response",
            "request_status": "not_accepted",
            "result_status": "transport_error",
            "result_available": False,
        }

    for frame in frames:
        code = str(frame.get("code", "")).strip()
        if code and code not in _ALLOWED_WS_CODES:
            return {
                "passed": False,
                "reason": f"响应码非预期: {code}",
                "transport_status": "received",
                "request_status": "not_accepted",
                "result_status": "protocol_error",
                "result_available": False,
            }

    ack = [frame for frame in frames if frame.get("message") == "send question success"]
    if not ack:
        if any(_is_closed_conversation_frame(frame) for frame in frames):
            return _closed_conversation_result()
        return {
            "passed": False,
            "reason": "未收到问题受理回执(send question success)",
            "transport_status": "received",
            "request_status": "not_accepted",
            "result_status": "protocol_error",
                "result_available": False,
        }

    matching_ack = [
        frame
        for frame in ack
        if str((frame.get("data") or {}).get("question", "")) == question
    ]
    if not matching_ack:
        return {
            "passed": False,
            "reason": "受理回执的 question 与发送不一致",
            "transport_status": "received",
            "request_status": "rejected",
            "result_status": "protocol_error",
            "result_available": False,
        }

    ack_data = matching_ack[-1].get("data") or {}
    if str(ack_data.get("question", "")) != question:
        return {
            "passed": False,
            "reason": "受理回执的 question 与发送不一致",
            "transport_status": "received",
            "request_status": "rejected",
            "result_status": "protocol_error",
            "result_available": False,
        }
    if not str(ack_data.get("dialog_id") or "").strip():
        return {
            "passed": False,
            "reason": "受理回执缺少 dialog_id",
            "transport_status": "received",
            "request_status": "rejected",
            "result_status": "protocol_error",
            "result_available": False,
        }

    if not any(str(frame.get("finish", "")).strip().lower() == "y" for frame in frames):
        return {
            "passed": False,
            "reason": "未收到业务终态帧(finish=y)",
            "transport_status": "received",
            "request_status": "accepted",
            "result_status": "incomplete",
            "result_available": False,
        }

    content = [
        frame
        for frame in frames
        if _is_terminal_business_frame(frame)
    ]
    if not content:
        if any(_is_closed_conversation_frame(frame) for frame in frames):
            return _closed_conversation_result()
        return {
            "passed": False,
            "reason": "仅收到进度响应，未收到完整业务结果（内容帧缺少有效业务结果）",
            "transport_status": "received",
            "request_status": "accepted",
            "result_status": "incomplete",
            "result_available": False,
        }

    return {
        "passed": True,
        "reason": "",
        "transport_status": "received",
        "request_status": "accepted",
        "result_status": "completed",
        "result_available": True,
    }


def assert_ws_question_ok(frames: list[dict[str, Any]], question: str) -> tuple[bool, str]:
    """WS 断言（分享页单问题）。"""
    if not frames:
        return False, "WS 未返回有效 JSON 消息"

    for frame in frames:
        code = str(frame.get("code", "")).strip()
        if code and code not in _ALLOWED_WS_CODES:
            return False, f"响应码非预期: {code}"

    ack = [frame for frame in frames if frame.get("message") == "send question success"]
    if not ack:
        if any(_is_closed_conversation_frame(frame) for frame in frames):
            return False, _closed_conversation_result()["reason"]
        return False, "未收到问题受理回执(send question success)"
    matching_ack = [
        frame
        for frame in ack
        if str((frame.get("data") or {}).get("question", "")) == question
    ]
    if not matching_ack:
        return False, "受理回执的 question 与发送不一致"
    ack_data = matching_ack[-1].get("data") or {}
    if str(ack_data.get("question", "")) != question:
        return False, "受理回执的 question 与发送不一致"
    if not str(ack_data.get("dialog_id") or "").strip():
        return False, "受理回执缺少 dialog_id"

    if not any(str(frame.get("finish", "")).strip().lower() == "y" for frame in frames):
        return False, "未收到终态帧(finish=y)"

    content = [frame for frame in frames if _is_terminal_business_frame(frame)]
    if not content:
        if any(_is_closed_conversation_frame(frame) for frame in frames):
            return False, _closed_conversation_result()["reason"]
        return False, "未收到 code=000000 的内容帧"

    for frame in content:
        payload = _content_payload(frame.get("data"))
        if isinstance(payload, str) and payload.strip():
            return True, ""
        if isinstance(payload, dict):
            if payload.get("answer") not in (None, ""):
                return True, ""
            if _has_meaningful_share_page_payload(payload):
                return True, ""
            variables = ((payload.get("output") or {}).get("variables") or {})
            if str(variables.get("intent") or "") == question:
                return True, ""
            last_code_response = variables.get("last_code_response")
            if isinstance(last_code_response, dict) and last_code_response:
                return True, ""
    return False, "内容帧缺少有效 answer/flow/意图"


async def _resolve_share_identity(
    http_url: str, ctx: RegressionDataContext
) -> tuple[bool, str, dict[str, Any]]:
    """业务接口断言（用业务状态码 code==000000，而非 HTTP 状态码）：

    1. get_robot_by_secret_id            → code==000000 + data.id（owner_robot_id）
    2. get_conversation_segment_code_share → code==000000 + data.segment_code/user_code
    3. get_shared_web_conversation       → code==000000
    """
    robot_id = (ctx.robot_id or "").strip()
    robot_key = (ctx.robot_key or "").strip()
    robot_token = (ctx.robot_token or "").strip()
    if not robot_id:
        return False, "分享页数据缺少 robot_id", {}
    if not robot_key or not robot_token:
        return False, "分享页数据缺少 robot_key / robot_token", {}
    base = (http_url or "").strip().rstrip("/")
    if not base:
        return False, "环境未配置 HTTP 地址", {}

    result: dict[str, Any] = {}
    # 与页面一致：user_code 由前端随机生成；get_robot_by_secret_id 的 secret_key 双重 URL 编码，
    # get_conversation_segment_code_share 的 body secret_key 为单重编码。
    from .segment_code import generate_random_segment_code

    user_code = generate_random_segment_code()
    double_encoded_key = quote(quote(robot_key, safe=""), safe="")
    single_encoded_key = quote(robot_key, safe="")
    robot_info_url = (
        f"{base}{ROBOT_BY_SECRET_PATH}?secret_id={quote(robot_id, safe='')}"
        f"&secret_key={double_encoded_key}"
    )
    robot_info_params = {"secret_id": robot_id, "secret_key": double_encoded_key}
    segment_url = f"{base}{SEGMENT_CODE_SHARE_PATH}"
    segment_body = {
        "message_source": "web_share",
        "secret_id": robot_id,
        "secret_key": single_encoded_key,
        "user_code": user_code,
    }
    segment_list_url = f"{base}{SEGMENT_LIST_SHARE_PATH}"
    segment_list_body = {
        "user_code": user_code,
        "secret_id": robot_id,
        "secret_key": single_encoded_key,
        "message_source": "web_share",
    }
    async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT, follow_redirects=True) as client:
        # 1) get_robot_by_secret_id
        try:
            response = await client.get(robot_info_url)
            data = response.json()
        except Exception as exc:
            return False, f"get_robot_by_secret_id 请求失败: {exc}", {
                "get_robot_by_secret_id": {"url": robot_info_url, "params": robot_info_params},
            }
        result["get_robot_by_secret_id"] = {
            "url": robot_info_url, "params": robot_info_params,
            "status": response.status_code, "response": data,
        }
        if str(data.get("code", "")) != SUCCESS_CODE:
            return False, (
                f"get_robot_by_secret_id 业务失败: code={data.get('code')} "
                f"message={data.get('message')}"
            ), result
        owner_id = (data.get("data") or {}).get("id")
        if not owner_id:
            return False, "get_robot_by_secret_id 缺少 data.id", result

        # 2) get_conversation_segment_code_share（POST，与页面同 body）
        try:
            segment_resp = await client.post(segment_url, json=segment_body)
            segment_data = segment_resp.json()
        except Exception as exc:
            return False, f"get_conversation_segment_code_share 请求失败: {exc}", result
        result["get_conversation_segment_code_share"] = {
            "url": segment_url, "request": segment_body,
            "status": segment_resp.status_code, "response": segment_data,
        }
        if str(segment_data.get("code", "")) != SUCCESS_CODE:
            return False, (
                f"get_conversation_segment_code_share 业务失败: code={segment_data.get('code')} "
                f"message={segment_data.get('message')}"
            ), result
        segment_payload = segment_data.get("data") or {}
        segment_code = str(segment_payload.get("segment_code") or "").strip()
        user_code = str(segment_payload.get("user_code") or user_code).strip()
        if not segment_code or not user_code:
            return False, "get_conversation_segment_code_share 缺少 segment_code / user_code", result

        # 3) get_conversation_segment_list_share（POST，与页面同 body）
        try:
            segment_list_resp = await client.post(segment_list_url, json=segment_list_body)
            segment_list_data = segment_list_resp.json()
        except Exception as exc:
            return False, f"get_conversation_segment_list_share 请求失败: {exc}", result
        result["get_conversation_segment_list_share"] = {
            "url": segment_list_url, "request": segment_list_body,
            "status": segment_list_resp.status_code, "response": segment_list_data,
        }
        if str(segment_list_data.get("code", "")) != SUCCESS_CODE:
            return False, (
                f"get_conversation_segment_list_share 业务失败: code={segment_list_data.get('code')} "
                f"message={segment_list_data.get('message')}"
            ), result

    return True, "", {
        **result,
        "owner_robot_id": owner_id,
        "segment_code": segment_code,
        "user_code": user_code,
        "segment_source": "share_api",
    }


async def _check_share_page(
    http_url: str, ctx: RegressionDataContext
) -> tuple[bool, str, dict[str, Any]]:
    """业务接口：GET 分享页，断言可达（HTTP 200）。"""
    url = build_share_page_url(http_url, ctx)
    masked_url = mask_share_page_url(url)
    try:
        async with httpx.AsyncClient(timeout=HTTP_REQUEST_TIMEOUT, follow_redirects=True) as client:
            response = await client.get(url)
        ok = response.status_code == 200
        return ok, "" if ok else f"分享页访问 HTTP {response.status_code}", {
            "status": response.status_code,
            "url": masked_url,
        }
    except Exception as exc:
        return False, f"分享页访问失败: {exc}", {"url": masked_url}


async def execute_share_page_query_input_verification(
    ws_url: str,
    ctx: RegressionDataContext,
    *,
    segment_code: str,
    owner_robot_id: Any,
    username: str,
    questions: list[str],
    auth_token: str = "",
) -> tuple[bool, str, dict[str, Any]]:
    """打开一条分享页 WS：同一会话（同一 segment_code）hello 一次，逐 question 发问并断言。"""
    raw_url = (ws_url or "").strip()
    if not raw_url:
        return False, "环境未配置 WS 地址", {}
    url = normalize_ws_url(raw_url, dialog_path=SHARE_DIALOG_PATH)
    trace_robot_id = (ctx.robot_id or "").strip() or str(owner_robot_id)

    hello = build_hello_payload(
        ctx,
        segment_code=segment_code,
        owner_robot_id=owner_robot_id,
        username=username,
        headers=_build_ws_headers(
            robot_id=trace_robot_id,
            segment_code=segment_code,
            message_type="hello",
        ),
        auth_token=auth_token,
    )
    hello_frames: list[dict[str, Any]] = []
    question_results: list[dict[str, Any]] = []
    previous_dialog_ids: set[str] = set()
    overall_passed = True

    try:
        async with websockets.connect(url, **build_websocket_kwargs()) as ws:
            log_request_response(stage="regression.share_page.hello", request=hello, extra={"ws_url": url})
            await ws.send(json.dumps(hello, ensure_ascii=False))
            hello_frames = await _collect_until_finish(ws)
            previous_dialog_ids.update(_dialog_ids_from_frames(hello_frames))

            for index, question in enumerate(questions, start=1):
                payload = build_question_payload(
                    ctx,
                    question,
                    segment_code=segment_code,
                    owner_robot_id=owner_robot_id,
                    username=username,
                    headers=_build_ws_headers(
                        robot_id=trace_robot_id,
                        segment_code=segment_code,
                        message_type="question",
                        question=question,
                    ),
                    auth_token=auth_token,
                )
                log_request_response(stage="regression.share_page.question", request=payload, extra={"ws_url": url, "index": index})
                await ws.send(json.dumps(payload, ensure_ascii=False))
                frames = await _collect_until_finish(
                    ws,
                    expected_question=question,
                    stale_dialog_ids=previous_dialog_ids,
                )
                auto_continue_requests: list[dict[str, Any]] = []
                current_frames = frames
                for auto_index in range(1, 4):
                    if _has_terminal_business_frame(current_frames):
                        break
                    auto_question = _resolve_flow_jump_auto_question(current_frames)
                    if auto_question is None:
                        break
                    auto_payload = build_question_payload(
                        ctx,
                        auto_question,
                        segment_code=segment_code,
                        owner_robot_id=owner_robot_id,
                        username=username,
                        headers=_build_ws_headers(
                            robot_id=trace_robot_id,
                            segment_code=segment_code,
                            message_type="question",
                            question=auto_question,
                        ),
                        auth_token=auth_token,
                    )
                    log_request_response(
                        stage="regression.share_page.auto_continue",
                        request=auto_payload,
                        extra={"ws_url": url, "index": index, "auto_index": auto_index},
                    )
                    await ws.send(json.dumps(auto_payload, ensure_ascii=False))
                    current_frames = await _collect_until_finish(
                        ws,
                        expected_question=auto_question,
                        stale_dialog_ids=previous_dialog_ids,
                    )
                    frames.extend(current_frames)
                    auto_continue_requests.append({
                        "index": auto_index,
                        "question": auto_question,
                        "request": auto_payload,
                        "raw_messages": current_frames,
                    })
                    previous_dialog_ids.update(_dialog_ids_from_frames(current_frames))
                previous_dialog_ids.update(_dialog_ids_from_frames(frames))
                validation = classify_ws_question_result(frames, question)
                if (
                    not validation["passed"]
                    and validation["result_status"] == "session_closed"
                    and _can_accept_completion_only(frames, index, question_results)
                ):
                    validation = _completion_only_result()
                passed = validation["passed"]
                reason = validation["reason"]
                final_response = (
                    _pick_completion_frame(frames)
                    if validation["passed"] and _pick_final_share_page_frame(frames) is None
                    else _pick_final_share_page_frame(frames)
                )
                question_results.append({
                    "index": index,
                    "question": question,
                    "passed": passed,
                    "reason": reason,
                    "status": validation["result_status"],
                    "transport_status": validation["transport_status"],
                    "request_status": validation["request_status"],
                    "result_available": validation["result_available"],
                    "result": {
                        "segment_code": segment_code,
                        "hello_request": hello,
                        "hello_messages": hello_frames,
                        "request": payload,
                        "raw_messages": frames,
                        "auto_continue_requests": auto_continue_requests,
                        "final_response": final_response,
                    },
                })
                if not passed:
                    overall_passed = False
                if validation["result_status"] == "session_closed":
                    break
    except Exception as exc:
        reason = format_ws_error(exc, url)
        logger.error("分享页 WS 请求失败: url=%s reason=%s", url, reason)
        return False, reason, {
            "ws_url": url,
            "hello_request": hello,
            "hello_messages": hello_frames,
            "questions": question_results,
        }

    result_data: dict[str, Any] = {
        "ws_url": url,
        "hello_request": hello,
        "hello_messages": hello_frames,
        "questions": question_results,
    }
    if overall_passed:
        return True, "", result_data
    first_fail = next((q for q in question_results if not q.get("passed")), None)
    reason = first_fail["reason"] if first_fail else "存在失败问题"
    return False, reason, result_data
