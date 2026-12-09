from __future__ import annotations

from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")


def to_beijing_naive(value: datetime) -> datetime:
    """Return a naive datetime whose wall-clock value is Beijing time."""
    if value.tzinfo is None:
        return value
    return value.astimezone(BEIJING_TZ).replace(tzinfo=None)


def beijing_now_naive(value: datetime | None = None) -> datetime:
    """Return current time, or the supplied instant, as naive Beijing time."""
    source = value or datetime.now(BEIJING_TZ)
    return to_beijing_naive(source)
