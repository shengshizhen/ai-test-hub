---
name: ui-self-healing
description: Use when a Playwright pytest UI automation script fails because locators, PageObject calls, iframes, dialogs, visibility, or action compatibility may have changed.
---

# UI Self Healing

Repair failed Intelligent UI automation scripts after execution evidence is available.

## Contract

Input is a JSON object with:

- `project`, `case`, `run`
- `script.path` and `script.content`
- `failure.runner_result`, `failure.failure_analysis`, and failed step logs
- `page_snapshot.final_page_text`, `page_snapshot.final_page_html`, and step snapshot data
- `artifacts.screenshots`, `artifacts.videos`, `artifacts.traces`

Output must follow `references/healing-schema.md`.

## Rules

- Return JSON only.
- Set `status` to `healed` only when `healed_script_content` is a complete runnable Python script.
- Set `manual_review_required` to `true` whenever a script is changed.
- Preserve project and case isolation; write final artifacts under `backend/app/modules/automation/ui_automation/projects/project_<id>/cases/case_<id>/self_healing`.
- Prefer stable Playwright locator forms: role, test id, label, placeholder, frame locator, visible indexed locator.
- Do not remove human-maintained manual sections unless they directly cause the failure.

## Command

```powershell
python app\modules\automation\skills\ui\ui-self-healing\scripts\heal_ui_script.py `
  --input backend\app\modules\automation\ui_automation\projects\project_1\cases\case_2\self_healing\input.json `
  --project-id 1
```
