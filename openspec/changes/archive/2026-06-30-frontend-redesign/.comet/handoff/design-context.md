# Comet Design Handoff

- Change: frontend-redesign
- Phase: design
- Mode: compact
- Context hash: 41697183eba02876ce1ec383af275f875003764a419a0857a8c927f04e7c9e62

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/frontend-redesign/proposal.md

- Source: openspec/changes/frontend-redesign/proposal.md
- Lines: 1-37
- SHA256: e6d5ca3a2c1a469af6883aaabe0d2e282adb6c7715efaeb930b6430d3b0263a2

```md
## Why

AItesthub 当前前端采用蓝色顶栏导航布局，视觉风格与 Demo 设计稿（紫色侧边栏）存在较大差距；同时 Demo 中的流水线执行视图、流程编排三层导航等功能在前端尚未实现。需要统一按 Demo 设计稿重设计视觉风格并补齐缺失功能，提升产品一致性和用户体验。

## What Changes

- **全局布局重构**：顶栏导航改为侧边栏（220px）+ 顶栏（面包屑 + 搜索框 + 用户操作）布局
- **主题色切换**：`#2f6feb`（蓝）→ `#7c3aed`（紫），统一 CSS 变量、按钮、选中态
- **新增 StatsCard 组件**：4 列统计卡片，对齐 Demo 样式
- **新增 StatusBadge 组件**：6 色状态标签（含颜色圆点）
- **新增 Breadcrumb + SearchBox 组件**：顶栏面包屑 + 全局搜索框
- **新增流水线执行视图**：5 阶段 Tab（分析→设计→执行→评估→归档）
- **新增流程编排三层导航**：Pipeline 列表 → 详情（只读 DAG）→ 编辑（画布）
- **Toast 增强**：新增 success 绿色变体
- **现有页面对齐**：项目管理、需求管理、技能管理、模型管理、对话页、用例集页、Run 页整合到新布局并 UI 对齐

## Capabilities

### New Capabilities
- `frontend-theme`: 紫色主题系统（CSS 变量、色彩体系、按钮/选中态/卡片等全局样式）
- `frontend-layout`: 侧边栏布局系统（侧边栏导航 + 顶栏面包屑/搜索/操作区 + 内容区）
- `pipeline-execution-view`: 流水线执行视图（5 阶段 Tab 页面：分析→设计→执行→评估→归档）
- `pipeline-navigation`: 流程编排三层导航（Pipeline 列表页 → Pipeline 详情页（只读 DAG）→ Pipeline 编辑页（画布编辑器））

### Modified Capabilities
- `pipeline-canvas`: 恢复前端可视化画布编辑器 UI（先前移除了 `/canvas` 路由与画布导航），作为三层导航的第三层"编辑"；新增 Pipeline 列表/详情路由

## Impact

- 前端 `index.css`：全局样式变量替换 + 布局系统重构
- 前端 `App.jsx`：路由结构从顶栏导航改为侧边栏 + 嵌套路由
- 前端 `pages/`：所有现有页面 UI 对齐
- 前端 `components/`：新增 StatsCard、StatusBadge、Breadcrumb、SearchBox、Toast 增强
- 后端 `app/db/models.py`：新增 `RunStage` 模型（`run_stages` 子表），`PipelineRun` 新增 `stages` 反向关系
- 后端 `app/routers/runs.py`：新增 `GET /api/runs/{run_id}/stages` 端点
- 后端阶段执行器：PipelineRun 触发后按序推进 5 阶段状态（analyze→design→execute→evaluate→archive）
- 数据库：新增 `run_stages` 表（Alembic migration），字段：`run_id`, `stage_name`, `status`, `started_at`, `finished_at`, `log`, `artifacts`
```

## openspec/changes/frontend-redesign/design.md

- Source: openspec/changes/frontend-redesign/design.md
- Lines: 1-120
- SHA256: 91669ef3a0d11106da4d5aa3e29c58ab02d137fae632b9b9b430326684533635

[TRUNCATED]

```md
## Context

AItesthub 当前前端采用蓝色（`#2f6feb`）顶栏导航（NavBar）布局，Demo 设计稿使用紫色（`#7c3aed`）侧边栏布局。现有前端缺少流水线执行视图和流程编排三层导航。后端 API（pipelines、requirements、runs、suites 等 10 个 router）已完备，数据库模型齐全。此 change 为纯前端工程，不涉及后端或数据库变更。

## Goals / Non-Goals

**Goals:**
- 全局布局从顶栏导航切换为侧边栏（220px）+ 顶栏（面包屑 + 搜索框 + 操作区）
- 主题色从蓝色 `#2f6feb` 切换为紫色 `#7c3aed`，统一 CSS 变量体系
- 新增 StatsCard、StatusBadge、Breadcrumb、SearchBox 组件
- 新增流水线执行视图（5 阶段 Tab）
- 新增流程编排三层导航（列表 → 详情 → 编辑）
- 现有所有页面 UI 对齐 Demo 设计稿
- Toast 增加 success 绿色变体

**Non-Goals:**
- 后端 API 变更（新增 stages 端点除外）
- 数据库 schema 变更（新增 run_stages 表除外）
- 登录/注册页面重设计
- React Flow 画布引擎替换（使用现有依赖）
- 新增后端功能

## Decisions

### 1. 布局架构：React Router 嵌套路由 + Layout 组件

**方案**：创建 `AppLayout` 组件（包含 Sidebar + TopBar + `<Outlet/>`），App.jsx 顶层路由包裹在 AppLayout 内。

**理由**：
- React Router v6 `<Outlet/>` 是嵌套布局的标准模式
- 侧边栏和顶栏在页面切换时保持挂载，避免重复渲染
- 现有页面组件无需修改路由结构，从 `<Route path="/" element={<AppLayout/>}>` 嵌套即可

**备选**：每个页面自行包含 Sidebar + TopBar wrapper（代码重复，页面切换时侧边栏卸载/重挂载影响体验）

### 2. 主题系统：CSS 自定义属性（CSS Variables）

**方案**：在 `index.css` 中定义 `:root` 级 CSS 变量，全局引用。核心变量：

```css
:root {
  --primary: #7c3aed;
  --primary-hover: #6d28d9;
  --primary-light: #ede9fe;
  --sidebar-width: 220px;
  --topbar-height: 56px;
  /* ... 其他变量沿用 Demo 设计 */
}
```

**理由**：
- CSS Variables 运行时可用，无需构建工具变更
- 与现有 `index.css` 1675 行中的变量体系兼容（替换变量值即可）
- 全局修改一处即生效，组件无需逐个改色值

**备选**：Tailwind CSS 主题（需引入额外依赖，对现有代码改动过大）

### 3. 组件分层

按 Demo HTML 提取可复用组件：

| 组件 | 说明 | 复用范围 |
|------|------|---------|
| `Sidebar` | 220px 侧边栏，含 Logo + 导航菜单 + 项目切换器 | 全局 |
| `TopBar` | 面包屑 + SearchBox + 用户操作 | 全局 |
| `StatsCard` | 4 列统计卡片（icon + value + label） | 各页面顶部 |
| `StatusBadge` | 6 色状态标签 + 颜色圆点 | 全局 |
| `Breadcrumb` | 动态面包屑导航 | TopBar 内 |
| `SearchBox` | 全局搜索输入框 | TopBar 内 |
| `Toast`（增强）| 增加 success 绿色变体 | 全局 |

### 4. 流程编排三层导航

**方案（选项 A）**：

```
/pipelines              → PipelineListPage   （列表：卡片网格 + 搜索 + 新建）
/pipelines/:id          → PipelineDetailPage （详情：只读 DAG 展示 + 元数据 + 触发 run）
/pipelines/:id/edit     → PipelineEditPage   （编辑：React Flow 画布编辑器）
```
```

Full source: openspec/changes/frontend-redesign/design.md

## openspec/changes/frontend-redesign/tasks.md

- Source: openspec/changes/frontend-redesign/tasks.md
- Lines: 1-54
- SHA256: 44e71b3109b163d8d9d300075d4c068f9d1d28256e0a353570ee8a0498b04e8d

```md
## 1. 主题系统（CSS 变量 + 全局样式）

- [ ] 1.1 替换 `index.css` 中的 `:root` CSS 变量：`--primary` 从 `#2f6feb` 改为 `#7c3aed`，新增 `--primary-hover: #6d28d9`、`--primary-light: #ede9fe`，对齐 Demo 色彩体系
- [ ] 1.2 新增 6 色状态色系统变量（success/warning/error/info/pending/archived）和排版变量（字号/字重/行高）
- [ ] 1.3 更新全局按钮样式（`.btn-primary` 等）、选中态、聚焦态使用新紫色变量
- [ ] 1.4 验证：各页面在紫色主题下视觉正常，无色值硬编码遗漏

## 2. 全局布局（Sidebar + TopBar + AppLayout）

- [ ] 2.1 创建 `Sidebar` 组件（220px 固定宽度，含 Logo + 项目切换器 + 导航菜单，路由感知高亮）
- [ ] 2.2 创建 `TopBar` 组件（56px，含 Breadcrumb + SearchBox + 用户操作区）
- [ ] 2.3 创建 `AppLayout` 组件（Sidebar + TopBar + `<Outlet/>` 内容区）
- [ ] 2.4 修改 `App.jsx`：路由包裹在 AppLayout 内，移除旧版 NavBar 导航，确保现有所有路由在新布局下可用
- [ ] 2.5 验证：所有页面在侧边栏布局下正常渲染，侧边栏切换不闪烁，面包屑正确

## 3. 核心可复用组件

- [ ] 3.1 创建 `StatsCard` 组件（图标 + 数值 + 标签，4 列网格，千位分隔符，悬停微动效）
- [ ] 3.2 创建 `StatusBadge` 组件（颜色圆点 + 状态文字，6 色映射，未知状态默认灰）
- [ ] 3.3 创建 `Breadcrumb` 组件（接收 items 数组，`>` 分隔，末项纯文本，前项可点击）
- [ ] 3.4 创建 `SearchBox` 组件（搜索图标 + 输入框 + 清除按钮，300ms 防抖）
- [ ] 3.5 增强 `Toast` 组件：success 绿色变体（绿色图标 + 绿色边框 + 浅绿背景，3 秒自动消失）
- [ ] 3.6 验证：各组件在 Storybook/页面中独立渲染正常，props 覆盖所有边界情况

## 4. 现有页面 UI 对齐

- [ ] 4.1 `ProjectsPage` UI 对齐：顶部 StatsCard 行 + 搜索/新建操作栏 + 卡片网格对齐 Demo 样式
- [ ] 4.2 `RequirementsPage` UI 对齐：顶部 StatsCard 行 + 搜索/筛选操作栏 + 列表/卡片对齐 Demo 样式
- [ ] 4.3 `SkillsPage` UI 对齐：顶部 StatsCard 行 + 卡片网格对齐 Demo 样式
- [ ] 4.4 `ConfigPage`（模型管理）UI 对齐：按 provider 分组展示模型卡片 + 连通性状态 Badge
- [ ] 4.5 `ChatPage`、`SuitesPage`、`RunsPage` 整合到新布局并 UI 对齐
- [ ] 4.6 验证：各页面功能正常（CRUD、搜索、筛选、Modal 等），视觉对齐 Demo 设计稿

## 5. 流程编排三层导航

- [ ] 5.1 创建 `PipelineListPage`（`/pipelines`）：卡片网格 + 搜索 + 空状态引导 + 新建按钮
- [ ] 5.2 创建 `PipelineDetailPage`（`/pipelines/:id`）：元数据展示 + DAG 只读可视化 + 历史运行列表 + 编辑/运行按钮
- [ ] 5.3 恢复/重写 `PipelineEditPage`（`/pipelines/:id/edit`）：React Flow 画布编辑器（拖拽 4 类节点 + 有向连线 + 节点配置面板 + 保存）
- [ ] 5.4 新建画布路由（`/pipelines/new`）：空白画布编辑器，保存后创建 Pipeline 并跳转详情
- [ ] 5.5 验证：三层导航完整可用（列表→详情→编辑→返回），画布编辑保存/还原正常

## 6. 流水线执行视图

- [ ] 6.1 创建 `PipelineRunPage`（`/pipelines/:id/runs/:runId`）：顶部运行摘要条 + 5 阶段 Tab
- [ ] 6.2 实现阶段 Tab 状态展示（pending 灰圈 / running 蓝旋转 / done 绿勾 / failed 红叉）和 5s 轮询更新
- [ ] 6.3 实现阶段内容区（日志/Markdown 输出 + 产物链接 + 耗时）
- [ ] 6.4 验证：触发 run → 执行视图实时展示阶段进展 → 完成后显示全绿勾

## 7. 路由与导航整合

- [ ] 7.1 在 Sidebar 添加"流程编排"导航项，链接到 `/pipelines`
- [ ] 7.2 确保所有路由（现有 + 新增）在 AppLayout 下正确嵌套
- [ ] 7.3 前端 `npm run build` 无错误
- [ ] 7.4 验证：全站导航畅通，面包屑正确，无 404 或路由冲突
```

## openspec/changes/frontend-redesign/specs/frontend-layout/spec.md

- Source: openspec/changes/frontend-redesign/specs/frontend-layout/spec.md
- Lines: 1-78
- SHA256: 79f3ea204472f2c7a5079927daec48e9dae3c3f57fca84efaac72164b6035cb4

```md
## ADDED Requirements

### Requirement: 侧边栏导航
系统 SHALL 提供固定宽 220px 的左侧侧边栏（Sidebar），包含 Logo 区、项目切换器、主导航菜单；侧边栏 SHALL 在页面切换时保持挂载不刷新；当前活跃菜单项 SHALL 高亮显示（紫色背景 + 白色文字）。

#### Scenario: 侧边栏常驻
- **WHEN** 用户在页面间切换
- **THEN** 侧边栏保持渲染不闪烁，当前路由对应的菜单项高亮

#### Scenario: 项目切换
- **WHEN** 用户点击项目切换器
- **THEN** 显示项目下拉列表，选择后切换上下文并刷新内容区

#### Scenario: 导航菜单项
- **WHEN** 侧边栏渲染
- **THEN** 显示导航项：概览、项目管理、需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史

#### Scenario: 导航分组
- **WHEN** 侧边栏渲染导航菜单
- **THEN** 导航项分为两组：主导航（概览、项目管理）和测试工作流（需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史），两组间以视觉分隔线区分

### Requirement: 顶栏
系统 SHALL 在内容区顶部提供固定高 56px 的顶栏（TopBar），包含面包屑导航、全局搜索框、用户操作区（通知图标 + 用户头像/退出）；面包屑 SHALL 根据当前路由动态生成。

#### Scenario: 面包屑导航
- **WHEN** 用户访问 `/pipelines/123/edit`
- **THEN** 顶栏显示面包屑：流程编排 > Pipeline 名称 > 编辑

#### Scenario: 全局搜索
- **WHEN** 用户在搜索框输入关键词并回车
- **THEN** 系统执行全局搜索并展示结果

### Requirement: 统计卡片组件
系统 SHALL 提供 StatsCard 组件（4 列网格），每个卡片包含图标、数值（28px bold）、标签文字；StatsCard SHALL 接收 `icon`、`value`、`label`、`color` props；卡片 SHALL 带圆角、浅色背景、悬停微动效。

#### Scenario: 四列统计展示
- **WHEN** 页面顶部渲染 StatsCard
- **THEN** 显示 4 列等宽统计卡片，每列含图标 + 数值 + 标签

#### Scenario: 数值格式化
- **WHEN** StatsCard 接收数值 > 999
- **THEN** 显示千位分隔符（如 1,234）

### Requirement: 状态标签组件
系统 SHALL 提供 StatusBadge 组件，包含颜色圆点（`.status-dot`）+ 状态文字；StatusBadge SHALL 接收 `status` prop（success/warning/error/info/pending/archived），映射到对应色系。

#### Scenario: 六色渲染
- **WHEN** StatusBadge 接收任意有效 status 值
- **THEN** 渲染对应颜色的圆点 + 状态文字

#### Scenario: 未知状态回退
- **WHEN** StatusBadge 接收未定义的 status 值
- **THEN** 使用默认灰色渲染，不崩溃

### Requirement: 面包屑组件
系统 SHALL 提供 Breadcrumb 组件，接收 `items` 数组（`{label, path?}`），渲染为 `> ` 分隔的面包屑路径；最后一项 SHALL 为非链接纯文本（当前页），前面各项 SHALL 为可点击链接。

#### Scenario: 多级面包屑
- **WHEN** Breadcrumb 接收 3 个 items
- **THEN** 渲染为 "项目 > 流程编排 > Pipeline 名称"，前两项可点击

### Requirement: 搜索框组件
系统 SHALL 提供 SearchBox 组件，包含搜索图标 + 输入框 + 清除按钮；SearchBox SHALL 支持 `placeholder`、`onSearch`、`debounceMs`（默认 300ms）props。

#### Scenario: 防抖搜索
- **WHEN** 用户连续输入 "hello"
- **THEN** 仅在停止输入 300ms 后触发 `onSearch`

#### Scenario: 清除搜索
- **WHEN** 用户点击清除按钮
- **THEN** 输入框清空并触发 `onSearch('')`

### Requirement: Toast 增强
系统 SHALL 在现有 Toast 系统（error/success 变体）基础上增强 success 变体的视觉样式：绿色图标 + 绿色边框 + 浅绿色背景；Toast SHALL 支持 3 秒自动消失。

#### Scenario: 成功 Toast
- **WHEN** 操作成功触发 success Toast
- **THEN** 显示绿色 Toast 通知，3 秒后自动消失
```

## openspec/changes/frontend-redesign/specs/frontend-theme/spec.md

- Source: openspec/changes/frontend-redesign/specs/frontend-theme/spec.md
- Lines: 1-34
- SHA256: afda2cb788493cefec35014619ee364fc95f3e1a2783a31153dcb847a6c342ba

```md
## ADDED Requirements

### Requirement: 全局主题变量
系统 SHALL 定义一套以紫色（`#7c3aed`）为主色的 CSS 自定义属性体系，作用于 `:root`；系统 SHALL 包含主色、主色悬停态（`#6d28d9`）、主色浅色背景（`#ede9fe`）、文字色、背景色、边框色、阴影、圆角等全局设计令牌；所有组件和页面 SHALL 通过 CSS 变量引用设计令牌，而非硬编码色值。

#### Scenario: 主题色一致性
- **WHEN** 用户浏览任意页面
- **THEN** 所有按钮、链接、选中态、图标高亮均使用紫色主题（`--primary: #7c3aed`）

#### Scenario: CSS 变量单点变更
- **WHEN** 开发者在 `:root` 中修改 `--primary` 值
- **THEN** 全局所有引用 `var(--primary)` 的元素自动更新

### Requirement: 组件色系统
系统 SHALL 定义 6 色状态标签色系统（success 绿、warning 橙、error 红、info 蓝、pending 灰、archived 紫），每个状态色 SHALL 包含前景色和浅色背景色；StatusBadge 和其他状态展示组件 SHALL 使用此色系统。

#### Scenario: 状态色映射
- **WHEN** 页面展示一个 `success` 状态标签
- **THEN** 标签显示绿色前景文字 + 浅绿色背景 + 绿色圆点

#### Scenario: 六种状态覆盖
- **WHEN** 页面展示任意状态（success/warning/error/info/pending/archived）
- **THEN** 每种状态有独立的颜色方案，视觉可区分

### Requirement: 排版变量
系统 SHALL 定义字号（xs/sm/base/lg/xl/2xl/3xl）、字重（normal/medium/semibold/bold）、行高的全局 CSS 变量；页面标题 SHALL 使用 `--font-size-2xl`（24px）加粗，统计卡片数值 SHALL 使用 `--font-size-3xl`（28px）加粗。

#### Scenario: 标题层级
- **WHEN** 页面渲染标题
- **THEN** 主标题使用 24px 加粗，次标题使用 18px 加粗，正文使用 14px

#### Scenario: 统计卡片数值
- **WHEN** StatsCard 渲染统计数值
- **THEN** 数值使用 28px 加粗字体，标签使用 12px 常规字体
```

## openspec/changes/frontend-redesign/specs/pipeline-canvas/spec.md

- Source: openspec/changes/frontend-redesign/specs/pipeline-canvas/spec.md
- Lines: 1-24
- SHA256: 0530f0c573a9ea01babe393ca1bc3f35583831a496fe353d27b24bb25a147d71

```md
## MODIFIED Requirements

### Requirement: 画布节点与连线
系统 SHALL 通过 API 接受并持久化评测流程图：节点类型 SHALL 限定为评测域四类——`dataset`（引用一个项目内 TestSuite）、`model`（引用一个项目内 ModelConfig）、`rule`（设默认 matcher）、`run`（触发执行并汇出结果）；节点间 SHALL 以有向连线表达数据流；同一图 SHALL 允许放置多个 model 节点以表达横评扇出；系统 SHALL NOT 支持任意条件分支、循环或自定义代码节点。系统 SHALL 在前端提供可视化画布编辑器 UI（React Flow），作为流程编排三层导航的第三层"编辑"，允许成员通过 GUI 而非仅 API 组装和编辑评测流程图。

#### Scenario: 组装评测流程
- **WHEN** 成员通过 API 或前端画布编辑器提交并连接 dataset、model、rule、run 节点
- **THEN** 系统记录节点与其有向连线，形成评测流程图

#### Scenario: 多模型扇出
- **WHEN** 图中放置多个 model 节点并连向 run
- **THEN** 触发 run 时系统对全部 model 节点执行横评（用例集 × 各模型）

#### Scenario: 节点引用项目资源
- **WHEN** 成员配置 dataset/model 节点
- **THEN** 节点引用该项目内的 TestSuite / ModelConfig；跨项目引用被拒

#### Scenario: 不支持的控制流被拒
- **WHEN** 成员试图配置条件分支/循环/自定义代码节点
- **THEN** 系统后端拒绝此类图（不提供此类节点类型）

#### Scenario: 前端画布编辑器可见
- **WHEN** 成员从 Pipeline 详情页点击"编辑"按钮
- **THEN** 系统展示可视化画布编辑器页面（`/pipelines/:id/edit`），可拖拽添加节点、连线、编辑节点属性并保存
```

## openspec/changes/frontend-redesign/specs/pipeline-execution-view/spec.md

- Source: openspec/changes/frontend-redesign/specs/pipeline-execution-view/spec.md
- Lines: 1-41
- SHA256: f253b55fa162d5a9f85b3220b989c0f69d497b94f6c684a610269dabb81926a2

```md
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
```

## openspec/changes/frontend-redesign/specs/pipeline-navigation/spec.md

- Source: openspec/changes/frontend-redesign/specs/pipeline-navigation/spec.md
- Lines: 1-58
- SHA256: 9f71b2d65a91346be39b92c1e45f5a0a41224607f87f22e348e2508682b7c3c0

```md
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
```

