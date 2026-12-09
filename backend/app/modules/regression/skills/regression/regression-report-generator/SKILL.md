---
name: regression-report-generator
description: Generate a task-level regression report (Markdown + JSON summary) from task summary, environment snapshot, all item results and AI failure analysis.
---

# Regression Report Generator

## Workflow

Use the bundled script for deterministic report generation:

```powershell
python "<skill-dir>\scripts\generate_regression_report.py" --input "<report_input.json>" --out-dir "<out-dir>"
```

- `--input`: JSON with `{task, environment, summary, items, analyses, generated_at}`.
- `--out-dir`: writes `report.md` and `report.json`.

## Output Contract

`report.md` contains:

- Task metadata (name, execution_no, environment, version, status, generated_at)
- 执行概览 (totals, pass rate, failure classification)
- 执行明细 table (item, agent, api type, status, error type, error message)
- 失败分析 (embedded failure analyses)

`report.json` contains the structured summary for the reports list/detail.

## Rules

- Input item data must be redacted (no plaintext secrets).
- Report generation never changes the task pass/fail status.
