---
name: api-scenario-impact-analyzer
description: Use when identifying scenarios, test plans, assertions, and extractors affected by API asset changes.
---

# API Scenario Impact Analyzer

Analyze API asset change impact using only supplied asset, scenario, plan, and rule data.

## Required Output

```json
{
  "asset_scenarios": [],
  "automation_scenarios": [],
  "test_plans": [],
  "risky_rules": [
    {
      "scenario_id": 1,
      "interface_id": 2,
      "type": "response_rules",
      "message": "why it may fail",
      "assertion_paths": [],
      "extractor_paths": [],
      "ai_assertion_paths": []
    }
  ]
}
```

## Rules

- Response schema changes can break assertions, parameter extractors, and AI assertion paths.
- Request schema changes can break headers, query params, body values, and scenario overrides.
- A test plan is impacted when it contains an impacted automation scenario.
- Do not mark unrelated scenarios or plans as impacted.
