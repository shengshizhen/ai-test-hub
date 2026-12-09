from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class StepRecord:
    index: int
    action: str
    description: str
    status: str
    message: str = ""
    screenshot: Optional[str] = None
    duration_ms: int = 0
    diagnostics: Dict[str, Any] = field(default_factory=dict)


def _locator_signature(strategy: str, value: str) -> str:
    return f"{str(strategy or '').strip().lower()}::{str(value or '').strip()}"


def _update_locator_bucket(bucket: Dict[str, Any], status: str) -> None:
    bucket["attempts"] = int(bucket.get("attempts") or 0) + 1
    if status == "passed":
        bucket["passed"] = int(bucket.get("passed") or 0) + 1
    elif status == "failed":
        bucket["failed"] = int(bucket.get("failed") or 0) + 1
    attempts = int(bucket.get("attempts") or 0)
    passed = int(bucket.get("passed") or 0)
    bucket["success_rate"] = round((passed / attempts) * 100, 1) if attempts else 0.0


def build_locator_statistics(steps: List[StepRecord]) -> Dict[str, Any]:
    strategies: Dict[str, Dict[str, Any]] = {}
    locators: Dict[str, Dict[str, Any]] = {}
    element_changes: List[Dict[str, Any]] = []
    total_attempts = 0
    passed_attempts = 0
    failed_attempts = 0

    for step in steps:
        diagnostics = step.diagnostics or {}
        attempts = diagnostics.get("attempts") if isinstance(diagnostics.get("attempts"), list) else []
        for attempt in attempts:
            if not isinstance(attempt, dict):
                continue
            strategy = str(attempt.get("strategy") or diagnostics.get("locator_strategy") or "").strip().lower()
            value = str(attempt.get("value") or diagnostics.get("locator_value") or "").strip()
            if not strategy or not value:
                continue
            status = str(attempt.get("status") or "").lower()
            if status not in {"passed", "failed"}:
                continue
            total_attempts += 1
            if status == "passed":
                passed_attempts += 1
            else:
                failed_attempts += 1
            strategy_bucket = strategies.setdefault(
                strategy,
                {"attempts": 0, "passed": 0, "failed": 0, "success_rate": 0.0},
            )
            locator_bucket = locators.setdefault(
                _locator_signature(strategy, value),
                {
                    "strategy": strategy,
                    "value": value,
                    "attempts": 0,
                    "passed": 0,
                    "failed": 0,
                    "success_rate": 0.0,
                },
            )
            _update_locator_bucket(strategy_bucket, status)
            _update_locator_bucket(locator_bucket, status)

        change = diagnostics.get("element_change")
        if isinstance(change, dict) and change:
            element_changes.append(
                {
                    "step_index": step.index,
                    "action": step.action,
                    "description": step.description,
                    **change,
                }
            )

    success_rate = round((passed_attempts / total_attempts) * 100, 1) if total_attempts else 0.0
    ranked_locators = sorted(
        locators.values(),
        key=lambda item: (item.get("success_rate", 0.0), item.get("passed", 0), -item.get("failed", 0), item.get("attempts", 0)),
        reverse=True,
    )
    ranked_strategies = sorted(
        (
            {"strategy": strategy, **bucket}
            for strategy, bucket in strategies.items()
        ),
        key=lambda item: (item.get("success_rate", 0.0), item.get("passed", 0), -item.get("failed", 0), item.get("attempts", 0)),
        reverse=True,
    )
    return {
        "total_attempts": total_attempts,
        "passed_attempts": passed_attempts,
        "failed_attempts": failed_attempts,
        "success_rate": success_rate,
        "strategies": {item["strategy"]: {k: v for k, v in item.items() if k != "strategy"} for item in ranked_strategies},
        "locators": ranked_locators,
        "element_changes": element_changes,
    }


@dataclass
class ArtifactManager:
    """Stores screenshots, videos, traces, and JSON reports for one test run."""

    root: Path
    report_root: Path
    case_name: str
    run_id: str = field(default_factory=lambda: time.strftime("%Y%m%d_%H%M%S"))

    def __post_init__(self) -> None:
        safe_case_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in self.case_name)
        self.case_dir = Path(self.root) / safe_case_name / self.run_id
        self.screenshot_dir = self.case_dir / "screenshots"
        self.video_dir = self.case_dir / "videos"
        self.trace_dir = self.case_dir / "traces"
        self.report_dir = Path(self.report_root)
        for path in (self.screenshot_dir, self.video_dir, self.trace_dir, self.report_dir):
            path.mkdir(parents=True, exist_ok=True)
        self.steps: List[StepRecord] = []

    def screenshot_path(self, step_index: int, label: str = "step") -> Path:
        safe_label = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in label)[:40]
        return self.screenshot_dir / f"{step_index:03d}_{safe_label}.png"

    def add_step(self, record: StepRecord) -> None:
        self.steps.append(record)

    def build_report(self, status: str, started_at: float, finished_at: float, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        passed = sum(1 for step in self.steps if step.status == "passed")
        failed = sum(1 for step in self.steps if step.status == "failed")
        locator_statistics = build_locator_statistics(self.steps)
        report = {
            "case_name": self.case_name,
            "run_id": self.run_id,
            "status": status,
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_ms": int((finished_at - started_at) * 1000),
            "summary": {
                "total_steps": len(self.steps),
                "passed_steps": passed,
                "failed_steps": failed,
            },
            "artifacts": {
                "root": str(self.case_dir),
                "screenshots": str(self.screenshot_dir),
                "videos": str(self.video_dir),
                "traces": str(self.trace_dir),
            },
            "steps": [step.__dict__ for step in self.steps],
            "locator_statistics": locator_statistics,
            "element_changes": locator_statistics["element_changes"],
        }
        if extra:
            report.update(extra)
        return report

    def write_report(self, report: Dict[str, Any]) -> Path:
        report_path = self.report_dir / f"{self.case_name}_{self.run_id}.json"
        with open(report_path, "w", encoding="utf-8") as file_obj:
            json.dump(report, file_obj, ensure_ascii=False, indent=2)
        return report_path
