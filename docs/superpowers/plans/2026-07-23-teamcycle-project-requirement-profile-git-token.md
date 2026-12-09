# TeamCycle Project/Requirement and Profile Git Token Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace editable local project/requirement listings with read-only TeamCycle-backed listings while preserving local workflow execution, and add one encrypted Git Access Token per user through a new profile page.

**Architecture:** A focused `TeamCycleClient` owns upstream HTTP behavior, while a synchronization service upserts local Project and Requirement shadow rows used by existing foreign keys and workflow APIs. The frontend continues using local IDs for routes, renders upstream metadata read-only, and adds a protected profile API/page backed by a one-to-one encrypted user credential record.

**Tech Stack:** FastAPI, Pydantic Settings, httpx, SQLAlchemy async, SQLite/MySQL compatibility helpers, React 18, React Router 6, Vitest, Testing Library, pytest.

## Global Constraints

- `TEAMCYCLE_TOKEN` is read only by the backend from the repository-root `.env`.
- TeamCycle is the only displayed business data source for projects and requirements.
- TeamCycle project and requirement records are read-only in this application.
- Local shadow IDs remain the route and foreign-key IDs for pipelines, bindings, runs, history, and reports.
- Missing upstream records are marked invisible, never deleted.
- Each user has at most one encrypted Git Access Token; HTTP APIs never return plaintext.
- Git commit, push, merge, and workflow token injection are outside this implementation.
- Use TDD for every behavior change and commit after each independently passing task.

## File Structure

- Create `backend/app/services/teamcycle_client.py`: upstream request construction, validation, and typed errors.
- Create `backend/app/services/teamcycle_sync.py`: project/requirement shadow upserts and visibility reconciliation.
- Create `backend/app/services/user_git_credentials.py`: encrypted per-user token persistence and internal plaintext retrieval.
- Create `backend/app/routers/profile.py`: authenticated profile Git-token endpoints.
- Modify `backend/app/config.py`: `TEAMCYCLE_TOKEN` and endpoint settings.
- Modify `backend/app/db/models.py`: shadow metadata columns and `UserGitCredential`.
- Modify `backend/app/db/session.py`: idempotent SQLite/MySQL schema upgrades and indexes.
- Modify `backend/app/main.py`: register profile router.
- Modify `backend/app/routers/projects.py`: TeamCycle-backed list/detail and read-only guards.
- Modify `backend/app/routers/requirements.py`: TeamCycle-backed list/stats and read-only guards.
- Modify `frontend/src/api.js`: profile API and normalized TeamCycle fields.
- Modify `frontend/src/pages/ProjectsPage.jsx`: read-only TeamCycle project UI.
- Modify `frontend/src/pages/RequirementsPage.jsx`: read-only TeamCycle requirement UI with existing workflow actions.
- Create `frontend/src/pages/ProfilePage.jsx`: single-token profile form.
- Modify `frontend/src/components/TopBar.jsx`: accessible user dropdown.
- Modify `frontend/src/App.jsx`: protected `/profile` route.
- Modify `frontend/src/index.css`: TeamCycle metadata, user menu, and profile styles.

---

### Task 1: TeamCycle Client and Configuration

**Files:**
- Create: `backend/app/services/teamcycle_client.py`
- Modify: `backend/app/config.py`
- Test: `backend/tests/test_teamcycle_client.py`

**Interfaces:**
- Produces: `TeamCycleClient.list_projects() -> list[dict]`
- Produces: `TeamCycleClient.list_requirements(project_id: int) -> list[dict]`
- Produces: `TeamCycleUnavailable`, `TeamCycleBadGateway`
- Consumes later: `settings.teamcycle_token`, `settings.teamcycle_url`

- [ ] **Step 1: Write failing client tests**

Create tests with `httpx.MockTransport` that assert the exact POST URL, `token` and `Content-Type` headers, and bodies:

```python
assert request.json() == {
    "toolId": "project_list",
    "arguments": {"payload": {}},
}
assert requirement_request.json()["arguments"]["payload"] == {"projectId": 68}
```

Also test missing token, timeout/connect failure, non-2xx, invalid JSON, mismatched `tool_id`, and non-list `result`; assert unavailable errors map separately from bad-gateway errors.

- [ ] **Step 2: Run tests and confirm failure**

Run: `cd backend && pytest tests/test_teamcycle_client.py -q`

Expected: collection failure because `app.services.teamcycle_client` does not exist.

- [ ] **Step 3: Add explicit settings**

Add to `Settings`:

```python
teamcycle_token: str | None = Field(default=None, validation_alias="TEAMCYCLE_TOKEN")
teamcycle_url: str = Field(
    default="https://teamcycle.100credit.cn/api/mcp/tools/run",
    validation_alias="TEAMCYCLE_URL",
)
```

- [ ] **Step 4: Implement the minimal client**

Implement a client with injectable `httpx.AsyncClient`, a 15-second timeout, private `_run_tool(tool_id, payload)`, exact response-envelope validation, and exception messages safe for API responses. Do not log request headers or raw response bodies.

```python
class TeamCycleUnavailable(RuntimeError): ...
class TeamCycleBadGateway(RuntimeError): ...

async def list_requirements(self, project_id: int) -> list[dict]:
    return await self._run_tool("requirement_list", {"projectId": project_id})
```

- [ ] **Step 5: Run focused tests**

Run: `cd backend && pytest tests/test_teamcycle_client.py -q`

Expected: all TeamCycle client tests pass.

- [ ] **Step 6: Commit**

```bash
git add backend/app/config.py backend/app/services/teamcycle_client.py backend/tests/test_teamcycle_client.py
git commit -m "feat: add TeamCycle API client"
```

### Task 2: Shadow Schema and Idempotent Migration

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Test: `backend/tests/test_db_schema.py`
- Test: `backend/tests/test_db_session.py`

**Interfaces:**
- Produces: `Project.source`, `external_project_id`, `external_project_key`, `external_metadata`, `external_visible`
- Produces: `Requirement.source`, `external_project_id`, `external_requirement_id`, `external_version_id`, `external_state`, `external_status_name`, `external_visible`
- Produces: `UserGitCredential(user_id, encrypted_token, updated_at)`

- [ ] **Step 1: Write failing model/schema tests**

Assert SQLAlchemy metadata includes all named columns, `user_git_credentials.user_id` is both PK and FK, and these uniqueness rules exist:

```python
("source", "external_project_id")
("source", "external_project_id", "external_requirement_id")
```

Add upgrade tests that build the legacy tables, run the ensure helpers twice, and verify columns/indexes/table exist after both runs for SQLite. Cover MySQL SQL selection through the existing dialect test pattern.

- [ ] **Step 2: Run schema tests and confirm failure**

Run: `cd backend && pytest tests/test_db_schema.py tests/test_db_session.py -q`

Expected: failures for missing external columns and credential table.

- [ ] **Step 3: Add models**

Add nullable external IDs for old rows, `source="local"` defaults, JSON metadata default `{}`, visible default `True`, and:

```python
class UserGitCredential(Base):
    __tablename__ = "user_git_credentials"
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    encrypted_token: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
```

- [ ] **Step 4: Add idempotent migration helpers**

Add `_ensure_teamcycle_project_columns`, `_ensure_teamcycle_requirement_columns`, and `_ensure_user_git_credentials_table`. Use dialect-aware column inspection already present in `session.py`, create unique indexes only after columns exist, and invoke the helpers from `init_db` for both SQLite and MySQL paths.

- [ ] **Step 5: Run schema tests**

Run: `cd backend && pytest tests/test_db_schema.py tests/test_db_session.py -q`

Expected: all selected tests pass.

- [ ] **Step 6: Commit**

```bash
git add backend/app/db/models.py backend/app/db/session.py backend/tests/test_db_schema.py backend/tests/test_db_session.py
git commit -m "feat: add TeamCycle shadow and user credential schema"
```

### Task 3: Project and Requirement Synchronization

**Files:**
- Create: `backend/app/services/teamcycle_sync.py`
- Modify: `backend/app/routers/projects.py`
- Modify: `backend/app/routers/requirements.py`
- Test: `backend/tests/test_teamcycle_sync.py`
- Test: `backend/tests/test_projects_api.py`
- Test: `backend/tests/test_requirements.py`
- Test: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Consumes: `TeamCycleClient` and shadow model fields from Tasks 1–2.
- Produces: `sync_projects(db, user, rows) -> list[Project]`
- Produces: `sync_requirements(db, project, rows) -> list[Requirement]`
- Preserves: existing local-ID workflow endpoints.

- [ ] **Step 1: Write failing synchronization tests**

Test first sync, repeat sync without duplicate rows, metadata changes, missing rows becoming invisible, restored rows becoming visible, and identical requirement IDs under different external projects remaining distinct. Verify a second user gets a membership row without changing the shadow project's owner.

- [ ] **Step 2: Run synchronization tests and confirm failure**

Run: `cd backend && pytest tests/test_teamcycle_sync.py -q`

Expected: module import failure.

- [ ] **Step 3: Implement transactional upserts**

Normalize upstream rows with explicit key access. For projects, map `id`, `projectName`, `projectKey`, managers, creator, description, business, department, template, QA flag, and create time. For requirements map `id`, `projectId`, `versionId`, `requirementTitle`, `requirementState`, `projectName`, `manager`, and `statusName`.

Use one commit per complete synchronization, `flush()` for IDs, and set missing rows invisible only after the upstream result is validated.

- [ ] **Step 4: Write failing router tests**

Override the TeamCycle client dependency. Assert:

```python
assert response.json()[0]["teamcycle_project_id"] == 596
assert requirement_call_project_id == 596
assert response.json()[0]["teamcycle_requirement_id"] == 26606
assert response.json()[0]["status_name"] == "需求沟通中"
```

Assert TeamCycle shadow project/requirement POST, PATCH, DELETE, member, secret, and material mutations return `409`; local legacy records retain their old behavior. Assert upstream unavailable returns 503 and invalid/upstream failure returns 502.

- [ ] **Step 5: Replace project list/detail data flow**

Inject a client factory/dependency, call `list_projects`, synchronize, and serialize upstream metadata plus local ID. Update project stats to count the current visible TeamCycle shadow rows. Add a shared guard:

```python
def reject_external_write(project: Project) -> None:
    if project.source == "teamcycle":
        raise HTTPException(409, "TeamCycle 项目为只读数据")
```

Apply it before all project, member, and project-secret mutations.

- [ ] **Step 6: Replace requirement list/stats data flow**

For TeamCycle projects, call `list_requirements(project.external_project_id)`, synchronize, and return external fields plus current pipeline/run state. Compute total and dynamic status groups from the validated current result. Keep detail, binding, execution, run, report, and archive endpoints on local requirement IDs.

Add:

```python
def reject_external_requirement_write(req: Requirement) -> None:
    if req.source == "teamcycle":
        raise HTTPException(409, "TeamCycle 需求为只读数据")
```

Apply it to create/update/delete/material mutations without blocking binding or execution endpoints.

- [ ] **Step 7: Run API and workflow regression tests**

Run:

```bash
cd backend
pytest tests/test_teamcycle_sync.py tests/test_projects_api.py tests/test_requirements.py tests/test_requirement_workflow_api.py -q
```

Expected: all selected tests pass, including existing workflow binding and execution tests.

- [ ] **Step 8: Commit**

```bash
git add backend/app/services/teamcycle_sync.py backend/app/routers/projects.py backend/app/routers/requirements.py backend/tests/test_teamcycle_sync.py backend/tests/test_projects_api.py backend/tests/test_requirements.py backend/tests/test_requirement_workflow_api.py
git commit -m "feat: sync TeamCycle projects and requirements"
```

### Task 4: Encrypted Per-User Git Token API

**Files:**
- Create: `backend/app/services/user_git_credentials.py`
- Create: `backend/app/routers/profile.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_profile_api.py`
- Test: `backend/tests/test_user_git_credentials.py`

**Interfaces:**
- Produces: `save_for_user(db, user_id, token) -> UserGitCredential`
- Produces: `get_masked_for_user(db, user_id) -> dict`
- Produces: `get_plaintext_for_user(db, user_id) -> str | None` for future internal use only.
- Produces: authenticated `GET/PUT /api/profile/git-token`.

- [ ] **Step 1: Write failing service/API tests**

Verify plaintext differs from `encrypted_token`, decryption returns the original token, masking exposes only the final four characters, a second PUT replaces rather than inserts, blank and overlong values return 422, GET never includes plaintext/ciphertext, and one user cannot influence another user's credential by adding a user ID to the request.

- [ ] **Step 2: Run tests and confirm failure**

Run: `cd backend && pytest tests/test_user_git_credentials.py tests/test_profile_api.py -q`

Expected: missing service/router failures.

- [ ] **Step 3: Implement credential service**

Reuse `encrypt_secret`, `decrypt_secret`, and `mask_key`. Strip outer whitespace before validation and never log the token. Keep plaintext retrieval out of router imports except for service-level tests.

- [ ] **Step 4: Implement profile router**

Use:

```python
class GitTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=2048)

class GitTokenOut(BaseModel):
    configured: bool
    masked_token: str | None
    updated_at: datetime | None
```

Both endpoints derive `user_id` exclusively from `get_current_user`. Register the router in `main.py`.

- [ ] **Step 5: Run focused tests**

Run: `cd backend && pytest tests/test_user_git_credentials.py tests/test_profile_api.py tests/test_auth_api.py -q`

Expected: all selected tests pass.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/user_git_credentials.py backend/app/routers/profile.py backend/app/main.py backend/tests/test_user_git_credentials.py backend/tests/test_profile_api.py
git commit -m "feat: add encrypted user Git token profile API"
```

### Task 5: Read-Only TeamCycle Project and Requirement UI

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/ProjectsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/pages/ProjectsPage.test.jsx`
- Test: `frontend/src/pages/RequirementsPage.test.jsx`

**Interfaces:**
- Consumes: local `id`, `teamcycle_project_id`, `teamcycle_requirement_id`, `status_name`, and existing workflow action fields.
- Preserves: routes `/projects/:pid/requirements` and existing binding/execution routes.

- [ ] **Step 1: Write failing project-page tests**

Mock `useProject` with TeamCycle records. Assert project name, key, manager, creator, business, and create time render; assert new/edit/delete/member/secret controls are absent; assert entering requirements uses the local `id`.

- [ ] **Step 2: Write failing requirement-page tests**

Mock API results and assert TeamCycle ID, title, manager, and arbitrary `status_name` render. Assert create/edit/delete/material actions are absent, while workflow bind, execute/continue, history, and report actions remain available.

- [ ] **Step 3: Run page tests and confirm failure**

Run:

```bash
cd frontend
npm test -- --run src/pages/ProjectsPage.test.jsx src/pages/RequirementsPage.test.jsx
```

Expected: assertions fail against the editable local UI.

- [ ] **Step 4: Simplify ProjectsPage**

Remove local project mutation/member/secret state and handlers. Keep search, selection, navigation, refresh, and safe stale-content error behavior. Render normalized TeamCycle metadata with semantic labels.

- [ ] **Step 5: Adapt RequirementsPage**

Remove create/edit/delete/material form state and UI. Derive dynamic status filters from returned `status_name`; keep workflow modal, binding, execution, run navigation, and report actions unchanged. When refresh fails, keep the previous `requirements` array and display a retry action.

- [ ] **Step 6: Add focused styles**

Add only metadata grid, status badge fallback, and retry-state styles. Reuse existing cards, tables, buttons, spacing, and color tokens.

- [ ] **Step 7: Run frontend page tests**

Run:

```bash
cd frontend
npm test -- --run src/pages/ProjectsPage.test.jsx src/pages/RequirementsPage.test.jsx
npm run build
```

Expected: tests pass and Vite build succeeds.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/api.js frontend/src/pages/ProjectsPage.jsx frontend/src/pages/RequirementsPage.jsx frontend/src/index.css frontend/src/pages/ProjectsPage.test.jsx frontend/src/pages/RequirementsPage.test.jsx
git commit -m "feat: show read-only TeamCycle projects and requirements"
```

### Task 6: User Menu and Profile Page

**Files:**
- Create: `frontend/src/pages/ProfilePage.jsx`
- Modify: `frontend/src/components/TopBar.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/index.css`
- Test: `frontend/src/components/TopBar.test.jsx`
- Test: `frontend/src/pages/ProfilePage.test.jsx`

**Interfaces:**
- Consumes: `api.getGitTokenProfile()` and `api.updateGitToken(token)`.
- Produces: protected `/profile` page and accessible user dropdown.

- [ ] **Step 1: Write failing TopBar tests**

Assert the menu button has `aria-haspopup="menu"` and toggles `aria-expanded`; menu contains “个人中心” and “退出登录”; Escape and outside click close it; profile navigates to `/profile`; logout calls `api.logout` and redirects to `/login`.

- [ ] **Step 2: Write failing profile tests**

Assert unconfigured/configured states, masked value and update time, password input without prefilled value, disabled save while pending, input clearing after success, refreshed mask, and retained input plus error message after failure.

- [ ] **Step 3: Run tests and confirm failure**

Run:

```bash
cd frontend
npm test -- --run src/components/TopBar.test.jsx src/pages/ProfilePage.test.jsx
```

Expected: missing page/API and old logout-button assertions fail.

- [ ] **Step 4: Add API methods and route**

Add:

```javascript
getGitTokenProfile: () => request("GET", "/profile/git-token"),
updateGitToken: (token) => request("PUT", "/profile/git-token", { body: { token } }),
```

Lazy-load `ProfilePage` and register `/profile` inside `ProtectedRoute`, without `RequireProject`.

- [ ] **Step 5: Implement accessible dropdown**

Use a ref for outside-click detection, document keydown for Escape, a button with the username and arrow, and `role="menu"` / `role="menuitem"` elements. Close before navigation or logout.

- [ ] **Step 6: Implement ProfilePage**

Load `api.me()` and token metadata in parallel. Submit only nonblank new values, use `type="password"` and `autoComplete="new-password"`, clear on success, reload metadata, and show API errors through the existing toast.

- [ ] **Step 7: Add profile/menu styles and run tests**

Run:

```bash
cd frontend
npm test -- --run src/components/TopBar.test.jsx src/pages/ProfilePage.test.jsx
npm run build
```

Expected: tests pass and build succeeds.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/pages/ProfilePage.jsx frontend/src/components/TopBar.jsx frontend/src/App.jsx frontend/src/api.js frontend/src/index.css frontend/src/components/TopBar.test.jsx frontend/src/pages/ProfilePage.test.jsx
git commit -m "feat: add profile Git token settings"
```

### Task 7: Full Regression and Documentation

**Files:**
- Modify: `README.md`
- Create: `docs/superpowers/reports/2026-07-23-teamcycle-project-requirement-profile-git-token-verify.md`

**Interfaces:**
- Verifies all outputs from Tasks 1–6.

- [ ] **Step 1: Document deployment configuration**

Add `TEAMCYCLE_TOKEN` and optional `TEAMCYCLE_URL` to the README environment section. State that the token is server-only and that TeamCycle project/requirement data is read-only.

- [ ] **Step 2: Run the full backend suite**

Run: `cd backend && pytest -q`

Expected: all tests pass.

- [ ] **Step 3: Run the full frontend suite and build**

Run:

```bash
cd frontend
npm test -- --run
npm run build
```

Expected: all tests pass and production build succeeds.

- [ ] **Step 4: Perform secret and placeholder scans**

Run:

```bash
rg -n "11bc5c4ff29844eaad6b5249ac619688|TEAMCYCLE_TOKEN\\s*=\\s*[^<]" backend frontend README.md
rg -n "PLACEHOLDER|implement later|fill in" docs/superpowers/plans/2026-07-23-teamcycle-project-requirement-profile-git-token.md
git diff --check
```

Expected: no hard-coded provided token, no implementation placeholders, and no whitespace errors.

- [ ] **Step 5: Write verification report**

Record commands, exit codes, passed-test counts, build result, known environment constraints, and direct mapping to the eight acceptance criteria in the approved design.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/superpowers/reports/2026-07-23-teamcycle-project-requirement-profile-git-token-verify.md
git commit -m "docs: verify TeamCycle and profile integration"
```
