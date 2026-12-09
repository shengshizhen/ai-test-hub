# 智能 UI 元素解析与测试计划质量门禁设计

## 1. 背景

“测试”计划运行失败暴露出一条系统性问题链：登录页账号、密码和验证码输入框被识别为 `BUTTON`，验证码图片未被建模，PageObject 的 `login()` 仅点击账号元素；规划器仍生成可编译计划，执行阶段在导航后因定位器或步骤缺失中断，自愈随后生成完整脚本但需要人工审核，原运行仍然失败；同时 Windows 子进程使用 GBK 解码导致原始异常丢失。

本设计采用完整 C 方案，将质量控制前移到元素解析和测试计划生成，并补充运行前预检、自愈约束和 UTF-8 日志闭环。

## 2. 目标

1. 输入框、图片、勾选框、按钮等元素类型必须优先依据 DOM 原生语义判断。
2. 所有解析元素继续经过人工审核，存在语义冲突时明确显示原因。
3. 测试计划必须覆盖自然语言中的关键步骤，存在阻断项时不能编译或执行。
4. 正式执行前使用无头浏览器验证关键定位器是否存在、唯一、可见和可操作。
5. 自愈只修复有证据支持的定位器或等待条件，不重写安全策略和完整业务流程。
6. Windows、Linux 运行日志统一使用 UTF-8，完整保存 pytest 异常。
7. 账号、密码等敏感值不写入生成脚本和报告，运行时通过变量或密钥注入。

## 3. 非目标

- 不绕过短信验证码、MFA 或滑块验证码。
- 不允许在生产环境启用图形验证码 OCR。
- 不让 AI 自愈自动确认并无限重试登录。
- 不重新设计现有元素管理、测试用例和测试计划页面整体布局。

## 4. 总体架构

```mermaid
flowchart LR
    A[DOM/截图/状态探索] --> B[元素语义归一化]
    B --> C[定位器验证与风险评分]
    C --> D[待审核元素]
    D -->|审核通过| E[PageObject 能力建模]
    E --> F[自然语言步骤解析]
    F --> G[计划覆盖率与阻断校验]
    G -->|通过| H[无头预检]
    G -->|失败| I[待完善计划]
    H -->|通过| J[正式执行]
    H -->|失败| I
    J -->|失败| K[结构化失败分类]
    K --> L[受控自愈建议]
    L -->|人工确认| H
```

## 5. 元素解析质量增强

### 5.1 语义推断优先级

元素类型按以下证据优先级确定：

1. DOM 原生标签和属性：`input`、`textarea`、`select`、`button`、`img`、`input[type=checkbox]`。
2. ARIA 语义：`role`、`aria-label`、`aria-labelledby`。
3. 输入特征：`type=password`、`placeholder`、`autocomplete`、`name`。
4. 可见文本、上下文标签和截图语义。
5. AI 推断只作为补充证据，不得覆盖明确的 DOM 原生语义。

示例规则：

- `input[type=text|email|tel|password]` 必须归一化为 `INPUT`，动作是 `fill`。
- `input[type=checkbox]` 必须归一化为 `CHECKBOX`，动作是 `check` 或 `click`。
- `img`、`canvas` 或具有验证码背景图特征的节点归一化为 `IMAGE`，验证码场景动作是 `screenshot`。
- `button` 或 `role=button` 归一化为 `BUTTON`，动作是 `click`。
- DOM 类型与 AI 类型冲突时，元素进入待审核并记录 `semantic_conflict`。

### 5.2 质量证据

复用 `AutomationUiElement.confidence_details`，不新增数据库字段。保存：

- `dom_type`
- `normalized_type`
- `normalized_action`
- `semantic_evidence`
- `semantic_conflicts`
- `locator_match_count`
- `locator_visible`
- `locator_unique`
- `risk_codes`

所有导入元素仍保存为 `pending_review`。审核页显示风险原因，但正式元素列表不增加置信度列。

### 5.3 登录页能力完整性

识别到登录页面时，生成登录能力清单：

- `username_input`
- `password_input`
- `captcha_image`，仅在页面存在图形验证码时必需
- `captcha_input`，仅在页面存在图形验证码时必需
- `agreement_checkbox`，仅在自然语言要求同意协议时必需
- `login_button`

关键元素缺失时，不生成可调用的 `login()` 公共方法；PageObject 元数据记录 `capability_status=blocked` 和缺失项。

## 6. PageObject 能力建模

PageObject 的 `db_payload.json` 增加兼容字段：

```json
{
  "capabilities": {
    "login": {
      "status": "ready",
      "required_elements": ["username_input", "password_input", "login_button"],
      "optional_elements": ["captcha_image", "captcha_input", "agreement_checkbox"],
      "parameters": ["username", "password"]
    }
  }
}
```

公共方法必须满足：

- 参数声明完整；禁止生成空参数登录方法。
- 方法引用的元素均已审核通过。
- 元素动作和类型兼容。
- 图形验证码通过 `runtime.solve_captcha(...)` 调用，不在 PageObject 或测试脚本中初始化 `ddddocr`。

## 7. 测试计划质量门禁

### 7.1 自然语言步骤拆分

规划器将自然语言转换为有序需求单元，每个单元保存：

- 原始文本
- 目标页面或页面状态
- 动作
- 目标元素语义
- 输入变量
- 是否关键步骤
- 对应计划步骤编号

### 7.2 覆盖率计算

计划元数据增加：

```json
{
  "quality_gate": {
    "status": "passed",
    "coverage_rate": 1.0,
    "critical_step_coverage": 1.0,
    "blocking_issues": [],
    "warnings": []
  }
}
```

执行门槛：

- 所有关键步骤必须覆盖。
- `unresolved_requirements` 为空。
- 方法参数不得为空或缺失。
- 关键元素必须审核通过。
- 元素类型与动作必须兼容。
- 存在验证码登录时，必须同时具备验证码图片和输入框。

任一阻断条件不满足时：

- 用例状态设为 `plan_incomplete`。
- 前端运行和加入测试计划按钮禁用。
- 展示缺失页面、元素、参数和自然语言步骤。
- 编译 API 再次执行相同门禁，不能只依赖前端。

## 8. 运行前无头预检

正式执行前创建预检结果，不产生业务写操作：

1. 使用 `headless=True` 打开起始页面。
2. 加载授权登录态或测试环境变量。
3. 逐个验证关键定位器：存在、唯一、可见、可编辑或可点击。
4. 验证 PageObject 公共方法所需参数已注入。
5. 验证 OCR 环境和域名白名单，但不提交登录表单。
6. 保存预检截图、最终 URL 和阻断原因。

预检结果进入运行日志，状态为 `preflight_passed` 或 `preflight_failed`。预检失败不创建正式执行报告。

## 9. 执行与失败分类

失败分类使用固定错误码：

- `element_missing`
- `element_not_unique`
- `element_not_visible`
- `element_action_mismatch`
- `variable_missing`
- `captcha_policy_rejected`
- `captcha_recognition_failed`
- `navigation_timeout`
- `assertion_failed`
- `application_error`

每个错误包含步骤、页面、定位器候选、截图、URL、异常类型和建议动作。报告不再仅显示“执行失败”。

## 10. 自愈约束

- 第一层自愈使用 `UIElement.backup_locators`。
- 第二层 AI 自愈只能修改失败元素的定位器、等待条件或页面状态判断。
- 保留 `runtime.solve_captcha(...)`，禁止把 OCR 初始化复制到脚本。
- 禁止补造自然语言没有要求的业务步骤。
- 自愈结果先运行无头预检，预检通过后进入 `pending_review`。
- 人工确认后允许重新执行；原运行记录保持不可变。
- 单次运行每个失败步骤最多产生一次自愈建议，登录提交次数受 Runtime 限制。

## 11. 日志与编码

- 所有 Python 子进程显式设置 `encoding="utf-8"` 和 `errors="replace"`。
- Windows 子进程环境设置 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`。
- 分别保存 `stdout`、`stderr`、pytest 返回码和结构化错误。
- 解码异常不能覆盖原始执行状态。
- 页面展示优先使用结构化错误，原始日志可折叠查看。

## 12. 前端交互

### 元素审核

- 显示元素类型、动作、主定位器、备用定位器和语义风险。
- 支持批量审核，但存在 `semantic_conflict` 的元素不能直接批量通过。
- 用户修改类型或动作后重新计算定位器风险。

### 测试用例和测试计划

- 显示“计划质量”：通过、待完善、预检失败。
- 展示关键步骤覆盖率和阻断项。
- 运行按钮禁用时显示具体原因。
- 支持从阻断项跳转到对应页面的待审核元素。

## 13. 数据与迁移

第一阶段不新增数据库字段：

- 元素质量证据写入 `confidence_details`。
- PageObject 能力和计划质量写入 JSON 文件。
- 用例使用现有 `status` 表示 `plan_incomplete`、`preflight_failed`、`planned`。
- 运行预检结果写入现有 `summary`、`logs` 和 `artifacts`。

如后续需要按质量状态高频查询，再单独增加结构化字段和数据库迁移。

## 14. 分期实施

### 第一期：解析和计划质量

- 元素语义归一化。
- 语义冲突审核提示。
- PageObject 能力完整性。
- 自然语言步骤覆盖率。
- 后端编译和执行门禁。

### 第二期：运行前预检

- 无头定位器预检。
- 预检结果和截图。
- 前端阻断展示。

### 第三期：执行和自愈闭环

- 结构化失败分类。
- 自愈范围约束。
- 自愈后预检和人工确认重跑。

### 第四期：日志和安全收尾

- Windows/Linux UTF-8 日志统一。
- 敏感变量运行时注入和报告脱敏。
- 历史计划质量诊断工具。

## 15. 验收场景

以“发布自主规划agent”用例作为回归基线：

1. 登录页账号和密码识别为 `INPUT/fill`。
2. 验证码图片识别为 `IMAGE/screenshot`，验证码框识别为 `INPUT/fill`。
3. 协议勾选框和登录按钮类型正确。
4. 缺少创建智能体页面元素时，计划状态为 `plan_incomplete`，不能运行。
5. 所有相关页面元素审核通过后，12 个自然语言步骤均有映射。
6. 计划通过无头预检后才创建正式运行。
7. 定位器变化时生成受控自愈建议，不在脚本中直接初始化 OCR。
8. pytest 异常在 Windows 和 Linux 中均能完整显示。
9. 账号和密码不出现在生成脚本、报告和普通日志中。

## 16. 测试策略

- 单元测试：元素类型归一化、冲突检测、能力完整性、步骤覆盖率和门禁规则。
- 集成测试：导入登录页、审核元素、构建 PageObject、生成计划、阻止不完整计划执行。
- Playwright 测试：无头预检、备用定位器、OCR 策略校验。
- 回归测试：现有无验证码登录、普通点击输入、状态探索和人工登录态保存流程不受影响。