# TeamCycle Project Real Response Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `GET /api/projects` accept the real TeamCycle `project_list` response while retaining compatibility with the existing legacy field shape.

**Architecture:** Keep transport validation in `TeamCycleClient` and business-field normalization in `teamcycle_sync`. Add small coercion helpers for login-name manager IDs and integer QA flags, then use real-field-first fallbacks in `_normalize_project_rows`.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, pytest

## Global Constraints

- Prefer `projectDesc`, `processTemplateId`, and `qaStatistics`; retain legacy field fallbacks.
- Preserve strict validation and the existing 502 behavior for malformed rows.
- Store `manager_id` as a string so comma-separated login names are retained.
- Follow test-driven development.

---

### Task 1: Accept the real TeamCycle project row

**Files:**
- Modify: `backend/tests/test_teamcycle_sync.py`
- Modify: `backend/tests/test_projects_api.py`
- Modify: `backend/app/services/teamcycle_sync.py`

**Interfaces:**
- Consumes: `sync_projects(db, user, rows)` and `_normalize_project_rows(rows)`.
- Produces: normalized metadata keys `manager_id: str | None`, `description: str | None`, `template_id: int | None`, and `is_qa: bool | None`.

- [ ] **Step 1: Write the failing synchronization test**

Add a project row matching the real response:

```python
REAL_PROJECT_ROW = {
    "id": 596,
    "projectName": "百语",
    "projectKey": "AIOT",
    "createName": "张战举",
    "createLoginName": "zhanju.zhang",
    "manager": "张战举,王奎鹃",
    "managerId": "zhanju.zhang,kuijuan.wang",
    "projectDesc": "",
    "processTemplateId": 68,
    "createTime": "2026-05-09 14:14:00",
    "projectType": 0,
    "departmented": 0,
    "business": "AaaS",
    "department": "",
    "qaStatistics": 0,
}
```

Assert synchronization succeeds and metadata contains the login-name manager ID, template ID `68`, empty description normalized to `None`, and `is_qa is False`.

- [ ] **Step 2: Run the test and verify RED**

Run:

```bash
cd backend
.venv/bin/pytest -q tests/test_teamcycle_sync.py -k real_project
```

Expected: FAIL because `managerId` is parsed as numeric and real field names are not read.

- [ ] **Step 3: Implement minimal compatible normalization**

Add helpers that:

```python
def _optional_identifier_text(value, label):
    if value is None:
        return None
    if type(value) is int:
        return str(value)
    return _text(value, label, max_length=256, optional=True)

def _boolean_flag(value, label):
    if value in (0, 1) and type(value) is int:
        return bool(value)
    return _boolean(value, label)
```

In `_normalize_project_rows`, prefer the real keys and fall back to legacy keys using explicit key-presence checks so valid falsey values are preserved.

- [ ] **Step 4: Update API fixture and verify GREEN**

Use the real field shape in the `/api/projects` synchronization test and assert a 200 response with correct public fields.

Run:

```bash
cd backend
.venv/bin/pytest -q tests/test_teamcycle_sync.py tests/test_projects_api.py
```

Expected: all selected tests pass.

- [ ] **Step 5: Run full backend regression and commit**

Run:

```bash
cd backend
.venv/bin/pytest -q
```

Expected: all tests pass.

Commit:

```bash
git add backend/app/services/teamcycle_sync.py backend/tests/test_teamcycle_sync.py backend/tests/test_projects_api.py
git commit -m "fix: accept real TeamCycle project fields"
```
