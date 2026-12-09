## ADDED Requirements

### Requirement: Pipeline 列表页
系统 SHALL 提供 Pipeline 列表页（`/pipelines`），以卡片网格展示当前项目所有 Pipeline；每个卡片 SHALL 显示 Pipeline 名称、描述摘要、节点数、最近运行状态、更新时间；列表页 SHALL 支持搜索（按名称）和新建 Pipeline 按钮。

#### Scenario: 空列表
- **WHEN** 项目尚无 Pipeline
- **THEN** 显示空状态引导："创建第一个流程"，含新建按钮

#### Scenario: 卡片网格
- **WHEN** 项目存在多个 Pipeline
- **THEN** 以响应式卡片网格展示（≥3 列），每张卡片可点击进入详情

#### Scenario: 搜索过滤
- **WHEN** 用户在搜索框输入 Pipeline 名称关键词
- **THEN** 卡片网格实时过滤，仅显示匹配项

#### Scenario: 新建 Pipeline
- **WHEN** 用户点击"新建 Pipeline"按钮
- **THEN** 跳转到 Pipeline 编辑页创建新画布

### Requirement: Pipeline 详情页
系统 SHALL 提供 Pipeline 详情页（`/pipelines/:id`），展示 Pipeline 元数据（名称、描述、创建/更新时间、节点/连线数）和 DAG 只读可视化；详情页 SHALL 列出该 Pipeline 的历史运行记录（含状态、触发时间、耗时）；详情页 SHALL 提供"编辑"按钮进入画布编辑器和"运行"按钮触发新 run。

#### Scenario: DAG 只读展示
- **WHEN** 用户访问 Pipeline 详情页
- **THEN** 可视化展示 Pipeline 的 DAG 结构（节点 + 连线），不可编辑

#### Scenario: 历史运行列表
- **WHEN** Pipeline 有多次运行历史
- **THEN** 详情页以列表展示每次运行的状态、触发时间、耗时，点击可进入执行视图

#### Scenario: 触发运行
- **WHEN** 用户点击"运行"按钮
- **THEN** 系统触发 Pipeline run 并跳转到执行视图

#### Scenario: 进入编辑
- **WHEN** 用户点击"编辑"按钮
- **THEN** 跳转到 `/pipelines/:id/edit` 画布编辑器

### Requirement: Pipeline 编辑页（画布编辑器）
系统 SHALL 提供 Pipeline 编辑页（`/pipelines/:id/edit`），使用 React Flow 提供可视化画布编辑器；画布 SHALL 支持拖拽添加 dataset/model/rule/run 四类节点、节点间有向连线、节点配置编辑（侧边面板）、画布保存；编辑页 SHALL 提供"保存"和"返回详情"按钮。

#### Scenario: 画布编辑
- **WHEN** 用户在画布上拖拽添加节点并连线
- **THEN** 画布实时显示节点和连线，可拖拽调整节点位置

#### Scenario: 节点配置
- **WHEN** 用户点击画布上的节点
- **THEN** 打开侧边配置面板，可编辑节点属性（名称、引用的 TestSuite/ModelConfig 等）

#### Scenario: 保存画布
- **WHEN** 用户点击"保存"按钮
- **THEN** 系统持久化画布图结构到后端，显示保存成功 Toast

#### Scenario: 新建画布
- **WHEN** 用户访问 `/pipelines/new`（无 id）
- **THEN** 打开空白画布编辑器，保存后创建新 Pipeline 并跳转到详情页
