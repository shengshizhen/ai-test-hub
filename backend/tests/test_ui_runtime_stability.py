from __future__ import annotations

import pytest

from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
from app.modules.automation.framework.elements import ElementLocator, UIElement


def _runtime(tmp_path, *, enable_self_healing=False):
    return AutomationRuntime(
        RuntimeEnvironment.from_mapping(
            {
                "artifact_root": str(tmp_path / "artifacts"),
                "report_root": str(tmp_path / "reports"),
                "timeout_ms": 1200,
                "enable_self_healing": enable_self_healing,
                "screenshot_on_failure": False,
            }
        ),
        case_name="runtime stability",
    )


class _Locator:
    def __init__(self, *, error=None):
        self.error = error
        self.wait_calls = []
        self.clicked = False
        self.first = self

    def count(self):
        return 1

    def wait_for(self, state=None, timeout=None):
        self.wait_calls.append((state, timeout))
        if self.error:
            raise self.error

    def click(self, force=False):
        self.clicked = True


class _CandidatePage:
    url = "https://example.test/dashboard"

    def __init__(self):
        self.primary = _Locator(error=RuntimeError("legacy locator disappeared"))
        self.fallback = _Locator()

    def locator(self, value):
        assert value == "#legacy-submit"
        return self.primary

    def get_by_test_id(self, value):
        assert value == "submit-button"
        return self.fallback

    def wait_for_timeout(self, _timeout):
        return None


def test_run_step_uses_visible_wait_and_falls_back_through_candidates_when_healing_disabled(tmp_path):
    runtime = _runtime(tmp_path, enable_self_healing=False)
    runtime.page = _CandidatePage()
    element = UIElement(
        name="submit",
        locators=[
            ElementLocator("css", "#legacy-submit"),
            ElementLocator("testid", "submit-button", is_primary=False),
        ],
        wait_timeout_ms=1200,
    )

    runtime.run_step(1, "click", "submit form", element=element)

    step = runtime.artifacts.steps[-1]
    assert runtime.page.primary.wait_calls == [("visible", 1200)]
    assert runtime.page.fallback.wait_calls == [("visible", 1200)]
    assert runtime.page.fallback.clicked is True
    assert step.diagnostics["locator_strategy"] == "testid"
    assert step.diagnostics["fallback_used"] is True
    assert step.diagnostics["retry_count"] == 1
    assert step.diagnostics["attempts"][0]["error"] == "legacy locator disappeared"


def test_ensure_page_state_waits_for_ready_locator_candidates_and_records_fallback(tmp_path):
    runtime = _runtime(tmp_path)
    runtime.page = _CandidatePage()
    runtime.register_page_state(
        "dashboard",
        page_name="Dashboard",
        url_pattern="/dashboard",
        ready_locators=[
            {"strategy": "css", "value": "#legacy-submit"},
            {"strategy": "testid", "value": "submit-button"},
        ],
        ready_timeout_ms=1200,
    )

    runtime.ensure_page_state("dashboard")

    assert runtime.page.primary.wait_calls == [("visible", 600)]
    assert runtime.page.fallback.wait_calls == [("visible", 600)]
    assert runtime.runtime_diagnostics["page_ready"]["locator_strategy"] == "testid"
    assert runtime.runtime_diagnostics["page_ready"]["fallback_used"] is True
    assert runtime.runtime_diagnostics["page_ready"]["retry_count"] == 1


def test_failed_step_report_keeps_locator_retry_diagnostics(tmp_path):
    runtime = _runtime(tmp_path)
    runtime.page = type(
        "MissingPage",
        (),
        {
            "url": "https://example.test/dashboard",
            "locator": lambda _self, _value: _Locator(error=RuntimeError("missing")),
        },
    )()
    element = UIElement(
        name="submit",
        locators=[
            ElementLocator("css", "#primary"),
            ElementLocator("css", "#backup", is_primary=False),
        ],
    )

    with pytest.raises(AssertionError, match="Element not found: submit"):
        runtime.run_step(1, "click", "submit form", element=element)

    report = runtime.artifacts.build_report("failed", 0, 1)
    diagnostics = report["steps"][0]["diagnostics"]
    assert diagnostics["locator_strategy"] == "css"
    assert diagnostics["fallback_used"] is True
    assert diagnostics["retry_count"] == 1
    assert [item["value"] for item in diagnostics["attempts"]] == ["#primary", "#backup"]


class _AllMissingPage(_CandidatePage):
    def __init__(self):
        self.primary = _Locator(error=RuntimeError("legacy ready locator disappeared"))
        self.fallback = _Locator(error=RuntimeError("backup ready locator disappeared"))


def test_failed_page_ready_report_counts_retries_not_attempts(tmp_path):
    runtime = _runtime(tmp_path)
    runtime.page = _AllMissingPage()
    runtime.register_page_state(
        "dashboard",
        page_name="Dashboard",
        url_pattern="/dashboard",
        ready_locators=[
            {"strategy": "css", "value": "#legacy-submit"},
            {"strategy": "testid", "value": "submit-button"},
        ],
        ready_timeout_ms=1200,
    )

    with pytest.raises(AssertionError, match="is not ready"):
        runtime.ensure_page_state("dashboard")

    diagnostics = runtime.runtime_diagnostics["page_ready"]
    assert diagnostics["fallback_used"] is True
    assert diagnostics["retry_count"] == 1
    assert len(diagnostics["attempts"]) == 2


def test_failed_page_ready_step_records_ready_locator_diagnostics(tmp_path):
    runtime = _runtime(tmp_path)
    runtime.page = _AllMissingPage()
    runtime.register_page_state(
        "dashboard",
        page_name="Dashboard",
        url_pattern="/dashboard",
        ready_locators=[
            {"strategy": "css", "value": "#legacy-submit"},
            {"strategy": "testid", "value": "submit-button"},
        ],
        ready_timeout_ms=1200,
    )
    element = UIElement(
        name="submit",
        page="dashboard",
        locators=[ElementLocator("css", "#legacy-submit")],
    )

    with pytest.raises(AssertionError, match="is not ready"):
        runtime.run_step(1, "click", "submit form", element=element)

    diagnostics = runtime.artifacts.steps[-1].diagnostics
    assert diagnostics["locator_strategy"] == "testid"
    assert diagnostics["fallback_used"] is True
    assert diagnostics["retry_count"] == 1
    assert len(diagnostics["attempts"]) == 2


def test_run_step_clears_previous_runtime_locator_diagnostics(tmp_path):
    runtime = _runtime(tmp_path, enable_self_healing=False)
    runtime.page = _CandidatePage()
    element = UIElement(
        name="submit",
        locators=[
            ElementLocator("css", "#legacy-submit"),
            ElementLocator("testid", "submit-button", is_primary=False),
        ],
    )

    runtime.run_step(1, "click", "submit form", element=element)
    runtime.run_step(2, "wait", "wait for refresh", value=1)

    assert runtime.runtime_diagnostics["locator"] == {}
    assert runtime.artifacts.steps[-1].diagnostics == {}


def test_build_report_includes_locator_success_statistics_and_element_changes(tmp_path):
    runtime = _runtime(tmp_path)
    runtime.page = _CandidatePage()
    element = UIElement(
        name="submit",
        locators=[
            ElementLocator("css", "#legacy-submit"),
            ElementLocator("testid", "submit-button", is_primary=False),
        ],
    )

    runtime.run_step(1, "click", "submit form", element=element)
    report = runtime.artifacts.build_report("passed", 0, 1)

    locator_statistics = report["locator_statistics"]
    assert locator_statistics["total_attempts"] == 2
    assert locator_statistics["passed_attempts"] == 1
    assert locator_statistics["success_rate"] == 50.0
    assert locator_statistics["strategies"]["css"]["attempts"] == 1
    assert locator_statistics["strategies"]["testid"]["passed"] == 1
    assert report["element_changes"][0]["change_type"] == "locator_fallback"
