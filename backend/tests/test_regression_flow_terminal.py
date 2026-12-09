"""回归：对话流终态判定与空执行计划的假通过修复。

覆盖三处曾产出「看似成功、实则无业务结果」的缺陷：
1. 空执行计划落库成 passed + items=[]；
2. flow_enter 带 node_answer_finish=y 被误判为整轮终态，只收到开头 3 帧；
3. 走到终态但无业务答案（流程等用户输入）被算作通过。
"""

from types import SimpleNamespace

import pytest

from app.modules.regression.runners.internal_upload_runner import (
    _resolve_ws_stream_result,
)
from app.modules.regression.services import debug_service


def _ctx(**overrides):
    values = {
        "id": 3,
        "project_id": 18,
        "data_type": "workflow",
        "verification_method": "query_input",
        "agent": "智能运营项目助手",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


@pytest.mark.asyncio
async def test_debug_falls_back_to_init_only_when_workflow_has_no_questions():
    """对话流 + query输入 不配 Question 是合法配置：走初始化验证，不报错。"""
    # 关键：不能因为没 Question 就判失败，必须选中 query-only 链路
    from app.modules.regression.runners.questions import get_effective_questions

    ctx = SimpleNamespace(
        data_type="workflow", verification_method="query_input",
        questions=[],
    )
    assert get_effective_questions(ctx) == []
    handler = debug_service.get_execution_handler(ctx, "openapi")
    assert handler is debug_service._run_workflow_internal_api_query


@pytest.mark.asyncio
async def test_debug_reports_failure_instead_of_empty_pass_when_no_api_type(monkeypatch):
    """无法解析出执行项时必须 failed，而不是空跑成 passed + items=[]。

    当前 resolve_api_types 对所有合法组合都会返回执行项，这里直接把它打桩成空
    来锁住兜底行为——循环空转会把 overall_passed 停在初始 True，产出
    status=passed + items=[] 的假成功（前端只显示「步骤 0」的空白结果）。
    """
    monkeypatch.setattr(debug_service, "resolve_api_types", lambda **_kwargs: [])
    data_row = SimpleNamespace(
        id=99, project_id=18, data_type="agent",
        verification_method="query_input",
        agent="无执行项", workflow_name="", username="", robot_id="",
        flow_uuid="", tenant_name="", file_format="",
        questions=[], expected_answers=[],
        robot_key_secret_id=None, robot_token_secret_id=None,
    )
    environment = SimpleNamespace(
        id=1, name="兆维", ws_address="", http_address="", secret_id=None
    )

    result = await debug_service.execute_regression_data_debug(
        None, data_row, environment
    )

    assert result["status"] == "failed"
    assert len(result["items"]) == 1
    assert result["items"][0]["status"] == "failed"
    assert result["items"][0]["result_data"]["execution_handler"] == "unsupported"


def test_resolve_api_types_no_longer_takes_business_type():
    """business_type 已整体移除，路由只看 data_type + verification_method。"""
    import inspect

    from app.modules.regression.enums import resolve_api_types

    assert "business_type" not in inspect.signature(resolve_api_types).parameters
    assert resolve_api_types(
        data_type="workflow", verification_method="query_input"
    ) == ["openapi"]


def test_unsupported_reason_mentions_question_is_optional():
    reason = debug_service.unsupported_execution_reason(_ctx())

    assert "不配 Question" in reason


def test_extract_answer_text_reads_nested_last_response():
    """对话流真实答案在 data.data.output.variables.last_response。"""
    result_data = {
        "final_response": {
            "code": "000000",
            "data": {
                "code": "002001",
                "flow_stage": "flow_exit",
                "answer": "flow_exit",
                "data": {
                    "output": {
                        "variables": {"last_response": "APICODE: 3710099, 客户名称: 众邦银行"}
                    }
                },
            },
        }
    }

    assert debug_service._extract_answer_text(result_data) == (
        "APICODE: 3710099, 客户名称: 众邦银行"
    )


def test_extract_answer_text_still_reads_agent_answer():
    result_data = {"final_response": {"code": "000000", "data": {"answer": "今天天气不错"}}}

    assert debug_service._extract_answer_text(result_data) == "今天天气不错"


def test_resolve_stream_result_rejects_flow_that_never_reaches_terminal():
    """只收到 flow_enter / flow_running 就结束 = 未跑完，不能算通过。"""
    messages = [
        {"code": "400000", "data": {"task_id": "t1"}},
        {"code": "000000", "data": {"code": "002000", "flow_stage": "flow_enter", "answer": "flow_enter"}},
        {"code": "000000", "data": {"code": "002002", "flow_stage": "flow_running", "answer": "node_id: n1 enter"}},
    ]

    error_message, final, reason = _resolve_ws_stream_result(messages, "初始化")

    assert final is None
    assert "未走到终态" in reason
    assert "flow_running" in reason


def test_resolve_stream_result_rejects_terminal_without_business_answer():
    """走到终态但没有任何业务答案（流程在等用户输入）= 未完成。"""
    messages = [
        {"code": "400000", "data": {"task_id": "t1"}},
        {"code": "000000", "data": {"code": "002000", "flow_stage": "flow_enter", "answer": "flow_enter"}},
        {"code": "000000", "data": {"code": "002002", "flow_stage": "flow_running", "answer": "node_id: n1 enter"}},
        {"code": "400000", "data": {"code": "002005", "answer": "current_communication_complete"}},
    ]

    error_message, final, reason = _resolve_ws_stream_result(messages, "初始化")

    assert final is None
    assert "未产出业务答案" in reason


def test_resolve_stream_result_accepts_flow_with_business_answer():
    messages = [
        {"code": "400000", "data": {"task_id": "t1"}},
        {"code": "000000", "data": {"code": "002000", "flow_stage": "flow_enter", "answer": "flow_enter"}},
        {"code": "000000", "data": {"code": "000000", "flow_stage": "flow_running", "answer": "### 租房法律条款速查"}},
        {"code": "000000", "data": {"code": "002001", "flow_stage": "flow_exit", "answer": "flow_exit"}},
    ]

    error_message, final, reason = _resolve_ws_stream_result(messages, "初始化")

    assert error_message is None
    assert reason == ""
    assert final is messages[-1]
