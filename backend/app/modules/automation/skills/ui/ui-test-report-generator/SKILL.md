---
name: ui-test-report-generator
description: Generate standardized UI automation test plan reports from ai-test-platform UI test plan execution JSON. Use when the backend needs to summarize UI test plan runs, calculate case/step pass metrics, group Playwright artifacts, include AI assertion and failure analysis, create Markdown and JSON report artifacts, and prepare report data for database persistence and frontend display.
---

# UI Test Report Generator

Use this skill after a UI automation test plan finishes executing.

## Contract

Input is a JSON payload containing:

- `test_plan`
- `report`
- `selected_case_ids`
- `cases`

Each case item may contain:

- case metadata
- execution record snapshot
- runner result
- script path and script snapshot
- screenshots, videos, traces
- AI assertion and AI failure analysis

The skill writes report artifacts and prints one JSON object to stdout:

- `summary`
- `results`
- `logs`
- `json_path`
- `md_path`

## Command

```powershell
python app\modules\automation\skills\ui\ui-test-report-generator\scripts\generate_ui_test_report.py `
  backend\app\modules\automation\ui_automation\test-plan-reports\1\report_1_input.json `
  --out-dir backend\app\modules\automation\ui_automation\test-plan-reports\1 `
  --prefix report_1
```

## Rules

- Do not execute Playwright scripts.
- Do not call AI directly.
- Preserve all execution evidence from runner output.
- Normalize report status to `PASSED` only when every selected case passed.
- Include AI assertion and AI failure analysis if present in input data.
