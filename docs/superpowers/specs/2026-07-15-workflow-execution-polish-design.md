# Workflow Execution Polish Design

## Goal

Complete the workspace directory lifecycle and make requirement workflow execution easier to scan and operate, with a Vibeflow-inspired node conversation drawer and message actions.

## Workspace Directory Lifecycle

Workspace paths use readable mapped names plus stable database IDs so duplicate or renamed records cannot collide:

```text
workspace/projects/<project-name>-<project-id>/
  <requirement-date>/<requirement-title>-<requirement-id>/
    运行-<run-id>/<node-name>-<node-id>/
```

Creating a project creates the project directory. Creating a requirement creates its dated requirement directory. Creating a workflow run creates every business-node directory before returning the run. Start and End remain virtual and do not receive directories. Directory creation is idempotent and uses the existing workspace path guard and sanitized mapped names.

## Workflow Status UI

The node rail keeps its horizontal layout but strengthens state communication with four signals: a status marker, state-specific background and border, explicit Chinese status text, and connector progress. Running nodes use restrained motion; ready nodes emphasize the action; review nodes use amber; passed nodes use green with a check; failed nodes use red; locked nodes stay neutral. Selection remains distinct from execution state through an outer focus ring.

## Node Conversation Drawer

The right drawer follows a quiet Vibeflow-style conversation layout: compact node-aware header, full-width scrolling message stream, user bubbles, unframed assistant Markdown responses, and a sticky composer. Assistant responses have a three-dot menu in their top-right corner with:

- Copy: writes the complete Markdown source to the clipboard.
- Regenerate: preserves the selected response and appends a new assistant candidate generated from that response and the current node conversation context.
- Adopt: copies that assistant response into the editable node report using the existing adoption contract.

The menu is keyboard accessible, closes after selection or outside click, and clearly marks the adopted response. Read-only legacy responses allow copying but not regeneration or adoption.

## Backend Regeneration

A message-level regeneration endpoint validates project, requirement, run, node ownership, assistant role, and review state. It moves the node to running, constructs context from persisted node messages plus an explicit regeneration instruction referencing the selected response, and schedules the existing node executor. The executor appends a new assistant message and returns the node to review without deleting or overwriting earlier messages.

## Error Handling And Compatibility

Directory creation failures return a clear workspace error. Regeneration requests in invalid states return 409; foreign or missing messages do not leak resource existence. Existing workflow runs and synthetic legacy messages remain readable. Existing report adoption, editing, approval, download, and archive behavior is unchanged.

## Verification

Backend tests cover project/requirement/run directory creation and message regeneration lifecycle. Frontend tests cover state labels/classes, three-dot menu actions, copying, regeneration, and adoption. The relevant backend suites, full frontend tests, production build, and `git diff --check` must pass.
