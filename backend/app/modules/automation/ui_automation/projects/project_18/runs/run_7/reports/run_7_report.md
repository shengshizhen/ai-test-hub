# 创建自主规划agent 调试报告

## 汇总

- 测试计划：创建自主规划agent
- 执行状态：失败
- 用例结果：0/1
- 步骤结果：5/6
- 通过率：0.0%
- 执行耗时：0ms
- 截图/视频/Trace：7/1/0
- 开始时间：2026-08-06T18:08:02.126012+08:00
- 结束时间：2026-08-06T18:10:01.853140+08:00
- 执行人：-

## 用例结果

### 创建自主规划agent

- 状态：失败
- 步骤：5/6
- 最终页面：百融百工 https://www.cybotstar.cn/login
- 脚本：`D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\cases\case_2\generated_scripts\test_agent.py`

| 步骤 | 状态 | 动作 | 说明 | 错误 |
| --- | --- | --- | --- | --- |
| 1 | passed | navigate | 访问 https://www.cybotstar.cn/login | - |
| 2 | passed | fill | 输入登录账号 | - |
| 3 | passed | fill | 输入登录密码 | - |
| 4 | passed | captcha | 识别并填写图形验证码 | - |
| 5 | passed | check | 勾选并同意用户协议 | - |
| 6 | failed | captchaLogin | 点击登录按钮 | 验证码登录失败，2 次提交后仍未进入目标页面 **。最后错误：验证码校验失败，登录页面未发生跳转 |

AI分析：

```json
{
  "post_assertion": {
    "enabled": true,
    "status": "failed",
    "assertion": "页面中存在”自动化创建001“的智能体",
    "reason": "登录失败，未进入工作台页面，后续创建智能体步骤未执行，页面中不存在'自动化创建001'的智能体",
    "evidence": [
      "final_url为https://www.cybotstar.cn/login，未跳转",
      "final_page_text仍为登录页内容，无'自动化创建001'字样",
      "execution_report中第6步'captchaLogin'失败，错误信息为'验证码校验失败，登录页面未发生跳转'"
    ],
    "model": "qwen-plus"
  },
  "failure_analysis": {},
  "logs_tail": "lc(100% - 150px);\\\"><div data-v-726e9ed3=\\\"\\\" class=\\\"field-wrapper\\\"><div data-v-726e9ed3=\\\"\\\" class=\\\"uui-input-wrap uui-input-wrap-large uui-input-text uui-input-wrap-label-left uui-input-wrap-variant-surface\\\"><!----><input class=\\\"uui-input\\\" type=\\\"text\\\" placeholder=\\\"请输入邮箱/手机号\\\" maxlength=\\\"128\\\" autocomplete=\\\"off\\\" spellcheck=\\\"false\\\" value=\\\"bg.br@brgroup.com\\\" style=\\\"\\\"><!----><!----></div></div><!----></div></div><div class=\\\"uui-form-item\\\"><div class=\\\"uui-form-item-label uui-form-item-label-required uui-form-item-label-right\\\" style=\\\"width: 150px;\\\"><label>密码</label></div><div class=\\\"uui-form-item-content has-success\\\" style=\\\"width: calc(100% - 150px);\\\"><div data-v-726e9ed3=\\\"\\\" class=\\\"field-wrapper\\\"><div data-v-726e9ed3=\\\"\\\" class=\\\"password-wrap\\\"><div data-v-726e9ed3=\\\"\\\" class=\\\"uui-input-wrap uui-input-wrap-large uui-input-password uui-input-wrap-label-left uui-input-wrap-variant-surface\\\"><!----><input class=\\\"uui-input\\\" type=\\\"password\\\" placeholder=\\\"请输入密码\\\" maxlength=\\\"20\\\" autocomplete=\\\"current-password\\\" spellcheck=\\\"false\\\" value=\\\"@Brgroup0\\\" style=\\\"\\\"><!----><span class=\\\"uui-input-icon uui-input-icon-button\\\"><i class=\\\"uui-icon\\\"><svg class=\\\"icon\\\" width=\\\"64px\\\" height=\\\"64.00px\\\" viewBox=\\\"0 0 1024 1024\\\" version=\\\"1.1\\\" xmlns=\\\"http://www.w3.org/2000/svg\\\"><path fill=\\\"currentColor\\\" d=\\\"M512 256c81.28 0 165.653333 45.290667 241.386667 120.874667 30.122667 30.037333 56.874667 63.146667 76.629333 93.653333 8.426667 13.013333 15.104 24.853333 19.434667 34.261333l1.28 2.816 1.066666 2.56 0.682667 1.813334-0.704 1.877333c-0.64 1.578667-1.408 3.392-2.325333 5.333333-4.330667 9.429333-11.008 21.269333-19.434667 34.282667a555.989333 555.989333 0 0 1-45.162667 59.797333l62.421334 58.282667C900.202667 610.730667 938.666667 545.685333 938.666667 512c0-40.490667-55.530667-126.208-125.013334-195.541333C723.413333 226.410667 619.605333 170.666667 512 170.666667c-54.293333 0-107.605333 14.186667-158.72 39.829333l67.861333 63.317333C451.456 262.186667 481.941333 256 512 256zM494.421333 342.229333l188.16 175.594667a170.666667\", \"report_file\": \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\runtime_reports\\\\创建自主规划agent_20260806_180804.json\"}], \"artifacts\": {\"screenshots\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\001_navigate.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\002_fill.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\003_fill.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\004_captcha.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\005_check.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\006_failed.png\", \"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\screenshots\\\\007_failure.png\"], \"videos\": [\"D:\\\\code\\\\python\\\\ai-test-hub\\\\backend\\\\app\\\\modules\\\\automation\\\\ui_automation\\\\projects\\\\project_18\\\\runs\\\\run_7\\\\cases\\\\case_2\\\\artifacts\\\\创建自主规划agent\\\\20260806_180804\\\\videos\\\\page@d2388fdccdd33e5e1577eb141ec05374.webm\"], \"traces\": []}}]"
}
```

执行产物：

- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\001_navigate.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\002_fill.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\003_fill.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\004_captcha.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\005_check.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\006_failed.png`
- 截图: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\screenshots\007_failure.png`
- 视频: `D:\code\python\ai-test-hub\backend\app\modules\automation\ui_automation\projects\project_18\runs\run_7\cases\case_2\artifacts\创建自主规划agent\20260806_180804\videos\page@d2388fdccdd33e5e1577eb141ec05374.webm`
