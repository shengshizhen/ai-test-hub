# Real login smoke 调试报告

## 汇总

- 测试计划：Real login smoke
- 执行状态：失败
- 用例结果：0/1
- 步骤结果：0/0
- 通过率：0.0%
- 执行耗时：0ms
- 截图/视频/Trace：0/0/0
- 开始时间：2026-07-29T01:28:35
- 结束时间：2026-07-29T01:28:47.236130+00:00
- 执行人：-

## 用例结果

### Real login smoke

- 状态：失败
- 步骤：0/0
- 最终页面：- 
- 脚本：`D:\code\python\ai-test-hub\temp\ui-real-run2\workspace\ui_automation\projects\project_1\cases\case_1\generated_scripts\test_real_login_smoke.py`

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
  "logs_tail": "[{\"script\": \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py\", \"status\": \"failed\", \"pytest\": {\"returncode\": 1, \"command\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\venv\\\\Scripts\\\\python.exe\", \"-m\", \"pytest\", \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py\", \"-q\", \"-s\", \"--tb=short\"], \"duration_ms\": 10625, \"stdout_tail\": \"F\\n================================== FAILURES ===================================\\n____________________________ test_real_login_smoke ____________________________\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:75: in test_real_login_smoke\\n    with AutomationRuntime(environment, case_name='Real login smoke') as runtime:\\n         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\\n..\\\\..\\\\backend\\\\app\\\\modules\\\\automation\\\\framework\\\\runtime.py:57: in __enter__\\n    self.page.goto(self.environment.base_url, wait_until=\\\"domcontentloaded\\\")\\n..\\\\..\\\\backend\\\\venv\\\\Lib\\\\site-packages\\\\playwright\\\\sync_api\\\\_generated.py:9770: in goto\\n    self._sync(\\n..\\\\..\\\\backend\\\\venv\\\\Lib\\\\site-packages\\\\playwright\\\\_impl\\\\_page.py:560: in goto\\n    return await self._main_frame.goto(**locals_to_params(locals()))\\n           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\\n..\\\\..\\\\backend\\\\venv\\\\Lib\\\\site-packages\\\\playwright\\\\_impl\\\\_frame.py:156: in goto\\n    await self._channel.send(\\n..\\\\..\\\\backend\\\\venv\\\\Lib\\\\site-packages\\\\playwright\\\\_impl\\\\_connection.py:69: in send\\n    return await self._connection.wrap_api_call(\\n..\\\\..\\\\backend\\\\venv\\\\Lib\\\\site-packages\\\\playwright\\\\_impl\\\\_connection.py:563: in wrap_api_call\\n    raise rewrite_error(error, f\\\"{parsed_st['apiName']}: {error}\\\") from None\\nE   playwright._impl._errors.Error: Page.goto: net::ERR_NAME_NOT_RESOLVED at https://example.test/login\\nE   Call log:\\nE     - navigating to \\\"https://example.test/login\\\", waiting until \\\"domcontentloaded\\\"\\n============================== warnings summary ===============================\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:71\\n  D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run2\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_real_login_smoke.py:71: PytestUnknownMarkWarning: Unknown pytest.mark.ui - is this a typo?  You can register custom marks to avoid this warning - for details, see https://docs.pytest.org/en/stable/how-to/mark.html\\n    @pytest.mark.ui\\n\\n-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html\\n=========================== short test summary info ===========================\\nFAILED workspace/ui_automation/projects/project_1/cases/case_1/generated_scripts/test_real_login_smoke.py::test_real_login_smoke\\n1 failed, 1 warning in 8.75s\\n\", \"stderr_tail\": \"\"}, \"reports\": [], \"artifacts\": {\"screenshots\": [], \"videos\": [], \"traces\": []}}]"
}
```

执行产物：
