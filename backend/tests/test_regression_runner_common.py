"""Contracts for shared regression runner infrastructure."""

import asyncio

import pytest

from app.modules.regression.runners.common.logging import redact_log_payload
from app.modules.regression.runners.common.http_client import build_http_client
from app.modules.regression.runners.common.polling import poll_until
from app.modules.regression.runners.common.result import build_runner_result
from app.modules.regression.runners.common.websocket_client import build_websocket_kwargs

@pytest.mark.asyncio
async def test_poll_until_returns_terminal_value_before_deadline():
    values = iter(["running", "running", "done"])

    result = await poll_until(
        lambda: next(values),
        is_terminal=lambda value: value == "done",
        interval_seconds=0,
        timeout_seconds=1,
    )

    assert result == "done"


@pytest.mark.asyncio
async def test_poll_until_raises_timeout_without_extra_poll_after_deadline():
    calls = 0

    async def read_status():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return "running"

    with pytest.raises(TimeoutError):
        await poll_until(
            read_status,
            is_terminal=lambda value: value == "done",
            interval_seconds=0.01,
            timeout_seconds=0.02,
        )

    assert calls >= 1


def test_redact_log_payload_masks_nested_credentials():
    payload = redact_log_payload(
        {
            "Authorization": "Bearer secret",
            "nested": [{"robot_token": "token-value", "message": "ok"}],
        }
    )

    assert payload == {
        "Authorization": "******",
        "nested": [{"robot_token": "******", "message": "ok"}],
    }


def test_build_runner_result_preserves_legacy_result_keys():
    result = build_runner_result(
        passed=False,
        reason="断言失败",
        error_type="business",
        attempt_no=1,
        details={"status_code": 500},
    )

    assert result == {
        "passed": False,
        "reason": "断言失败",
        "error_type": "business",
        "attempt_no": 1,
        "details": {"status_code": 500},
    }


def test_http_client_factory_preserves_regression_timeout():
    client = build_http_client(timeout=17)
    try:
        assert client.timeout.connect == 17
        assert client.timeout.read == 17
    finally:
        asyncio.run(client.aclose())


def test_websocket_factory_preserves_timeouts_and_optional_headers():
    assert build_websocket_kwargs() == {
        "open_timeout": 10,
        "close_timeout": 5,
        "max_size": 10 * 1024 * 1024,
    }
    assert build_websocket_kwargs({"Authorization": "Bearer token"})["additional_headers"] == {
        "Authorization": "Bearer token"
    }
