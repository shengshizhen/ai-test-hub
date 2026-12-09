# pipeline-canvas Specification (Delta)

## MODIFIED Requirements

### Requirement: 节点编辑操作
编辑模式下，系统 SHALL 支持以下节点操作：单击选中（紫色边框 + 发光）、~~双击编辑 Skill 绑定（弹出 prompt 输入框）~~ **单击选中后通过右侧属性面板编辑节点属性**、拖拽移动（mousedown/mousemove/mouseup）、删除（悬停显示红色 × 按钮，点击后删除节点及相关连线）。属性面板 SHALL 提供：Skill 下拉选择（从系统已发现 skill 列表中选取）、节点标签（label，文本输入）、阶段提示（description，文本域，用于阶段对话的上下文描述）、超时时间（timeout_minutes，整数输入，单位分钟）。

#### Scenario: 选中节点
- **WHEN** 用户单击画布上的节点
- **THEN** 节点显示紫色边框 + `box-shadow` 发光效果，右侧显示属性面板

#### Scenario: 编辑 Skill 绑定
- **WHEN** 用户在属性面板的 Skill 下拉框中选择一个 skill
- **THEN** 节点 `data.skill` 更新为所选 skill 名称，下拉列表数据来源于 `GET /api/skills`

#### Scenario: 编辑节点描述
- **WHEN** 用户在属性面板的"阶段提示"文本域中输入描述
- **THEN** 节点 `data.description` 更新为用户输入的内容

#### Scenario: 编辑超时时间
- **WHEN** 用户在属性面板的"超时"输入框中输入 30
- **THEN** 节点 `data.timeout_minutes` 更新为 30

#### Scenario: 删除节点
- **WHEN** 用户点击节点悬停时显示的红色删除按钮或属性面板中的"删除节点"按钮
- **THEN** 节点及其所有关联连线被移除，属性面板关闭

### Requirement: 画布持久的 Pipeline CRUD
系统 SHALL 将画布图（含节点 x/y 坐标、节点类型、节点 data（含 skill/label/description/timeout_minutes）、有向连线）通过 API 持久化为 Pipeline 资源；后端 SHALL 接受 12 种 NodeType（4 种旧类型 + 8 种新阶段类型）以确保向后兼容；Pipeline 资源 SHALL 支持 `pipeline_type` 字段用于流程模板分类（分析流程/设计流程/执行流程/评估流程/归档流程）。

#### Scenario: 保存画布
- **WHEN** 成员在编辑页点击"保存"按钮
- **THEN** 系统将当前 nodes（含 x/y 坐标和 data 含 skill/label/description/timeout_minutes）和 edges 持久化到后端，跳转到详情页

#### Scenario: 加载已有画布
- **WHEN** 成员打开已有 Pipeline 的编辑页
- **THEN** 画布还原全部节点位置、连线、和完整 data 字段（skill/label/description/timeout_minutes）以及 pipeline_type

#### Scenario: 图格式向后兼容
- **WHEN** 加载旧格式图数据（节点使用 `position: {x, y}` 而非顶层 `x`/`y`，边使用 `[source, target]` 数组而非 `{source, target}` 对象，或 data 不含 description/timeout_minutes 字段）
- **THEN** WorkflowDAG 自动标准化为新格式并正确渲染，缺失字段以空值/NULL 填充
