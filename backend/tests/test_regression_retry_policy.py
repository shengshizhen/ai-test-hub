import pytest

from app.modules.regression.runners.retry import classify_error, is_retryable_error


@pytest.mark.parametrize(
    "reason",
    [
        "HTTP 503 service unavailable",
        "connection reset by peer",
        "ECONNREFUSED",
        "WS 握手失败",
        "连接被关闭",
    ],
)
def test_transient_network_errors_are_retryable(reason):
    assert is_retryable_error(reason) is True


@pytest.mark.parametrize(
    "reason",
    [
        "invalid token",
        "assertion failed",
        "workflow does not exist",
        "response answer is empty",
    ],
)
def test_business_and_configuration_errors_are_not_retryable(reason):
    assert is_retryable_error(reason) is False


@pytest.mark.parametrize(
    ("reason", "expected"),
    [
        ("执行超时", "timeout"),
        ("connection reset by peer", "network"),
        ("HTTP 504 gateway timeout", "network"),
        ("缺少 flow_uuid", "config"),
        ("assertion failed", "business"),
    ],
)
def test_error_classification_is_consistent_with_retry_policy(reason, expected):
    assert classify_error(reason) == expected
