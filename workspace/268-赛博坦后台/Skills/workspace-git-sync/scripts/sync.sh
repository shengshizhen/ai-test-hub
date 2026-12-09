#!/usr/bin/env bash
set -euo pipefail

workspace_git_sync_usage() {
  printf '%s\n' 'Usage: /workspace-git-sync [--dry-run] [--push=true|--push=false|--no-push] [--message TEXT]'
}

workspace_git_sync_main() {
  local dry_run=false
  local push=true
  local message=""

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --dry-run)
        dry_run=true
        shift
        ;;
      --push=false|--no-push)
        push=false
        shift
        ;;
      --push=true)
        push=true
        shift
        ;;
      --message=*)
        message="${1#--message=}"
        shift
        ;;
      --message)
        shift
        if [ "$#" -eq 0 ]; then
          echo "Missing value for --message" >&2
          return 2
        fi
        message="$1"
        shift
        ;;
      --help|-h)
        workspace_git_sync_usage
        return 0
        ;;
      执行|执行一下|同步|同步一下)
        shift
        ;;
      *)
        echo "Unknown argument: $1" >&2
        workspace_git_sync_usage >&2
        return 2
        ;;
    esac
  done

  if [ ! -d ".git" ]; then
    echo "Current directory is not a Git repository root; cannot sync workspace." >&2
    return 1
  fi

  local credential_url=""
  if [ -f ".env" ]; then
    local env_line
    while IFS= read -r env_line || [ -n "$env_line" ]; do
      case "$env_line" in
        WORKSPACE_GIT_URL=*)
          credential_url="${env_line#WORKSPACE_GIT_URL=}"
          credential_url="${credential_url%$'\r'}"
          credential_url="${credential_url%\"}"
          credential_url="${credential_url#\"}"
          break
          ;;
      esac
    done < ".env"
  fi

  if [ -n "$credential_url" ]; then
    if [ "$dry_run" = true ]; then
      echo "WORKSPACE_GIT_URL is set; dry run leaves remote URL unchanged"
    else
      local current_remote
      current_remote=$(git remote get-url origin 2>/dev/null || echo "")
      if [ "$current_remote" != "$credential_url" ]; then
        git remote set-url origin "$credential_url"
        echo "Loaded WORKSPACE_GIT_URL into origin remote"
      else
        echo "Origin remote already matches WORKSPACE_GIT_URL"
      fi
    fi
  else
    echo "WORKSPACE_GIT_URL not set; using existing remote URL"
  fi

  local raw_status
  raw_status=$(git -c core.quotepath=false status --short -- workspace/ 2>/dev/null || true)

  local changes=()
  local added=0
  local modified=0
  local deleted=0
  local line status path

  while IFS= read -r line || [ -n "$line" ]; do
    [ -n "$line" ] || continue
    case "$line" in
      *"workspace/skills/"*|*"workspace/temp/"*) continue ;;
    esac

    status="${line:0:2}"
    path="${line:3}"
    case "$path" in
      workspace/*) ;;
      *) continue ;;
    esac

    changes+=("$line")
    case "$status" in
      "??"|A*|*A) added=$((added + 1)) ;;
      D*|*D) deleted=$((deleted + 1)) ;;
      *) modified=$((modified + 1)) ;;
    esac
  done <<< "$raw_status"

  if [ "${#changes[@]}" -eq 0 ]; then
    echo "workspace has no changes; skipped"
    return 0
  fi

  echo "Added: $added  Modified: $modified  Deleted: $deleted"
  printf '%s\n' "${changes[@]}"

  if [ "$dry_run" = true ]; then
    echo "Dry run; no changes were staged, committed, pushed, or used to change remote URL"
    return 0
  fi

  local add_paths=()
  local rm_paths=()
  for line in "${changes[@]}"; do
    status="${line:0:2}"
    path="${line:3}"
    case "$path" in
      workspace/skills/*|workspace/temp/*) continue ;;
      workspace/*) ;;
      *) continue ;;
    esac

    case "$status" in
      D*|*D) rm_paths+=("$path") ;;
      *) add_paths+=("$path") ;;
    esac
  done

  if [ "${#add_paths[@]}" -gt 0 ]; then
    git add -- "${add_paths[@]}"
  fi
  if [ "${#rm_paths[@]}" -gt 0 ]; then
    git rm -- "${rm_paths[@]}"
  fi

  if [ -z "$message" ]; then
    message=$'feat(workspace): sync workspace files\n\nFiles:\n'
    for line in "${changes[@]}"; do
      message="${message}  ${line}"$'\n'
    done
  fi

  git commit -m "$message"

  if [ "$push" = true ]; then
    git push
  else
    echo "Committed; skipped push because push=false"
  fi
}

workspace_git_sync_main "$@"
workspace_git_sync_status=$?
return "$workspace_git_sync_status" 2>/dev/null || exit "$workspace_git_sync_status"
