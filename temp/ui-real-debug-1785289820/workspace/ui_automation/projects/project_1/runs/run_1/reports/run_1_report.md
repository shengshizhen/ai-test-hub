# Local login smoke 调试报告

## 汇总

- 测试计划：Local login smoke
- 执行状态：执行通过
- 用例结果：1/1
- 步骤结果：1/1
- 通过率：100.0%
- 执行耗时：0ms
- 截图/视频/Trace：1/1/0
- 开始时间：2026-07-29T01:50:21
- 结束时间：2026-07-29T01:50:36.034253+00:00
- 执行人：-

## 用例结果

### Local login smoke

- 状态：通过
- 步骤：1/1
- 最终页面：Login page file:///D:/code/python/ai-test-hub/temp/ui-real-debug-1785289820/login.html
- 脚本：`D:\code\python\ai-test-hub\temp\ui-real-debug-1785289820\workspace\ui_automation\projects\project_1\cases\case_1\generated_scripts\test_local_login_smoke.py`

| 步骤 | 状态 | 动作 | 说明 | 错误 |
| --- | --- | --- | --- | --- |
| 1 | passed | click | Fallback click on submit login | - |

AI分析：

```json
{
  "post_assertion": {
    "enabled": true,
    "status": "skipped",
    "assertion": "Home page is visible",
    "reason": "no AI model config found",
    "evidence": []
  },
  "failure_analysis": {},
  "logs_tail": "[{\"script\": \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py\", \"status\": \"passed\", \"pytest\": {\"returncode\": 0, \"command\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\venv\\\\Scripts\\\\python.exe\", \"-m\", \"pytest\", \"workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py\", \"-q\", \"-s\", \"--tb=short\"], \"duration_ms\": 12813, \"stdout_tail\": \".\\n============================== warnings summary ===============================\\nworkspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py:71\\n  D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\cases\\\\case_1\\\\generated_scripts\\\\test_local_login_smoke.py:71: PytestUnknownMarkWarning: Unknown pytest.mark.ui - is this a typo?  You can register custom marks to avoid this warning - for details, see https://docs.pytest.org/en/stable/how-to/mark.html\\n    @pytest.mark.ui\\n\\n-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html\\n1 passed, 1 warning in 11.27s\\n\", \"stderr_tail\": \"\"}, \"reports\": [{\"case_name\": \"Local login smoke\", \"run_id\": \"20260729_095024\", \"status\": \"passed\", \"started_at\": 1785289824.994646, \"finished_at\": 1785289834.832601, \"duration_ms\": 9837, \"summary\": {\"total_steps\": 1, \"passed_steps\": 1, \"failed_steps\": 0}, \"artifacts\": {\"root\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\", \"screenshots\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\screenshots\", \"videos\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\videos\", \"traces\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\traces\"}, \"steps\": [{\"index\": 1, \"action\": \"click\", \"description\": \"Fallback click on submit login\", \"status\": \"passed\", \"message\": \"\", \"screenshot\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\screenshots\\\\001_click.png\", \"duration_ms\": 852}], \"final_url\": \"file:///D:/code/python/ai-test-hub/temp/ui-real-debug-1785289820/login.html\", \"final_title\": \"Login page\", \"final_page_text\": \"Login\\nHome page\", \"final_page_html\": \"<html><head><title>Login page</title></head>\\n          <body>\\n            <button id=\\\"login\\\">Login</button>\\n            <div id=\\\"home\\\">Home page</div>\\n          \\n        \\n        </body></html>\", \"report_file\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\runtime_reports\\\\Local login smoke_20260729_095024.json\"}], \"artifacts\": {\"screenshots\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\screenshots\\\\001_click.png\"], \"videos\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\temp\\\\ui-real-debug-1785289820\\\\workspace\\\\ui_automation\\\\projects\\\\project_1\\\\runs\\\\run_1\\\\cases\\\\case_1\\\\artifacts\\\\Local_login_smoke\\\\20260729_095024\\\\videos\\\\page@f0b5aa13ba6451c6f872c2bb8c78108b.webm\"], \"traces\": []}}]"
}
```

执行产物：

- 截图: `D:\code\python\ai-test-hub\temp\ui-real-debug-1785289820\workspace\ui_automation\projects\project_1\runs\run_1\cases\case_1\artifacts\Local_login_smoke\20260729_095024\screenshots\001_click.png`
- 视频: `D:\code\python\ai-test-hub\temp\ui-real-debug-1785289820\workspace\ui_automation\projects\project_1\runs\run_1\cases\case_1\artifacts\Local_login_smoke\20260729_095024\videos\page@f0b5aa13ba6451c6f872c2bb8c78108b.webm`
