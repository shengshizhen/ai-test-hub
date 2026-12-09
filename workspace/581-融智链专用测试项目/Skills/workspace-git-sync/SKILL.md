---
name: workspace-git-sync
description: Use when syncing changed files under workspace/ to the current Git repository while excluding workspace/skills and workspace/temp.
license: MIT
command-dispatch: tool
command-tool: bash
command-template:
  command: ". workspace/skills/workspace-git-sync/scripts/sync.sh {raw_args}"
  timeout: 120
metadata:
  author: custom
  version: "2.1"
---

# workspace-git-sync

This skill is command-dispatched. When the user runs `/workspace-git-sync`,
the backend calls the `bash` tool directly with `scripts/sync.sh`; it does not
ask the model to read `.env`, `.git/config`, or skill files.

## Arguments

| Argument | Default | Meaning |
| --- | --- | --- |
| `--dry-run` | `false` | Preview workspace changes only. Do not stage, commit, push, or change remote URL. |
| `--push=true` | `true` | Push after a successful commit. |
| `--push=false` | - | Commit without pushing. |
| `--no-push` | - | Same as `--push=false`. |
| `--message TEXT` | auto | Use a custom commit message. |
| `--message=TEXT` | auto | Use a custom commit message. |

## Behavior

- Scans only `workspace/`.
- Excludes `workspace/skills/` and `workspace/temp/`.
- Reads `WORKSPACE_GIT_URL` from repository `.env` with Bash, not the `read` tool.
- Uses an existing Git remote when `WORKSPACE_GIT_URL` is missing.
- In `--dry-run`, prints a summary and file list, then stops without side effects.

## Examples

```text
/workspace-git-sync --dry-run
/workspace-git-sync --push=false
/workspace-git-sync --message "feat(workspace): sync test plan"
```
