"""Regression observability contracts."""

import logging

from app.config import settings
from app.modules.regression import observability
from app.modules.regression.runners.constants import (
    ITEM_EXECUTION_TIMEOUT,
    OFFLINE_TASK_ITEM_EXECUTION_TIMEOUT,
)


def test_regression_configuration_defaults_match_existing_runner_constants():
    assert settings.regression_item_timeout == ITEM_EXECUTION_TIMEOUT
    assert settings.regression_offline_item_timeout == OFFLINE_TASK_ITEM_EXECUTION_TIMEOUT
    assert settings.regression_task_concurrency == 3
    assert settings.regression_global_concurrency == 10
    assert settings.regression_max_retries == 2


def test_log_context_exposes_stable_structured_fields(caplog):
    logger = logging.getLogger("regression-observability-test")
    caplog.set_level(logging.INFO, logger=logger.name)

    logger.info(
        "item finished",
        extra=observability.log_context(
            project_id=8,
            task_id=12,
            item_id=34,
            worker_id="worker-a",
            runner="openapi",
            attempt=2,
            duration_ms=150,
            error_code="network",
        ),
    )

    record = caplog.records[-1]
    assert record.project_id == 8
    assert record.task_id == 12
    assert record.item_id == 34
    assert record.worker_id == "worker-a"
    assert record.runner == "openapi"
    assert record.attempt == 2
    assert record.duration_ms == 150
    assert record.error_code == "network"


def test_metrics_snapshot_tracks_counts_and_durations():
    metrics = observability.RegressionMetrics()

    metrics.increment("retries")
    metrics.increment("retries", 2)
    metrics.observe_duration("item_duration_ms", 100)
    metrics.observe_duration("item_duration_ms", 300)

    assert metrics.snapshot() == {
        "counters": {"retries": 3},
        "durations": {
            "item_duration_ms": {
                "count": 2,
                "total": 400,
                "average": 200.0,
                "maximum": 300,
            }
        },
    }
