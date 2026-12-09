"""Stable result builders for the internal upload flow."""

from __future__ import annotations

from typing import Any


def build_failure_result(error_step: str, reason: str, *, ws_url: str = "", **details: Any) -> dict[str, Any]:
    result = {"ws_url": ws_url, **details, "error_step": error_step, "passed": False, "reason": reason}
    return result


def build_success_result(
    *, ws_url: str, final_response: dict[str, Any], file_info: dict[str, Any], **details: Any
) -> dict[str, Any]:
    return {
        "ws_url": ws_url,
        **details,
        "final_response": final_response,
        "file_info": file_info,
        "passed": True,
        "reason": "",
    }
