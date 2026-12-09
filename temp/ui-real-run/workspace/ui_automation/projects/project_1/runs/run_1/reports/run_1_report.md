# Real login smoke 调试报告

## 汇总

- 测试计划：Real login smoke
- 执行状态：失败
- 用例结果：0/1
- 步骤结果：0/0
- 通过率：0.0%
- 执行耗时：0ms
- 截图/视频/Trace：0/0/0
- 开始时间：2026-07-28T13:43:15
- 结束时间：2026-07-28T13:43:16.706209+00:00
- 执行人：-

## 用例结果

### Real login smoke

- 状态：失败
- 步骤：0/0
- 最终页面：- 
- 脚本：`D:\code\python\ai-test-hub\temp\ui-real-run\workspace\ui_automation\projects\project_1\cases\case_1\generated_scripts\test_real_login_smoke.py`

| 步骤 | 状态 | 动作 | 说明 | 错误 |
| --- | --- | --- | --- | --- |

AI分析：

```json
{
  "post_assertion": {
    "enabled": true,
    "status": "skipped",
    "assertion": "Home page is visible",
    "reason": "no runtime report found",
    "evidence": []
  },
  "failure_analysis": {},
  "logs_tail": "[{\"script\": \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py\", \"status\": \"failed\", \"pytest\": {\"returncode\": 1, \"command\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\venv\\\\Scripts\\\\python.exe\", \"-m\", \"pytest\", \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py\", \"-q\", \"-s\", \"--tb=short\"], \"duration_ms\": 1055, \"stdout_tail\": \"F\\n================================== FAILURES ===================================\\n____________________________ test_real_login_smoke ____________________________\\n..\\\\..\\\\backend\\\\app\\\\modules\\\\automation\\\\framework\\\\runtime.py:34: in __enter__\\n    from playwright.sync_api import sync_playwright\\nE   ModuleNotFoundError: No module named 'playwright'\\n\\nThe above exception was the direct cause of the following exception:\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:75: in test_real_login_smoke\\n    with AutomationRuntime(environment, case_name='Real login smoke') as runtime:\\n         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\\n..\\\\..\\\\backend\\\\app\\\\modules\\\\automation\\\\framework\\\\runtime.py:36: in __enter__\\n    raise RuntimeError(\\\"Playwright is not installed; install playwright before running UI automation scripts\\\") from exc\\nE   RuntimeError: Playwright is not installed; install playwright before running UI automation scripts\\n============================== warnings summary ===============================\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:71\\n  D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:71: PytestUnknownMarkWarning: Unknown pytest.mark.ui - is this a typo?  You can register custom marks to avoid this warning - for details, see https://docs.pytest.org/en/stable/how-to/mark.html\\n    @pytest.mark.ui\\n\\n-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html\\n=========================== short test summary info ===========================\\nFAILED workspace/ui_automation/projects/project_1/cases/case_1/generated_scripts/test_real_login_smoke.py::test_real_login_smoke\\n1 failed, 1 warning in 0.39s\\n\", \"stderr_tail\": \"\"}, \"reports\": [], \"artifacts\": {\"screenshots\": [], \"videos\": [], \"traces\": []}}]"
}
```

执行产物：
