---
name: ui-test-script-runner
description: Execute generated ai-test-platform UI automation pytest scripts with Playwright, environment overrides, variables, mock data, artifact collection, optional post-execution AI assertion, and database result write-back. Use when Codex or the backend needs to run PageObjectPlanCompiler output scripts, collect screenshots/videos/traces/reports, or persist UI automation execution results.
---

# UI Test Script Runner

Run already generated UI automation scripts. This skill is the execution stage after:

`natural language -> test plan JSON -> PageObject calls -> pytest script`

Do not generate scripts here. Do not bypass the generated PageObject script. Execute pytest and collect the produced runtime artifacts.

## Workflow

1. Read one or more generated pytest scripts from `backend/app/modules/automation/ui_automation/generated_cases/...`.
2. Optionally read the matching `test_plan.json` to get `post_assertion`.
3. Merge environment overrides, variables, and mock data into `UI_AUTOMATION_ENVIRONMENT_OVERRIDES`.
4. Execute each script with `python -m pytest <script> -q -s --tb=short`.
5. Collect generated JSON reports from `backend/app/modules/automation/ui_automation/reports`.
6. Collect screenshots, videos, and traces from report artifact paths.
7. If post assertion is enabled, call AI after pytest finishes using the final report and final page snapshot.
8. Write `run_result.json`.
9. If database ids are provided, write the result back to `AIExecutionRecord` or `TestExecution`.

## Command

Run a generated script:

```powershell
python app\modules\automation\skills\ui\ui-test-script-runner\scripts\run_ui_script.py `
  --script backend\app\modules\automation\ui_automation\generated_cases\account_password_login_success\test_account_password_login_success.py `
  --plan backend\app\modules\automation\ui_automation\test_plans\account_password_login_success\test_plan.json `
  --environment-json "{\"headless\": false, \"browser\": \"chromium\"}" `
  --variables-json "{\"username\": \"bg.br@brgroup.com\", \"password\": \"@Brgroup0\"}" `
  --mock-json "{\"captcha\": \"1234\"}"
```

Run multiple generated scripts:

```powershell
python app\modules\automation\skills\ui\ui-test-script-runner\scripts\run_ui_script.py `
  --script backend\app\modules\automation\ui_automation\generated_cases\case_a\test_case_a.py backend\app\modules\automation\ui_automation\generated_cases\case_b\test_case_b.py `
  --environment-json "{\"headless\": true}"
```

Run scripts from JSON:

```powershell
python app\modules\automation\skills\ui\ui-test-script-runner\scripts\run_ui_script.py `
  --scripts-json "[\"backend/app/modules/automation/ui_automation/generated_cases/case_a/test_case_a.py\", \"backend/app/modules/automation/ui_automation/generated_cases/case_b/test_case_b.py\"]"
```

Write back to an AI execution record:

```powershell
python app\modules\automation\skills\ui\ui-test-script-runner\scripts\run_ui_script.py `
  --script backend\app\modules\automation\ui_automation\generated_cases\account_password_login_success\test_account_password_login_success.py `
  --plan backend\app\modules\automation\ui_automation\test_plans\account_password_login_success\test_plan.json `
  --ai-case-id 1 `
  --user-id 1 `
  --db-write
```

## Inputs

- `--script` - generated pytest file path. Can be repeated or passed multiple paths after one flag.
- `--scripts-json` - JSON array or file path containing generated pytest paths.
- `--plan` - optional planner JSON for post assertion metadata.
- `--environment-json` - JSON object or JSON file path for runtime environment overrides.
- `--variables-json` - JSON object or JSON file path for `${variable}` values.
- `--mock-json` - JSON object or JSON file path for mock data and dynamic placeholders.
- `--assertion` - optional natural-language post assertion. Overrides plan assertion text.
- `--db-write` - enable database write-back.
- `--ai-case-id` / `--ai-execution-id` - write to UI AI execution records.
- `--test-script-id` - write to UI test script execution records.

## Output

The runner prints and writes `run_result.json`. Read `references/result-schema.md` before changing the output contract.

## Rules

- Always run pytest as a subprocess.
- Support both single-script and multi-script execution.
- Keep the human-editable generated script as the source of truth.
- Pass environment and mock values through `UI_AUTOMATION_ENVIRONMENT_OVERRIDES`.
- Treat post AI assertion as a second-stage assertion after Playwright finishes.
- If no AI model is configured, mark AI assertion as `skipped`, not `passed`.
- Never hide pytest failures. A non-zero pytest return code makes the run failed.
