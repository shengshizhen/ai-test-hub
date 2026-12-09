# TeamCycle Requirement Chat and Workspace Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 调整 TeamCycle 需求列表，并实现使用项目默认模型自动选择 Skill 的需求级共享对话和基于 TeamCycle 原始 ID 的工作目录。

**Architecture:** 在同步层持久化测试负责人，在目录服务中集中处理 TeamCycle 与本地目录映射。新增独立的需求对话服务完成共享消息持久化、两阶段 Skill 路由和模型回答，路由器通过现有 Skill 发现器及模型客户端工作；前端用独立弹窗组件接入列表。

**Tech Stack:** FastAPI、SQLAlchemy Async、Pydantic、React、Vitest、pytest、现有模型 Provider 与 Skill Engine。

## Global Constraints

- TeamCycle 项目和需求目录必须使用原始外部 ID。
- 项目同步时创建项目目录；首次对话或绑定工作流时创建需求根目录、`node_flow`、`chat_flow`。
- 每个需求只有一份项目成员共享的持续对话。
- 模型自动选择 Skill；Skill 范围是 `workspace/skills` 下可发现且可用的全部 Skill，与绑定工作流无关。
- 未配置项目默认模型时固定提示“请先去模型管理配置模型”。
- Skill 产物目录限制为当前需求的 `chat_flow/{skillKey}`。
- 保留现有本地数据目录兼容路径，不移动或删除历史文件。

---

### Task 1: TeamCycle 测试负责人字段与项目目录同步

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/teamcycle_sync.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/app/routers/projects.py`
- Test: `backend/tests/test_teamcycle_sync.py`
- Test: `backend/tests/test_projects_api.py`
- Test: `backend/tests/test_requirements.py`

**Interfaces:**
- Produces: `Requirement.external_test_manager: str | None`
- Produces: `RequirementOut.test_manager: str | None`
- Consumes: `requirement_workflow_service.ensure_project_directory(project)`

- [ ] **Step 1: Write failing sync and API tests**

Add fixtures containing:

```python
"customCols": {"负责人": "郑鑫鑫", "测试负责人": "徐垚"}
```

Assert the synchronized requirement keeps `manager == "郑鑫鑫"` and returns `test_manager == "徐垚"`. In the projects API test, monkeypatch `ensure_project_directory` and assert it is called for every successfully synchronized TeamCycle project.

- [ ] **Step 2: Run focused tests and verify failure**

Run:

```bash
pytest backend/tests/test_teamcycle_sync.py backend/tests/test_projects_api.py backend/tests/test_requirements.py -q
```

Expected: failures for the missing `external_test_manager` column/output and missing directory calls.

- [ ] **Step 3: Add storage, migration, mapping, and serialization**

Add the nullable model field:

```python
external_test_manager: Mapped[str | None] = mapped_column(String(128), nullable=True)
```

Add the matching SQLite/MySQL additive migration in `session.py`. Map it without replacing `manager`:

```python
"external_test_manager": _optional_text(custom_cols.get("测试负责人")),
```

Expose it as:

```python
test_manager: str | None = None
```

After project synchronization and before returning the response, call `ensure_project_directory` for every returned TeamCycle project.

- [ ] **Step 4: Run focused tests**

Run the Task 1 pytest command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/db/models.py backend/app/db/session.py backend/app/services/teamcycle_sync.py backend/app/routers/requirements.py backend/app/routers/projects.py backend/tests/test_teamcycle_sync.py backend/tests/test_projects_api.py backend/tests/test_requirements.py
git commit -m "feat: persist TeamCycle test managers"
```

### Task 2: TeamCycle ID 目录生命周期

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/app/routers/requirements.py`
- Test: `backend/tests/test_requirement_workflow_api.py`
- Test: `backend/tests/test_requirements.py`

**Interfaces:**
- Produces: `project_directory_for(project: Project) -> str`
- Produces: `requirement_directory_for(project: Project, requirement: Requirement) -> str`
- Produces: `ensure_requirement_flow_directories(project, requirement) -> dict[str, str]`
- Produces: `ensure_bound_pipeline_node_directories(project, requirement, pipeline) -> list[str]`

- [ ] **Step 1: Write failing directory tests**

Test that TeamCycle records map to:

```python
assert project_directory_for(project) == "projects/68"
assert requirement_directory_for(project, requirement) == "projects/68/26606"
```

Assert `ensure_requirement_flow_directories` creates `node_flow` and `chat_flow`, and binding a pipeline with node IDs `start` and `review` creates:

```text
projects/68/26606/node_flow/start
projects/68/26606/node_flow/review
```

Also assert a local requirement still resolves through the existing dated/name-based path.

- [ ] **Step 2: Run focused tests and verify failure**

Run:

```bash
pytest backend/tests/test_requirement_workflow_api.py backend/tests/test_requirements.py -q
```

Expected: failures because the new path helpers and bind-time directory creation do not exist.

- [ ] **Step 3: Implement centralized path helpers**

Use external IDs only when both records are TeamCycle-backed:

```python
def project_directory_for(project: Project) -> str:
    if project.source == "teamcycle" and project.external_project_id:
        return f"projects/{safe_path_component(project.external_project_id, 'project')}"
    return project_directory(project.name, project.id)

def requirement_directory_for(project: Project, requirement: Requirement) -> str:
    if (
        project.source == "teamcycle"
        and requirement.source == "teamcycle"
        and requirement.external_project_id
        and requirement.external_requirement_id
    ):
        return (
            f"projects/{safe_path_component(requirement.external_project_id, 'project')}/"
            f"{safe_path_component(requirement.external_requirement_id, 'requirement')}"
        )
    return requirement_directory(
        project_name=project.name,
        project_id=project.id,
        requirement_title=requirement.title,
        requirement_id=requirement.id,
        create_date=requirement.create_date,
    )
```

Create both flow roots idempotently. Read pipeline nodes from its persisted graph using the same node extraction already used by workflow execution, validate node IDs with `safe_path_component`, and create one stable directory per node.

- [ ] **Step 4: Invoke helpers during project sync and pipeline binding**

Change `ensure_project_directory` and `ensure_requirement_directory` to use the new record-aware helpers. In `bind_requirement_pipeline`, create the requirement flow roots and all bound node directories before committing the binding; convert filesystem errors into a clear HTTP 500 detail.

- [ ] **Step 5: Run focused tests and commit**

Run the Task 2 pytest command. Expected: PASS.

```bash
git add backend/app/services/requirement_workflow_service.py backend/app/routers/requirements.py backend/tests/test_requirement_workflow_api.py backend/tests/test_requirements.py
git commit -m "feat: map TeamCycle workflow directories by external id"
```

### Task 3: 需求共享对话、Skill 自动路由与模型回答

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Create: `backend/app/services/requirement_chat_service.py`
- Modify: `backend/app/routers/requirements.py`
- Test: `backend/tests/test_requirement_chat_api.py`

**Interfaces:**
- Produces: `RequirementChatMessage` SQLAlchemy model
- Produces: `list_messages(db, project, requirement) -> list[RequirementChatMessage]`
- Produces: `send_message(db, project, requirement, member, content) -> tuple[RequirementChatMessage, RequirementChatMessage]`
- Produces API: `GET /api/projects/{pid}/requirements/{rid}/chat/messages`
- Produces API: `POST /api/projects/{pid}/requirements/{rid}/chat/messages`

- [ ] **Step 1: Write failing API tests**

Cover:

```python
def test_requirement_chat_is_shared_between_project_members(): ...
def test_requirement_chat_requires_default_model(): ...
def test_requirement_chat_routes_to_valid_skill_and_records_skill_key(): ...
def test_invalid_router_output_falls_back_to_plain_chat(): ...
def test_first_chat_creates_requirement_flow_directories(): ...
def test_non_member_cannot_read_or_send_requirement_chat(): ...
```

Mock the model client with ordered responses: router JSON first, final answer second. Assert the fixed no-model detail is exactly `请先去模型管理配置模型`.

- [ ] **Step 2: Run new tests and verify failure**

Run:

```bash
pytest backend/tests/test_requirement_chat_api.py -q
```

Expected: collection or 404 failures because the model, service, and endpoints do not exist.

- [ ] **Step 3: Add message persistence**

Create a table with:

```python
class RequirementChatMessage(Base):
    __tablename__ = "requirement_chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    skill_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

Add the repository’s established additive migration/index handling.

- [ ] **Step 4: Implement bounded two-stage routing**

In `requirement_chat_service.py`:

- discover `settings.workspace_dir / "skills"` using `discover_skills`;
- keep only `valid and visible` Skills and, when DB metadata exists, exclude disabled/deleted entries;
- request strict JSON `{"skillKey": "<key or null>"}`;
- parse JSON defensively and accept only a key in the candidate map;
- create `chat_flow/{skillKey}` only for a valid selection;
- build the final system message from requirement context, shared history, optional Skill body, and the resolved output directory;
- call the existing project default model client;
- persist the user and assistant messages after a successful answer in one commit.

Do not expose a generic filesystem tool or execute shell commands. The output directory is context for Skills that produce supported files through existing bounded application services.

- [ ] **Step 5: Add authenticated endpoints**

Use `require_project_member()` plus `repo.get_requirement(db, project.id, rid)`. Return serialized messages ordered by `(created_at, id)`. Reject blank or oversized content with Pydantic bounds:

```python
class RequirementChatMessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
```

- [ ] **Step 6: Run tests and commit**

Run:

```bash
pytest backend/tests/test_requirement_chat_api.py backend/tests/test_skill_engine.py backend/tests/test_configs_api.py -q
```

Expected: PASS.

```bash
git add backend/app/db/models.py backend/app/db/session.py backend/app/services/requirement_chat_service.py backend/app/routers/requirements.py backend/tests/test_requirement_chat_api.py
git commit -m "feat: add shared requirement skill chat"
```

### Task 4: 需求列表与对话弹窗

**Files:**
- Modify: `frontend/src/api.js`
- Create: `frontend/src/components/RequirementChatModal.jsx`
- Create: `frontend/src/components/RequirementChatModal.test.jsx`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes API: `requirementsApi.listChatMessages(pid, rid)`
- Consumes API: `requirementsApi.sendChatMessage(pid, rid, content)`
- Produces component: `<RequirementChatModal open requirement pid onClose />`

- [ ] **Step 1: Write failing component/page tests**

Assert the TeamCycle header contains “测试负责人” but not “项目” or plain “负责人”; assert the row renders `test_manager`. Assert the upload control has an accessible name such as `上传主需求文档` but visible text does not contain “上传文档”. Assert clicking “需求对话” loads shared history, sending appends the response and selected Skill badge, and a 400 detail displays “请先去模型管理配置模型”.

- [ ] **Step 2: Run focused frontend tests and verify failure**

Run:

```bash
cd frontend && npm test -- --run src/pages/RequirementsPage.test.jsx src/components/RequirementChatModal.test.jsx
```

Expected: FAIL for missing columns, modal, and API methods.

- [ ] **Step 3: Add API methods and focused modal**

Add:

```javascript
listChatMessages: (pid, rid) =>
  request("GET", `/projects/${pid}/requirements/${rid}/chat/messages`),
sendChatMessage: (pid, rid, content) =>
  request("POST", `/projects/${pid}/requirements/${rid}/chat/messages`, { body: { content } }),
```

The modal owns loading, error, history, draft, and sending state. It renders sender/time, message content, optional `skill_key`, an input textarea, and send/close buttons. Preserve the draft on request failure.

- [ ] **Step 4: Simplify TeamCycle columns and actions**

Render columns in this order:

```text
TeamCycle 需求 ID | 标题 | 测试负责人 | 状态 | 主需求文档 | 工作流绑定 | 最近执行 | 操作
```

Replace the upload text button with an icon-only button using the project’s existing icon approach, plus `title` and `aria-label`. Add a compact chat action that opens `RequirementChatModal`.

- [ ] **Step 5: Update responsive CSS**

Change `.teamcycle-req-row` to eight columns, reserve enough width for title and actions, and add modal/message styles consistent with existing cards, controls, spacing, and mobile breakpoints.

- [ ] **Step 6: Run focused tests and commit**

Run the Task 4 frontend test command. Expected: PASS.

```bash
git add frontend/src/api.js frontend/src/components/RequirementChatModal.jsx frontend/src/components/RequirementChatModal.test.jsx frontend/src/pages/RequirementsPage.jsx frontend/src/pages/RequirementsPage.test.jsx frontend/src/index.css
git commit -m "feat: add TeamCycle requirement chat UI"
```

### Task 5: 回归验证与兼容性收尾

**Files:**
- Modify only files implicated by failing tests from Tasks 1–4.

**Interfaces:**
- Consumes all interfaces produced by Tasks 1–4.
- Produces a fully verified backend/frontend integration.

- [ ] **Step 1: Run backend regression**

```bash
pytest backend/tests -q
```

Expected: all tests PASS with no unexpected warnings introduced by this change.

- [ ] **Step 2: Run frontend regression**

```bash
cd frontend && npm test -- --run
```

Expected: all tests PASS.

- [ ] **Step 3: Run production build**

```bash
cd frontend && npm run build
```

Expected: Vite exits 0 and produces the production bundle.

- [ ] **Step 4: Inspect filesystem and git diff**

Verify tests only created temporary directories, the three pre-existing user/runtime paths remain untouched, and:

```bash
git diff --check
git status --short
```

Expected: no whitespace errors; only intended implementation files plus the known pre-existing runtime changes are present.

- [ ] **Step 5: Commit any verified integration fix**

If regression required a code fix, stage only the implicated implementation/test files and commit:

```bash
git commit -m "fix: complete requirement chat integration"
```

If no fix was needed, do not create an empty commit.
