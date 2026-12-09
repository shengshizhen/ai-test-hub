# Local login smoke 调试报告

## 汇总

- 测试计划：Local login smoke
- 执行状态：失败
- 用例结果：0/1
- 步骤结果：0/0
- 通过率：0.0%
- 执行耗时：0ms
- 截图/视频/Trace：1/1/0
- 开始时间：2026-07-29T01:29:36
- 结束时间：2026-07-29T01:29:48.052771+00:00
- 执行人：-

## 用例结果

### Local login smoke

- 状态：失败
- 步骤：0/0
- 最终页面：Login page file:///D:/code/python/ai-test-hub/temp/ui-real-run-local-pass/login.html
- 脚本：`D:\code\python\ai-test-hub\temp\ui-real-run-local-pass\workspace\ui_automation\projects\project_1\cases\case_1\generated_scripts\test_local_login_smoke.py`

| 步骤 | 状态 | 动作 | 说明 | 错误 |
| --- | --- | --- | --- | --- |

AI分析：

```json
{
  "post_assertion": {
    "enabled": false,
    "status": "skipped",
    "assertion": "",
    "reason": "post assertion disabled",
    "evidence": []
  },
  "failure_analysis": {},
  "logs_tail": "[{\"script\": \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py\", \"status\": \"failed\", \"pytest\": {\"returncode\": 1, \"command\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\venv\\\\Scripts\\\\python.exe\", \"-m\", \"pytest\", \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py\", \"-q\", \"-s\", \"--tb=short\"], \"duration_ms\": 10323, \"stdout_tail\": \"F\\n================================== FAILURES ===================================\\n___________________________ test_local_login_smoke ____________________________\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py:77: in test_local_login_smoke\\n    assert False, 'No executable steps generated for this PageObject plan'\\nE   AssertionError: No executable steps generated for this PageObject plan\\nE   assert False\\n============================== warnings summary ===============================\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py:71\\n  D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py:71: PytestUnknownMarkWarning: Unknown pytest.mark.ui - is this a typo?  You can register custom marks to avoid this warning - for details, see https://docs.pytest.org/en/stable/how-to/mark.html\\n    @pytest.mark.ui\\n\\n-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html\\n=========================== short test summary info ===========================\\nFAILED workspace/ui_automation/projects/project_1/cases/case_1/generated_scripts/test_local_login_smoke.py::test_local_login_smoke\\n1 failed, 1 warning in 9.30s\\n\", \"stderr_tail\": \"\"}, \"reports\": [{\"case_name\": \"Local login smoke\", \"run_id\": \"20260729_092938\", \"status\": \"failed\", \"started_at\": 1785288579.0647833, \"finished_at\": 1785288586.539314, \"duration_ms\": 7474, \"summary\": {\"total_steps\": 0, \"passed_steps\": 0, \"failed_steps\": 0}, \"artifacts\": {\"root\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\", \"screenshots\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\\\\screenshots\", \"videos\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\\\\videos\", \"traces\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\\\\traces\"}, \"steps\": [], \"final_url\": \"file:///D:/code/python/ai-test-hub/temp/ui-real-run-local-pass/login.html\", \"final_title\": \"Login page\", \"final_page_text\": \"Login\\nHome page\", \"final_page_html\": \"<!DOCTYPE html><html><head><title>Login page</title></head><body><button id=\\\"login\\\">Login</button><div id=\\\"home\\\">Home page</div></body></html>\", \"report_file\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\runtime_reports\\\\Local login smoke_20260729_092938.json\"}], \"artifacts\": {\"screenshots\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\\\\screenshots\\\\001_failure.png\"], \"videos\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-run-local-pass\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_092938\\\\videos\\\\page@06ca21f8f67c9938250e64bf9b2b4595.webm\"], \"traces\": []}}]"
}
```

执行产物：

- 截图: `D:\code\python\ai-test-hub\temp\ui-real-run-local-pass\workspace\ui_automation\projects\project_1\runs\run_1\cases\case_1\artifacts\Local_login_smoke\20260729_092938\screenshots\001_failure.png`
- 视频: `D:\code\python\ai-test-hub\temp\ui-real-run-local-pass\workspace\ui_automation\projects\project_1\runs\run_1\cases\case_1\artifacts\Local_login_smoke\20260729_092938\videos\page@06ca21f8f67c9938250e64bf9b2b4595.webm`
