"""Safe logging payload helpers."""

from __future__ import annotations

import logging
from typing import Any

from app.modules.regression.services.redaction import redact_sensitive

logger = logging.getLogger(__name__)


def truncate_log_payload(payload: Any, *, max_chars: int = 3000) -> Any:
    if isinstance(payload, str):
        return payload if len(payload) <= max_chars else f"{payload[:max_chars]}...<truncated>"
    if isinstance(payload, list):
        return [truncate_log_payload(item, max_chars=max_chars) for item in payload]
    if isinstance(payload, tuple):
        return tuple(truncate_log_payload(item, max_chars=max_chars) for item in payload)
    if isinstance(payload, dict):
        return {
            key: truncate_log_payload(value, max_chars=max_chars)
            for key, value in payload.items()
        }
    return payload


def redact_log_payload(payload: Any) -> Any:
    """Return a recursively redacted value suitable for structured logs."""
    return truncate_log_payload(redact_sensitive(payload))


def log_request_response(
    *,
    stage: str,
    request: Any | None = None,
    response: Any | None = None,
    extra: dict[str, Any] | None = None,
    level: int = logging.INFO,
) -> None:
    payload: dict[str, Any] = {"stage": stage}
    if request is not None:
        payload["request"] = redact_log_payload(request)
    if response is not None:
        payload["response"] = redact_log_payload(response)
    if extra:
        payload["extra"] = redact_log_payload(extra)
    logger.log(level, "regression transport payload: %s", payload)
