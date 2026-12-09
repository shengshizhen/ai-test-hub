"""回归测试专用脱敏：递归掩码敏感键值。

相比 automation/api_execution.redact_sensitive，这里额外覆盖
robot_key / robot_token / cybertron_robot_* / segment_code 等回归凭据键。
"""
from __future__ import annotations

import re
from typing import Any

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(token|authorization|robot_key|robot_token|cybertron_robot_key|"
    r"cybertron_robot_token|segment_code|secret_key|cookie|set-cookie|access_token|refresh_token)",
    re.IGNORECASE,
)


def _is_sensitive_key(key: Any) -> bool:
    return bool(_SENSITIVE_KEY_PATTERN.search(str(key)))


def redact_sensitive(value: Any, redacted: str = "******") -> Any:
    """递归脱敏 dict/list；敏感键的值统一替换为占位符。"""
    if isinstance(value, dict):
        return {
            key: redacted if _is_sensitive_key(key) else redact_sensitive(item, redacted=redacted)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive(item, redacted=redacted) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive(item, redacted=redacted) for item in value)
    return value
