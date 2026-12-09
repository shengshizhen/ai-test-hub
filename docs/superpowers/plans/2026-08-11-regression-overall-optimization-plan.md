# Regression Overall Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement the phase plans in order. Do not start a later phase until the previous compatibility gate passes.

**Goal:** Optimize the implemented regression module without changing existing data, API URLs, or primary user workflows.

**Architecture:** Stabilize worker execution and transactions first, refactor backend boundaries under contract tests second, and refactor frontend pages and polling under interaction tests third.

**Tech Stack:** FastAPI, SQLAlchemy AsyncSession, React, React Router, pytest, Vitest.

## Global Constraints

- Do not delete, rename, or reinterpret existing database fields.
- Do not change existing `/api/projects/{pid}/automation/regression` URLs.
- Do not require users to re-enter existing regression data.
- Do not modify API testing, intelligent UI, project management, or workflow orchestration behavior.
- Write compatibility tests before moving or changing behavior.
- Do not clean, stage, commit, or overwrite unrelated workspace changes.
- Do not create commits unless the user explicitly requests them.

## Phase Plans

1. `docs/superpowers/plans/2026-08-11-regression-stability-optimization.md`
2. `docs/superpowers/plans/2026-08-11-regression-backend-architecture-optimization.md`
3. `docs/superpowers/plans/2026-08-11-regression-frontend-experience-optimization.md`

## Required Order

```text
Baseline verification
→ Stability optimization
→ Backend architecture optimization
→ Frontend experience optimization
→ Full automated verification
→ Real Agent and Workflow smoke tests
```

## Global Compatibility Gate

```powershell
Set-Location backend
.\venv\Scripts\python.exe -m pytest tests\test_regression_api.py tests\test_regression_task.py tests\test_regression_report.py tests\test_regression_ops.py -q
Set-Location ..\frontend
npm test -- --run
npm run build
```

The implementation is accepted only when existing regression routes, persisted records, status values, task actions, schedules, reports, and operations remain available.
