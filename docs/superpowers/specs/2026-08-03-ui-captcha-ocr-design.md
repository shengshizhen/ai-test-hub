# 智能 UI 受控验证码识别设计

## 目标

在测试、预发布和 UAT 环境中，当自然语言用例明确包含图形验证码登录时，生成简洁的 Playwright 脚本步骤，由运行时调用 `ddddocr` 识别验证码并填写验证码输入框。状态探索继续使用无头浏览器后台渲染。

## 安全边界

- OCR 默认关闭，必须通过服务端环境变量显式启用。
- 仅允许 `test`、`pre`、`uat` 等配置的测试环境。
- 仅允许服务端白名单中的域名。
- 单步骤最多识别 2 次，仅对识别为空或格式无效进行重试，不重复提交登录按钮。
- 短信验证码、MFA、滑块验证码和生产环境不支持自动识别。

## 架构

1. `ui_captcha.py`：封装策略校验、域名校验、`ddddocr` 懒加载和识别结果清洗。
2. `RuntimeEnvironment`：接收计划请求的 `captcha_mode` 和 `captcha_max_attempts`，服务端环境变量仍是最终授权来源。
3. `AutomationRuntime.solve_captcha()`：通过 PageObject 元素和备选定位器获取验证码图片、调用 OCR、填写输入框并记录步骤。
4. `PageObjectPlanCompiler`：把 `captcha` 类型步骤编译成一行 `runtime.solve_captcha(...)`。
5. `ui-test-case-planner`：自然语言包含“验证码/图形验证码”时匹配账号、密码、验证码图片、验证码输入框和登录按钮，按顺序生成登录步骤。
6. `ui-self-healing`：保留验证码策略边界，仅修复元素定位，不删除域名和环境校验。

## 自愈机制

- 运行时优先使用主定位器，失败后依次尝试 `backup_locators`。
- 脚本失败后现有 AI 自愈读取脚本、页面快照、截图和 trace，生成完整修复脚本并要求人工审核。
- 验证码步骤保持简单，不在生成脚本内出现 OCR 初始化、图片处理和重试循环。

## 配置

- `UI_CAPTCHA_OCR_ENABLED=true`
- `UI_CAPTCHA_OCR_ALLOWED_HOSTS=saibotan-pre.100credit.cn`
- `UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS=test,pre,uat`
- `UI_CAPTCHA_OCR_MAX_ATTEMPTS=2`

## 验收标准

- 状态探索仍以 `headless=True` 运行。
- 未开启 OCR、环境不允许或域名不在白名单时明确失败。
- 合法测试环境中能够截取验证码元素、调用 `ddddocr` 并填写验证码输入框。
- 自然语言包含验证码登录时生成 `captcha` 计划步骤和简洁可读脚本。
- 定位器变化时能够使用备选定位器，并保留现有 AI 自愈入口。