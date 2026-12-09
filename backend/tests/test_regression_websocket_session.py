"""Contracts for the internal upload WebSocket session component."""

import asyncio

import pytest

from app.modules.regression.runners.internal_upload.websocket_session import (
    collect_stream_messages,
    find_first_error_message,
)


class _FakeSocket:
    def __init__(self, messages):
        self._messages = iter(messages)

    async def recv(self):
        try:
            return next(self._messages)
        except StopIteration:
            await asyncio.sleep(0.01)
            raise asyncio.TimeoutError


@pytest.mark.asyncio
async def test_collect_stream_messages_parses_valid_frames_and_skips_invalid_frames():
    socket = _FakeSocket([
        "not-json",
        '{"code":"400000","data":{"answer":"working"}}',
        '{"code":"000000","data":{"answer":"done"}}',
    ])

    messages = await collect_stream_messages(
        socket,
        asyncio.get_running_loop().time() + 0.1,
        stream_idle_timeout=0.05,
    )

    assert [message["code"] for message in messages] == ["400000", "000000"]


def test_find_first_error_message_returns_first_invalid_frame():
    messages = [
        {"code": "400000", "data": {}},
        {"code": "500000", "message": "服务错误"},
        {"code": "000000", "data": {}},
    ]

    message, reason = find_first_error_message(messages, "上传")

    assert message == messages[1]
    assert "500000" in reason
