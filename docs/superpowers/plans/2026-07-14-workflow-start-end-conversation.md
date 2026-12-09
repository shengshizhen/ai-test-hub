# Workflow Start End Conversation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace automatic workflow starts and direct report regeneration with explicit Start/End controls and persisted node conversations whose assistant replies require adoption.

**Architecture:** `PipelineRun` remains the aggregate; Start and End are virtual nodes derived during serialization, while new `WorkflowNodeMessage` rows persist every user and assistant turn. The workflow service owns state transitions, conversation execution, adoption, and compatibility synthesis for historical node output.

**Tech Stack:** FastAPI, SQLAlchemy async, SQLite/MySQL compatibility migrations, python-docx, React 18, React Router, Vitest.

## Global Constraints

- New runs stay `pending` until the user clicks Start.
- Execution UI always displays Start and End in the same ordered rail as the graph nodes.
- End is the only UI location for archive initiation after all business nodes pass.
- A node report cannot be edited or passed until an assistant message is adopted.
- Existing runs must remain viewable; legacy `raw_output` or `report_content` is exposed as an initial assistant message.
- Existing project CSS tokens, buttons, dialogs, and responsive conventions are reused.

---

### Task 1: Persist Node Conversations And Start State

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/tests/test_db_schema.py`
- Modify: `backend/tests/test_requirement_workflow_service.py`

**Interfaces:**
- Produces: `WorkflowNodeMessage(node_run_id, role, content, created_at)`.
- Produces: `start_workflow_run(db, run)` and virtual Start/End records in `serialize_workflow_run`.

- [ ] **Step 1: Write failing persistence tests**

```python
def test_workflow_node_messages_table_columns(engine):
    assert "workflow_node_messages" in inspect(engine).get_table_names()
```

- [ ] **Step 2: Run the test and verify failure**

Run: `cd backend && .venv/bin/pytest -q tests/test_db_schema.py -k workflow_node_messages`

Expected: failure because the table is absent.

- [ ] **Step 3: Add model, relationship, migration and start transition**

Create `WorkflowNodeMessage`; set new workflow runs to `pending` with every real node `locked`. Add `start_workflow_run` which atomically moves `pending -> running`, marks the first real node ready, and schedules it with `source_refs=["original"]`.

- [ ] **Step 4: Implement virtual Start/End serialization**

Serialize Start before real nodes and End after them. For legacy running runs Start is `pass` if any real node has started; End is `ready` if `workflow_status == "ready_to_archive"`.

- [ ] **Step 5: Run focused service tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_db_schema.py tests/test_requirement_workflow_service.py`

Expected: PASS.

### Task 2: Add Start, Chat, Adoption And End APIs

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Produces: `POST .../workflow-runs/{run_id}/start`.
- Produces: `GET/POST .../nodes/{node_id}/messages` and `POST .../messages/{message_id}/accept`.

- [ ] **Step 1: Write failing API lifecycle tests**

```python
response = await client.post(f"{detail_url}/start")
assert response.json()["nodes"][0]["node_id"] == "__start__"
assert response.json()["nodes"][1]["status"] == "running"
```

Add assertions that an assistant result is not report content until its message is accepted, then becomes editable report content; assert End is ready after final approval and archive only succeeds through its existing archive API.

- [ ] **Step 2: Implement start endpoint and remove auto-start**

Creation returns pending run. Start validates `workflow_status == "pending"`; repeated start returns a 409 state error.

- [ ] **Step 3: Implement conversation persistence and execution**

Save user text first; construct model context from the selected node, source inputs, existing report, and ordered node messages; execute the same node skill; save assistant output. Legacy output becomes a read-only synthetic assistant message only when no persisted messages exist.

- [ ] **Step 4: Implement adoption**

Only assistant messages on the target node can be adopted. Copy content into `report_content`, set `accepted_message_id`, keep node in `review`, and permit the existing report PATCH/approve flow.

- [ ] **Step 5: Run API regression tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_api.py tests/test_requirement_workflow_service.py`

Expected: PASS.

### Task 3: Build Start/End Rail And Node Chat Drawer

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/components/WorkflowNodeRail.jsx`
- Modify: `frontend/src/components/EditableNodeReport.jsx`
- Create: `frontend/src/components/NodeChatDrawer.jsx`
- Modify: `frontend/src/pages/RequirementWorkflowRunPage.jsx`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/utils/workflowNodeSelection.js`
- Modify: `frontend/src/utils/workflowNodeSelection.test.js`

**Interfaces:**
- Consumes: virtual `__start__` / `__end__` nodes and node `messages` APIs.
- Produces: Start click, End archive dialog trigger, selected-node chat drawer, and message adoption.

- [ ] **Step 1: Write failing selection tests**

```javascript
expect(chooseWorkflowNodeId([{ node_id: "__start__", status: "ready" }])).toBe("__start__");
```

- [ ] **Step 2: Implement Start/End rail controls**

Start shows “开始执行” only when ready. End shows “归档” only when ready. Remove the fixed archive action bar and remove the report regenerate action.

- [ ] **Step 3: Implement robot drawer and message adoption**

The robot button is visible only for selected real nodes. Drawer fetches messages, submits user text, polls while a response is running, and renders each assistant reply with “采纳”. Adopting refreshes the node panel and enables existing report edit/pass controls.

- [ ] **Step 4: Run frontend tests and build**

Run: `cd frontend && npm test -- --run && npm run build`

Expected: all Vitest suites pass and Vite exits 0.

### Task 4: Verify Compatibility And Remove Superseded UI

**Files:**
- Modify only files required by failed verification.

- [ ] **Step 1: Run focused legacy compatibility test**

Create a workflow run with `raw_output` and no `WorkflowNodeMessage`; assert `GET messages` returns one synthetic assistant message and that the report remains downloadable.

- [ ] **Step 2: Run complete relevant suites**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_api.py tests/test_requirement_workflow_service.py tests/test_requirements.py`

Run: `cd frontend && npm test -- --run && npm run build`

Expected: all commands exit 0.

- [ ] **Step 3: Check scope**

Run: `git diff --check`

Expected: no whitespace errors and no remaining `regenerate` UI or `workflow-archive-action-bar` CSS selector.
