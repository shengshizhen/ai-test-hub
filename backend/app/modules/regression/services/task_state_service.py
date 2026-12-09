"""Regression task status transitions and aggregate counter rules."""

from __future__ import annotations

from collections.abc import Iterable


class TaskStateTransitionError(ValueError):
    """Raised when an existing task cannot move to the requested state."""


_ALLOWED_TRANSITIONS = {
    "pending": {"running", "cancelled"},
    "running": {"passed", "failed", "cancelling", "interrupted"},
    "cancelling": {"cancelled"},
    "interrupted": {"pending"},
    "passed": set(),
    "failed": set(),
    "cancelled": set(),
}


def transition_task_status(current: str, target: str) -> str:
    """Validate a status transition while preserving existing status strings."""
    current_status = (current or "").strip()
    target_status = (target or "").strip()
    if current_status == target_status and current_status in _ALLOWED_TRANSITIONS:
        return target_status
    if target_status in _ALLOWED_TRANSITIONS.get(current_status, set()):
        return target_status
    raise TaskStateTransitionError(
        f"unsupported regression task transition: {current_status!r} -> {target_status!r}"
    )


def aggregate_task_counts(statuses: Iterable[str]) -> dict[str, int]:
    """Return counters using the regression task's existing persisted contract."""
    normalized = [(status or "").strip() for status in statuses]
    total = len(normalized)
    pending = normalized.count("pending")
    running = normalized.count("running")
    passed = normalized.count("passed")
    failed = normalized.count("failed")
    skipped = normalized.count("skipped") + normalized.count("cancelled")
    completed = passed + failed + skipped
    progress = round(completed / total * 100) if total else 100
    return {
        "total_count": total,
        "pending_count": pending,
        "running_count": running,
        "passed_count": passed,
        "failed_count": failed,
        "skipped_count": skipped,
        "progress": progress,
    }
