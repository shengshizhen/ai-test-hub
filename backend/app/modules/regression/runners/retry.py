"""Retry and error classification policy for regression execution."""

from __future__ import annotations


_RETRYABLE_NETWORK_MARKERS = (
    "502",
    "503",
    "504",
    "connection reset",
    "connection refused",
    "connection closed",
    "connection aborted",
    "connect call failed",
    "econnrefused",
    "econnreset",
    "ws 握手失败",
    "ws 连接或请求失败",
    "ws 流式响应空闲超时",
    "连接重置",
    "连接失败",
    "连接被关闭",
    "连接异常",
    "网络异常",
    "网络错误",
    "暂时不可用",
    "服务不可用",
    "无法连接",
    "远程主机",
)

_CONFIG_MARKERS = (
    "缺少",
    "未配置",
    "不支持",
    "无效",
    "为空",
    "不存在",
)


def is_retryable_error(reason: str) -> bool:
    text = (reason or "").lower()
    return any(marker in text for marker in _RETRYABLE_NETWORK_MARKERS)


def classify_error(reason: str) -> str:
    text = (reason or "").lower()
    if any(marker in text for marker in _RETRYABLE_NETWORK_MARKERS):
        return "network"
    if "超时" in text or "timeout" in text:
        return "timeout"
    if any(marker in text for marker in _CONFIG_MARKERS):
        return "config"
    return "business"
