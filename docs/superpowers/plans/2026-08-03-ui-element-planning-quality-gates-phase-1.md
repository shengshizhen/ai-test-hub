# UI Element Parsing and Plan Quality Gates Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent incorrectly parsed UI elements and incomplete natural-language test plans from reaching script compilation or execution.

**Architecture:** Add a focused semantic normalization service before element persistence, enrich PageObject payloads with capability readiness, and evaluate every generated plan through a shared backend quality gate. The UI exposes blocking issues and disables execution while the backend independently enforces the same rule.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, Playwright metadata, React, Vitest, pytest.

## Global Constraints

- All imported elements remain `pending_review` until a user accepts them.
- DOM native semantics override AI-inferred element types.
- No new database columns in Phase 1; reuse `confidence_details`, case `status`, and plan JSON.
- A plan with unresolved requirements, missing critical steps, invalid method parameters, or incompatible element actions must not compile or execute.
- Generated captcha steps call `runtime.solve_captcha(...)`; generated scripts must not initialize `ddddocr`.
- Do not change existing project-management or workflow-orchestration modules.
- Do not commit changes unless the user explicitly requests a commit.

---

### Task 1: Element Semantic Normalization Service

**Files:**
- Create: `backend/app/modules/automation/services/ui_element_semantics.py`
- Create: `backend/tests/test_ui_element_semantics.py`

**Interfaces:**
- Consumes: extractor element dictionaries containing `tag`, `type`, `role`, `action`, `placeholder`, `name`, and `recommendedLocator`.
- Produces: `normalize_element_semantics(item: Mapping[str, Any]) -> dict[str, Any]` and `semantic_conflicts(item: Mapping[str, Any], normalized: Mapping[str, Any]) -> list[str]`.

- [ ] **Step 1: Write failing semantic normalization tests**

```python
from app.modules.automation.services.ui_element_semantics import normalize_element_semantics


def test_password_input_dom_semantics_override_ai_button_type():
    result = normalize_element_semantics({
        "tag": "input",
        "type": "password",
        "element_type": "BUTTON",
        "action": "click",
        "placeholder": "请输入密码",
    })

    assert result["element_type"] == "INPUT"
    assert result["action_type"] == "fill"
    assert "element_type:BUTTON->INPUT" in result["semantic_conflicts"]


def test_captcha_image_and_input_are_distinct_semantics():
    image = normalize_element_semantics({"tag": "img", "name": "图形验证码图片"})
    field = normalize_element_semantics({"tag": "input", "placeholder": "请输入验证码"})

    assert (image["element_type"], image["action_type"]) == ("IMAGE", "screenshot")
    assert (field["element_type"], field["action_type"]) == ("INPUT", "fill")
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_element_semantics.py -q --basetemp ..\temp\pytest-ui-semantics-red -p no:cacheprovider
```

Expected: collection fails because `ui_element_semantics` does not exist.

- [ ] **Step 3: Implement deterministic DOM-first normalization**

```python
from __future__ import annotations

from typing import Any, Mapping


def normalize_element_semantics(item: Mapping[str, Any]) -> dict[str, Any]:
    tag = str(item.get("tag") or "").strip().lower()
    input_type = str(item.get("type") or item.get("input_type") or "").strip().lower()
    role = str(item.get("role") or "").strip().lower()
    declared_type = str(item.get("element_type") or "").strip().upper()
    declared_action = str(item.get("action_type") or item.get("action") or "").strip().lower()

    if (tag == "input" and input_type == "checkbox") or role == "checkbox":
        element_type, action_type = "CHECKBOX", "check"
    elif (tag == "input" and input_type == "radio") or role == "radio":
        element_type, action_type = "RADIO", "check"
    elif tag in {"input", "textarea"} or role in {"textbox", "searchbox"}:
        element_type, action_type = "INPUT", "fill"
    elif tag == "select" or role in {"combobox", "listbox"}:
        element_type, action_type = "DROPDOWN", "select"
    elif tag == "img" or role == "img":
        element_type, action_type = "IMAGE", "screenshot"
    elif tag == "a" or role == "link":
        element_type, action_type = "LINK", "click"
    else:
        element_type, action_type = "BUTTON", "click"

    conflicts = []
    if declared_type and declared_type != element_type:
        conflicts.append(f"element_type:{declared_type}->{element_type}")
    if declared_action and declared_action != action_type:
        conflicts.append(f"action_type:{declared_action}->{action_type}")

    return {
        **dict(item),
        "element_type": element_type,
        "action_type": action_type,
        "semantic_conflicts": conflicts,
        "semantic_evidence": {
            "tag": tag,
            "input_type": input_type,
            "role": role,
        },
    }
```

Implementation must check checkbox/radio before the generic input branch so native input types are preserved.

- [ ] **Step 4: Run tests and verify GREEN**

Run the command from Step 2.

Expected: all semantic tests pass.

- [ ] **Step 5: Review scoped diff**

Run:

```powershell
git diff --check -- backend/app/modules/automation/services/ui_element_semantics.py backend/tests/test_ui_element_semantics.py
```

Expected: exit code 0.

---

### Task 2: Persist Semantic Evidence During Element Import

**Files:**
- Modify: `backend/app/modules/automation/services/ui_imports.py:26-100`
- Modify: `backend/app/modules/automation/services/ui_imports.py:576-610`
- Modify: `backend/app/modules/automation/ui_router.py:567-608`
- Test: `backend/tests/test_ui_element_review.py`
- Test: `backend/tests/test_ui_visual_fusion.py`

**Interfaces:**
- Consumes: `normalize_element_semantics()` from Task 1.
- Produces: persisted `confidence_details.semantic_*` fields and PageObject payload fields `tag`, `type`, `role`, `element_type`, and `action`.

- [ ] **Step 1: Add failing import persistence test**

```python
@pytest.mark.asyncio
async def test_imported_password_input_persists_normalized_semantics(client, monkeypatch):
    # Arrange extractor result with tag=input but AI element_type=BUTTON.
    # Run the existing import endpoint and wait for completion.
    review = await client.get("/api/projects/1/automation/ui/element-reviews")
    password = next(item for item in review.json() if item["name"] == "密码")

    assert password["confidence_details"]["normalized_type"] == "INPUT"
    assert password["confidence_details"]["normalized_action"] == "fill"
    assert "semantic_conflict" in password["confidence_details"]["risk_codes"]
```

Use the existing project/import fixtures in `test_ui_element_review.py`; do not add a second database fixture.

- [ ] **Step 2: Run the focused test and verify RED**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_element_review.py::test_imported_password_input_persists_normalized_semantics -q --basetemp ..\temp\pytest-ui-import-semantics-red -p no:cacheprovider
```

Expected: normalized semantic fields are absent.

- [ ] **Step 3: Normalize each extractor item before scoring and persistence**

In `ui_imports.py`, call:

```python
normalized_item = normalize_element_semantics(item)
selector, selector_type = _locator_info(normalized_item)
confidence_score, confidence_details, risk_status = score_element(
    normalized_item,
    selector,
    selector_type,
    selector_counts,
    bool(task.screenshot_path),
)
confidence_details.update({
    "dom_type": normalized_item.get("semantic_evidence", {}).get("tag"),
    "normalized_type": normalized_item["element_type"],
    "normalized_action": normalized_item["action_type"],
    "semantic_evidence": normalized_item.get("semantic_evidence") or {},
    "semantic_conflicts": normalized_item.get("semantic_conflicts") or [],
    "risk_codes": [
        *confidence_details.get("risk_codes", []),
        *(["semantic_conflict"] if normalized_item.get("semantic_conflicts") else []),
    ],
})
```

Keep `review_status = "pending_review"` for every imported element.

- [ ] **Step 4: Preserve semantic fields when accepted elements become PageObject input**

In `_page_object_payload()`, populate:

```python
semantic = element.confidence_details or {}
"tag": semantic.get("semantic_evidence", {}).get("tag", ""),
"type": semantic.get("semantic_evidence", {}).get("input_type", ""),
"role": semantic.get("semantic_evidence", {}).get("role", ""),
"element_type": semantic.get("normalized_type", "BUTTON"),
"action": semantic.get("normalized_action", "click"),
```

Do not derive action from `selector_type`.

- [ ] **Step 5: Run import and visual-fusion regression tests**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_element_review.py tests\test_ui_visual_fusion.py -q --basetemp ..\temp\pytest-ui-import-semantics-green -p no:cacheprovider
```

Expected: tests pass; all imported elements remain pending review.

---

### Task 3: PageObject Capability Readiness

**Files:**
- Modify: `backend/app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py:76-117`
- Modify: `backend/app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py:319-355`
- Modify: `backend/app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py:465-492`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Consumes: normalized element dictionaries from Task 2.
- Produces: `build_capabilities(page_key: str, elements: list[dict[str, Any]]) -> dict[str, Any]`; `db_payload.json.capabilities`.

- [ ] **Step 1: Add failing capability tests**

```python
def test_page_object_builder_blocks_incomplete_login_capability(tmp_path):
    result = builder.build({
        "pageInfo": {"name": "登录页"},
        "testableElements": [password_input, login_button],
    }, tmp_path, "login")
    payload = json.loads(Path(result["pages"][0]["files"]["db_payload"]).read_text("utf-8"))

    assert payload["capabilities"]["login"]["status"] == "blocked"
    assert "username_input" in payload["capabilities"]["login"]["missing_elements"]
    assert not any(method["name"] == "login" for method in payload["public_methods"])
```

Add a second test where username, password, captcha image, captcha input, agreement checkbox, and login button produce a ready capability and a parameterized login method.

- [ ] **Step 2: Run tests and verify RED**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -k "page_object_builder and login_capability" -q --basetemp ..\temp\pytest-ui-capability-red -p no:cacheprovider
```

Expected: `capabilities` is absent or invalid login method still exists.

- [ ] **Step 3: Implement capability construction**

```python
def build_capabilities(page_key: str, elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    if page_key != "login" and not any(item["element_type"] == "INPUT" and "password" in item["name"] for item in elements):
        return {}
    required = {
        "username_input": find_first(elements, ["username", "email", "phone", "account"], element_type="INPUT"),
        "password_input": find_first(elements, ["password"], element_type="INPUT"),
        "login_button": find_first(elements, ["login"], action="click", exact_names=["login_button"]),
    }
    optional = {
        "captcha_image": find_first(elements, ["captcha"], element_type="IMAGE"),
        "captcha_input": find_first(elements, ["captcha"], element_type="INPUT"),
        "agreement_checkbox": find_first(elements, ["agreement", "protocol", "privacy"], element_type="CHECKBOX"),
    }
    missing = [name for name, element in required.items() if element is None]
    captcha_partial = bool(optional["captcha_image"]) != bool(optional["captcha_input"])
    if captcha_partial:
        missing.extend(name for name in ("captcha_image", "captcha_input") if optional[name] is None)
    return {
        "login": {
            "status": "ready" if not missing else "blocked",
            "required_elements": [name for name, element in required.items() if element],
            "optional_elements": [name for name, element in optional.items() if element],
            "missing_elements": missing,
            "parameters": ["username", "password"],
        }
    }
```

- [ ] **Step 4: Generate `login()` only for ready capability**

Change `public_methods()` to receive capabilities. A ready login method must declare `parameters=["username", "password"]` and use `fill` steps for both inputs. If captcha image/input exist, add a structured captcha method step or leave captcha to the planner; never generate a click-only login method.

- [ ] **Step 5: Persist capabilities and run tests**

Add `"capabilities": capabilities` to `db_payload.json`, then run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -k "page_object_builder or planner" -q --basetemp ..\temp\pytest-ui-capability-green -p no:cacheprovider
```

Expected: capability tests and existing builder/planner tests pass.

---

### Task 4: Shared Plan Quality Evaluation

**Files:**
- Create: `backend/app/modules/automation/services/ui_plan_quality.py`
- Modify: `backend/app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py`
- Create: `backend/tests/test_ui_plan_quality.py`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Produces: `evaluate_plan_quality(plan: Mapping[str, Any]) -> dict[str, Any]`, `PlanQualityError`, and plan metadata `quality_gate`.

- [ ] **Step 1: Add failing quality-gate tests**

```python
def test_quality_gate_blocks_unresolved_and_uncovered_critical_steps():
    result = evaluate_plan_quality({
        "requirements": [
            {"id": "r1", "text": "输入账号", "critical": True, "mapped_steps": [1]},
            {"id": "r2", "text": "识别验证码", "critical": True, "mapped_steps": []},
        ],
        "steps": [{"step": 1, "type": "element", "action": "fill", "element": "username_input"}],
        "unresolved_requirements": [{"text": "验证码登录", "reason": "captcha image missing"}],
    })

    assert result["status"] == "blocked"
    assert result["critical_step_coverage"] == 0.5
    assert "unresolved_requirements" in result["blocking_codes"]
    assert "critical_steps_uncovered" in result["blocking_codes"]
```

Add tests for empty method parameters and action/type incompatibility.

- [ ] **Step 2: Run tests and verify RED**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_plan_quality.py -q --basetemp ..\temp\pytest-ui-plan-quality-red -p no:cacheprovider
```

Expected: module does not exist.

- [ ] **Step 3: Implement quality evaluation**

The result shape must be:

```python
{
    "status": "passed" | "blocked",
    "coverage_rate": float,
    "critical_step_coverage": float,
    "blocking_codes": list[str],
    "blocking_issues": list[dict[str, Any]],
    "warnings": list[dict[str, Any]],
}
```

Block on:

- non-empty `unresolved_requirements`
- critical requirement with no mapped step
- method step whose declared method parameters are missing from `params`
- captcha step without image/input elements
- action incompatible with element type
- no executable steps

- [ ] **Step 4: Add requirement mapping to the planner**

Each parsed natural-language clause becomes:

```python
{
    "id": f"requirement_{index}",
    "text": clause,
    "critical": True,
    "mapped_steps": [step_number, ...],
    "status": "covered" if mapped_steps else "uncovered",
}
```

After steps are built:

```python
plan["requirements"] = requirements
plan["metadata"]["quality_gate"] = evaluate_plan_quality(plan)
plan["metadata"]["can_compile_without_review"] = (
    plan["metadata"]["quality_gate"]["status"] == "passed"
)
```

- [ ] **Step 5: Run quality and planner tests**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_plan_quality.py tests\test_automation_ui.py -k "planner or plan_quality" -q --basetemp ..\temp\pytest-ui-plan-quality-green -p no:cacheprovider
```

Expected: incomplete 12-step login plan is blocked; complete simple plans remain compilable.

---

### Task 5: Enforce Backend Compilation and Execution Gates

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py:496-504`
- Modify: `backend/app/modules/automation/ui_router.py:783-839`
- Modify: `backend/app/modules/automation/ui_router.py:1903-1934`
- Modify: `backend/app/modules/automation/ui_router.py:2072-2115`
- Test: `backend/tests/test_automation_ui.py`

**Interfaces:**
- Consumes: `evaluate_plan_quality()` from Task 4.
- Produces: HTTP `409` with `{detail, code, quality_gate}` for blocked compile/debug/plan-run requests.

- [ ] **Step 1: Add failing API gate tests**

```python
@pytest.mark.asyncio
async def test_debug_case_rejects_incomplete_plan(client, monkeypatch):
    # Create a case whose plan contains uncovered critical requirements.
    response = await client.post(f"/api/projects/{project_id}/automation/ui/cases/{case_id}/debug")

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "ui_plan_quality_blocked"
    assert response.json()["detail"]["quality_gate"]["status"] == "blocked"
```

Add a test ensuring a test plan containing one blocked case creates no `AutomationUiRun` row.

- [ ] **Step 2: Run tests and verify RED**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -k "rejects_incomplete_plan or blocked_case" -q --basetemp ..\temp\pytest-ui-api-gate-red -p no:cacheprovider
```

Expected: API currently creates or starts a run.

- [ ] **Step 3: Add a single backend assertion helper**

```python
def _assert_plan_quality(plan: Mapping[str, Any]) -> dict[str, Any]:
    quality = evaluate_plan_quality(plan)
    if quality["status"] != "passed":
        raise HTTPException(
            409,
            {
                "code": "ui_plan_quality_blocked",
                "message": "测试计划存在未解决的关键步骤，不能编译或执行",
                "quality_gate": quality,
            },
        )
    return quality
```

Call it after `_ensure_case_plan()` and before compilation, debug run creation, or test-plan run creation.

- [ ] **Step 4: Persist case status and return quality summary**

- `case.status = "plan_incomplete"` when blocked.
- `case.status = "planned"` only when quality passes.
- `_plan_summary()` includes `requirements` and `quality_gate`.
- `_load_case_plan_quality(case)` reads `case.plan_path` safely and returns the stored gate, or a blocked gate when the file is missing or invalid.
- `case_out()` includes `quality_gate` so the test-case list can show the blocking reason.
- `plan_out()` includes `blocked_case_ids`, `blocked_case_count`, and an aggregated `quality_gate`; list/get plan endpoints build this data from the plan’s selected cases.
- Test-plan execution validates every case before creating `AutomationUiRun`.

- [ ] **Step 5: Run API regression tests**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_automation_ui.py -q --basetemp ..\temp\pytest-ui-api-gate-green -p no:cacheprovider
```

Expected: new gate tests pass. Record any existing unrelated failures without changing unrelated modules.

---

### Task 6: Display Quality State and Disable Execution

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx:80-110`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx:2380-2520`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx:2640-2705`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: case/plan payload `status`, `quality_gate`, `blocking_issues`, and API 409 detail.
- Produces: quality status badge, blocking detail panel, and disabled run buttons with tooltip text.

- [ ] **Step 1: Add failing frontend tests**

```jsx
it("disables UI plan execution when a selected case is plan_incomplete", async () => {
  render(<UiTestPlansPage />);
  expect(await screen.findByText("待完善")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "执行" })).toBeDisabled();
  expect(screen.getByText("验证码图片未匹配")).toBeInTheDocument();
});
```

Add a test for displaying a backend `ui_plan_quality_blocked` response without creating a running state.

- [ ] **Step 2: Run tests and verify RED**

```powershell
cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

Expected: quality state and disabled behavior are absent.

- [ ] **Step 3: Add quality presentation helpers**

```jsx
function qualityGateOf(item) {
  return item?.quality_gate || item?.metadata?.quality_gate || {};
}

function canRunUiItem(item) {
  const quality = qualityGateOf(item);
  return item?.status !== "plan_incomplete" && quality.status !== "blocked";
}
```

Display `待完善`, coverage percentage, and the first blocking issue. Use the existing table/list style; do not introduce a new standalone card.

- [ ] **Step 4: Disable execution with explicit reason**

```jsx
<button
  className="btn btn-outline btn-sm"
  type="button"
  disabled={!canRunUiItem(row)}
  title={!canRunUiItem(row) ? "测试计划存在未覆盖的关键步骤" : "执行测试计划"}
  onClick={() => runPlan(row)}
>
  执行
</button>
```

When API returns `ui_plan_quality_blocked`, show its message and blocking issues through the existing toast/drawer patterns.

- [ ] **Step 5: Run frontend test and production build**

```powershell
cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
npm run build
```

Expected: tests and build pass.

---

### Task 7: End-to-End Regression for the Failed Plan Pattern

**Files:**
- Modify: `backend/tests/test_automation_ui.py`
- Create: `backend/tests/fixtures/ui/login_page_elements.json`
- Modify: `docs/superpowers/specs/2026-08-03-ui-element-planning-quality-gates-design.md` only if implementation constraints require clarification.

**Interfaces:**
- Consumes: all Phase 1 services and gates.
- Produces: regression evidence for the “发布自主规划agent” failure class without using real credentials or sending real requests.

- [ ] **Step 1: Create sanitized login fixture**

Fixture includes:

- username input
- password input
- captcha image
- captcha input
- agreement checkbox
- login button

Use placeholders such as `{{username}}` and `{{password}}`; never copy real account credentials from historical artifacts.

- [ ] **Step 2: Add blocked-plan regression test**

Generate a plan from the 12-step natural-language case while only the login page elements exist.

Assert:

```python
assert plan["metadata"]["quality_gate"]["status"] == "blocked"
assert any("创建智能体" in issue["text"] for issue in plan["metadata"]["quality_gate"]["blocking_issues"])
assert case.status == "plan_incomplete"
```

- [ ] **Step 3: Add complete simple-login regression test**

For a natural-language case that ends after successful login, assert:

```python
assert plan["metadata"]["quality_gate"]["status"] == "passed"
assert [step.get("action") or step["type"] for step in plan["steps"] if step["type"] in {"element", "captcha"}] == [
    "fill", "fill", "captcha", "click", "click"
]
```

The exact agreement/login ordering must match the approved planner behavior.

- [ ] **Step 4: Run Phase 1 backend suite**

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest tests\test_ui_element_semantics.py tests\test_ui_plan_quality.py tests\test_ui_element_review.py tests\test_automation_ui.py -q --basetemp ..\temp\pytest-ui-quality-phase1-final -p no:cacheprovider
```

Expected: all new tests pass; unrelated pre-existing failures are reported separately.

- [ ] **Step 5: Run syntax and diff validation**

```powershell
cd backend
.\venv\Scripts\python.exe -m py_compile app\modules\automation\services\ui_element_semantics.py app\modules\automation\services\ui_plan_quality.py app\modules\automation\services\ui_imports.py app\modules\automation\ui_router.py app\modules\automation\skills\ui\page-object-builder\scripts\build_page_object.py app\modules\automation\skills\ui\ui-test-case-planner\scripts\plan_test_case.py
cd ..
git diff --check
```

Expected: both commands exit 0.

## Phase 1 Completion Criteria

- Password and account inputs cannot persist as buttons when DOM says `input`.
- Captcha image and captcha input remain distinct semantic elements.
- Incomplete login capabilities do not generate callable login methods.
- Every critical natural-language requirement maps to a plan step.
- Blocked cases cannot compile, debug, or run through a test plan.
- The frontend displays why execution is disabled.
- The historical 12-step failure pattern is blocked before browser execution.
- Existing project-management and workflow-orchestration tests are untouched.