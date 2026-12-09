"""Shared runner result construction."""

from __future__ import annotations

from typing import Any


def build_runner_result(
    *,
    passed: bool,
    reason: str = "",
    error_type: str = "",
    attempt_no: int = 0,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the stable subset used by existing regression result payloads."""
    return {
        "passed": bool(passed),
        "reason": reason or "",
        "error_type": error_type or "",
        "attempt_no": int(attempt_no or 0),
        "details": details or {},
    }
