from types import SimpleNamespace

import pytest

from app.modules.regression.runners.cancellation import RegressionCancelledError
from app.modules.regression.services import execution


async def _context(*args, **kwargs):
    return SimpleNamespace()


async def _decrypt(*args, **kwargs):
    return ""


@pytest.mark.asyncio
async def test_execute_task_item_records_the_successful_attempt(monkeypatch):
    responses = iter(
        [
            (False, "503 service unavailable", {}),
            (True, "", {"answer": "ok"}),
        ]
    )

    async def _run(*args, **kwargs):
        return next(responses)

    monkeypatch.setattr(execution, "build_context_from_snapshot", _context)
    monkeypatch.setattr(execution.credential_service, "decrypt", _decrypt)
    monkeypatch.setattr(execution.debug_service, "get_execution_handler", lambda *args: _run)
    monkeypatch.setattr(execution.debug_service, "run_handler_with_timeout", _run)
    item = SimpleNamespace(
        id=1,
        data_snapshot={},
        api_type="openapi",
        max_attempts=3,
    )

    passed, reason, _, result = await execution.execute_task_item(None, item, [])

    assert passed is True
    assert reason == ""
    assert result["attempt_no"] == 2


@pytest.mark.asyncio
async def test_execute_task_item_records_the_final_failed_attempt(monkeypatch):
    async def _run(*args, **kwargs):
        return False, "503 service unavailable", {}

    monkeypatch.setattr(execution, "build_context_from_snapshot", _context)
    monkeypatch.setattr(execution.credential_service, "decrypt", _decrypt)
    monkeypatch.setattr(execution.debug_service, "get_execution_handler", lambda *args: _run)
    monkeypatch.setattr(execution.debug_service, "run_handler_with_timeout", _run)
    item = SimpleNamespace(
        id=2,
        data_snapshot={},
        api_type="openapi",
        max_attempts=3,
    )

    passed, _, _, result = await execution.execute_task_item(None, item, [])

    assert passed is False
    assert result["attempt_no"] == 3


@pytest.mark.asyncio
async def test_execute_task_item_stops_before_retry_when_task_is_cancelled(monkeypatch):
    handler_calls = 0
    cancellation_checks = 0

    async def _run(*args, **kwargs):
        nonlocal handler_calls
        handler_calls += 1
        return False, "503 service unavailable", {}

    async def _cancel_check():
        nonlocal cancellation_checks
        cancellation_checks += 1
        if cancellation_checks >= 2:
            raise RegressionCancelledError("task cancelled")

    monkeypatch.setattr(execution, "build_context_from_snapshot", _context)
    monkeypatch.setattr(execution.credential_service, "decrypt", _decrypt)
    monkeypatch.setattr(execution.debug_service, "get_execution_handler", lambda *args: _run)
    monkeypatch.setattr(execution.debug_service, "run_handler_with_timeout", _run)
    item = SimpleNamespace(
        id=3,
        data_snapshot={},
        api_type="openapi",
        max_attempts=3,
    )

    with pytest.raises(RegressionCancelledError) as error:
        await execution.execute_task_item(None, item, [], cancel_check=_cancel_check)

    assert handler_calls == 1
    assert error.value.attempt_no == 1
