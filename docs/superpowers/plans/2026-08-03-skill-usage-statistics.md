# Skill Usage Statistics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Add a system-level “Skill 统计” page below “运行历史” that reports project-scoped Skill calls without changing existing Skill execution semantics.

**Architecture:** Add a skill_invocations persistence model plus a best-effort recorder service. Existing chat, workflow, HAR, and UI entry points call the recorder around their current execution code; read APIs aggregate only projects visible through ProjectMember. The React page loads summary first, then trends/rankings and paginated details.

**Tech Stack:** FastAPI, SQLAlchemy 2 async, Pydantic, React 18, React Router 6, Vitest, Testing Library, CSS/SVG without new dependencies.

## Global Constraints

- Do not change Skill discovery, selection, prompt construction, execution order, retry semantics, result handling, or existing API responses.
- Recording is best-effort: recorder failures are logged and never escape into the caller.
- Every real execution attempt counts once; retries are separate records linked by business_key, attempt_no, and parent_invocation_id.
- Users can query only projects where ProjectMember.user_id equals current_user.id; do not introduce a global administrator role.
- Never persist Authorization, Cookie, Token, passwords, full request bodies, or full model conversations.
- Default reporting window is 30 days; invocation lists use server-side pagination.
- Place the sidebar item directly below “运行历史” and route it to /settings/skill-usage without RequireProject.
- Do not add a chart library; render the trend with accessible SVG/CSS.
- Keep unrelated workspace changes untouched.

## File Map

- Modify backend/app/db/models.py: SkillInvocation ORM model.
- Create backend/app/services/skill_usage_service.py: recorder and redaction.
- Create backend/app/services/skill_usage_query_service.py: filters and aggregations.
- Create backend/app/routers/skill_usage.py and register it in backend/app/main.py.
- Instrument sessions.py, requirement_chat_service.py, runs.py, requirements.py, requirement_workflow_service.py, HAR and UI automation call sites.
- Add backend tests: test_skill_usage_service.py, test_skill_usage_api.py, and focused integration assertions.
- Modify frontend/src/api.js, Sidebar.jsx, App.jsx, index.css.
- Create frontend/src/pages/SkillUsagePage.jsx and SkillUsagePage.test.jsx.

---

### Task 1: Persist Invocations and Add the Recorder

**Files:**
- Modify: backend/app/db/models.py
- Create: backend/app/services/skill_usage_service.py
- Modify: backend/tests/test_db_schema.py
- Create: backend/tests/test_skill_usage_service.py

**Interfaces:**
- Produces SkillInvocation.
- Produces SkillInvocationContext.
- Produces start_invocation(context), finish_success(id, metadata), finish_failure(id, error), finish_cancelled(id, reason), and next_attempt_no(project_id, business_key).

- [ ] **Step 1: Write the failing schema test**

Add a test asserting skill_invocations has these columns: id, invocation_id, project_id, skill_name, skill_version, skill_source, caller_type, invocation_kind, source_module, user_id, session_id, requirement_id, pipeline_run_id, node_run_id, business_key, attempt_no, parent_invocation_id, status, started_at, finished_at, duration_ms, error_type, error_message, metadata. Assert composite indexes on project/time, project/skill/time, project/status/time, and project/source/time.

- [ ] **Step 2: Run the schema test**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_db_schema.py::test_skill_invocations_table_contract -q

Expected: FAIL because the table does not exist.

- [ ] **Step 3: Add SkillInvocation**

Import Index in models.py. Define check constraints for caller_type user/system, invocation_kind explicit/automatic/workflow/internal, and status started/succeeded/failed/cancelled. Add a unique invocation_id, composite indexes, and nullable foreign keys with SET NULL for user/session/requirement/run/node. Map the database column metadata to the Python attribute metadata_json because metadata is reserved by SQLAlchemy.

Use this core shape:

~~~python
class SkillInvocation(Base):
    __tablename__ = "skill_invocations"
    invocation_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    skill_name: Mapped[str] = mapped_column(String(128), nullable=False)
    caller_type: Mapped[str] = mapped_column(String(16), nullable=False)
    invocation_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    source_module: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="started", server_default="started")
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict, nullable=False)
~~~

- [ ] **Step 4: Write recorder tests**

Cover successful finish with duration, failed finish with error type, idempotent second finish, cancellation, next attempt number, nested metadata redaction, and a broken SessionLocal that must not raise to the caller.

- [ ] **Step 5: Run recorder tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_skill_usage_service.py -q

Expected: FAIL because the service does not exist.

- [ ] **Step 6: Implement the recorder**

Define:

~~~python
@dataclass(frozen=True)
class SkillInvocationContext:
    project_id: int
    skill_name: str
    skill_source: str
    caller_type: str
    invocation_kind: str
    source_module: str
    user_id: int | None = None
    session_id: int | None = None
    requirement_id: int | None = None
    pipeline_run_id: int | None = None
    node_run_id: int | None = None
    business_key: str | None = None
    attempt_no: int = 1
    parent_invocation_id: str | None = None
    skill_version: str | None = None
    metadata: dict[str, Any] | None = None
~~~

start_invocation always returns uuid4().hex, even when persistence fails. Finish operations use a conditional update where status is started, calculate duration_ms, merge sanitized metadata, and never raise. Redact keys matching authorization, cookie, token, secret, password, and api_key; truncate errors to 2,000 characters.

- [ ] **Step 7: Run focused tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_db_schema.py::test_skill_invocations_table_contract tests\test_skill_usage_service.py -q

Expected: PASS.

- [ ] **Step 8: Commit Task 1**

~~~powershell
git add backend/app/db/models.py backend/app/services/skill_usage_service.py backend/tests/test_db_schema.py backend/tests/test_skill_usage_service.py
git commit -m "feat: add skill invocation recorder"
~~~

---

### Task 2: Add Permission-Safe Statistics APIs

**Files:**
- Create: backend/app/services/skill_usage_query_service.py
- Create: backend/app/routers/skill_usage.py
- Modify: backend/app/main.py
- Create: backend/tests/test_skill_usage_api.py

**Interfaces:**
- Consumes SkillInvocation.
- Produces GET /api/skill-usage/summary, /trend, /skill-ranking, /project-ranking, /invocations, /invocations/{id}, and /export.

- [ ] **Step 1: Write API tests**

Seed two users, two projects, memberships, and invocations. Assert summary counts only visible projects; requested project IDs are intersected with membership; foreign detail returns 404; default date range excludes old rows; repeated filters work; trend buckets, rankings, pagination, and CSV output are stable.

Expected summary shape:

~~~json
{
  "total_invocations": 3,
  "success_rate": 50.0,
  "failure_count": 1,
  "average_duration_ms": 150,
  "active_skill_count": 2,
  "user_invocations": 2,
  "system_invocations": 1,
  "logical_task_count": 2,
  "retry_count": 1
}
~~~

- [ ] **Step 2: Run API tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_skill_usage_api.py -q

Expected: FAIL with 404 routes.

- [ ] **Step 3: Implement query filters**

Create SkillUsageFilters with visible project IDs, start/end dates, skill names, caller types, invocation kinds, source modules, statuses, and user IDs. visible_project_ids must query ProjectMember by current user. Omitted dates become now minus 30 days through now. Reject start after end with HTTP 422.

- [ ] **Step 4: Implement portable aggregations**

Fetch one bounded row set and aggregate in Python for SQLite/MySQL parity. Bucket trend by hour for up to 48 hours, day for up to 90 days, otherwise week. Implement get_summary, get_trend, get_skill_ranking, get_project_ranking, list_invocations, get_invocation_detail, and iter_export_rows.

- [ ] **Step 5: Implement and register the router**

Use get_current_user on every endpoint. list invocations returns items, page, page_size, total with page_size limited to 100. Detail returns 404 for missing or invisible rows. Export returns UTF-8 BOM CSV. Register skill_usage.router in main.py.

- [ ] **Step 6: Run API tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_skill_usage_api.py -q

Expected: PASS.

- [ ] **Step 7: Commit Task 2**

~~~powershell
git add backend/app/services/skill_usage_query_service.py backend/app/routers/skill_usage.py backend/app/main.py backend/tests/test_skill_usage_api.py
git commit -m "feat: add skill usage statistics api"
~~~

---

### Task 3: Instrument User-Visible Chat Calls

**Files:**
- Modify: backend/app/routers/sessions.py
- Modify: backend/app/services/requirement_chat_service.py
- Modify: backend/tests/test_sessions_api.py
- Modify: backend/tests/test_requirement_chat_api.py

**Interfaces:**
- Consumes the Task 1 recorder.
- Produces explicit normal-chat and automatic requirement-chat invocation rows.

- [ ] **Step 1: Add failing normal-chat tests**

Create a valid example-skill fixture, send /example-skill through the SSE endpoint, and assert one row with project ID, Skill name, caller_type user, invocation_kind explicit, source_module chat, session ID, user ID, and succeeded status. Add a provider-error case that records failed while preserving the existing SSE error contract.

- [ ] **Step 2: Add failing requirement-chat tests**

Mock the requirement router to select one Skill. Assert invocation_kind automatic, source_module requirement_chat, requirement ID, project ID, member user ID, and the same answer payload as before instrumentation.

- [ ] **Step 3: Run focused tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_sessions_api.py -k skill_usage tests\test_requirement_chat_api.py -k skill_usage -q

Expected: FAIL because no invocation rows are written.

- [ ] **Step 4: Instrument sessions.py outside AgentCore**

Retain the ProjectMember from require_project_member. Parse payload.content with the existing parse_skill_command, validate the name against discovered valid Skills, and start recording immediately before core.run. Use project ID, session ID, member user ID, Skill prompt version, caller_type user, invocation_kind explicit, source_module chat, and business_key chat:{session_id}:{user_message_id}.

Finish exactly once on AgentCore done. Finish failed on AgentCore error or the outer generator exception. Guard with a local invocation_finished boolean so stream cleanup cannot update twice. Do not modify AgentCore event shapes.

- [ ] **Step 5: Instrument requirement_chat_service.py**

In stream_message and send_message, start only when selected is not None, immediately before deterministic tool dispatch or model completion. Use caller_type user, invocation_kind automatic, source_module requirement_chat, project ID, requirement ID, and member.user_id. Finish after answer production; fail and re-raise on exception. Do not alter persisted chat messages or SSE events.

- [ ] **Step 6: Run chat regression tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_sessions_api.py tests\test_requirement_chat_api.py -q

Expected: PASS.

- [ ] **Step 7: Commit Task 3**

~~~powershell
git add backend/app/routers/sessions.py backend/app/services/requirement_chat_service.py backend/tests/test_sessions_api.py backend/tests/test_requirement_chat_api.py
git commit -m "feat: track chat skill usage"
~~~

---

### Task 4: Instrument Workflow and Pipeline Calls

**Files:**
- Modify: backend/app/routers/runs.py
- Modify: backend/app/routers/requirements.py
- Modify: backend/app/services/requirement_workflow_service.py
- Modify: backend/tests/test_runs_api.py
- Modify: backend/tests/test_requirement_workflow_api.py
- Modify: backend/tests/test_requirement_workflow_service.py

**Interfaces:**
- Consumes the recorder and next_attempt_no.
- Produces one invocation per concrete workflow-node execution attempt.

- [ ] **Step 1: Add failing workflow tests**

Execute one bound Skill node and assert invocation_kind workflow, source_module pipeline or requirement_workflow, pipeline_run_id, node_run_id, business_key workflow:{run_id}:node:{node_row_id}, and attempt_no 1. Add a retry test that creates attempt 2 without overwriting attempt 1. Add a failed-node test that records failed while preserving the existing node status and response.

- [ ] **Step 2: Run focused tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_runs_api.py -k skill_usage tests\test_requirement_workflow_api.py -k skill_usage tests\test_requirement_workflow_service.py -k skill_usage -q

Expected: FAIL because workflow calls are not recorded.

- [ ] **Step 3: Implement next_attempt_no**

Query max SkillInvocation.attempt_no for project_id and business_key, return max plus one, and return 1 after logging if the query fails.

- [ ] **Step 4: Instrument persisted requirement workflow nodes**

In _execute_node_task, start after run, node, and skill_name are known and before execute_workflow. Use caller_type system, source_module requirement_workflow, pipeline_run_id, node_run_id, requirement_id, and the computed attempt. Finish in the existing success and exception branches without changing node state handling.

- [ ] **Step 5: Instrument direct execution streams**

In runs.py and requirements.py, wrap direct non-persisted execute_workflow paths. Use caller_type user and the ProjectMember user ID. Start and finish per node rather than once for the whole workflow. Avoid duplicate records: persisted background nodes are recorded only by requirement_workflow_service, while direct router streams are recorded only by their router.

- [ ] **Step 6: Run workflow regression tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_runs_api.py tests\test_requirement_workflow_api.py tests\test_requirement_workflow_service.py -q

Expected: PASS.

- [ ] **Step 7: Commit Task 4**

~~~powershell
git add backend/app/services/skill_usage_service.py backend/app/routers/runs.py backend/app/routers/requirements.py backend/app/services/requirement_workflow_service.py backend/tests/test_runs_api.py backend/tests/test_requirement_workflow_api.py backend/tests/test_requirement_workflow_service.py
git commit -m "feat: track workflow skill usage"
~~~

---

### Task 5: Instrument HAR and UI Internal Skills

**Files:**
- Modify: backend/app/modules/automation/services/har_parser.py
- Modify: backend/app/modules/automation/api_router.py
- Modify: backend/app/modules/automation/services/ui_skills.py
- Modify: backend/app/modules/automation/services/ui_execution.py
- Modify: backend/app/modules/automation/ui_router.py
- Modify: backend/app/modules/automation/services/ui_imports.py
- Modify: backend/app/modules/automation/services/ui_state_explorer.py
- Modify: backend/tests/test_automation_api.py
- Modify: backend/tests/test_automation_ui.py

**Interfaces:**
- Produces internal rows for har-interface-parser, web-page-extractor, page-object-builder, ui-test-case-planner, ui-test-script-runner, and ui-test-report-generator.

- [ ] **Step 1: Add failing automation tests**

Mock subprocess execution and assert successful and failed internal calls create rows with caller_type system, invocation_kind internal, skill_source automation, correct project ID, and source_module har or ui_automation. Assert current API responses and stored artifacts remain unchanged.

- [ ] **Step 2: Run focused tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_api.py -k skill_usage tests\test_automation_ui.py -k skill_usage -q

Expected: FAIL because internal Skills are not recorded.

- [ ] **Step 3: Add tracked async wrappers without changing sync helpers**

Keep existing parse_har_file, build_page_object_from_json, extract_web_page_from_html, plan_ui_case, generate_ui_report, and run_script signatures intact. Add async wrappers named parse_har_file_tracked, build_page_object_from_json_tracked, extract_web_page_from_html_tracked, plan_ui_case_tracked, generate_ui_report_tracked, and run_script_tracked.

Use this shared pattern:

~~~python
async def run_tracked_internal_skill(context, operation):
    invocation_id = await start_invocation(context)
    try:
        result = await asyncio.to_thread(operation)
    except Exception as exc:
        await finish_failure(invocation_id, exc)
        raise
    await finish_success(invocation_id)
    return result
~~~

This preserves synchronous helpers for existing callers and moves only async application call sites to the wrappers.

- [ ] **Step 4: Pass project-safe context from call sites**

HAR context uses skill_name har-interface-parser, source_module har, project ID from scenario, and business_key har:scenario:{scenario_id}. UI contexts use concrete Skill names, project IDs from the route/case/run/import, source_module ui_automation, and metadata containing only IDs and filenames. Never include page HTML, credentials, request bodies, or model prompts.

- [ ] **Step 5: Run automation regression tests**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest tests\test_automation_api.py tests\test_automation_ui.py -q

Expected: PASS.

- [ ] **Step 6: Commit Task 5**

~~~powershell
git add backend/app/modules/automation/services/har_parser.py backend/app/modules/automation/api_router.py backend/app/modules/automation/services/ui_skills.py backend/app/modules/automation/services/ui_execution.py backend/app/modules/automation/ui_router.py backend/app/modules/automation/services/ui_imports.py backend/app/modules/automation/services/ui_state_explorer.py backend/tests/test_automation_api.py backend/tests/test_automation_ui.py
git commit -m "feat: track automation skill usage"
~~~

---

### Task 6: Add Frontend API, Route, and Sidebar Entry

**Files:**
- Modify: frontend/src/api.js
- Modify: frontend/src/components/Sidebar.jsx
- Modify: frontend/src/components/Sidebar.test.jsx
- Modify: frontend/src/App.jsx
- Modify: frontend/src/App.test.jsx

**Interfaces:**
- Produces getSkillUsageSummary, getSkillUsageTrend, getSkillUsageSkillRanking, getSkillUsageProjectRanking, listSkillInvocations, getSkillInvocation, and skillUsageExportUrl.
- Produces /settings/skill-usage without RequireProject.

- [ ] **Step 1: Add failing navigation tests**

In Sidebar.test.jsx, assert “Skill 统计” links to /settings/skill-usage and appears after “运行历史”. In App.test.jsx, mock SkillUsagePage and assert /settings/skill-usage renders inside ProtectedRoute with visible projects empty and no selected project.

- [ ] **Step 2: Run navigation tests**

Run: Set-Location frontend; npm test -- --run src/components/Sidebar.test.jsx src/App.test.jsx

Expected: FAIL because the menu and route do not exist.

- [ ] **Step 3: Add query serialization and API methods**

Add a queryString helper that emits repeated URLSearchParams entries for arrays and omits empty values. Extend request to pass AbortSignal as it already accepts signal. Add these methods to api:

~~~javascript
getSkillUsageSummary: (filters, options = {}) =>
  request("GET", "/skill-usage/summary" + queryString(filters), { signal: options.signal }),
getSkillUsageTrend: (filters, options = {}) =>
  request("GET", "/skill-usage/trend" + queryString(filters), { signal: options.signal }),
getSkillUsageSkillRanking: (filters, options = {}) =>
  request("GET", "/skill-usage/skill-ranking" + queryString(filters), { signal: options.signal }),
getSkillUsageProjectRanking: (filters, options = {}) =>
  request("GET", "/skill-usage/project-ranking" + queryString(filters), { signal: options.signal }),
listSkillInvocations: (filters, options = {}) =>
  request("GET", "/skill-usage/invocations" + queryString(filters), { signal: options.signal }),
getSkillInvocation: (id, options = {}) =>
  request("GET", "/skill-usage/invocations/" + id, { signal: options.signal }),
skillUsageExportUrl: (filters) => BASE + "/skill-usage/export" + queryString(filters),
~~~

- [ ] **Step 4: Add sidebar icon and item**

Add a chart-style iconPaths.skillUsage. Insert this item immediately after runHistory:

~~~javascript
{ key: "skillUsage", label: "Skill 统计", to: "/settings/skill-usage", needsProject: false },
~~~

- [ ] **Step 5: Add the protected route**

Lazy-load SkillUsagePage and add a Suspense route under ProtectedRoute only. Do not wrap it with RequireProject.

- [ ] **Step 6: Run navigation tests**

Run: Set-Location frontend; npm test -- --run src/components/Sidebar.test.jsx src/App.test.jsx

Expected: PASS.

- [ ] **Step 7: Commit Task 6**

~~~powershell
git add frontend/src/api.js frontend/src/components/Sidebar.jsx frontend/src/components/Sidebar.test.jsx frontend/src/App.jsx frontend/src/App.test.jsx
git commit -m "feat: add skill statistics navigation"
~~~

---

### Task 7: Build the Skill Statistics Page

**Files:**
- Create: frontend/src/pages/SkillUsagePage.jsx
- Create: frontend/src/pages/SkillUsagePage.test.jsx
- Modify: frontend/src/index.css

**Interfaces:**
- Consumes Task 6 API methods and useProject().projects as the visible project selector source.
- Produces filters, staged loading, summary cards, accessible SVG trend, rankings, paginated table, and detail drawer.

- [ ] **Step 1: Write page tests first**

Mock project context and every Skill usage API method. Assert the heading, five primary metrics, staged loading order, project/status filters, stale-request abort, empty state, error toast, pagination, clicking a Skill ranking to filter, detail drawer open/close, native tooltip text, and export URL.

Core assertions:

~~~javascript
expect(await screen.findByRole("heading", { name: "Skill 调用统计" })).toBeInTheDocument();
expect(screen.getByText("总调用次数")).toBeInTheDocument();
expect(screen.getByText("成功率")).toBeInTheDocument();
expect(api.getSkillUsageSummary).toHaveBeenCalled();
expect(api.listSkillInvocations).toHaveBeenCalled();
~~~

- [ ] **Step 2: Run page tests**

Run: Set-Location frontend; npm test -- --run src/pages/SkillUsagePage.test.jsx

Expected: FAIL because the page does not exist.

- [ ] **Step 3: Implement normalized filter state**

Use one filter object with project_ids, range, skill_names, caller_types, invocation_kinds, source_modules, statuses, and user_ids. Convert range to started_from/started_to ISO strings before requests. Default to all visible project IDs and 30 days.

- [ ] **Step 4: Implement staged and cancellable loading**

Create one AbortController per refresh. Await summary first, then load trend and rankings with Promise.all, then load invocation page 1. Ignore AbortError and show other failures through useToast. Changing filters aborts the previous request set.

- [ ] **Step 5: Implement cards, trend, and rankings**

Reuse StatsCard for total calls, success rate, failures, average duration, and active Skills. Render an accessible SVG polyline with circle title elements for exact bucket values. Ranking rows are buttons; clicking a Skill or project applies that filter and reloads.

Use this trend structure:

~~~jsx
<svg className="skill-usage-trend" role="img" aria-label="Skill 调用趋势">
  <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2" />
  {trend.map((point, index) => (
    <circle key={point.bucket} cx={x(index)} cy={y(point.total)} r="3">
      <title>{point.bucket + "：" + point.total + " 次"}</title>
    </circle>
  ))}
</svg>
~~~

- [ ] **Step 6: Implement table and drawer**

The table shows time, project, Skill, caller, invocation kind, source, status, duration, user, attempt, and action. Use fixed-width cells, one-line ellipsis, and title attributes. Pagination calls the server with page and page_size.

On “查看详情”, load the invocation and render an aside with role complementary and aria-label “Skill 调用详情”. Tabs show basic information, associations, input/output summaries, error, metadata, and retries. Filter sensitive keys again in the UI before rendering defensive JSON.

- [ ] **Step 7: Add responsive CSS**

Add scoped classes skill-usage-page, skill-usage-filter-grid, skill-usage-summary-grid, skill-usage-chart-card, skill-usage-ranking-grid, skill-usage-table, skill-usage-ellipsis, and skill-usage-drawer. Reuse existing variables, form controls, tables, and drawer colors. Below 900px, stack ranking cards and reduce summary columns.

- [ ] **Step 8: Run page tests**

Run: Set-Location frontend; npm test -- --run src/pages/SkillUsagePage.test.jsx

Expected: PASS.

- [ ] **Step 9: Commit Task 7**

~~~powershell
git add frontend/src/pages/SkillUsagePage.jsx frontend/src/pages/SkillUsagePage.test.jsx frontend/src/index.css
git commit -m "feat: build skill usage statistics page"
~~~

---

### Task 8: Cross-Layer Verification and Documentation Alignment

**Files:**
- Verify all files from Tasks 1–7.
- Modify docs/superpowers/specs/2026-08-03-project-skill-usage-statistics-design.md only if implementation reveals a mismatch.

**Interfaces:**
- Produces a verified feature with unchanged existing execution contracts.

- [ ] **Step 1: Run focused backend tests**

Run:

~~~powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_db_schema.py tests\test_skill_usage_service.py tests\test_skill_usage_api.py tests\test_sessions_api.py tests\test_requirement_chat_api.py tests\test_runs_api.py tests\test_requirement_workflow_api.py tests\test_requirement_workflow_service.py tests\test_automation_api.py tests\test_automation_ui.py -q
~~~

Expected: PASS.

- [ ] **Step 2: Run focused frontend tests**

Run: Set-Location frontend; npm test -- --run src/components/Sidebar.test.jsx src/App.test.jsx src/pages/SkillUsagePage.test.jsx

Expected: PASS.

- [ ] **Step 3: Run the frontend build**

Run: Set-Location frontend; npm run build

Expected: Vite exits 0 and produces frontend/dist.

- [ ] **Step 4: Run the full backend suite**

Run: Set-Location backend; .\venv\Scripts\python.exe -m pytest -q

Expected: PASS. Record unrelated pre-existing failures without changing unrelated code.

- [ ] **Step 5: Verify secret redaction end to end**

Seed a failure containing Authorization, Cookie, token, password, secret, and API key values. Query detail and export endpoints and assert the values never appear.

- [ ] **Step 6: Verify existing contracts are unchanged**

Confirm existing chat SSE events, requirement messages, workflow node states, HAR import artifacts, and UI run responses have identical fields and status codes before and after instrumentation.

- [ ] **Step 7: Self-review against the design**

Confirm every design section maps to a task, no placeholder language remains, signatures match across tasks, all users are restricted to member-visible projects, and no global admin role was added.

- [ ] **Step 8: Commit documentation alignment only if needed**

~~~powershell
git add docs/superpowers/specs/2026-08-03-project-skill-usage-statistics-design.md
git commit -m "docs: align skill usage statistics design"
~~~

Skip this commit when the design document did not change.
