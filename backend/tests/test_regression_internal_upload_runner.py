"""Public orchestration contracts for the internal upload runner."""

import pytest

from app.modules.regression.context import RegressionDataContext
from app.modules.regression.runners.internal_upload import runner


def _context(**overrides):
    values = {
        "id": 1,
        "environment_id": 2,
        "environment_name": "内网环境",
        "data_type": "workflow",
        "verification_method": "upload_image",
        "file_format": "image",
        "agent": "测试智能体",
        "robot_id": "robot-1",
        "flow_uuid": "flow-1",
    }
    values.update(overrides)
    return RegressionDataContext(**values)


def test_public_runner_builds_internal_dialog_url_and_payloads():
    context = _context()

    assert runner.build_internal_dialog_ws_url("https://example.test/custom") == (
        "wss://example.test/api/ws/dialog_v1/"
    )
    assert runner.build_init_payload(context, "Bearer token")["robot_id"] == "robot-1"
    assert runner.build_upload_payload(
        context,
        "Bearer token",
        dialog_id="dialog-1",
        session_id="session-1",
        flow_uuid="runtime-flow",
    )["flow_uuid"] == "runtime-flow"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("ws_url", "http_url", "context", "auth_token", "reason"),
    [
        ("", "https://example.test", _context(), "token", "环境未配置 WS 地址"),
        ("wss://example.test", "", _context(), "token", "环境未配置 HTTP 地址"),
        ("wss://example.test", "https://example.test", _context(robot_id=""), "token", "回归数据缺少 robot_id"),
        ("wss://example.test", "https://example.test", _context(flow_uuid=""), "token", "回归数据缺少 flow_uuid"),
        ("wss://example.test", "https://example.test", _context(), "", "环境未配置鉴权 Token"),
    ],
)
async def test_public_runner_preserves_validation_failures(
    ws_url, http_url, context, auth_token, reason
):
    assert await runner.execute_internal_api_upload_verification(
        ws_url,
        http_url,
        context,
        auth_token=auth_token,
    ) == (False, reason, {})


@pytest.mark.asyncio
async def test_public_runner_allows_missing_file_format_for_query_only_mode(
    monkeypatch,
):
    """内网对话流 query-only 模式不要求 file_format（只有上传文件才需要）。

    旧契约把 file_format 当必填，重构放宽后老断言失效：这里锁住新行为，
    同时确认确实走了不带上传的 query 流程。
    """
    calls = {}

    async def _query_flow(ws_url, data_row, token):
        calls["query_flow"] = ws_url
        return {"passed": True, "reason": ""}

    from app.modules.regression.runners import internal_upload_runner as legacy

    monkeypatch.setattr(legacy, "_run_internal_query_flow", _query_flow)

    passed, reason, result = await runner.execute_internal_api_upload_verification(
        "wss://example.test",
        "https://example.test",
        _context(file_format=""),
        auth_token="token",
    )

    assert passed is True
    assert reason == ""
    assert calls["query_flow"] == "wss://example.test/api/ws/dialog_v1/"
    assert result["file_format"] == ""
    assert result["file_info"] == {}
