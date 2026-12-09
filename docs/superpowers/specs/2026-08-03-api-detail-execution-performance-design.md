# API Detail and Execution Performance Design

## Context

The API asset detail drawer and automation scenario detail page feel slow when opened. The current UI starts several requests at once, but those requests still return large payloads before useful content is available:

- The API asset drawer immediately requests the complete version history.
- The scenario interface list returns full request definitions, debug results, and AI analysis for every interface.
- Scenario run history returns complete logs even when the page only needs a run summary.
- Scenario execution resolves related `ApiAsset` records one interface at a time, producing an N+1 database access pattern. A real 84-step PRE run spent about 9.8 seconds in HTTP requests but about 81 seconds end to end.

## Goals

1. Make API asset and scenario details visibly open before heavy data finishes loading.
2. Reduce first-load response size without removing existing full-detail capabilities.
3. Eliminate per-step asset lookup during scenario execution.
4. Preserve sequential execution, variable extraction, assertions, reports, and existing stored data.
5. Add timing data that separates preparation, HTTP execution, persistence, and total duration.

## Non-Goals

- Parallel execution of scenario steps.
- Distributed caching or Redis.
- Database schema migration.
- Changing report content or variable precedence.
- Redesigning the visual language of the existing application.

## Selected Approach

Use lightweight first responses, lazy heavy-data loading, and bulk backend preloading.

### API Asset Detail

- Open the drawer immediately using the selected list row as provisional data.
- Request the current full asset detail in the background so stale list data is refreshed without blocking the drawer.
- Do not request versions when the drawer opens. Request versions on the first activation of the version-history tab.
- Track detail and version loading independently.
- Ignore responses belonging to an asset that is no longer selected, preventing fast-click races.
- Reuse the already loaded scenario and maintenance-task collections for relationship display.

### Scenario Detail

- Keep scenario metadata, interface rows, environments, and run history independent so one slow request does not block the others.
- Add a lightweight interface-list representation containing table fields and small status metadata only.
- Exclude full `headers`, query/path parameters, Body, assertions, extractors, `debug_result`, and AI analysis from the summary response.
- Add or reuse a single-interface detail endpoint for the assignment/detail drawer. Fetch the full interface only when the user opens it.
- Return run summaries by default. Load full logs only when the user explicitly opens a run/report detail.
- Keep the existing full response mode available for compatibility with callers that still need it.

### Scenario Execution

- Load all scenario interfaces in one ordered query.
- Load all referenced `ApiAsset` rows in one `IN (...)` query and build an in-memory map.
- Bind only genuinely unbound interfaces before execution, then refresh the asset map once if binding created assets.
- Build each effective interface from the in-memory asset map instead of calling `db.get()` for every step.
- Execute steps sequentially to preserve extracted-variable dependencies.
- Accumulate interface status/result mutations in memory and commit once after the run/report records are assembled.
- Keep AI failure analysis behavior unchanged.

### Performance Telemetry

Add non-breaking timing metadata to a run summary:

- `prepare_ms`: interface/asset/environment preparation.
- `request_ms`: sum of interface HTTP elapsed time.
- `persist_ms`: final run/report persistence and commit.
- `total_ms`: complete scenario debug duration.

Timing values are diagnostic metadata and do not affect pass/fail status.

## API Shape

### Interface List

The existing scenario interfaces endpoint accepts a lightweight mode, for example:

```text
GET /api/projects/{project_id}/automation/api/scenarios/{scenario_id}/interfaces?summary=true
```

A summary row includes:

```json
{
  "id": 146,
  "asset_id": 91,
  "asset_version": 1,
  "asset_latest_version": 1,
  "asset_outdated": false,
  "name": "POST /api/example",
  "method": "POST",
  "path": "/api/example",
  "debug_status": "passed",
  "position": 0,
  "created_at": "2026-08-03T08:00:00"
}
```

### Interface Detail

A single-interface endpoint returns the existing full `interface_out` structure:

```text
GET /api/projects/{project_id}/automation/api/interfaces/{interface_id}
```

### Scenario Runs

The existing runs endpoint defaults to summaries and accepts an explicit full mode only where needed:

```text
GET /api/projects/{project_id}/automation/api/scenarios/{scenario_id}/runs?include_logs=false
```

The report/run detail flow remains responsible for loading complete logs.

## Frontend State and Loading

- Drawer visibility is controlled separately from network completion.
- Each heavy section has its own loading state and empty/error state.
- Lazy requests are cached for the currently selected entity during the drawer lifetime.
- Closing or switching selection invalidates the previous request result.
- Existing layout, tabs, buttons, typography, and widths remain the style source of truth.

## Error Handling

- Failure to load versions does not close or block the asset drawer.
- Failure to load a full interface keeps the summary row visible and shows a local retry action in the detail area.
- Failure to load run history does not block scenario metadata or interfaces.
- Scenario execution retains the current persisted failure result behavior.

## Test Strategy

### Backend

- Assert summary interface responses omit heavy fields.
- Assert full single-interface detail still contains all editable fields.
- Assert scenario run summaries omit logs unless explicitly requested.
- Assert execution resolves all bound assets with a bulk query and does not call per-step asset lookup.
- Assert execution order and extracted-variable propagation remain unchanged.
- Assert timing metadata is persisted in run summary.

### Frontend

- Assert the asset drawer opens before versions resolve.
- Assert versions load only after the version tab is selected.
- Assert stale async responses do not replace the currently selected asset.
- Assert scenario rows render from summary responses.
- Assert opening assignment/detail fetches full interface data and shows a local loading state.
- Assert scenario metadata remains visible while interfaces or runs are still loading.

## Acceptance Criteria

- API asset and scenario shells open immediately from existing list data.
- Version history, full interface configuration, and full run logs are not part of initial detail loading.
- An 84-step bound scenario performs one bulk asset query instead of one asset query per step.
- Sequential variable-dependent execution behavior is unchanged.
- Existing API callers can still request full structures.
- Targeted backend/frontend tests and production frontend build pass.
- Measured end-to-end scenario duration moves materially closer to accumulated HTTP request time, with timing metadata identifying the remaining overhead.