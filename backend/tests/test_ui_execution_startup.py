from __future__ import annotations

import json

import pytest


def test_compile_case_plan_reports_invalid_json_as_ui_skill_error(tmp_path):
    from app.modules.automation.services import ui_execution
    from app.modules.automation.services.ui_skills import UiSkillError

    plan_path = tmp_path / "broken_plan.json"
    plan_path.write_text('{"engine": "playwright", "framework": "pytest"', encoding="utf-8")

    with pytest.raises(UiSkillError, match="invalid JSON"):
        ui_execution.compile_case_plan(plan_path, output_dir=tmp_path / "scripts")


def test_classify_startup_failure_distinguishes_script_and_browser_errors():
    import importlib.util
    import sys
    from pathlib import Path

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-script-runner/scripts/run_ui_script.py"
    )
    spec = importlib.util.spec_from_file_location("run_ui_script_startup", script_path)
    runner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = runner
    spec.loader.exec_module(runner)

    script_result = runner.classify_startup_failure(
        {"returncode": 1, "stdout_tail": "", "stderr_tail": "SyntaxError: invalid syntax"},
        [],
    )
    browser_result = runner.classify_startup_failure(
        {"returncode": 1, "stdout_tail": "", "stderr_tail": "BrowserType.launch: Executable doesn't exist"},
        [],
    )

    assert script_result["phase"] == "startup"
    assert script_result["error_type"] == "script_import_error"
    assert browser_result["phase"] == "startup"
    assert browser_result["error_type"] == "browser_startup_error"


def test_ui_report_generator_preserves_startup_diagnostics_in_failure_analysis():
    import importlib.util
    import sys
    from pathlib import Path

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-report-generator/scripts/generate_ui_test_report.py"
    )
    spec = importlib.util.spec_from_file_location("generate_ui_report_startup", script_path)
    generator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = generator
    spec.loader.exec_module(generator)

    startup_diagnostics = {
        "phase": "startup",
        "error_type": "browser_startup_error",
        "message": "BrowserType.launch: Executable doesn't exist",
    }
    analysis = generator.collect_ai_analysis(
        "",
        [],
        {
            "status": "failed",
            "startup_diagnostics": startup_diagnostics,
            "failure_analysis": {
                "phase": "startup",
                "error_type": "browser_startup_error",
                "root_cause": startup_diagnostics["message"],
            },
        },
    )

    assert analysis["failure_analysis"]["phase"] == "startup"
    assert analysis["failure_analysis"]["error_type"] == "browser_startup_error"


def test_ui_report_generator_preserves_locator_statistics_and_element_changes():
    import importlib.util
    import sys
    from pathlib import Path

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-report-generator/scripts/generate_ui_test_report.py"
    )
    spec = importlib.util.spec_from_file_location("generate_ui_report_locator_stats", script_path)
    generator = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = generator
    spec.loader.exec_module(generator)

    case = generator.normalize_case(
        {
            "case_id": 1,
            "case_name": "定位统计",
            "execution": {"id": 1, "status": "passed", "logs": ""},
            "runner_result": {
                "status": "passed",
                "artifacts": {"screenshots": [], "videos": [], "traces": []},
                "reports": [
                    {
                        "steps": [],
                        "locator_statistics": {"total_attempts": 2, "passed_attempts": 1, "failed_attempts": 1, "success_rate": 50.0},
                        "element_changes": [{"change_type": "locator_fallback"}],
                    }
                ],
            },
            "screenshots": [],
            "videos": [],
            "traces": [],
        }
    )

    assert case["locator_statistics"]["success_rate"] == 50.0
    assert case["element_changes"][0]["change_type"] == "locator_fallback"
