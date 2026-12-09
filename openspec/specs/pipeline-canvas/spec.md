# pipeline-canvas Specification

## Purpose
定义流程编排画布编辑器的 DAG 可视化能力：自定义 DAG 渲染（WorkflowDAG 组件）、8 种阶段节点类型、基于端口（port）的有向连线创建、Skill 绑定编辑、以及 Pipeline 的 CRUD 持久化 API。替代旧 ReactFlow 实现。
## Requirements
### Requirement: 自定义 DAG 画布渲染
系统 SHALL 提供自定义 DAG 渲染组件（WorkflowDAG），使用定位 div 渲染节点（150px 宽）和 SVG Bezier 曲线渲染有向边，替代 ReactFlow；组件 SHALL 支持只读（detail 视图）和编辑（edit 视图）两种模式，通过 `readOnly` prop 控制；画布 SHALL 具有点阵背景（`.canvas-scroll`），画布区域 SHALL 为 3000×2000 可滚动空间。

#### Scenario: 只读模式渲染
- **WHEN** WorkflowDAG 以 `readOnly=true` 渲染
- **THEN** 显示节点和连线，端口（port）和删除按钮隐藏，节点不可拖拽

#### Scenario: 编辑模式渲染
- **WHEN** WorkflowDAG 以 `readOnly=false` 渲染
- **THEN** 显示绿色 port-in（左侧）、紫色 port-out（右侧）、悬停时显示红色删除按钮，节点可拖拽移动

#### Scenario: 空画布
- **WHEN** 画布无节点
- **THEN** 显示空状态提示文字（由 `emptyText` prop 指定）

### Requirement: 8 种阶段节点类型
系统 SHALL 预定义 8 种节点类型，对应 Pipeline 工作流的各个阶段，每种节点有唯一的图标、名称和颜色标识：需求分析📋（`#8b5cf6`）、方案设计📐（`#3b82f6`）、用例设计📊（`#6366f1`）、代码分析🔍（`#06b6d4`）、测试执行▶（`#10b981`）、回归测试🔄（`#f97316`）、缺陷提交🐛（`#f59e0b`）、报告生成📄（`#ef4444`）。节点 SHALL 在画布上显示为 150px 宽的定位卡片，包含类型颜色圆点、图标、名称和 Skill 绑定信息。

#### Scenario: 节点渲染
- **WHEN** 画布渲染一个类型为 `test-execution` 的节点
- **THEN** 节点卡片显示绿色圆点 + ▶ 图标 + "测试执行"名称

#### Scenario: Skill 绑定显示
- **WHEN** 节点 `data.skill` 非空
- **THEN** 节点卡片显示 Skill 名称，替代"双击编辑 Skill"占位文字

### Requirement: 端口连线创建
系统 SHALL 支持通过点击节点端口（port）创建有向连线：点击源节点的 port-out（紫色）后进入连接状态，再点击目标节点的 port-in（绿色）完成连线；已存在的连线 SHALL 不可重复创建；再次点击同一端口 SHALL 取消连接状态。

#### Scenario: 创建连线
- **WHEN** 用户依次点击节点 A 的 port-out 和节点 B 的 port-in
- **THEN** 画布创建从 A 到 B 的 SVG Bezier 曲线连线（紫色，2.5px 描边）

#### Scenario: 防止重复连线
- **WHEN** A→B 连线已存在，用户再次尝试创建 A→B
- **THEN** 系统拒绝创建重复连线

#### Scenario: 取消连接
- **WHEN** 用户点击 port-out 进入连接状态后，再次点击同一 port-out
- **THEN** 连接状态取消，无连线创建

### Requirement: 节点面板（NodePalette）
系统 SHALL 提供节点面板（NodePalette），列出所有可用节点类型供拖拽添加；每种节点类型 SHALL 以彩色方块 + 图标 + 名称的形式展示，支持 `draggable="true"` 拖拽到画布；面板底部 SHALL 提供"新建节点类型"按钮，点击后弹出模态框允许用户创建自定义节点类型（名称 + 图标 + 颜色）。

#### Scenario: 拖拽添加节点
- **WHEN** 用户从面板拖拽"需求分析"节点到画布
- **THEN** 画布在放置位置创建新的需求分析节点，自动分配唯一 ID

#### Scenario: 新建自定义节点类型
- **WHEN** 用户点击"新建节点类型"按钮，输入名称、选择图标和颜色，点击创建
- **THEN** 新节点类型添加到面板，可供拖拽使用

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

### Requirement: 后端 NodeType 扩展
后端 Pipeline API SHALL 接受以下 NodeType 字面量：`dataset`、`model`、`rule`、`run`（旧评测域四类）以及 `requirement-analysis`、`plan-design`、`case-design`、`code-analysis`、`test-execution`、`regression-test`、`defect-submit`、`report-gen`（新 8 种阶段类型）。Pipeline 数据库表 SHALL 新增 `type` 列（VARCHAR 32，可空）用于存储 `pipeline_type`。

#### Scenario: 新节点类型验证通过
- **WHEN** Pipeline 图包含 `requirement-analysis` 或 `test-execution` 节点
- **THEN** 后端接受并持久化该图

#### Scenario: 非法节点类型被拒
- **WHEN** Pipeline 图包含未定义的节点类型
- **THEN** 后端返回 422 验证错误

### Requirement: Pipeline 编排页阶段类型过滤
系统 SHALL 在 Pipeline 编排关联页（`/projects/:pid/requirements/:rid/pipeline`）的关联/标签页视图中，根据当前选中的阶段 Tab 自动过滤展示对应类型的流水线模板：分析阶段 SHALL 仅展示"分析流程"类型、设计阶段 SHALL 仅展示"设计流程"类型、执行阶段 SHALL 仅展示"执行流程"类型、评估阶段 SHALL 仅展示"评估流程"类型、归档阶段 SHALL 仅展示"归档流程"类型。阶段定义（`PIPELINE_STAGES`）中每个阶段 SHALL 包含 `pipelineType` 字段明确其对应的流程类型。

#### Scenario: 切换阶段 Tab 过滤流水线
- **WHEN** 用户在编排关联页点击"设计阶段"Tab
- **THEN** 流水线列表仅显示 `pipeline_type` 为"设计流程"的模板

#### Scenario: 当前阶段类型无可用流水线
- **WHEN** 当前选中阶段类型的流水线数量为 0，但项目存在其他类型的流水线
- **THEN** 显示"暂无'{当前阶段的 pipelineType}'类型的流水线"提示，并引导用户创建对应类型模板或切换到其他阶段

#### Scenario: 项目无任何流水线
- **WHEN** 项目尚未创建任何流水线模板
- **THEN** 显示"暂无可用流水线"提示，引导用户先在流程编排中创建流水线模板

