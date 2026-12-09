# TeamCycle Project/Requirement and Profile Git Token Verification

Date: 2026-07-23

Verdict: **PASS**. The final review fix wave closes all eight Important items,
includes every localized Minor item, and leaves no Critical or Important finding
in the independent final diff review. The full backend and frontend suites,
production build, Compose validation, and source-hygiene checks all pass.

## Final review fix wave

### TeamCycle workflow material

TeamCycle shadow requirements now provide a deterministic in-memory textual
snapshot at the workflow service boundary. The snapshot contains the synced
title, manager, status, project IDs, and requirement IDs, but never invents a
filesystem path. Material upload remains read-only.

The end-to-end API regression synchronizes a TeamCycle project and requirement,
binds a pipeline, creates and starts a workflow run, and then checks history,
messages, candidate acceptance, and report state through the local shadow IDs.

### Git credential safety and concurrency

Credential masking is deliberately stricter than a generic suffix mask:

- tokens of length 1–4 are completely masked;
- tokens of length 5 or more reveal only the final four characters.

Service and GET/PUT API regressions cover lengths 1, 4, and 5. Credential saves
use dialect-native atomic upserts: SQLite `ON CONFLICT DO UPDATE` and
MySQL/MariaDB `ON DUPLICATE KEY UPDATE`. Deterministic concurrent first-save,
dialect compilation, one-row, and sequential replacement regressions pass.

### Local and TeamCycle requirement UI

Project and requirement API responses serialize `source`.
`RequirementsPage` now branches on that value:

- TeamCycle data remains externally managed and read-only while retaining local
  workflow actions;
- legacy local projects retain the feature-base create/edit/delete, material,
  status/stage, workflow, history, and report controls.

Route-generation guards discard late responses and stale local save state when
the route project changes. Workflow rows are excluded from legacy stage batches,
and history badges use `workflow_status`.

### Project and profile state

`ProjectContext` distinguishes initial synchronization failure from a successful
empty list, keeps the last good snapshot, exposes retry, ignores superseded
responses, and exposes a separately validated selection.
`ProjectsPage` renders the initial error and retry rather than “no projects.”

Profile metadata begins in an unknown/loading state. Initial failure renders an
inline retry and cannot render “未配置”; only a successful
`configured: false` response may do that. Pending retry and post-save response
races are covered.

### Configuration and route validity

Settings resolve the default environment file as `REPO_ROOT / ".env"`,
independent of process CWD. Tests rebind the settings file to a temporary path,
change CWD to `backend`, and never read or print the repository's real `.env`.
The test bootstrap points global settings to `os.devnull` before importing
configuration, preventing collection-time access to the real root file.

Global project-scoped routes require the selected `projectId` to match
`selectedProject`. A TeamCycle selection is validated directly from the
synchronized list. A persisted selection absent from that list is retained only
when `getProject(projectId)` returns the same ID with `source === "local"`; the
local detail is never appended to the TeamCycle business list. First-user,
cleared-storage, stale-ID, and inaccessible-ID states show project-selection
guidance. Explicit `/projects/:pid/requirements...` direct links remain
available because the project identity is carried by the route itself.

### Legacy pipeline direct-link compatibility

Legacy `/pipelines/:id`, `/pipelines/:id/edit`, and
`/pipelines/:id/runs/:runId` obtain their project identity from
`ProjectContext`, not from the route. They now accept a separately validated
legacy-local selection while keeping TeamCycle projects as the only business
list.

The fallback detail lookup is deliberately narrow:

- it queries only the persisted project ID;
- it accepts only a same-ID `source === "local"` response;
- an unlisted TeamCycle detail cannot be inferred as selected;
- definitive 4xx responses clear the stored ID;
- transient failures preserve the ID and expose retry; and
- a late local detail response cannot overwrite a newer TeamCycle selection.

Guarded-route guidance receives the context synchronization error and presents
the failure text with retry instead of a misleading empty state.

If the TeamCycle list fails on cold start, the provider still checks the project
ID captured at refresh start with `getProject(projectId)`. A same-ID
`source === "local"` result becomes the separately validated selection while
the TeamCycle list remains empty (or retains its last successful snapshot).
Legacy pipeline detail/edit/run routes remain open and show a non-blocking
synchronization warning with retry.

Inaccessible 4xx details, nonlocal details, and mismatched local IDs are not
validated. Request-generation and persisted-ID checks prevent a late cold-start
detail response from overwriting a newer selection.

### Localized review fixes

- Equivalent SQLite/MySQL unique indexes are detected by ordered indexed
  columns, not just index names.
- Exhausted local TeamCycle sync conflicts map to HTTP 503.
- The timeout-only TeamCycle client test closes its internally owned client.
- Top-bar menus and workflow history dialogs implement Escape, focus entry, and
  trigger-focus restoration.
- `ready_to_archive` has a dedicated status label.

## TDD and review evidence

Each Important item began with a focused regression that collected and failed at
the intended assertion. Representative RED tests were:

- TeamCycle sync/bind/create/start/history/report using local IDs;
- 1-, 4-, and 5-character token masking through service and API paths;
- two synchronized concurrent first credential saves;
- TeamCycle and feature-base local requirement page behavior;
- initial project synchronization failure and a superseded-response race;
- initial profile rejection, retry, and pending-retry status;
- root-env loading after changing CWD; and
- stale, absent, and valid selected-project route states.

After the minimal production changes, each focused regression passed. The final
diff reviewer then found three Important edge cases: a transient false
unconfigured profile status, stale save state after a requirement route change,
and collection-time access to the repository env file. A failing assertion was
added for each before the correction. The reviewer rechecked the resulting diff
and reported no remaining Critical or Important findings.

The legacy direct-link follow-up began with 8 assertion-level failures across
provider, route, and guidance tests. Review then added assertion-level REDs for
transient detail failure and an in-flight selection race. A targeted mutation
also proved the unlisted-TeamCycle rejection test catches a loosened source
guard. Focused GREEN completed with 3 files and 30 tests. Independent re-review
found no remaining Critical or Important issue.

The cold-start outage follow-up produced 6 assertion-level failures covering a
valid local detail, inaccessible/nonlocal/mismatched details, a late-selection
race, and non-blocking retry UI. Focused GREEN completed with 2 files and 32
tests.

Implementation commits:

- `0c01b99 fix: restore requirement and project frontend states`
- `914948f fix: harden TeamCycle workflow and Git credentials`

## Final verification results

### Backend

```bash
cd backend
.venv/bin/pytest -q
```

Result: exit `0`; **641 passed, 14 warnings in 179.28s**.

The warnings are non-failing dependency deprecations, synchronous tests carrying
an asyncio marker, SQLAlchemy's cyclic-FK table-sort warning, and
timing-dependent aiosqlite worker threads observing test event loops that have
already closed.

### Frontend

```bash
cd frontend
npm test -- --run
```

Result: exit `0`; **26 test files and 128 tests passed in 7.86s**.

One non-failing React warning is confined to the route-race regression's
synthetic controlled-input transition.

```bash
npm run build
```

Result: exit `0`; Vite transformed **344 modules** and completed the production
build in **5.96s**.

### Docker Compose

```bash
TEAMCYCLE_TOKEN=compose-validation-placeholder \
OPENAI_API_KEY=compose-validation-placeholder \
ANTHROPIC_API_KEY=compose-validation-placeholder \
docker compose --env-file /dev/null config -q
```

Result: exit `0`, no output. Supplying `/dev/null` as the env file prevented
automatic repository `.env` loading, and no expanded secret value was printed.

### Secret, placeholder, and whitespace scans

The tracked-source scan was restricted to application, frontend, README, and
Compose files. It did not open or scan any `.env` file.

```bash
git ls-files -z backend/app frontend/src README.md docker-compose.yml |
  xargs -0 rg -l --pcre2 \
  'sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|TEAMCYCLE_TOKEN[[:space:]]*(?:=|:)[[:space:]]*[A-Za-z0-9]'
```

Result: exit `1`, no output—the expected `rg` no-match result.

The changed implementation-file incomplete-marker scan also returned expected
no-match exit `1` with no output. The plan placeholder scan returned only line
498, where its verification command contains the searched words.

```bash
git diff --check
```

Result: exit `0`, no output.

## Acceptance criteria mapping

1. **Projects come from TeamCycle `project_list`: PASS.** Exact request-envelope,
   normalization, synchronization, visibility, conflict, and router tests pass.
2. **Requirements use the selected project's TeamCycle ID: PASS.** The shadow
   route resolves the selected local project to its external project ID before
   calling `requirement_list`.
3. **Requirements display TeamCycle title, manager, and status: PASS.** Backend
   normalization and frontend arbitrary-status regressions pass.
4. **External project/requirement business data is read-only: PASS.** Backend
   mutation routes return conflict and TeamCycle UI omits business-data mutation
   controls, while legacy local controls are preserved.
5. **TeamCycle requirements retain workflows and reports: PASS.** The full
   sync-to-report API path uses local shadow IDs and an in-memory TeamCycle
   material snapshot.
6. **The top-right menu contains profile and logout: PASS.** Navigation, logout,
   outside click, Escape, and focus semantics pass.
7. **Each user has one encrypted Git token and APIs never expose plaintext:
   PASS.** Atomic dialect-safe upsert, encryption at rest, short-token masking,
   replacement, validation, and cross-user isolation regressions pass.
8. **TeamCycle unavailability preserves local state: PASS.** Backend snapshot
   reconciliation retains shadows/history; frontend state keeps the last good
   snapshot, separately validates legacy local selections, renders explicit
   errors, retries, and rejects stale responses.

## Environment constraints and cleanup

- Verification used the repository's existing `backend/.venv/bin/pytest`.
- TeamCycle tests used mocked transports and dependency overrides; no live token
  or network call was required.
- No real `.env` file was opened, scanned, or printed.
- Backend workflow tests touched tracked workspace fixtures and generated report
  files. Tracked fixtures were restored. Generated artifacts were moved, not
  deleted, to
  `/private/tmp/ai-test-hub-final-fix-artifacts.FAVJ3E`.
