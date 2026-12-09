# 测试用例列表 AI 自愈实施计划

> **For agentic workers:** Implement this plan task-by-task with verification checkpoints. Do not change existing ordinary debug or bound test-plan execution behavior.

**Goal:** 在智能 UI 测试用例列表新增 AI 自愈按钮，检测元素定位变化，重新生成计划和脚本，最多自动验证 3 次，成功后进入现有脚本审核，失败则保留原产物。

**Architecture:** 使用现有 `AutomationUiScriptHealing` 作为任务与结果记录，新增独立 self-heal 创建/查询接口和 FastAPI `BackgroundTasks` 编排。每次尝试使用独立候选目录；候选脚本验证通过后才替换用例绑定的计划/脚本路径，验证失败不修改原文件。前端复用现有测试用例列表和脚本审核 UI，通过轮询任务详情更新按钮和提示。

**Tech Stack:** FastAPI、SQLAlchemy AsyncSession、React、现有 UI PageObject Builder/Planner/Compiler/Runner、Vitest/React Testing Library、pytest。

## Global Constraints

- 最大验证次数固定为 3。
- 验证失败不覆盖原计划、原脚本和脚本版本。
- 验证通过后状态必须是 `pending_review`，不能自动确认脚本。
- 已绑定测试计划的脚本快照不直接修改。
- 现有普通调试、脚本确认/驳回和测试计划执行接口保持原行为。

---

### Task 1: 增加后端自愈任务编排测试

**Files:**
- Modify: `D:\code\python\ai-test-hub\backend\tests\test_automation_ui.py`
- Modify: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_router.py`
- Modify: `D:\code\python\ai-test-hub\backend\app\modules\automation\services\ui_self_healing.py`

**Interfaces:**
- New service function: `async def start_case_self_healing(db, project, case) -> AutomationUiScriptHealing`
- New service function: `async def run_case_self_healing_task(project_id: int, case_id: int, healing_id: int) -> None`
- New router endpoints: `POST /cases/{case_id}/self-heal`, `GET /cases/{case_id}/self-heal/{healing_id}`

- [ ] **Step 1: Write failing backend tests**

Add tests using the existing API client and monkeypatch existing generation/execution functions:

```python
async def test_case_self_healing_succeeds_on_second_attempt(client, monkeypatch, tmp_path):
    case = await create_debuggable_ui_case(client, tmp_path)
    attempts = []

    async def fake_run_task(project_id, case_id, healing_id):
        attempts.extend(["failed", "passed"])

    monkeypatch.setattr(ui_self_healing, "run_case_self_healing_task", fake_run_task)
    response = await client.post(f"/api/projects/{project_id}/automation/ui/cases/{case['id']}/self-heal")
    assert response.status_code == 201
    assert response.json()["status"] == "queued"


async def test_case_self_healing_keeps_original_script_after_three_failures(client, monkeypatch):
    original = script_path.read_text(encoding="utf-8")
    result = await client.post(self_heal_url)
    detail = await wait_for_healing_result(client, result.json()["task_id"])
    assert detail["status"] == "failed"
    assert detail["attempts"] == 3
    assert script_path.read_text(encoding="utf-8") == original
```

Add a successful-attempt assertion that the case enters `pending_review`, and a duplicate request assertion that an existing `queued/running` task returns `409`.

- [ ] **Step 2: Run the focused tests and verify they fail**

Run from `D:\code\python\ai-test-hub\backend`:

```powershell
& '.\venv\Scripts\python.exe' -m pytest tests\test_automation_ui.py -q -k "case_self_healing" --basetemp D:\code\python\ai-test-hub\temp\pytest-case-self-healing-red
```

Expected: FAIL because the new endpoints and task functions do not exist.

---

### Task 2: Implement persisted self-healing task lifecycle

**Files:**
- Modify: `D:\code\python\ai-test-hub\backend\app\modules\automation\services\ui_self_healing.py:301`
- Modify: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_router.py:36,2434`

**Interfaces:**

Use `AutomationUiScriptHealing` with `run_id=None` for the self-healing task. Store lifecycle details in `healing_result`:

```python
{
    "task_id": record.id,
    "status": "queued|running|passed_pending_review|failed",
    "attempts": [],
    "max_attempts": 3,
    "original": {"plan_path": ..., "script_path": ..., "script_version": ..., "script_hash": ...},
    "candidate": {},
}
```

- [ ] **Step 1: Add task creation service**

Implement `start_case_self_healing()` to:

- reject a case with an existing `queued` or `running` record;
- require the current case script/plan or allow the existing ensure functions to create them;
- create an `AutomationUiScriptHealing` row with status `queued` and original hash/path metadata;
- flush and return the row.

- [ ] **Step 2: Add background task runner**

Implement `run_case_self_healing_task()` using a fresh `SessionLocal` session:

- load project, case, and healing record by IDs and verify project ownership;
- set status to `running`;
- loop `attempt in range(1, 4)`;
- call `_ensure_case_page_objects()` to refresh PageObjects from current accepted elements;
- force plan regeneration by clearing only in-memory generation targets and writing into an attempt-specific candidate directory;
- compile the candidate plan into an attempt-specific generated-script directory;
- execute the candidate script with the existing `ui_execution.run_script_tracked()`;
- append status, failure reason, plan/script paths and element-change summary to `healing_result["attempts"]`;
- on passed execution, back up the original plan/script, atomically replace the case candidate paths, increment `script_version`, set `script_review_status = pending_review`, and set task status `passed_pending_review`;
- after three failures, set task status `failed`, keep original case paths/version/status unchanged, and leave candidate artifacts only in the healing record directory.

- [ ] **Step 3: Add task endpoints**

Add to `ui_router.py`:

```python
@router.post("/cases/{case_id}/self-heal", status_code=201)
async def start_case_self_heal(...): ...

@router.get("/cases/{case_id}/self-heal/{healing_id}")
async def get_case_self_heal(...): ...
```

The POST endpoint creates the record and schedules `run_case_self_healing_task` through `BackgroundTasks`; the GET endpoint returns the latest lifecycle and attempts. It must reject cross-project records and duplicate active tasks.

- [ ] **Step 4: Run backend tests**

```powershell
& '.\venv\Scripts\python.exe' -m pytest tests\test_automation_ui.py -q -k "case_self_healing" --basetemp D:\code\python\ai-test-hub\temp\pytest-case-self-healing-green
```

Expected: all new lifecycle tests pass.

---

### Task 3: Add element-change comparison and candidate artifact reporting

**Files:**
- Modify: `D:\code\python\ai-test-hub\backend\app\modules\automation\services\ui_self_healing.py`
- Test: `D:\code\python\ai-test-hub\backend\tests\test_automation_ui.py`

**Interfaces:**

Add pure helper:

```python
def compare_case_element_locators(
    previous_elements: Mapping[str, Any],
    current_elements: Mapping[str, Any],
) -> list[dict[str, Any]]: ...
```

The comparison must normalize primary/backup locator values and return changes with `element_id`, `name`, `old_locator`, `new_locator`, and `reason`. If no previous snapshot exists, return an empty list and record `comparison_status = "unavailable"` rather than treating every element as changed.

- [ ] **Step 1: Add failing comparison tests**

Cover unchanged locator, changed primary locator, newly added element, and missing previous snapshot.

- [ ] **Step 2: Implement comparison and attempt serialization**

Store comparison output in each attempt and expose it through the GET endpoint. Do not update accepted element rows automatically; the self-healing action only updates the case candidate after script verification passes.

- [ ] **Step 3: Run comparison tests**

```powershell
& '.\venv\Scripts\python.exe' -m pytest tests\test_automation_ui.py -q -k "compare_case_element_locators" --basetemp D:\code\python\ai-test-hub\temp\pytest-element-compare-green
```

Expected: all comparison tests pass.

---

### Task 4: Add frontend API and list-row action

**Files:**
- Modify: `D:\code\python\ai-test-hub\frontend\src\api.js:203`
- Modify: `D:\code\python\ai-test-hub\frontend\src\pages\workspace\AutomationWorkbenchPages.jsx:2548`
- Modify: `D:\code\python\ai-test-hub\frontend\src\pages\workspace\AutomationWorkbenchPages.test.jsx`
- Modify: `D:\code\python\ai-test-hub\frontend\src\index.css`

**Interfaces:**

Add API methods:

```javascript
startCaseSelfHealing: (pid, caseId) => request("POST", `/projects/${pid}/automation/ui/cases/${caseId}/self-heal`),
getCaseSelfHealing: (pid, caseId, healingId) => request("GET", `/projects/${pid}/automation/ui/cases/${caseId}/self-heal/${healingId}`),
```

- [ ] **Step 1: Add failing component tests**

Mock the two API methods and verify:

- each row renders `AI 自愈`;
- clicking it calls the start endpoint;
- while running it displays `自愈中` and disables the button;
- polling updates success text `AI 自愈完成，脚本验证通过，等待确认`;
- polling updates failure text `AI 自愈已尝试 3 次，脚本仍未验证通过，原脚本未修改`;
- details show attempt failure reasons.

- [ ] **Step 2: Add API functions and component state**

Maintain `healingTasks` keyed by case ID and a timer cleanup ref. On start, save `task_id`, set status `queued`, and poll at 1 second intervals until a terminal state. Refresh `cases` after `passed_pending_review` or `failed`.

- [ ] **Step 3: Add row action and status rendering**

Add the button to the existing case table action column. Do not remove or alter current debug, view script, confirm, reject, edit, or delete actions. Disable self-healing for cases without a script/PageObject and show the backend error through the existing toast.

- [ ] **Step 4: Add compact styles**

Add styles under the existing automation action classes for running/failed/success states and attempt summary; do not introduce a new component library.

- [ ] **Step 5: Run frontend tests**

From `D:\code\python\ai-test-hub\frontend`:

```powershell
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

Expected: existing and new UI case tests pass.

---

### Task 5: Run final regression and verify safety rules

**Files:**
- No production file changes expected unless a regression is found.

- [ ] **Step 1: Run backend targeted regression**

```powershell
Set-Location D:\code\python\ai-test-hub\backend
& '.\venv\Scripts\python.exe' -m pytest tests\test_automation_ui.py -q -k "case_self_healing or page_object_builder or page_object_plan or ui_runtime" --basetemp D:\code\python\ai-test-hub\temp\pytest-ui-case-healing-final
```

- [ ] **Step 2: Run frontend targeted regression**

```powershell
Set-Location D:\code\python\ai-test-hub\frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

- [ ] **Step 3: Verify safety behavior**

Confirm from test output and temporary artifacts that a three-failure run leaves the original script hash, plan path, `script_version`, and review status unchanged; a passing run creates a backup, updates the candidate binding, and marks `pending_review`.

- [ ] **Step 4: Report changed files and known unrelated failures**

Do not commit or reset existing user changes. Report any pre-existing full-suite failures separately.
