"""Typed domain values shared by regression runners and reporting.

These objects are intentionally small compatibility wrappers. Database models
and the existing tuple return contract remain unchanged during the migration.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class RegressionExecutionContext:
    project_id: int
    task_id: int
    item_id: int
    data_id: int
    api_type: str
    environment_name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "task_id": self.task_id,
            "item_id": self.item_id,
            "regression_data_id": self.data_id,
            "api_type": self.api_type,
            "environment_name": self.environment_name,
        }


@dataclass(frozen=True)
class RegressionAssertionResult:
    path: str
    operator: str
    expected: Any = None
    actual: Any = None
    passed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RegressionStepResult:
    name: str
    passed: bool
    assertions: list[RegressionAssertionResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "assertions": [assertion.to_dict() for assertion in self.assertions],
        }


@dataclass(frozen=True)
class RegressionExecutionResult:
    passed: bool
    reason: str = ""
    error_type: str = ""
    attempt_no: int = 0
    steps: list[RegressionStepResult] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "reason": self.reason,
            "error_type": self.error_type,
            "attempt_no": self.attempt_no,
            "steps": [step.to_dict() for step in self.steps],
            "details": self.details,
        }


class RegressionDomainError(ValueError):
    """Base error for typed regression domain failures."""


class RegressionConfigurationError(RegressionDomainError):
    """Raised when a regression item has invalid execution configuration."""

    code = "config"


class RegressionBusinessError(RegressionDomainError):
    """Raised when a remote service returns a business-level failure."""

    code = "business"


class RegressionNetworkError(RegressionDomainError):
    """Raised for retryable network failures."""

    code = "network"


class RegressionTimeoutError(RegressionDomainError):
    """Raised when a regression operation exceeds its deadline."""

    code = "timeout"


__all__ = [
    "RegressionAssertionResult",
    "RegressionBusinessError",
    "RegressionConfigurationError",
    "RegressionDomainError",
    "RegressionExecutionContext",
    "RegressionExecutionResult",
    "RegressionNetworkError",
    "RegressionStepResult",
    "RegressionTimeoutError",
]
