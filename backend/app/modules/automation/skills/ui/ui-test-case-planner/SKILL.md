---
name: ui-test-case-planner
description: Convert natural-language UI automation cases into structured Playwright-ready PageObject test plans for ai-test-platform. Use when Codex or the backend needs to plan a saved AICase, match it against existing page-object-builder outputs, choose PageObject public methods and elements, preserve variables and assertions, and produce JSON for ScriptCaseCompiler or an enhanced compiler. Do not use for direct pytest generation or page source extraction.
---

# UI Test Case Planner

Plan natural-language UI test cases into structured JSON that can be compiled into Playwright pytest scripts later.

## Contract

The skill must follow this flow:

`natural language -> test plan JSON -> PageObject calls -> compiler -> Playwright script`

Do not generate pytest code directly. Do not bypass PageObject, element management, or public methods.

## Workflow

1. Read existing PageObject outputs from `backend/app/modules/automation/ui_automation/page_objects/manifest.json`.
2. Load each page folder's `db_payload.json` and `elements.json`.
3. Match the natural-language case to one or more PageObjects.
4. Prefer `public_methods` over raw element actions.
5. Output a JSON plan with `compiler_target: playwright_pytest_page_object`.
6. Save the plan under `backend/app/modules/automation/ui_automation/test_plans/<case_key>/test_plan.json`.
7. Let `ScriptCaseCompiler` or an enhanced compiler turn the JSON plan into executable Playwright pytest code.

## Command

Plan from text:

```powershell
python app\modules\automation\skills\ui\ui-test-case-planner\scripts\plan_test_case.py `
  --case-name "账号密码登录成功" `
  --case-text "1.访问https://www.cybotstar.cn/login`n2.输入账号bg.br@brgroup.com`n3.输入密码@Brgroup0`n4.识别验证码图片，输入验证码，勾选协议`n5.点击登录" `
  --page-objects backend\app\modules\automation\ui_automation\page_objects `
  --output backend\app\modules\automation\ui_automation\test_plans
```

Plan from JSON:

```powershell
python app\modules\automation\skills\ui\ui-test-case-planner\scripts\plan_test_case.py `
  --case-json backend\app\modules\automation\ui_automation\cases\case.json `
  --page-objects backend\app\modules\automation\ui_automation\page_objects
```

## Outputs

The script prints and writes:

- `test_plan.json` - structured plan for the compiler.
- `matched_page_objects` - PageObject metadata and matched public methods.
- `steps` - runtime and PageObject method calls.
- `variables` - detected data and placeholders.
- `post_assertion` - AI assertion config when the assertion cannot be mapped to a public method.
- `unresolved_requirements` - natural-language requirements not supported by current PageObject data.

Read `references/plan-schema.md` when changing the output contract or compiler integration.

## Rules

- Always use real `page-object-builder` outputs; never invent PageObject methods.
- Prefer a public method when its parameters and intent match the natural language.
- Use raw elements only as fallback plan items, and mark them as fallback.
- Preserve runtime variables using `{{variable}}` placeholders.
- Convert concrete credentials from natural language into `variables` defaults; mark passwords as sensitive.
- Treat captcha recognition as dynamic input unless a concrete captcha value is provided.
- If a requested action is not available in PageObject data, add it to `unresolved_requirements` instead of fabricating a method.
- Emit Playwright-facing runtime metadata, but leave code generation to the compiler.
