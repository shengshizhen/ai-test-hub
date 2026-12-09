"""Shared WebSocket connection options for regression runners."""

from __future__ import annotations

from typing import Any

from app.modules.regression.runners.constants import WS_CONNECT_TIMEOUT


def build_websocket_kwargs(
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    options: dict[str, Any] = {
        "open_timeout": WS_CONNECT_TIMEOUT,
        "close_timeout": 5,
        "max_size": 10 * 1024 * 1024,
    }
    if headers:
        options["additional_headers"] = headers
    return options
