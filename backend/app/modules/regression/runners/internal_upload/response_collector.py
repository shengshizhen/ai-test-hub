"""Response parsing and validation for the internal upload WebSocket flow."""

from __future__ import annotations

from typing import Any

from app.modules.regression.runners.constants import (
    FLOW_ANSWER_CONVERSATION_CLOSED,
    FLOW_CODE_CONVERSATION_CLOSED,
    FLOW_CODE_NODE_EXIT,
    FLOW_STAGE_EXIT,
    INTERNAL_API_FLOW_EXIT_ANSWER,
    INTERNAL_API_STREAM_CODE,
    NON_TERMINAL_FLOW_STAGES,
    SUCCESS_CODE,
)


def _get_response_data(message: dict[str, Any]) -> dict[str, Any]:
    data = message.get("data")
    return data if isinstance(data, dict) else {}


def _get_top_level_code(message: dict[str, Any]) -> str:
    return str(message.get("code", "")).strip()


def _is_success_ws_message(message: dict[str, Any]) -> bool:
    return _get_top_level_code(message) == SUCCESS_CODE


def _get_message_answer(message: dict[str, Any]) -> Any:
    data = _get_response_data(message)
    if "answer" in data:
        return data.get("answer")
    return message.get("answer")


def _get_data_code(message: dict[str, Any]) -> str:
    return str(_get_response_data(message).get("code", "")).strip()


def _normalize_answer_text(answer: Any) -> str:
    if answer is None:
        return ""
    if isinstance(answer, str):
        return answer.strip()
    return str(answer).strip()


def _is_flow_exit_answer(answer: Any) -> bool:
    return _normalize_answer_text(answer).lower() == INTERNAL_API_FLOW_EXIT_ANSWER


def _is_flow_terminal_message(message: dict[str, Any]) -> bool:
    """对话流整轮终态：flow_exit(002001) 或会话结束(002005)。

    上传流程里 ``answer == 'flow_exit'`` 就是同一个终态（部分环境不带 flow_stage），
    这里一并认，避免只看 data.code 时漏判。
    """
    if _is_flow_exit_answer(_get_message_answer(message)):
        return True
    data = _get_response_data(message)
    stage = str(data.get('flow_stage') or '').strip()
    if stage in NON_TERMINAL_FLOW_STAGES:
        return False
    if stage == FLOW_STAGE_EXIT:
        return True
    data_code = _get_data_code(message)
    return data_code in (FLOW_CODE_NODE_EXIT, FLOW_CODE_CONVERSATION_CLOSED)


def _get_file_upload_dict(message: dict[str, Any]) -> dict[str, Any]:
    file_upload = message.get("file_upload")
    if isinstance(file_upload, dict):
        return file_upload
    data = _get_response_data(message)
    nested = data.get("file_upload")
    return nested if isinstance(nested, dict) else {}


def extract_dialog_context(message: dict[str, Any]) -> tuple[str | None, str | None]:
    dialog_id = message.get("dialog_id")
    session_id = message.get("session_id")
    data = message.get("data")
    if isinstance(data, dict):
        if dialog_id is None:
            dialog_id = data.get("dialog_id")
        if session_id is None:
            session_id = data.get("session_id")
    file_upload = message.get("file_upload")
    if not isinstance(file_upload, dict) and isinstance(data, dict):
        file_upload = data.get("file_upload")
    if isinstance(file_upload, dict):
        session_id = session_id or file_upload.get("session_id")
    return (
        str(dialog_id).strip() if dialog_id not in (None, "") else None,
        str(session_id).strip() if session_id not in (None, "") else None,
    )


def extract_node_id(message: dict[str, Any]) -> str | None:
    value = _get_response_data(message).get("cur_node_id")
    return str(value).strip() if value not in (None, "") else None


def extract_flow_uuid_from_message(message: dict[str, Any]) -> str | None:
    flow_uuid = _get_file_upload_dict(message).get("flow_uuid")
    if flow_uuid not in (None, ""):
        return str(flow_uuid).strip()
    answer = _get_response_data(message).get("answer")
    if isinstance(answer, dict):
        answer_data = answer.get("data")
        if isinstance(answer_data, dict) and answer_data.get("flow_uuid") not in (None, ""):
            return str(answer_data["flow_uuid"]).strip()
    return None


def extract_flow_uuid_from_init_messages(messages: list[dict[str, Any]]) -> str | None:
    for message in reversed(messages):
        flow_uuid = extract_flow_uuid_from_message(message)
        if flow_uuid:
            return flow_uuid
    return None


def _find_previous_ws_message(
    messages: list[dict[str, Any]], current: dict[str, Any]
) -> dict[str, Any] | None:
    for index, item in enumerate(messages):
        if item is current:
            return messages[index - 1] if index > 0 else None
    success_indices = [
        index for index, item in enumerate(messages) if _is_success_ws_message(item)
    ]
    if success_indices and success_indices[-1] > 0:
        return messages[success_indices[-1] - 1]
    return messages[-2] if len(messages) >= 2 else None


def _pick_answer_message(
    messages: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, str]:
    """从帧序列里挑出「带业务答案的那一帧」。

    先找终态帧（flow_exit / 002005）：终态帧本身通常只有 ``answer='flow_exit'``
    或 ``current_communication_complete``，真正的答案在它前面最后一个 data.code=000000
    且 answer 非空的帧上。找不到终态帧时，退回最后一条成功帧。
    """
    if not messages:
        return None, "empty"
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if not _is_flow_terminal_message(message):
            continue
        for previous in reversed(messages[:index]):
            if _is_flow_exit_answer(_get_message_answer(previous)):
                continue
            if _get_data_code(previous) != SUCCESS_CODE:
                continue
            answer = _get_message_answer(previous)
            if _normalize_answer_text(answer):
                return previous, "previous_on_flow_exit"
        return message, "final_flow_exit_no_previous"
    return _pick_last_success_ws_response(messages), "final"


def _pick_last_success_ws_response(
    messages: list[dict[str, Any]],
) -> dict[str, Any] | None:
    for message in reversed(messages):
        if _is_success_ws_message(message):
            return message
    return messages[-1] if messages else None


def resolve_upload_answer_source(
    final_message: dict[str, Any], messages: list[dict[str, Any]] | None = None
) -> tuple[dict[str, Any], str]:
    if messages:
        picked, source = _pick_answer_message(messages)
        if picked is not None:
            return picked, source
    if not _is_flow_exit_answer(_get_message_answer(final_message)):
        return final_message, "final"
    previous = _find_previous_ws_message(messages, final_message)
    if previous is None:
        return final_message, "final_flow_exit_no_previous"
    return previous, "previous_on_flow_exit"


def validate_upload_pass_response(
    message: dict[str, Any], *, messages: list[dict[str, Any]] | None = None
) -> tuple[bool, str]:
    if _get_top_level_code(message) != SUCCESS_CODE:
        return False, f'code 期望 {SUCCESS_CODE}，实际 {_get_top_level_code(message) or "空"}'
    data = _get_response_data(message)
    if not data:
        return False, "响应缺少 data 字段"
    finish = str(data.get("node_answer_finish", "")).strip().lower()
    if finish != "y":
        return False, f'data.node_answer_finish 期望 y，实际 {finish or "空"}'
    answer_message, answer_source = resolve_upload_answer_source(message, messages)
    if answer_source == "final_flow_exit_no_previous":
        return False, "data.answer 为 flow_exit，但无上一条 WS 响应可参考"
    source_label = "上一条 WS 响应" if answer_source == "previous_on_flow_exit" else "当前响应"
    data_code = _get_data_code(answer_message)
    if data_code != SUCCESS_CODE:
        return False, f'{source_label} data.code 期望 {SUCCESS_CODE}，实际 {data_code or "空"}'
    answer = _get_message_answer(answer_message)
    if answer is None or (isinstance(answer, str) and not answer.strip()):
        return False, f"{source_label} data.answer 为空"
    if isinstance(answer, (list, dict, tuple, set)) and not answer:
        return False, f"{source_label} data.answer 为空"
    if _is_flow_exit_answer(answer):
        return False, f"{source_label} data.answer 仍为 {INTERNAL_API_FLOW_EXIT_ANSWER}"
    return True, ""


def extract_upload_validation_result(
    final_message: dict[str, Any], messages: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    answer_message, answer_source = resolve_upload_answer_source(final_message, messages)
    return {
        "answer_source": answer_source,
        "final_response": final_message,
        "validated_response": answer_message,
        "validated_answer": _get_message_answer(answer_message),
        "validated_data_code": _get_data_code(answer_message),
    }


def extract_init_context_from_message(message: dict[str, Any] | None) -> dict[str, str]:
    if not message:
        return {}
    context: dict[str, str] = {}
    dialog_id, session_id = extract_dialog_context(message)
    if dialog_id:
        context["dialog_id"] = dialog_id
    if session_id:
        context["session_id"] = session_id
    node_id = extract_node_id(message)
    if node_id:
        context["node_id"] = node_id
    return context


def extract_init_context_from_messages(messages: list[dict[str, Any]]) -> dict[str, str]:
    success_messages = [item for item in messages if _is_success_ws_message(item)]
    scan_messages = success_messages if success_messages else messages
    context = extract_init_context_from_message(scan_messages[-1] if scan_messages else None)
    for message in reversed(scan_messages):
        for key, value in extract_init_context_from_message(message).items():
            context.setdefault(key, value)
        if all(context.get(key) for key in ("dialog_id", "session_id", "node_id")):
            break
    return context

