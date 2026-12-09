---
status: approved
feature: requirement-type-materials
date: 2026-07-10
---

# Requirement Type Materials Design

## Goal

Projects enter the requirement list as the main requirement-management surface. Creating a requirement must distinguish between functional requirements and API requirements, and each type must collect the correct source material.

## User-Facing Behavior

- Project list rows keep a clear entry point into `/projects/:pid/requirements`.
- Requirement creation and editing expose a type selector with two values:
  - `功能需求`
  - `接口需求`
- `功能需求` requires uploading a PRD document file. The app stores the uploaded document metadata on the requirement record.
- `接口需求` requires entering a `commit ID` text value. The app stores the commit ID directly on the requirement record.
- The requirement table shows the requirement type and a concise material summary.

## Data Model

Extend `requirements` with:

- `type`: string enum, default `功能需求`
- `prd_filename`: nullable text, used for functional requirements
- `commit_id`: nullable text, used for API requirements

Validation keeps the fields type-specific:

- Functional requirements must have `prd_filename`.
- API requirements must have `commit_id`.
- The irrelevant material field is cleared on create/update.

## API

The existing JSON requirement CRUD endpoints remain in place. `RequirementIn`, `RequirementUpdate`, and `RequirementOut` include the new fields. File content upload is represented by front-end file selection and filename metadata in the current requirement record; a separate binary storage endpoint is intentionally out of scope for this small change.

## Testing

- Backend tests cover creating both requirement types, validation failures, response serialization, and partial updates.
- Schema tests cover the new columns.
- Frontend build verifies the React changes compile.
