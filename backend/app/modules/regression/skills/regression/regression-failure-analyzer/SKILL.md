---
name: regression-failure-analyzer
description: Analyze failed regression task items and produce structured Markdown failure analysis (summary, classification, evidence, causes, suggestions, retry advice).
---

# Regression Failure Analyzer

## Workflow

Use the bundled script for deterministic failure analysis:

```powershell
python "<skill-dir>\scripts\analyze_failure.py" --input "<items.json>" --out "<analyses.json>"
```

- `--input`: JSON list of failed item summaries, each with `{item_id, agent, api_type, error_type, error_message, duration_ms}`.
- `--out`: writes `[{item_id, agent, error_type, markdown}]`.

## Output Contract

Each analysis Markdown contains:

- 失败摘要 (failure summary)
- 问题分类 (classification: timeout / network / config / business)
- 证据 (evidence: error message, api type, duration)
- 可能原因 (possible causes)
- 建议处理方式 (suggested handling)
- 是否建议重试 (retry recommendation)

## Rules

- Input must be redacted (no plaintext robot_key / robot_token / segment_code).
- Analysis is deterministic and rule-based; never modifies task/item results.
