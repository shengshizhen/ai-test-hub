import json
from contextlib import asynccontextmanager

import pytest
import websockets

from app.modules.regression.runners import ws_query_runner, ws_workflow_query_runner


class _FakeWS:
    def __init__(self, frames):
        self.frames = list(frames)

    async def send(self, _payload):
        return None

    async def recv(self):
        if not self.frames:
            raise websockets.exceptions.ConnectionClosedOK(None, None)
        return json.dumps(self.frames.pop(0), ensure_ascii=False)


def _ws_connect(frames):
    @asynccontextmanager
    async def _connect(*_args, **_kwargs):
        yield _FakeWS(frames)

    return _connect()


def _frame(*, code="000000", data=None, finish=None, message="success"):
    frame = {"code": code, "message": message, "type": "json"}
    if data is not None:
        frame["data"] = data
    if finish is not None:
        frame["finish"] = finish
    return frame


@pytest.mark.asyncio
async def test_agent_ws_waits_for_business_result_after_progress_frame(monkeypatch):
    ack = _frame(code="400000", message="send question success", data={"dialog_id": "d1"})
    progress = _frame(data={"answer": "好的，请稍等。"}, finish="y")
    final = _frame(data={"answer": "完整业务结果"}, finish="y")
    monkeypatch.setattr(ws_query_runner.websockets, "connect", lambda *_a, **_k: _ws_connect([ack, progress, final]))
    monkeypatch.setattr(ws_query_runner, "WS_TOTAL_TIMEOUT", 1)
    monkeypatch.setattr(ws_query_runner, "WS_RECV_TIMEOUT", 1)
    monkeypatch.setattr(ws_query_runner, "WS_STREAM_IDLE_TIMEOUT", 1)

    messages = await ws_query_runner._stream_ws_dialog(
        "ws://example.test/openapi/ws/agent-dialog/lightweight-beta/dialog/",
        {"question": "问题"},
    )

    assert len(messages) == 3
    assert ws_query_runner.validate_ws_response(messages[1])[0] is False
    assert ws_query_runner.validate_ws_response(messages[2])[0] is True


def _flow_frame(*, stage, data_code, answer, outer_code="000000", data=None, finish="y"):
    """构造对话流帧：业务码在 data.code，每个节点帧都带 node_answer_finish=y。"""
    payload = {"code": data_code, "flow_stage": stage, "answer": answer, "finish": finish}
    if data:
        payload.update(data)
    return _frame(code=outer_code, data=payload)


@pytest.mark.asyncio
async def test_workflow_ws_waits_past_flow_enter_and_collects_until_flow_exit(monkeypatch):
    """回归：flow_enter 带 node_answer_finish=y 曾被误判为终态，只收到开头 3 帧。"""
    ack = _frame(code="400000", message="send question success", data={"dialog_id": "d1"})
    enter = _flow_frame(stage="flow_enter", data_code="002000", answer="flow_enter")
    step = _flow_frame(
        stage="flow_running", data_code="002002", answer="node_id: n1 enter by prev_node_id: start"
    )
    text = _flow_frame(stage="flow_running", data_code="000000", answer="真实业务答案")
    exit_frame = _flow_frame(stage="flow_exit", data_code="002001", answer="flow_exit")
    monkeypatch.setattr(
        ws_workflow_query_runner.websockets,
        "connect",
        lambda *_a, **_k: _ws_connect([ack, enter, step, text, exit_frame]),
    )
    monkeypatch.setattr(ws_workflow_query_runner, "WS_TOTAL_TIMEOUT", 1)
    monkeypatch.setattr(ws_workflow_query_runner, "WS_RECV_TIMEOUT", 1)
    monkeypatch.setattr(ws_workflow_query_runner, "WS_STREAM_IDLE_TIMEOUT", 1)

    messages = await ws_workflow_query_runner._stream_workflow_ws_dialog(
        "ws://example.test/openapi/v2/ws/dialog/",
        {"question": "问题", "open_flow_uuid": "flow-1"},
    )

    # 不能停在 flow_enter，必须收满到 flow_exit
    assert len(messages) == 5
    assert messages[-1]["data"]["flow_stage"] == "flow_exit"


def test_workflow_flow_enter_is_not_terminal_even_with_node_answer_finish():
    enter = _flow_frame(stage="flow_enter", data_code="002000", answer="flow_enter")
    running = _flow_frame(stage="flow_running", data_code="002002", answer="node_id: n1 enter")
    text = _flow_frame(stage="flow_running", data_code="000000", answer="真实业务答案")
    exit_frame = _flow_frame(stage="flow_exit", data_code="002001", answer="flow_exit")
    closed = _frame(
        data={"code": "002005", "answer": "current_communication_complete"}, finish="y"
    )

    assert ws_query_runner.is_flow_terminal_frame(enter) is False
    assert ws_query_runner.is_flow_terminal_frame(running) is False
    assert ws_query_runner.is_flow_terminal_frame(text) is False
    assert ws_query_runner.is_flow_terminal_frame(exit_frame) is True
    assert ws_query_runner.is_flow_terminal_frame(closed) is True


def test_workflow_validation_rejects_non_terminal_flow_frames():
    enter = _flow_frame(stage="flow_enter", data_code="002000", answer="flow_enter")
    text = _flow_frame(stage="flow_running", data_code="000000", answer="真实业务答案")
    exit_frame = _flow_frame(stage="flow_exit", data_code="002001", answer="flow_exit")

    # 旧实现会把 flow_enter 判成通过，产出「答案 = flow_enter」的假成功
    passed, reason = ws_workflow_query_runner.validate_workflow_ws_response(enter)
    assert passed is False
    assert "flow_enter" in reason

    assert ws_workflow_query_runner.validate_workflow_ws_response(text)[0] is False
    assert ws_workflow_query_runner.validate_workflow_ws_response(exit_frame)[0] is True


def test_workflow_picks_answer_from_nested_data_payload():
    """对话流真实答案在 data.data.output.variables.last_response。"""
    exit_frame = _flow_frame(
        stage="flow_exit",
        data_code="002001",
        answer="flow_exit",
        data={
            "data": {
                "output": {"variables": {"last_response": "APICODE: 3710099, 客户名称: 众邦银行"}}
            }
        },
    )

    records = ws_workflow_query_runner._get_records_from_response(exit_frame)
    assert records is None  # last_code_response 在更深一层，此处只验证不再误判
    assert ws_workflow_query_runner.validate_workflow_ws_response(exit_frame)[0] is True


def test_ws_runner_rejects_closed_conversation_as_business_success():
    response = _frame(
        data={
            "code": "002005",
            "answer": "current_communication_complete",
        },
        finish="y",
    )

    assert ws_query_runner.validate_ws_response(response)[0] is False


def test_ws_runner_picks_business_result_before_closed_conversation_frame():
    final = _frame(data={"answer": "完整业务结果"}, finish="y")
    closed = _frame(
        data={
            "code": "002005",
            "answer": "current_communication_complete",
        },
        finish="y",
    )

    assert ws_query_runner.pick_final_response([final, closed]) == final
