# TeamCycle Unassigned Version Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow TeamCycle requirements with `versionId=-1` to load as unassigned versions without weakening other ID validation.

**Architecture:** Add a focused version-ID normalizer in `teamcycle_sync` that maps only the documented `-1` sentinel to `None` and delegates all other values to the existing strict numeric-ID validator. Keep database and API fields nullable.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, pytest

## Global Constraints

- Only `-1` is accepted as the unassigned-version sentinel.
- Other invalid non-positive values remain rejected.
- Follow RED-GREEN TDD and preserve pagination behavior.

---

### Task 1: Normalize the unassigned version sentinel

**Files:**
- Modify: `backend/tests/test_teamcycle_sync.py`
- Modify: `backend/tests/test_requirements.py`
- Modify: `backend/app/services/teamcycle_sync.py`

**Interfaces:**
- Consumes: TeamCycle `row["versionId"]`.
- Produces: `version_id: str | None` for requirement shadow synchronization.

- [ ] Add a failing test with `versionId=-1` and assert `external_version_id is None`.
- [ ] Run the focused test and confirm it fails in `_numeric_id`.
- [ ] Add `_optional_version_id` that maps exactly `-1` to `None` and otherwise calls `_numeric_id`.
- [ ] Add invalid `0` and `-2` assertions to preserve strict validation.
- [ ] Run synchronization and requirements API tests.
- [ ] Run the complete backend test suite and commit.
