"""Task state and aggregate rules that protect existing regression behavior."""

import pytest

from app.modules.regression.services.task_state_service import (
    TaskStateTransitionError,
    aggregate_task_counts,
    transition_task_status,
)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("pending", "running"),
        ("pending", "cancelled"),
        ("running", "passed"),
        ("running", "failed"),
        ("running", "cancelling"),
        ("running", "interrupted"),
        ("cancelling", "cancelled"),
        ("interrupted", "pending"),
        ("passed", "passed"),
    ],
)
def test_transition_task_status_allows_supported_transitions(current, target):
    assert transition_task_status(current, target) == target


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("pending", "passed"),
        ("passed", "running"),
        ("failed", "pending"),
        ("cancelled", "running"),
        ("cancelling", "passed"),
    ],
)
def test_transition_task_status_rejects_unsupported_transitions(current, target):
    with pytest.raises(TaskStateTransitionError):
        transition_task_status(current, target)


def test_aggregate_task_counts_preserves_existing_counter_contract():
    aggregate = aggregate_task_counts(
        ["pending", "running", "passed", "failed", "skipped", "cancelled"]
    )

    assert aggregate == {
        "total_count": 6,
        "pending_count": 1,
        "running_count": 1,
        "passed_count": 1,
        "failed_count": 1,
        "skipped_count": 2,
        "progress": 67,
    }


def test_aggregate_task_counts_empty_task_is_complete():
    assert aggregate_task_counts([]) == {
        "total_count": 0,
        "pending_count": 0,
        "running_count": 0,
        "passed_count": 0,
        "failed_count": 0,
        "skipped_count": 0,
        "progress": 100,
    }
