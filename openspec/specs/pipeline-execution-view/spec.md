# pipeline-execution-view Specification

## Purpose
定义流水线运行执行视图页面（`/pipelines/:id/runs/:runId`）的 UI 行为：顶部运行摘要信息条、水平阶段进度条（替代旧 Tab 视图）、阶段详情区（产物 + 日志）、以及 5 秒轮询实时状态更新。
## Requirements
### Requirement: 流水线执行视图页面
系统 SHALL 提供流水线执行视图页面（`/pipelines/:id/runs/:runId`），展示单次 Pipeline 运行的完整生命周期；页面 SHALL 以水平阶段条（`.pipeline-exec-bar`）替代旧 Tab 视图组织 5 个阶段：分析（Analyze）、设计（Design）、执行（Execute）、评估（Evaluate）、归档（Archive）。

#### Scenario: 导航到执行视图
- **WHEN** 用户从 Pipeline 详情页点击某次运行记录
- **THEN** 跳转到 `/pipelines/:id/runs/:runId` 展示执行视图

#### Scenario: 默认选中阶段
- **WHEN** 执行视图页面首次加载
- **THEN** 默认选中首个未完成阶段（首个 status 非 done/failed 的阶段），若全部完成则选中第一个阶段

### Requirement: 运行摘要信息条
执行视图页面顶部 SHALL 显示运行摘要条（`.run-summary`）：Pipeline 名称、运行编号（`#id`，等宽字体）、触发时间、总耗时、最终状态 Badge。

#### Scenario: 摘要信息展示
- **WHEN** 执行视图加载
- **THEN** 顶部以单行水平排列显示 Pipeline 名称、运行编号、触发时间、耗时、状态标签，格式匹配 `run-summary-row` 布局

### Requirement: 水平阶段进度条
系统 SHALL 以水平阶段进度条展示 5 个阶段，每个阶段渲染为 130px 宽的阶段卡片（`pipeline-exec-bar`），卡片之间以 24px 宽的彩色连接线相连；每个阶段卡片 SHALL 包含阶段图标（来自 STAGE_META 映射）、阶段名称、状态圆点图标。对话型流水线的卡片 SHALL 额外展示扩展状态：pending（灰色）、active（蓝色）、review（黄色）、done（绿色）。评测型流水线的卡片保持旧状态色：pending（灰色）、running（蓝色）、done（绿色）、failed（红色）。

#### Scenario: 对话型阶段卡片颜色
- **WHEN** 对话型流水线阶段状态为 active
- **THEN** 卡片显示蓝色背景 + 蓝色边框，状态圆点 🔵
- **WHEN** 对话型流水线阶段状态为 review
- **THEN** 卡片显示黄色/琥珀色背景 + 黄色边框，状态圆点 🟡
- **WHEN** 对话型流水线阶段状态为 done
- **THEN** 卡片显示绿色背景 + 绿色边框，状态圆点 🟢
- **WHEN** 对话型流水线阶段状态为 pending
- **THEN** 卡片显示灰色背景 + 灰色边框，状态圆点 ⚪

### Requirement: 阶段详情区
选中阶段后，详情区（`.pipeline-exec-detail`）SHALL 按流水线模式和阶段状态条件渲染：对话型流水线 SHALL 按状态渲染 StageStartCard/StageChat/StageReviewPanel/StageSummary；评测型流水线 SHALL 保持现有行为展示阶段名称 + 图标 + 状态文字、开始/结束时间、耗时、产物列表、日志输出。

#### Scenario: 对话型 active 阶段展示聊天界面
- **WHEN** 对话型流水线的选中阶段状态为 active
- **THEN** 详情区展示 StageChat 聊天界面，而非旧 log+artifacts 展示

### Requirement: 阶段状态轮询
系统 SHALL 通过 5 秒间隔轮询 `GET /api/runs/{run_id}/stages` 自动更新各阶段状态、日志、产物和耗时；轮询错误 SHALL 静默处理，不中断用户体验；初始加载完成后 SHALL 自动选中首个未完成阶段。

#### Scenario: 阶段实时更新
- **WHEN** 阶段状态在后端发生变化
- **THEN** 前端在 5 秒内通过轮询自动更新阶段卡片样式和详情区内容

#### Scenario: 加载状态
- **WHEN** 执行视图首次加载 run 数据
- **THEN** 显示"加载中..."文字

#### Scenario: 运行不存在
- **WHEN** run 数据为 null
- **THEN** 显示"运行记录不存在"提示

#### Scenario: 运行不属于当前流水线
- **WHEN** run.pipeline_id 与 URL 中的 id 不匹配
- **THEN** 显示"此运行记录不属于当前流水线"错误

### Requirement: 对话型 Pipeline 执行视图
当流水线的 graph.nodes 包含对话型节点（requirement-analysis/plan-design/case-design/code-analysis/test-execution/regression-test/defect-submit/report-gen）时，PipelineRunPage SHALL 以对话驱动界面渲染：阶段卡片展示扩展状态（pending/active/review/done），下方详情区 SHALL 按阶段状态条件渲染 StageStartCard（pending）、StageChat（active）、StageReviewPanel（review）或 StageSummary（done）。对话型流水线 SHALL NOT 启动后台 execute_run。

#### Scenario: 对话型流水线触发后阶段全部 pending
- **WHEN** 用户触发一条包含对话型节点的流水线
- **THEN** PipelineRunPage 展示 5 个 pending 阶段卡片，选中阶段显示 StageStartCard + "开始此阶段"按钮

#### Scenario: 阶段 active 时展示对话界面
- **WHEN** 用户启动阶段后 RunStage 状态变为 active
- **THEN** 详情区渲染 StageChat 组件（消息列表 + 输入框 + 附件栏 + 子步骤标签页）

#### Scenario: 阶段 review 时展示审核面板
- **WHEN** 用户提交审核后 RunStage 状态变为 review
- **THEN** 详情区渲染 StageReviewPanel（产物预览 + 通过/打回按钮）

#### Scenario: 阶段 done 时展示摘要
- **WHEN** RunStage 状态为 done
- **THEN** 详情区渲染 StageSummary（产物列表 + 耗时 + 对话摘要，只读）

### Requirement: 评测型 Pipeline 执行视图兼容
当流水线的 graph.nodes 仅包含评测型节点（dataset/model/rule/run）时，PipelineRunPage SHALL 保持现有行为：阶段卡片展示旧状态（pending/running/done/failed）、5 秒轮询阶段数据、详情区展示 log + artifacts、后台自动执行 execute_run。

#### Scenario: 评测型流水线保持旧界面
- **WHEN** 用户触发一条仅含评测型节点的流水线
- **THEN** PipelineRunPage 展示旧界面（被动监控），后台 execute_run 自动执行

#### Scenario: 对话型不启动轮询
- **WHEN** PipelineRunPage 检测到对话型流水线（isConversationMode 返回 true）
- **THEN** 系统不启动 5s 轮询（setInterval），状态更新由用户操作事件驱动（start/chat/submit-review/complete/reject 等 API 调用后局部刷新）

#### Scenario: 新旧模式选择逻辑
- **WHEN** PipelineRunPage 加载 run 数据
- **THEN** 系统根据 pipeline.graph.nodes 类型自动选择渲染模式（对话型 vs 评测型）

