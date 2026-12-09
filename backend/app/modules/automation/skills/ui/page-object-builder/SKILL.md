---
name: page-object-builder
description: Convert web-page-extractor JSON output or extracted UI element lists into PageObject-style page element wrappers, public business methods, generated Python page object files, and database payloads for the ai-test-platform UI automation module. Use after web-page-extractor has parsed a URL or HTML source, when Codex or the backend needs to group elements by page, name elements, create common methods, and save generated outputs under backend/app/modules/automation/ui_automation/page_objects.
---

# Page Object Builder

Build PageObject wrappers from UI element extraction results.

## Workflow

1. Use `web-page-extractor` first to produce JSON with `pageInfo`, `analysis`, `elements`, and `testableElements`.
2. Run `scripts/build_page_object.py` with the extractor JSON file or stdin.
3. Review the generated page folder under `backend/app/modules/automation/ui_automation/page_objects/<page_key>/`.
4. Save `db_payload.json` into the platform models:
   - `Element`
   - `PageObject`
   - `PageObjectElement`
5. Use generated `<page_key>_page.py` from later UI script generation.

## Command

```powershell
python app\modules\automation\skills\ui\page-object-builder\scripts\build_page_object.py `
  --input media\ui_imports\extracted_result.json `
  --output backend\app\modules\automation\ui_automation\page_objects
```

For stdin:

```powershell
Get-Content extracted_result.json | python app\modules\automation\skills\ui\page-object-builder\scripts\build_page_object.py --stdin
```

## Outputs

The script writes:

- `manifest.json` - summary of all generated pages.
- `<page_key>/elements.json` - normalized page elements.
- `<page_key>/<page_key>_page.py` - Python PageObject wrapper.
- `<page_key>/db_payload.json` - payload suitable for saving to existing Django models.

## Rules

- Group by explicit `page`, `pageKey`, `pageInfo.pageType`, or inferred page type.
- Prefer stable locators from `recommendedLocator`; keep alternatives in `backup_locators`.
- Do not persist current input values from HTML. Mask password/token-like values.
- Generate public methods for common page types, especially login/search/form/table pages.
- Generated code must use `app.modules.automation.framework.UIElement` and the runtime locator API.

## References

Read `references/output-schema.md` when changing output contracts or backend integration.
