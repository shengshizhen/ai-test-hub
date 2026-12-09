# UI 元素点选采集扩展设计

## 目标

在现有 UI 本地采集器 Chrome/Edge 扩展基础上增加“点选元素”能力。用户在目标业务页面开启点选模式后，点击页面中的一个元素，扩展自动提取该元素、当前页面和定位候选信息，并通过已有采集器令牌保存到元素管理的待审核列表。元素被审核采纳后，才能进入正式元素库，并作为后续 PageObject 封装、业务脚本生成和自愈定位的输入。

## 背景

项目已有最小版本地采集器：

- 元素管理页面可创建项目级本地采集器，并返回一次性令牌。
- 扩展目录位于 `tools/ui-local-collector-extension`。
- 扩展已支持配置平台地址、项目 ID、采集器 ID、令牌、心跳，以及整页 DOM + 可见截图上传。
- 后端已有令牌认证、采集器心跳、采集上传和普通元素导入任务复用链路。
- 当前元素管理中，手工新增元素默认进入待审核；已采纳元素才会被正式列表和脚本封装链路消费。

本次改动在该基础上增加单元素点选，不重新做独立扩展，不改变现有整页采集流程。

## 范围

### 包含

- 扩展 popup 增加“开始点选元素”和“停止点选”入口。
- 扩展向当前活动标签页注入 content script，用于鼠标悬浮高亮和点击捕获。
- 用户点击元素后，扩展提取页面信息和元素信息。
- 后端新增采集器令牌接口，用于保存单个点选元素。
- 保存后的元素进入 `pending_review`，来源标记为 `local_picker`。
- 待审核元素保留足够的定位证据，便于人工确认和后续脚本封装。
- 被采纳后同步项目元素文件，供 PageObject 和脚本生成使用。

### 不包含

- 不自动点击或操作业务页面。
- 不上传 Cookie、LocalStorage、SessionStorage、Authorization Header、账号密码或 MFA 信息。
- 不自动批量扫描页面全部元素。
- 不绕过现有元素审核流程。
- 不改变 UI 用例、测试计划和报告的整体结构。
- 不发布到 Chrome Web Store，仅保留本地“加载已解压扩展程序”的安装方式。

## 用户流程

1. 用户在元素管理中创建或选择本地采集器。
2. 用户将平台地址、项目 ID、采集器 ID 和令牌配置到扩展。
3. 用户在 Chrome/Edge 打开目标业务页面，并完成登录。
4. 用户点击扩展中的“开始点选元素”。
5. 扩展在当前页面显示轻量提示，并在鼠标悬浮元素时显示高亮框。
6. 用户点击目标元素。
7. content script 阻止本次真实点击，采集元素信息并发送给扩展后台。
8. 扩展后台调用后端点选元素接口。
9. 元素管理“待审核”列表出现该元素。
10. 用户采纳后，元素进入正式元素库。
11. 后续 PageObject 和脚本生成只使用已采纳元素。

## 数据采集内容

### 页面信息

- `page_name`：优先使用扩展配置的默认页面名；为空时使用页面标题。
- `page_url`：当前页面 URL。
- `page_title`：当前页面标题。

### 元素基础信息

- `tag`：元素标签名。
- `text`：可见文本，做长度限制。
- `role`：显式 role 或可推断 role。
- `id`
- `class`
- `name`
- `type`
- `placeholder`
- `aria-label`
- `title`
- `alt`
- `href`
- `data-testid`
- `data-test`
- `data-cy`

### 定位候选

扩展生成一组候选定位器，并按稳定性排序：

1. `data-testid` / `data-test` / `data-cy`
2. `id`
3. `aria-label`
4. `name`
5. 稳定 CSS 路径
6. XPath

后端保存主定位器到 `selector` 和 `selector_type`，完整候选列表保存到 `confidence_details.locator_candidates`。

### 语义信息

保存到 `confidence_details.semantic_evidence`：

- `tag`
- `role`
- `input_type`
- `visible_text`
- `accessible_name`
- `normalized_type`
- `normalized_action`
- `rect`

这些字段用于后续 PageObject 封装时判断元素类型，例如 `BUTTON`、`INPUT`、`CHECKBOX`、`IMAGE`，以及默认动作 `click`、`fill`、`check`、`screenshot`。

## 后端设计

### 新增请求模型

新增 collector-token 认证请求模型，例如 `ElementPickerCaptureIn`：

- `page_name`
- `page_url`
- `page_title`
- `name`
- `selector`
- `selector_type`
- `description`
- `locator_candidates`
- `semantic_evidence`
- `raw_attributes`

### 新增接口

新增：

`POST /api/projects/{pid}/automation/ui/local-collectors/{collector_id}/picked-elements`

接口行为：

- 使用现有 `X-Collector-Token` 认证。
- 校验采集器属于当前项目且已启用。
- 创建 `AutomationUiElement`。
- 设置 `source_kind=local_picker`。
- 设置 `review_status=pending_review`。
- 设置 `confidence_score`，优先由定位候选稳定性推导。
- 设置 `confidence_details`，包含定位候选、语义证据、采集器信息和页面标题。
- 更新采集器 `last_capture_at` 和 `last_seen_at`。
- 不立即同步正式项目元素文件，因为待审核元素不应被脚本封装消费。

### 审核后同步

沿用现有审核接口：

- 采纳时设置 `review_status=accepted`。
- 采纳后调用现有同步逻辑，让正式元素文件包含该元素。
- 忽略时设置 `review_status=ignored`，不参与脚本生成。

## 扩展设计

### 文件变化

在 `tools/ui-local-collector-extension` 中扩展现有文件，并新增 content script：

- 修改 `manifest.json`
- 修改 `popup.html`
- 修改 `popup.css`
- 修改 `popup.js`
- 修改 `service-worker.js`
- 新增 `content-picker.js`
- 修改 `README.md`

### Popup 行为

新增按钮：

- `开始点选元素`
- `停止点选`

新增状态提示：

- 当前连接状态。
- 当前页面。
- 点选模式是否开启。
- 最近保存的元素名称和后端元素 ID。

### Content Script 行为

注入后：

- 在页面右上角显示“AI Test Hub 点选模式”提示。
- 鼠标移动时绘制高亮框。
- 点击元素时阻止默认点击和冒泡。
- 按 `Esc` 退出点选模式。
- 抽取元素信息并发送给 service worker。
- 保存成功后展示短暂 toast。
- 保存失败时展示错误提示。

### Service Worker 行为

- 复用现有配置读取和令牌认证。
- 接收 content script 的元素 payload。
- 调用后端 `picked-elements` 接口。
- 将成功或失败结果返回给 content script。
- 保留现有心跳与整页采集能力。

## 元素命名规则

扩展侧生成初始名称，用户可在待审核中修改：

优先级：

1. `aria-label`
2. `placeholder`
3. `title`
4. `alt`
5. 可见文本
6. `name`
7. `id`
8. 标签名 + 序号

示例：

- `登录按钮`
- `用户名输入框`
- `同意协议复选框`
- `验证码图片`

## 脚本封装约束

这是本功能的核心约束：

- 点选保存的元素必须先进入待审核。
- PageObject 生成只消费 `review_status=accepted` 的元素。
- UI 自动化脚本不直接使用扩展采集的临时 selector。
- 脚本中的业务步骤引用 PageObject 中的语义化元素名称。
- `confidence_details.semantic_evidence` 用于推断元素类型和动作。
- 如果待审核元素未采纳，脚本生成不可使用它。

## 安全边界

- 只有用户点击“开始点选元素”后，当前活动页面才会注入脚本。
- 只采集被用户点击的单个元素，不后台扫描页面。
- 不读取或上传浏览器 Cookie、LocalStorage、SessionStorage、账号密码、Authorization Header 或 MFA 信息。
- 对 `input[type=password]` 不采集 value，仅记录其类型和语义。
- 对文本内容做长度限制，避免大段业务数据误上传。
- 采集器令牌仍只存本地扩展配置，后端只保存摘要。
- 后端仍按项目和采集器校验权限。

## 错误处理

- 未配置采集器：popup 提示先配置连接信息。
- 令牌错误：后端返回 403，扩展提示令牌无效或已轮换。
- 非 HTTP/HTTPS 页面：扩展提示不支持系统页面。
- 页面禁止注入：扩展提示当前页面不可点选。
- 定位器生成失败：保存 XPath 兜底，并降低置信度。
- 后端保存失败：页面 toast 显示错误，不影响业务页面状态。

## 测试策略

### 后端

- 正确令牌可保存点选元素，元素状态为 `pending_review`。
- 错误令牌返回 403。
- 跨项目采集器不可保存元素。
- 采集成功更新采集器最后采集时间。
- 采纳后元素进入正式列表并同步项目元素文件。

### 前端

- 元素管理待审核列表能显示 `local_picker` 来源元素。
- 采纳点选元素后，正式元素列表可见。
- 本地采集器抽屉说明中包含点选模式安装/使用提示。

### 扩展

- `manifest.json` 合法。
- `service-worker.js`、`popup.js`、`content-picker.js` 语法合法。
- content script 能生成 CSS selector 和 XPath。
- popup 能启动和停止点选模式。
- 保存元素请求包含页面信息、主定位器、候选定位器和语义证据。

## 验收标准

- 用户安装现有本地采集器扩展后，无需安装第二个扩展即可使用点选元素。
- 用户点击“开始点选元素”后，页面元素可悬浮高亮。
- 用户点击目标元素后，该元素出现在元素管理“待审核”。
- 待审核中可看到元素名称、页面、定位器、来源和置信度。
- 未采纳元素不会进入正式元素列表，不会参与 PageObject 或脚本生成。
- 采纳后元素可参与后续 PageObject 封装和 UI 自动化脚本生成。
- 现有整页采集、上传记录、本地采集器心跳、令牌轮换和删除能力保持可用。
