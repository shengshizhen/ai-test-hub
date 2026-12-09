"""Contracts for internal-upload response and result components."""

from app.modules.regression.runners.internal_upload.response_collector import (
    extract_init_context_from_messages,
    resolve_upload_answer_source,
    validate_upload_pass_response,
)
from app.modules.regression.runners.internal_upload.result_builder import (
    build_failure_result,
    build_success_result,
)


def test_response_collector_builds_init_context_from_success_frames():
    messages = [
        {
            "code": "000000",
            "data": {"dialog_id": "d-1", "session_id": "s-1"},
        },
        {
            "code": "000000",
            "data": {
                "cur_node_id": "node-1",
                "file_upload": {"flow_uuid": "flow-1"},
            },
        },
    ]

    assert extract_init_context_from_messages(messages) == {
        "dialog_id": "d-1",
        "session_id": "s-1",
        "node_id": "node-1",
    }


def test_response_collector_uses_previous_answer_when_final_is_flow_exit():
    previous = {"code": "000000", "data": {"code": "000000", "answer": "报告完成"}}
    final = {
        "code": "000000",
        "data": {"code": "000000", "node_answer_finish": "y", "answer": "flow_exit"},
    }

    selected, source = resolve_upload_answer_source(final, [previous, final])

    assert selected is previous
    assert source == "previous_on_flow_exit"
    assert validate_upload_pass_response(final, messages=[previous, final]) == (True, "")


def test_result_builder_preserves_legacy_internal_upload_keys():
    assert build_success_result(
        ws_url="wss://example.test/api/ws/dialog_v1/",
        final_response={"code": "000000"},
        file_info={"file_name": "a.png"},
    ) == {
        "ws_url": "wss://example.test/api/ws/dialog_v1/",
        "final_response": {"code": "000000"},
        "file_info": {"file_name": "a.png"},
        "passed": True,
        "reason": "",
    }

    assert build_failure_result("init", "初始化失败", ws_url="wss://example.test") == {
        "ws_url": "wss://example.test",
        "error_step": "init",
        "passed": False,
        "reason": "初始化失败",
    }
