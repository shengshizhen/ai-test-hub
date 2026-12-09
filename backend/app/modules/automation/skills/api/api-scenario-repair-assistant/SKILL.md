---
name: api-scenario-repair-assistant
description: Use when generating safe repair suggestions for API automation scenario steps after an API asset changes.
---

# API Scenario Repair Assistant

Generate reviewable repair suggestions for affected API scenario interfaces.

## Required Output

Return only JSON:

```json
{
  "suggestions": [
    {
      "id": "stable-id",
      "interface_id": 1,
      "interface_name": "接口名",
      "reason": "why this patch is needed",
      "patch": {
        "headers": {},
        "request_params": {},
        "body": {},
        "assertions": [],
        "parameter_extractors": [],
        "ai_assertion_params": {}
      }
    }
  ]
}
```

## Safety Contract

- Suggestions are not applied automatically.
- Only include fields that need changes.
- Preserve user-authored values unless a path or parameter clearly maps to the new asset definition.
- Prefer minimal patches: fix request params, assertions, extractors, and AI assertion params only.
- If no safe repair exists, return an empty `suggestions` array.
