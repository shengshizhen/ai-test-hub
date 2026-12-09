# UI PageObject 可读脚本设计

## 目标
生成的 UI 自动化脚本只表达业务步骤，元素定位统一来自元素管理审核通过的数据和 PageObject；自愈不得向脚本注入硬编码 selector。

## 设计
1. 元素管理中 `accepted` 元素按页面生成 PageObject，DOM/定位器语义优先推断 INPUT、IMAGE、CHECKBOX、BUTTON。
2. 测试计划只引用 PageObject 方法或 PageObject 元素；验证码统一编译为 `runtime.solve_captcha(...)`。
3. 登录流程顺序固定为账号、密码、验证码、协议、登录。
4. 自愈只能修改 PageObject 定位器或返回待审核建议；含 `runtime.run_step(..., selector=...)` 的脚本拒绝写入。
5. 自然语言未覆盖的跨页面步骤由质量门禁阻断，不生成猜测脚本。

## 验收
- 脚本中不存在 `selector=`。
- 登录 PageObject 参数包含 username/password。
- 目标用例重新规划后，已覆盖步骤生成直观 PageObject 调用；缺失页面能力明确阻断。
- 真实执行时失败日志能定位到具体业务步骤。