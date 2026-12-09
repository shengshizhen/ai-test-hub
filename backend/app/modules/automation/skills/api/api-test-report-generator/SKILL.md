---
name: api-test-report-generator
description: Generate standardized API automation test reports from ai-test-platform test plan execution JSON. Use when Codex or the backend needs to summarize test plan runs, calculate scenario/interface pass metrics, group request/response/assertion logs, create Markdown and JSON report artifacts, or prepare report data for database persistence and frontend display.
---

# API Test Report Generator

## Purpose

Use this skill to turn an interface automation test plan execution payload into stable report artifacts.

The backend should still own authentication, database writes, test execution, and permission checks. This skill owns report shaping:

- Calculate scenario and interface totals.
- Normalize scenario/interface result data.
- Group execution logs by scenario.
- Render a readable Markdown report.
- Write a structured JSON report for storage or later export.

## Runtime Script

Run `scripts/generate_api_test_report.py`.

```bash
python scripts/generate_api_test_report.py input.json --out-dir output --prefix report_1
```

The script prints one JSON object to stdout:

```json
{
  "summary": {
    "status": "PASSED",
    "scenario_total": 1,
    "scenario_passed": 1,
    "scenario_failed": 0,
    "interface_total": 3,
    "interface_passed": 3,
    "interface_failed": 0,
    "pass_rate": 100.0
  },
  "results": {},
  "logs": "formatted log text",
  "json_path": "output/report_1_report.json",
  "md_path": "output/report_1_report.md"
}
```

## Input Contract

Pass a UTF-8 JSON file with this shape:

```json
{
  "test_plan": {
    "id": 1,
    "name": "冒烟测试计划",
    "status": "PASSED"
  },
  "report": {
    "id": 10,
    "name": "冒烟测试计划-20260726162000",
    "started_at": "2026-07-26T16:20:00+08:00",
    "ended_at": "2026-07-26T16:20:05+08:00",
    "duration_ms": 5000,
    "executed_by": "admin"
  },
  "scenarios": [
    {
      "scenario_id": 1,
      "scenario_name": "登录场景",
      "scenario_module": "用户模块",
      "status": "PASSED",
      "total_count": 2,
      "passed_count": 2,
      "failed_count": 0,
      "logs": "raw scenario log",
      "interfaces": []
    }
  ]
}
```

Interface items may contain `sequence`, `name`, `method`, `url`, `headers`, `params`, `status_code`, `response_time`, `passed`, `error`, `assertions_results`, `wait_assertion_results`, `extracted_variables`, `response_headers`, `response_body`, and `ai_error_analysis`.

## Output Contract

Write two files:

- `<prefix>_report.json`: normalized report payload with `summary`, `test_plan`, `report`, and `scenarios`.
- `<prefix>_report.md`: readable Markdown report.

Return stdout JSON containing paths and summary. If generation fails, exit non-zero and write the reason to stderr.

## Backend Integration

In Django, call the script after test plan execution completes and before saving final report fields. Recommended behavior:

1. Build the input JSON from the collected scenario debug runs.
2. Write input under `MEDIA_ROOT/api-testing/test-plan-reports/<report_id>/`.
3. Run the skill script with `sys.executable`.
4. Save `summary`, `results`, and `logs` from stdout to `ApiTestPlanReport`.
5. Keep a fallback path in backend code so report persistence still works if the skill script is missing or fails.
