from datetime import datetime, timezone

from app.services.time_utils import beijing_now_naive, to_beijing_naive


def test_to_beijing_naive_converts_utc_aware_datetime():
    value = datetime(2026, 8, 8, 9, 20, 21, tzinfo=timezone.utc)

    assert to_beijing_naive(value) == datetime(2026, 8, 8, 17, 20, 21)


def test_to_beijing_naive_keeps_existing_naive_database_value():
    value = datetime(2026, 8, 8, 17, 20, 21)

    assert to_beijing_naive(value) == value


def test_beijing_now_naive_returns_naive_beijing_time():
    value = beijing_now_naive(datetime(2026, 8, 8, 9, 20, 21, tzinfo=timezone.utc))

    assert value == datetime(2026, 8, 8, 17, 20, 21)
    assert value.tzinfo is None
