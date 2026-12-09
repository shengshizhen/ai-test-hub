## ADDED Requirements

### Requirement: 流水线执行视图页面
系统 SHALL 提供流水线执行视图页面（`/pipelines/:id/runs/:runId`），展示单次 Pipeline 运行的完整生命周期；页面 SHALL 以 5 阶段 Tab 组织内容：分析（Analyze）、设计（Design）、执行（Execute）、评估（Evaluate）、归档（Archive）。

#### Scenario: 导航到执行视图
- **WHEN** 用户从 Pipeline 详情页点击某次运行记录
- **THEN** 跳转到 `/pipelines/:id/runs/:runId` 展示执行视图

#### Scenario: 默认 Tab
- **WHEN** 执行视图页面首次加载
- **THEN** 默认选中当前活跃阶段 Tab（首个未完成阶段，或最终阶段）

### Requirement: 阶段状态展示
每个阶段 Tab SHALL 显示阶段图标（pending 灰圈 / running 蓝旋转 / done 绿勾 / failed 红叉）；Tab 标签 SHALL 包含阶段名称 + 状态图标；当前活跃阶段 SHALL 高亮。

#### Scenario: 阶段进行中
- **WHEN** 某阶段正在执行
- **THEN** 该阶段 Tab 显示蓝色旋转图标，其他阶段按各自状态显示

#### Scenario: 全部阶段完成
- **WHEN** 所有 5 阶段均完成
- **THEN** 每个 Tab 显示绿色勾图标

### Requirement: 阶段内容区
每个阶段 Tab 的内容区 SHALL 展示：阶段日志/输出（文本或 Markdown）、阶段产物链接（如设计文档、测试报告）、阶段耗时；内容区 SHALL 在阶段未开始前显示"等待中"占位。

#### Scenario: 查看阶段产物
- **WHEN** 用户切换到"设计"阶段 Tab
- **THEN** 内容区展示设计文档链接和阶段日志

#### Scenario: 阶段实时更新
- **WHEN** 阶段状态在后端发生变化
- **THEN** 前端通过轮询 `GET /api/runs/{run_id}/stages`（5s 间隔）自动更新各阶段状态、日志、产物和耗时

### Requirement: 运行摘要信息
执行视图页面顶部 SHALL 显示运行摘要条：Pipeline 名称、触发人、触发时间、总耗时、最终状态 Badge。

#### Scenario: 摘要信息展示
- **WHEN** 执行视图加载
- **THEN** 顶部显示 Pipeline 名称、触发人、触发时间、耗时、状态标签
