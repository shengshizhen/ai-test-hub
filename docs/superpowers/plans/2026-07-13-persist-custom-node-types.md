---
change: persist-custom-node-types
design-doc: docs/superpowers/specs/2026-07-13-persist-custom-node-types-design.md
base-ref: 082e5a3a01889873d3822cb33ee50518fdad67fd
archived-with: 2026-07-13-persist-custom-node-types
---
# Persist Custom Node Types Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Persist Pipeline template custom node type definitions so they remain visible after saving and reopening the editor, even when no node of that type is on the canvas.

**Architecture:** Extend the existing Pipeline graph JSON contract with `custom_types`, validate and retain it in the backend Pydantic graph model, and centralize frontend graph serialization/restoration in pure utility functions. `PipelineEditPage` will use those utilities for both create/update saves and edit-page loading while old graphs default to an empty custom type list.

**Tech Stack:** FastAPI, Pydantic v2, pytest, React 18, Vitest, Vite.

## Global Constraints

- Store custom node types inside the existing JSON graph field; do not add a database column or migration.
- Preserve existing `nodes` and `edges` validation and execution behavior.
- Treat a missing `custom_types` field as an empty list for historical templates.
- Persist `id`, `name`, `icon`, `color`, and `pipeline_type` for each custom type.
- Do not create Git commits unless the user explicitly requests them.

archived-with: 2026-07-13-persist-custom-node-types
---

### Task 1: Backend Graph Contract Round Trip

**Files:**
- Modify: `backend/app/routers/pipelines.py:73`
- Modify: `backend/tests/test_pipelines_api.py:50`

**Interfaces:**
- Consumes: Existing `Graph`, `PipelineIn`, and `PipelinePatch` request models.
- Produces: `CustomNodeType` Pydantic model and `Graph.custom_types: list[CustomNodeType]`.

- [x] **Step 1: Add a failing create/read round-trip test**

Add a helper definition to the test and include it in the POST graph:

```python
def _custom_type():
    return {
        "id": "custom-review-123",
        "name": "评审阶段",
        "icon": "📋",
        "color": "#8b5cf6",
        "pipeline_type": "评估流程",
    }
```

Assert both the create response and subsequent detail response contain:

```python
assert response.json()["graph"]["custom_types"] == [_custom_type()]
assert got["graph"]["custom_types"] == [_custom_type()]
```

- [x] **Step 2: Run the test and verify the current model drops the field**

Run:

```powershell
& '.\venv\Scripts\python.exe' -m pytest tests\test_pipelines_api.py::test_save_and_reopen_pipeline -q
```

Working directory: `backend`

Expected: FAIL because `graph.custom_types` is absent from the response.

- [x] **Step 3: Add the validated backend model**

Add before `Graph`:

```python
class CustomNodeType(BaseModel):
    id: str = Field(min_length=8, max_length=160, pattern=r"^custom-")
    name: str = Field(min_length=1, max_length=120)
    icon: str = Field(min_length=1, max_length=32)
    color: str = Field(min_length=1, max_length=32)
    pipeline_type: str = Field(min_length=1, max_length=32)
```

Extend `Graph`:

```python
custom_types: list[CustomNodeType] = Field(default_factory=list)
```

- [x] **Step 4: Add update and legacy compatibility assertions**

Add a test that PATCHes `graph.custom_types` to a different single-item list and verifies GET returns the replacement. Add an assertion to an existing graph-without-custom-types test that the response returns `custom_types == []`.

- [x] **Step 5: Run backend Pipeline API tests**

Run:

```powershell
& '.\venv\Scripts\python.exe' -m pytest tests\test_pipelines_api.py -q
```

Working directory: `backend`

Expected: all tests pass.

archived-with: 2026-07-13-persist-custom-node-types
---

### Task 2: Frontend Graph Serialization Utilities

**Files:**
- Modify: `frontend/src/utils/pipelineNodes.js:1`
- Modify: `frontend/src/utils/pipelineNodes.test.js:1`

**Interfaces:**
- Produces: `createPipelineGraph(nodes, edges, customTypes)` returning `{ nodes, edges, custom_types }`.
- Produces: `getCustomNodeTypes(graph)` returning `graph.custom_types` or `[]`.
- Consumed by: `PipelineEditPage` in Task 3.

- [x] **Step 1: Write failing utility tests**

Import the new functions and add:

```javascript
describe("pipeline graph custom types", () => {
  it("serializes custom types independently of canvas nodes", () => {
    const customTypes = [{
      id: "custom-review-123",
      name: "评审阶段",
      icon: "📋",
      color: "#8b5cf6",
      pipeline_type: "评估流程",
    }];

    expect(createPipelineGraph([], [], customTypes)).toEqual({
      nodes: [],
      edges: [],
      custom_types: customTypes,
    });
  });

  it("restores custom types and supports legacy graphs", () => {
    expect(getCustomNodeTypes({ custom_types: [{ id: "custom-a" }] }))
      .toEqual([{ id: "custom-a" }]);
    expect(getCustomNodeTypes({ nodes: [], edges: [] })).toEqual([]);
    expect(getCustomNodeTypes(null)).toEqual([]);
  });
});
```

- [x] **Step 2: Run the focused test and verify missing exports fail**

Run:

```powershell
npm test -- --run src/utils/pipelineNodes.test.js
```

Working directory: `frontend`

Expected: FAIL because the new utility exports do not exist.

- [x] **Step 3: Implement the minimal pure functions**

Add:

```javascript
export function createPipelineGraph(nodes, edges, customTypes) {
  return { nodes, edges, custom_types: customTypes };
}

export function getCustomNodeTypes(graph) {
  return Array.isArray(graph?.custom_types) ? graph.custom_types : [];
}
```

- [x] **Step 4: Run the focused frontend test**

Run:

```powershell
npm test -- --run src/utils/pipelineNodes.test.js
```

Working directory: `frontend`

Expected: all tests pass.

archived-with: 2026-07-13-persist-custom-node-types
---

### Task 3: Editor Save and Restore Integration

**Files:**
- Modify: `frontend/src/pages/PipelineEditPage.jsx:1`

**Interfaces:**
- Consumes: `createPipelineGraph(nodes, edges, customTypes)` and `getCustomNodeTypes(graph)` from Task 2.
- Produces: Persistent editor behavior for both create and update requests.

- [x] **Step 1: Import the graph utility functions**

Extend the existing `pipelineNodes` import:

```javascript
import {
  createNodeData,
  createPipelineGraph,
  getCustomNodeTypes,
} from "../utils/pipelineNodes";
```

Keep any other existing imports from the module unchanged.

- [x] **Step 2: Restore custom types during detail loading**

Immediately after loading Pipeline metadata, add:

```javascript
setCustomTypes(getCustomNodeTypes(pl.graph));
```

This must execute before rendering the palette and must not derive types from `graph.nodes`.

- [x] **Step 3: Serialize custom types during save**

Replace:

```javascript
const graph = { nodes, edges };
```

with:

```javascript
const graph = createPipelineGraph(nodes, edges, customTypes);
```

Both `createPipeline` and `updatePipeline` continue to receive the same `graph` variable.

- [x] **Step 4: Run focused frontend tests and production build**

Run:

```powershell
npm test -- --run src/utils/pipelineNodes.test.js src/components/NodePalette.test.jsx
npm run build
```

Working directory: `frontend`

Expected: tests pass and Vite build completes successfully.

- [x] **Step 5: Run the combined regression checks**

Run:

```powershell
Set-Location backend
& '.\venv\Scripts\python.exe' -m pytest tests\test_pipelines_api.py -q
Set-Location ..\frontend
npm test -- --run src/utils/pipelineNodes.test.js src/components/NodePalette.test.jsx
npm run build
```

Working directory: repository root

Expected: all targeted tests pass and the production build succeeds.
