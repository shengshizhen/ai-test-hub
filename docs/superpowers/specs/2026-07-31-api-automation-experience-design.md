# API Automation Experience Optimization Design

## Goal

Improve the efficiency of maintaining API assets, scenarios, test plans, and API execution reports without changing existing execution semantics. The work is split into two deliverable phases:

1. Improve detail-page information density, progressive loading, table readability, and report diagnosis.
2. Add consistent batch operations for API assets, scenarios, and test plans.

## Scope

### Phase 1: Detail, loading, table, and report experience

#### API asset detail

- Keep the existing overview and action area visible at the top.
- Split request configuration into five tabs: request parameters, headers, body, assertions, and extractors.
- Load only lightweight interface metadata with the list or initial detail request.
- Fetch tab payloads on first activation and cache them for the current detail session.
- Preserve edits made in one tab while users switch between tabs.

#### Scenario detail loading

- Render the scenario list using lightweight fields only: id, name, status, request count, update time, and any existing summary.
- Selecting a scenario immediately renders its basic information and loading placeholders for detail regions.
- Load scenario detail, execution statistics, and variable preview independently and in parallel.
- Do not block scenario navigation on a slow statistics or variable-preview request.
- Ignore stale responses when the user selects a different scenario before a request finishes.

#### Table readability

- Apply one shared long-text presentation rule to API asset, scenario, and test-plan tables.
- Use fixed or bounded widths for path, body, assertion, error, and other potentially long columns.
- Show a single line with ellipsis in table cells.
- Expose the complete value through the existing tooltip mechanism or the native `title` fallback.
- Keep action columns visible and avoid expanding row height because of long content.

#### API execution report detail

- Organize the report as four tabs: summary, failure analysis, step details, and raw data.
- The summary tab contains total count, pass/fail count, duration, status, and the smallest useful execution context.
- The failure-analysis tab is visible only when failures exist and lists failed steps first with their request identity, assertion or execution reason, and concise error text.
- The step-details tab shows every execution step in order and supports a compact, scan-friendly layout.
- The raw-data tab keeps request/response payloads, logs, and serialized execution data out of the default reading path.
- Deep links or existing report navigation must continue to resolve to the same report id.

### Phase 2: Batch operations

#### Supported resources and actions

| Resource | Batch actions |
| --- | --- |
| API assets | Enable, disable, variableize, add to a plan, delete |
| Scenarios | Enable, disable, variableize, add to a plan, delete |
| Test plans | Enable, disable, delete |

Variableization is only offered when the selected resource type has a supported variableization contract. Adding to a plan opens one target-plan selector and applies that target to all eligible selected items.

#### Interaction model

- List tables provide checkboxes and a selected-count toolbar.
- The toolbar shows only actions valid for the current resource and selection.
- Destructive delete operations require the existing confirmation pattern.
- After completion, the UI presents a concise aggregate result and identifies items that failed.
- The list refreshes only the affected resource data and related lightweight counters.

#### Backend contract

- Use resource-specific batch endpoints with a common request shape:

```json
{
  "ids": [1, 2, 3],
  "action": "enable",
  "target_plan_id": 12
}
```

- `target_plan_id` is required only for the add-to-plan action.
- Return a per-item result so partial failure is explicit:

```json
{
  "succeeded_ids": [1, 3],
  "failed": [
    {
      "id": 2,
      "code": "not_found",
      "message": "Resource no longer exists."
    }
  ]
}
```

- Validate authorization, project ownership, resource eligibility, and target-plan compatibility before each mutation.
- A failure for one id must not roll back successfully processed independent ids.

## Data and Compatibility

- Do not add database columns solely for the UI changes.
- Reuse existing detail and report payloads where possible; introduce narrowly scoped detail fragments only when existing list endpoints include expensive nested data.
- Keep existing single-resource endpoints and legacy list response shapes compatible.
- Preserve current enable/disable meanings and all existing execution/report data.

## Implementation Boundaries

- Frontend changes belong in the API asset page and existing automation workspace pages, with shared display helpers added only when they remove duplication across all three tables.
- Backend changes are limited to API asset, scenario, test plan, and report endpoints that need a lightweight summary, lazy detail fragment, or batch action.
- Do not add unrelated dashboard cards, assignee workflow, priority, or additional maintenance states.

## Acceptance Criteria

### Phase 1

- API request parameters, headers, body, assertions, and extractors are separately navigable and no longer produce a single long detail page.
- Switching a request-detail tab does not refetch an already loaded fragment during the same detail session.
- Scenario lists become usable before scenario details, statistics, and variable previews finish loading.
- Long path, body, assertion, and error cells remain single-line and expose their complete values on hover.
- Reports emphasize status and failures first, retain ordered step diagnostics, and keep raw payloads out of the default view.

### Phase 2

- Each supported list has multi-select and only exposes valid batch actions.
- Batch enable, disable, variableize, add-to-plan, and delete return clear aggregate and per-item results.
- Partial batch failures do not hide successful changes or leave the list stale.
- Existing single-item operations, report routes, and legacy consumers keep working.

## Verification

- Add focused backend tests for lightweight detail endpoints and each batch contract, including partial failures and project-boundary validation.
- Add focused frontend tests for tab state and lazy loading, stale scenario-response handling, truncation/tooltip rendering, report failure ordering, and batch-result feedback.
- Run the affected frontend test files, backend test files, and the frontend production build before declaring the change complete.
