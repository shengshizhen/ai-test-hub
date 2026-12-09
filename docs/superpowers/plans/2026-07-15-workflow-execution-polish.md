# Workflow Execution Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete mapped workspace directory creation and improve requirement workflow status and node-conversation interactions.

**Architecture:** Existing mapped-path helpers remain in `requirement_workflow_service.py` to avoid a broad storage refactor. Backend regeneration reuses persisted node messages and the existing asynchronous node executor; frontend presentation is split between the node rail and focused message-action components.

**Tech Stack:** FastAPI, SQLAlchemy async, workspace path guards, React 18, react-markdown, Vitest, Testing Library.

## Global Constraints

- Paths use readable mapped names plus stable IDs and remain below `workspace/projects`.
- Start and End are virtual nodes and never receive filesystem directories.
- Regeneration appends a candidate and never overwrites or deletes an existing message.
- Legacy read-only messages support copy only.
- Existing adoption, report editing, approval, download, and archive contracts remain compatible.
- Reuse existing CSS tokens and dependencies; add no UI dependency.

---

### Task 1: Create Mapped Directories At Entity Lifecycle Boundaries

**Files:**
- Modify: `backend/app/routers/projects.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/tests/test_projects.py`
- Modify: `backend/tests/test_requirements.py`
- Modify: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Consumes: `project_directory`, `requirement_directory`, `workflow_node_directory`.
- Produces: `ensure_project_directory(project)`, `ensure_requirement_directory(project, requirement)`, and all persisted business-node directories during `create_workflow_run`.

- [ ] **Step 1: Write failing lifecycle tests**

```python
assert (workspace / f"projects/{mapped_project_name}-{project_id}").is_dir()
assert (project_dir / requirement.create_date.isoformat() / mapped_requirement).is_dir()
assert all((requirement_dir / f"运行-{run_id}" / mapped_node).is_dir() for mapped_node in expected_nodes)
```

- [ ] **Step 2: Run tests and verify missing project/node directories fail**

Run: `cd backend && .venv/bin/pytest -q tests/test_projects.py tests/test_requirements.py tests/test_requirement_workflow_api.py -k 'workspace or directory'`

Expected: FAIL because project creation does not create a directory and run creation does not create every node directory.

- [ ] **Step 3: Implement idempotent directory creation**

```python
def ensure_project_directory(project: Project) -> str:
    rel = project_directory(project.name, project.id)
    resolve_workspace_path(settings.workspace_dir, rel).mkdir(parents=True, exist_ok=True)
    return rel

def ensure_requirement_directory(project: Project, requirement: Requirement) -> str:
    rel = requirement_directory(
        project_name=project.name, project_id=project.id,
        requirement_title=requirement.title, requirement_id=requirement.id,
        create_date=requirement.create_date,
    )
    resolve_workspace_path(settings.workspace_dir, rel).mkdir(parents=True, exist_ok=True)
    return rel
```

After workflow node rows are flushed, call `workflow_node_directory(...)` for each real node and create it before committing the run.

- [ ] **Step 4: Run lifecycle tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_projects.py tests/test_requirements.py tests/test_requirement_workflow_api.py`

Expected: PASS.

### Task 2: Add Message-Level Regeneration API

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Produces: `regenerate_node_message(db, *, run, node, message_id)`.
- Produces: `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/messages/{message_id}/regenerate`.

- [ ] **Step 1: Write failing API lifecycle test**

```python
before = await client.get(detail_url + "/nodes/analyze/messages")
response = await client.post(detail_url + f"/messages/{assistant_id}/regenerate")
assert response.status_code == 200
await wait_for_review(client, detail_url, "analyze")
after = await client.get(detail_url + "/nodes/analyze/messages")
assert len(after.json()) == len(before.json()) + 1
assert after.json()[-1]["role"] == "assistant"
```

Also assert user messages, foreign-run messages, passed nodes, and read-only synthetic messages cannot regenerate.

- [ ] **Step 2: Run focused API test and verify 404**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_api.py -k regenerate_message`

Expected: FAIL because the endpoint is absent.

- [ ] **Step 3: Implement regeneration transition**

Validate the selected persisted message belongs to the target run's business node, has role `assistant`, and the node is in `review`. Set the node to `running`, persist the transition, and schedule `_execute_node_task` with ordered conversation context plus:

```text
请基于指定的助手回复重新生成一份完整候选报告。保留正确内容，修正表达和结构，不要覆盖历史回复。
```

- [ ] **Step 4: Run workflow service and API tests**

Run: `cd backend && .venv/bin/pytest -q tests/test_requirement_workflow_service.py tests/test_requirement_workflow_api.py`

Expected: PASS.

### Task 3: Strengthen Workflow State Presentation

**Files:**
- Modify: `frontend/src/components/WorkflowNodeRail.jsx`
- Modify: `frontend/src/index.css`
- Modify: `frontend/src/utils/workflowNodeSelection.test.js`
- Create: `frontend/src/components/WorkflowNodeRail.test.jsx`

**Interfaces:**
- Consumes: existing node statuses `locked|ready|running|review|pass|failed`.
- Produces: status marker, explicit label, accessible state description, and state-aware connector.

- [ ] **Step 1: Write failing render test**

```jsx
render(<WorkflowNodeRail nodes={nodes} selectedNodeId="design" onSelect={vi.fn()} onStart={vi.fn()} onArchive={vi.fn()} />);
expect(screen.getByLabelText("方案设计：待审核")).toBeInTheDocument();
expect(screen.getByText("执行中")).toBeInTheDocument();
```

- [ ] **Step 2: Run the test and verify missing accessible state fails**

Run: `cd frontend && npm test -- --run src/components/WorkflowNodeRail.test.jsx`

Expected: FAIL because nodes do not expose an accessible state label or marker.

- [ ] **Step 3: Implement status marker and state styling**

Render a `.workflow-node-status-marker`, set `aria-label={`${node.node_name}：${statusLabel}`}`, and add state-specific marker/connector styles. Use a restrained pulse only for `running`; keep selection as a separate outer ring.

- [ ] **Step 4: Run frontend node tests**

Run: `cd frontend && npm test -- --run src/components/WorkflowNodeRail.test.jsx src/utils/workflowNodeSelection.test.js`

Expected: PASS.

### Task 4: Build Vibeflow-Style Message Actions And Drawer

**Files:**
- Create: `frontend/src/components/NodeMessageActions.jsx`
- Create: `frontend/src/components/NodeMessageActions.test.jsx`
- Modify: `frontend/src/components/NodeChatDrawer.jsx`
- Modify: `frontend/src/pages/RequirementWorkflowRunPage.jsx`
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: message `{id, role, content, read_only}`, node status, existing accept API.
- Produces: `requirementsApi.regenerateWorkflowNodeMessage(pid, rid, runId, messageId)` and menu callbacks `onCopy`, `onRegenerate`, `onAccept`.

- [ ] **Step 1: Write failing action-menu tests**

```jsx
await user.click(screen.getByRole("button", { name: "消息操作" }));
expect(screen.getByRole("menuitem", { name: "复制" })).toBeInTheDocument();
expect(screen.getByRole("menuitem", { name: "重新生成" })).toBeInTheDocument();
expect(screen.getByRole("menuitem", { name: "采纳" })).toBeInTheDocument();
```

Assert read-only messages show only Copy and adopted messages show `已采纳`.

- [ ] **Step 2: Run component tests and verify the menu is absent**

Run: `cd frontend && npm test -- --run src/components/NodeMessageActions.test.jsx`

Expected: FAIL because the component does not exist.

- [ ] **Step 3: Implement menu and drawer layout**

Use a three-dot icon button with `aria-haspopup="menu"`; close on action and outside click. `navigator.clipboard.writeText(message.content)` copies Markdown. Regenerate calls the new API, refreshes the run, and message polling appends the new candidate. Adopt calls the existing handler.

Restyle the drawer with a compact node header, unframed assistant Markdown, user bubbles, a fixed composer, comfortable reading width, and clear busy feedback.

- [ ] **Step 4: Run complete frontend verification**

Run: `cd frontend && npm test -- --run && npm run build`

Expected: all Vitest suites pass and Vite exits 0.

### Task 5: Cross-Feature Verification

**Files:**
- Modify only files required by failed verification.

- [ ] **Step 1: Run backend regression suites**

Run: `cd backend && .venv/bin/pytest -q tests/test_projects.py tests/test_requirements.py tests/test_requirement_workflow_service.py tests/test_requirement_workflow_api.py`

Expected: PASS.

- [ ] **Step 2: Run frontend regression suites and build**

Run: `cd frontend && npm test -- --run && npm run build`

Expected: PASS.

- [ ] **Step 3: Check merge and formatting state**

Run: `git diff --check && ! rg -n '^(<<<<<<<|=======|>>>>>>>)' backend frontend scripts`

Expected: no whitespace errors or conflict markers.
