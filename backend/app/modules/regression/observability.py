"""Lightweight structured logging and in-process metrics for regression jobs."""

from __future__ import annotations

from collections import defaultdict
from threading import Lock
from typing import Any


_LOG_FIELDS = (
    "project_id",
    "task_id",
    "item_id",
    "worker_id",
    "runner",
    "attempt",
    "duration_ms",
    "error_code",
)


def log_context(**values: Any) -> dict[str, Any]:
    """Return stable fields for ``logging``'s ``extra`` argument."""
    return {field: values.get(field) for field in _LOG_FIELDS}


class RegressionMetrics:
    """Thread-safe in-process counters and duration summaries."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._durations: dict[str, list[float]] = defaultdict(list)

    def increment(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += int(value)

    def observe_duration(self, name: str, duration: float) -> None:
        with self._lock:
            self._durations[name].append(duration)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            counters = dict(self._counters)
            durations = {
                name: {
                    "count": len(values),
                    "total": sum(values),
                    "average": sum(values) / len(values),
                    "maximum": max(values),
                }
                for name, values in self._durations.items()
                if values
            }
        return {"counters": counters, "durations": durations}


metrics = RegressionMetrics()

__all__ = ["RegressionMetrics", "log_context", "metrics"]
