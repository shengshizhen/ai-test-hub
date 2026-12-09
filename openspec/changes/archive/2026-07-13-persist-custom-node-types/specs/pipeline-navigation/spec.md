# pipeline-navigation Delta Specification

## MODIFIED Requirements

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