# pipeline-navigation Specification

## Purpose
定义流程编排的导航结构：Pipeline 列表页（`/pipelines`）使用表格视图替代旧卡片网格、统计卡片行、流程类型筛选器、新建模版模态框；Pipeline 详情页（`/pipelines/:id`）使用只读 DAG + 元数据展示；Pipeline 编辑页（`/pipelines/:id/edit`）使用面板 + 画布 DAG 编辑器布局。
## Requirements
### Requirement: Pipeline 列表页
系统 SHALL 提供 Pipeline 列表页（`/pipelines`），以表格视图展示当前项目所有 Pipeline 模板；列表页 SHALL 包含：统计卡片行（`.stats-row`）、流程类型筛选按钮栏、数据表格（`.project-table-container`）、新建模版按钮和模态框。

#### Scenario: 统计卡片行
- **WHEN** 列表页加载
- **THEN** 顶部显示 4+ 张统计卡片（`.stat-card`）：模版总数、总节点数、总连线数、流程类型数，每张卡片含 `label`、`value`、`sub` 三层信息

#### Scenario: 流程类型筛选
- **WHEN** 列表页渲染筛选按钮栏
- **THEN** 显示筛选按钮：全部、分析流程（`#8b5cf6`）、设计流程（`#3b82f6`）、执行流程（`#10b981`）、评估流程（`#f59e0b`）、归档流程（`#6b7280`）；点击按钮筛选表格数据

#### Scenario: 数据表格
- **WHEN** 项目存在 Pipeline 数据
- **THEN** 以 CSS Grid 表格展示（`grid-template-columns: 1.2fr 100px 1fr 80px 100px 160px`），列：模版名称（含 🔀 图标）、类型（彩色标签）、描述、节点数、创建时间、操作按钮

#### Scenario: 操作按钮
- **WHEN** 表格渲染每行操作列
- **THEN** 显示"✏ 编辑"（btn-primary btn-sm）+ "查看"（btn-outline btn-sm）按钮

#### Scenario: 空列表
- **WHEN** 项目尚无 Pipeline
- **THEN** 表格区域显示空状态，仍可点击"新建模版"创建

#### Scenario: 新建模版模态框
- **WHEN** 用户点击"新建模版"按钮
- **THEN** 弹出模态框（`.modal-mask` + `.modal`），包含模版名称输入框、流程类型下拉选择（分析流程/设计流程/执行流程/评估流程/归档流程）、描述输入框、取消和创建按钮

#### Scenario: 创建模版
- **WHEN** 用户填写名称和类型后点击"创建"
- **THEN** 调用 `createPipeline` API（含 `pipeline_type`），创建成功后跳转到新 Pipeline 的编辑页

### Requirement: Pipeline 详情页
系统 SHALL 提供 Pipeline 详情页（`/pipelines/:id`），以只读 DAG 可视化（WorkflowDAG `readOnly=true`）展示 Pipeline 的节点和连线结构；详情页 SHALL 显示面包屑导航、Pipeline 名称、元数据行（节点数、连线数、流程类型）、"✏ 编辑"按钮和"← 返回列表"按钮。

#### Scenario: 只读 DAG 展示
- **WHEN** 用户访问 Pipeline 详情页
- **THEN** WorkflowDAG 以只读模式渲染所有节点（含类型颜色、图标、名称、Skill 绑定）和有向连线（SVG Bezier 曲线），无端口交互、无删除按钮

#### Scenario: 元数据展示
- **WHEN** 详情页加载 Pipeline 数据
- **THEN** 显示面包屑"首页 > 流程编排 > Pipeline 名称"、节点数、连线数、流程类型标签

#### Scenario: 编辑按钮
- **WHEN** 用户点击"✏ 编辑"按钮
- **THEN** 跳转到 `/pipelines/:id/edit` 编辑页

#### Scenario: 返回列表
- **WHEN** 用户点击"← 返回列表"按钮
- **THEN** 导航到 `/pipelines`

### Requirement: Pipeline 编辑页

系统 SHALL 提供 Pipeline 编辑页（`/pipelines/:id/edit`），使用 `.workflow-layout` 布局：左侧 NodePalette 面板（170px）+ 右侧画布区域（flex:1）；编辑页 SHALL 使用 WorkflowDAG 编辑模式（`readOnly=false`），支持从面板拖拽添加节点、端口连线、双击编辑 Skill、拖拽移动节点、删除节点；编辑页顶部 SHALL 包含面包屑、流水线名称输入框、"💾 保存"按钮和"返回"按钮。系统 SHALL 在 Pipeline 编辑页维护模板级自定义节点类型集合，并将该集合与画布节点、连线一起持久化；自定义节点类型是否已被拖入画布，不得影响其保存和恢复。

#### Scenario: 编辑页布局
- **WHEN** 用户访问 Pipeline 编辑页
- **THEN** 左侧显示 NodePalette（8 种预定义节点类型 + 新建节点类型按钮），右侧显示画布编辑器（WorkflowDAG），中间以 `border` 分隔

#### Scenario: 新建 Pipeline
- **WHEN** 用户访问 `/pipelines/new`（无 id）
- **THEN** 打开空白画布编辑器，保存后创建新 Pipeline 并跳转到详情页

#### Scenario: 保存画布
- **WHEN** 用户点击"💾 保存"按钮
- **THEN** 调用 `createPipeline`（新建）或 `updatePipeline`（编辑）API，包含 name、graph（nodes + edges + custom_types）、pipeline_type，保存成功后跳转到详情页

#### Scenario: 保存前校验
- **WHEN** 用户点击保存但名称为空
- **THEN** 弹出 alert 提示"请输入流水线名称"，阻止保存

#### Scenario: 返回按钮
- **WHEN** 用户点击"返回"按钮
- **THEN** 新建模式下导航到 `/pipelines`，编辑模式下导航到 `/pipelines/:id` 详情页

#### Scenario: 保存自定义节点类型
- **WHEN** 用户在 Pipeline 编辑页新建自定义节点类型并点击保存
- **THEN** 系统调用创建或更新 Pipeline API，并在 `graph.custom_types` 中提交该模板当前全部自定义节点类型

#### Scenario: 恢复未使用的自定义节点类型
- **WHEN** 自定义节点类型已保存但尚未拖入画布，用户再次打开 Pipeline 编辑页
- **THEN** 左侧 NodePalette 仍显示该自定义节点类型，并保留名称、图标、颜色和流程类型

#### Scenario: 兼容历史模板
- **WHEN** 用户打开不包含 `graph.custom_types` 的历史 Pipeline
- **THEN** 编辑页按空自定义类型集合加载，节点和连线仍正常显示与编辑

#### Scenario: 保存删除结果
- **WHEN** 用户删除一个自定义节点类型并再次保存 Pipeline
- **THEN** 后续重新打开编辑页时不再显示该自定义节点类型

