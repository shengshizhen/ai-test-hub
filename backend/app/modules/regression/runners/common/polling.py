"""Deadline-aware asynchronous polling helpers."""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def poll_until(
    read: Callable[[], T | Awaitable[T]],
    *,
    is_terminal: Callable[[T], bool],
    interval_seconds: float,
    timeout_seconds: float,
) -> T:
    """Read until ``is_terminal`` or raise ``TimeoutError``.

    The deadline is checked before each new read, preventing an extra request
    after the configured timeout.
    """
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError("轮询超时")
        value = read()
        if inspect.isawaitable(value):
            value = await value
        if is_terminal(value):
            return value
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("轮询超时")
        await asyncio.sleep(min(max(0.0, interval_seconds), remaining))
