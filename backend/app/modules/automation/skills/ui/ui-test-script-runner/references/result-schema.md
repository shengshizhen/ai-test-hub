# ui-test-script-runner Result Schema

`run_result.json` is the stable output for the runner.

```json
{
  "schemaVersion": "1.0.0",
  "runner": "ui-test-script-runner",
  "script": "backend/app/modules/automation/ui_automation/generated_cases/.../test_x.py",
  "scripts": [
    "backend/app/modules/automation/ui_automation/generated_cases/.../test_x.py"
  ],
  "plan": "backend/app/modules/automation/ui_automation/test_plans/.../test_plan.json",
  "status": "passed | failed",
  "pytest": {
    "returncode": 0,
    "command": ["python", "-m", "pytest", "..."],
    "duration_ms": 1000,
    "stdout_tail": "...",
    "stderr_tail": "..."
  },
  "executions": [
    {
      "script": "backend/app/modules/automation/ui_automation/generated_cases/.../test_x.py",
      "status": "passed",
      "pytest": {},
      "reports": [],
      "artifacts": {}
    }
  ],
  "environment_overrides": {},
  "reports": [],
  "artifacts": {
    "screenshots": [],
    "videos": [],
    "traces": []
  },
  "post_assertion": {
    "status": "passed | failed | skipped",
    "enabled": true,
    "assertion": "...",
    "reason": "...",
    "evidence": []
  },
  "database": {
    "enabled": false,
    "target": "",
    "record_id": null,
    "status": "skipped | updated | failed",
    "error": ""
  },
  "output_file": "backend/app/modules/automation/ui_automation/script_runs/.../run_result.json"
}
```

Status rules:

- `pytest.returncode != 0` makes the final `status` failed.
- Any failed script makes the final `status` failed.
- `post_assertion.status == failed` makes the final `status` failed.
- `post_assertion.status == skipped` does not fail the run by itself.
