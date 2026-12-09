---
name: api-asset-diff-analyzer
description: Use when comparing two versions of an API asset in interface testing maintenance.
---

# API Asset Diff Analyzer

Compare previous and current API asset definitions and return only structured JSON.

## Required Output

```json
{
  "identity_changes": {"method": {"before": "GET", "after": "POST"}},
  "request_schema": {"added": [], "removed": [], "modified": []},
  "response_schema": {"added": [], "removed": [], "modified": []},
  "risk_summary": ["short risk item"]
}
```

## Rules

- Treat `method`, `path`, `url`, and `status` changes as identity changes.
- Treat request changes as likely request parameter/header/body maintenance.
- Treat response changes as likely assertion, extractor, and AI assertion maintenance.
- Do not invent fields that are not visible in the supplied schemas.
