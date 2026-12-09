---
comet_change: frontend-redesign
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-30-frontend-redesign
status: final
---

# AItesthub 前端改版 + 流水线执行视图 技术设计

- Date: 2026-06-30
- Change: frontend-redesign
- Scope: 前端全局视觉改版 + 后端 `run_stages` 子表

## 1. 架构总览

### 1.1 布局架构：嵌套路由 + AppLayout

```
<BrowserRouter>
  <ProjectProvider>
    <Routes>
      <!-- 独立全屏页面（无 Sidebar） -->
      <Route path="/login" element={<LoginPage/>} />
      <Route path="/register" element={<RegisterPage/>} />

      <!-- AppLayout 包裹的主应用 -->
      <Route path="/" element={<AppLayout/>}>
        <Route index element={<HomePage/>} />
        <Route path="projects" element={<ProjectsPage/>} />
        <Route path="projects/:pid/requirements" element={<RequirementsPage/>} />
        <Route path="skills" element={<SkillsPage/>} />
        <Route path="config" element={<ConfigPage/>} />
        <Route path="suites" element={<SuitesPage/>} />
        <Route path="chat" element={<ChatPage/>} />
        <Route path="runs" element={<RunsPage/>} />
        <!-- 新增流水线路由 -->
        <Route path="pipelines" element={<PipelineListPage/>} />
        <Route path="pipelines/:id" element={<PipelineDetailPage/>} />
        <Route path="pipelines/:id/edit" element={<PipelineEditPage/>} />
        <Route path="pipelines/new" element={<PipelineEditPage/>} />
        <Route path="pipelines/:id/runs/:runId" element={<PipelineRunPage/>} />
      </Route>
    </Routes>
  </ProjectProvider>
</BrowserRouter>
```

**AppLayout 结构**：

```
┌──────────┬──────────────────────────────────────┐
│ Sidebar  │ TopBar (56px)                         │
│ (220px)  │ breadcrumb · SearchBox · user menu    │
│          ├──────────────────────────────────────┤
│ logo     │ <Outlet/> 内容区                      │
│ nav      │                                       │
│ project  │                                       │
│ switcher │                                       │
└──────────┴──────────────────────────────────────┘
```

- Sidebar 和 TopBar 在 `<Outlet/>` 切换时保持挂载，不重复渲染
- 登录/注册页独立全屏，不套 AppLayout，仅共用紫色 CSS 变量
- 侧边栏导航项目感知：无选中项目时，需项目上下文的路由项（需求管理、用例集、流程编排、Run 历史）灰显或隐藏

### 1.2 路由分层

| 路由 | 页面 | 布局 | 说明 |
|------|------|------|------|
| `/login`, `/register` | 登录/注册 | 独立全屏 | 无 Sidebar，紫色主题 |
| `/` | 概览 | AppLayout | 项目级统计仪表盘 |
| `/projects` | 项目列表 | AppLayout | 卡片网格 |
| `/projects/:pid/requirements` | 需求管理 | AppLayout | 需项目上下文 |
| `/skills` | 技能管理 | AppLayout | 全局 |
| `/config` | 模型管理 | AppLayout | 全局 |
| `/suites` | 用例集 | AppLayout | 需项目上下文 |
| `/chat` | 对话 | AppLayout | 需项目上下文 |
| `/runs` | Run 历史 | AppLayout | 需项目上下文 |
| `/pipelines` | Pipeline 列表 | AppLayout | 需项目上下文 |
| `/pipelines/:id` | Pipeline 详情 | AppLayout | 只读 DAG + 元数据 |
| `/pipelines/:id/edit` | Pipeline 编辑 | AppLayout | React Flow 画布编辑器 |
| `/pipelines/new` | 新建 Pipeline | AppLayout | 空白画布 |
| `/pipelines/:id/runs/:runId` | 执行视图 | AppLayout | 5 阶段 Tab |

### 1.3 页面切换流程

```
Pipeline 列表 ──click card──▶ Pipeline 详情 ──click "编辑"──▶ Pipeline 编辑（画布）
       │                            │                              │
       │ 新建                       │ 运行                         │ 保存
       ▼                            ▼                              ▼
  Pipeline 编辑（空白）      执行视图（5 Tab）              返回详情页
```

## 2. 后端变更：run_stages 子表

> **范围扩展**：原计划"纯前端、不涉及后端"，brainstorming 确认后端必须新增 `run_stages` 子表以支撑执行视图的真实性。此变更突破原 proposal 约束，需回写 proposal Impact。

### 2.1 数据库模型

新增 `run_stages` 表（SQLAlchemy 模型）：

```python
# backend/app/db/models.py

class RunStage(Base):
    __tablename__ = "run_stages"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_name = Column(String(32), nullable=False)   # analyze / design / execute / evaluate / archive
    status = Column(String(16), nullable=False, default="pending")  # pending / running / done / failed
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    log = Column(Text, nullable=True)                  # 阶段日志/Markdown 输出
    artifacts = Column(JSON, nullable=True)             # 阶段产物链接列表

    run = relationship("PipelineRun", back_populates="stages")
```

PipelineRun 反向关系：

```python
# 在 PipelineRun 模型中新增：
stages = relationship("RunStage", back_populates="run", order_by="RunStage.id",
                       cascade="all, delete-orphan")
```

### 2.2 阶段生命周期

5 个固定阶段按序执行：

```
analyze → design → execute → evaluate → archive
```

- PipelineRun 创建时，自动插入 5 条 `RunStage` 记录（status=pending）
- 阶段执行器按序更新每条记录：pending → running → done/failed
- 前一阶段 done 后才启动下一阶段；任一阶段 failed 时后续阶段保持 pending
- 5 阶段全部 done 后 PipelineRun status → done

### 2.3 API 端点

新增 `GET /api/runs/{run_id}/stages`：

```
Response: {
  run_id: int,
  stages: [
    {
      id: int,
      stage_name: "analyze",
      status: "done",
      started_at: "2026-06-30T10:00:00Z",
      finished_at: "2026-06-30T10:00:05Z",
      log: "...",
      artifacts: [{label: "设计文档", url: "/api/..."}]
    },
    ...
  ]
}
```

前端执行视图通过轮询此端点（5s 间隔）获取各阶段实时状态，替代原 spec 中"轮询 run status"的描述。

### 2.4 数据迁移

- 新表 `run_stages` 通过 Alembic migration 创建
- 已有 PipelineRun 记录不回填阶段数据（历史 run 无阶段粒度，执行视图显示"N/A"）

## 3. 组件设计方案

### 3.1 Sidebar 组件

```
┌───────────────┐
│  Logo         │  ← 40px padding, 点击回首页
│───────────────│
│ 项目切换器     │  ← <select> 或下拉菜单，显示当前项目名
│───────────────│
│ ● 概览        │  ← 导航项：图标 + 文字
│ ● 项目管理    │     当前路由匹配时：紫色背景 + 白色文字
│ ● 需求管理    │     需项目：无项目时灰显
│ ● 技能管理    │     全局项：始终可用
│ ● 模型管理    │
│ ● 流程编排    │
│ ● 用例集      │
│ ● 对话        │
│ ● Run 历史    │
└───────────────┘
```

**导航分组**（主导航 + 测试）：

```
主导航：概览、项目管理
测试工作流：需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史
```

两组之间以分隔线或间距区分。

**实现要点**：
- 使用 `useLocation()` 匹配当前路由，高亮对应项
- 项目切换器读取 ProjectContext，切换时调用 `setProject()`
- 需项目上下文的路由项：检查 `currentProject !== null`，无项目时添加 `disabled` class
- 侧边栏 `position: fixed; left: 0; top: 0; height: 100vh; width: 220px`

### 3.2 TopBar 组件

```
┌──────────────────────────────────────────────────────────────┐
│ 项目 > 流程编排 > Pipeline 名称          🔍 搜索...  🔔 👤 ▼ │
└──────────────────────────────────────────────────────────────┘
```

- 高度 56px，`position: sticky; top: 0`
- Breadcrumb：根据路由动态生成，最后一项纯文本
- SearchBox：页面级搜索，搜索行为随当前页面变化
- 通知图标 + 用户头像/下拉菜单（退出登录）

### 3.3 StatsCard 组件

```jsx
<StatsCard icon={<FiDatabase/>} value={1234} label="总需求数" color="#7c3aed" />
```

- 4 列 CSS Grid：`grid-template-columns: repeat(4, 1fr); gap: 16px`
- 卡片：圆角 8px，浅色背景 `var(--panel)`，16px padding
- 数值：28px bold，千位分隔符（`toLocaleString()`）
- 悬停：`transform: translateY(-2px); box-shadow: ...`

### 3.4 StatusBadge 组件

```jsx
<StatusBadge status="running" />
```

6 色映射：

| status | 圆点色 | 文字色 | 背景色 |
|--------|--------|--------|--------|
| success | `#10b981` | `#065f46` | `#d1fae5` |
| warning | `#f59e0b` | `#92400e` | `#fef3c7` |
| error | `#ef4444` | `#991b1b` | `#fee2e2` |
| info | `#3b82f6` | `#1e40af` | `#dbeafe` |
| pending | `#6b7280` | `#374151` | `#f3f4f6` |
| archived | `#7c3aed` | `#5b21b6` | `#ede9fe` |
| unknown | `#6b7280` | `#374151` | `#f3f4f6` |

### 3.5 Breadcrumb 组件

```jsx
<Breadcrumb items={[
  {label: '项目', path: '/projects'},
  {label: '流程编排', path: '/pipelines'},
  {label: 'Pipeline 名称'}
]} />
```

- `>` 分隔符（CSS `::after` pseudo-element）
- 最后一项：非链接纯文本，灰色
- 前面各项：`<Link>` 可点击，紫色 hover

### 3.6 SearchBox 组件

```jsx
<SearchBox placeholder="搜索需求..." onSearch={fn} debounceMs={300} />
```

- 搜索图标（左侧）+ 输入框 + 清除按钮（有内容时显示）
- 300ms 防抖：使用 `useRef` 存储 timeout ID
- `onSearch` 回调接收当前输入值

### 3.7 Toast 增强

在现有 Toast 系统基础上增强 success 变体：

- 绿色图标（`CheckCircle`）+ 绿色左边框 + 浅绿背景 `#f0fdf4`
- 3 秒 `setTimeout` 自动消失
- 与现有 error Toast 共享 ToastContainer 和队列逻辑

### 3.8 画布编辑器组件族

```
PipelineEditPage
├── CanvasToolbar        ← 顶部工具栏：添加节点按钮 + 撤销/重做 + 保存 + 返回
├── ReactFlowCanvas      ← 核心画布（React Flow）
│   ├── DatasetNode      ← 自定义节点：数据集
│   ├── ModelNode        ← 自定义节点：模型
│   ├── RuleNode         ← 自定义节点：规则
│   └── RunNode          ← 自定义节点：运行
└── NodeConfigPanel      ← 侧边配置面板（点击节点后滑出）
```

**4 类自定义节点**：

| 节点类型 | 颜色 | 配置项 |
|---------|------|--------|
| dataset | 蓝色 `#3b82f6` | 引用 TestSuite |
| model | 绿色 `#10b981` | 引用 ModelConfig |
| rule | 橙色 `#f59e0b` | matcher 选择 |
| run | 紫色 `#7c3aed` | run 参数配置 |

**画布交互**：
- 从 CanvasToolbar 拖拽节点类型到画布 → 创建新节点
- 节点间拖拽 handle → 创建有向连线（edge）
- 点击节点 → 打开 NodeConfigPanel 侧边面板
- 保存 → 序列化 nodes + edges 为 JSON → PATCH `/api/pipelines/:plid`
- 新建 Pipeline → POST `/api/pipelines` → 跳转详情

### 3.9 PipelineDAGViewer（只读 DAG）

详情页的只读 DAG 展示，复用 React Flow 但设为只读模式：

- `nodesDraggable={false}`, `nodesConnectable={false}`, `elementsSelectable={false}`
- `fitView` 自动缩放至视口
- 复用相同的自定义节点组件（DatasetNode/ModelNode/RuleNode/RunNode）
- 仅视觉展示，无编辑交互

## 4. CSS 迁移策略

### 4.1 迁移顺序

```
Phase 1: :root 变量替换 → Phase 2: 布局重构 → Phase 3: 组件样式追加
```

**Phase 1 — 变量替换**（`index.css` `:root` 块）：

```css
:root {
  /* 主色：蓝 → 紫 */
  --primary: #7c3aed;
  --primary-hover: #6d28d9;
  --primary-light: #ede9fe;

  /* 布局尺寸 */
  --sidebar-width: 220px;
  --topbar-height: 56px;

  /* 状态色（新增） */
  --success: #10b981;
  --success-bg: #d1fae5;
  --warning: #f59e0b;
  --warning-bg: #fef3c7;
  --error: #ef4444;
  --error-bg: #fee2e2;
  --info: #3b82f6;
  --info-bg: #dbeafe;
  --pending: #6b7280;
  --pending-bg: #f3f4f6;
  --archived: #7c3aed;
  --archived-bg: #ede9fe;

  /* 排版 */
  --font-size-xs: 0.75rem;
  --font-size-sm: 0.875rem;
  --font-size-base: 1rem;
  --font-size-lg: 1.125rem;
  --font-size-xl: 1.25rem;
  --font-size-2xl: 1.5rem;
  --font-size-stats: 1.75rem;
  --font-weight-normal: 400;
  --font-weight-medium: 500;
  --font-weight-semibold: 600;
  --font-weight-bold: 700;
  --line-height-tight: 1.25;
  --line-height-normal: 1.5;
}
```

**Phase 2 — 布局重构**：

- 移除 `.app-header`（旧顶栏）和 `.nav-item` 样式
- 新增 `.app-layout`：`display: flex; min-height: 100vh`
- 新增 `.sidebar`：`position: fixed; width: 220px; height: 100vh; overflow-y: auto`
- 新增 `.main-area`：`margin-left: 220px; display: flex; flex-direction: column`
- 新增 `.topbar`：`position: sticky; top: 0; height: 56px; z-index: 100`
- 新增 `.content`：`flex: 1; padding: 24px`

**Phase 3 — 组件样式追加**：

- `.stat-card`, `.status-badge`, `.breadcrumb`, `.search-box` 等
- `.btn-primary` 更新为紫色变量
- 现有页面样式适配新布局（移除旧顶栏相关样式）

### 4.2 回归风险控制

- Phase 1 可独立验证：仅改色值，不改布局
- Phase 2 逐页面适配：先 AppLayout 空壳，再逐个迁移页面
- 每 Phase 完成后 `npm run build` 确保无 CSS 编译错误
- 全站视觉回归：各页面对比 Demo HTML 截图

## 5. 测试策略

### 5.1 前端组件单元测试

| 组件 | 测试点 |
|------|--------|
| StatsCard | 正常渲染、千位分隔符、自定义 color、缺失 props 回退 |
| StatusBadge | 6 色正确渲染、未知 status 灰色回退、不崩溃 |
| Breadcrumb | 单级/多级渲染、最后一项非链接、路径正确 |
| SearchBox | 防抖 300ms、清除按钮、placeholder、空输入 |
| Toast | success 变体渲染、3s 自动消失、与 error 变体共存 |

### 5.2 前端布局集成测试

- AppLayout 嵌套路由：`/`、`/projects`、`/pipelines` 在 Outlet 内渲染
- 侧边栏导航高亮：路由变化时对应项高亮
- 登录/注册页不渲染 Sidebar
- 项目切换后内容区刷新

### 5.3 画布编辑器 E2E

- 拖拽 dataset 节点到画布 → 节点出现
- 节点间连线 → edge 创建
- 点击节点 → 配置面板滑出 → 编辑属性 → 保存
- 保存画布 → GET 再查 → 节点/连线/属性完整还原
- 新建 Pipeline → 空白画布 → 保存 → 创建成功 → 跳转详情

### 5.4 流水线执行视图

- 5 阶段 Tab 渲染：默认选中活跃阶段
- 轮询 `GET /runs/:rid/stages`：阶段状态变化后 UI 更新
- 阶段图标转换：pending → running → done/failed
- 阶段内容区：日志渲染、产物链接渲染
- run 完成：全部阶段绿色勾

### 5.5 后端 run_stages 单元测试

- `PipelineRun` 创建时自动生成 5 条 `RunStage`（status=pending）
- 阶段按序推进：analyze done → design running → ...
- 阶段失败后后续阶段保持 pending
- `GET /runs/:rid/stages` 返回完整 5 阶段数据
- 历史 run（无 stage 数据）返回空列表或适当 fallback

### 5.6 全站视觉回归

- 各页面截图对比 Demo HTML 设计稿
- 紫色主题一致性检查（无色值硬编码遗漏）
- 状态色系统覆盖所有 Badge 使用场景

## 6. Spec Patch（需回写 OpenSpec delta spec）

以下变更在 brainstorming 中发现，需回写到对应的 OpenSpec delta spec 文件：

### Patch 1: proposal.md Impact 节

```diff
- 后端：无需变更（所有需要的 API 已存在）
- 数据库：无需变更
+ 后端 `app/db/models.py`：新增 `RunStage` 模型（run_stages 子表）
+ 后端 `app/routers/runs.py`：新增 `GET /runs/{run_id}/stages` 端点
+ 后端阶段执行器：按序推进 5 阶段状态（analyze→design→execute→evaluate→archive）
+ 数据库：新增 `run_stages` 表（Alembic migration）
```

### Patch 2: design.md Non-Goals

```diff
- 后端 API 变更
- 数据库 schema 变更
+ 后端 API 变更（新增 stages 端点除外）
+ 数据库 schema 变更（新增 run_stages 表除外）
```

### Patch 3: pipeline-execution-view spec — "阶段实时更新" Scenario

```diff
  #### Scenario: 阶段实时更新
  - **WHEN** 阶段状态在后端发生变化
- - **THEN** 前端通过轮询（5s 间隔）自动更新阶段状态和内容
+ - **THEN** 前端通过轮询 `GET /api/runs/{run_id}/stages`（5s 间隔）自动更新各阶段状态、日志、产物和耗时
```

### Patch 4: frontend-layout spec — 导航分组

在 "侧边栏导航" Requirement 的 Scenario 列表中新增：

```markdown
#### Scenario: 导航分组
- **WHEN** 侧边栏渲染导航菜单
- **THEN** 导航项分为两组：主导航（概览、项目管理）和测试工作流（需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史），两组间以视觉分隔线区分
```

## 7. 关键技术风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| CSS 变量替换导致未测试页面颜色异常 | 中 | Phase 1 单独验证 + 逐页视觉检查 |
| 画布从零重写，React Flow 节点/连线交互复杂 | 高 | 复用旧代码思路，独立组件测试，E2E 覆盖 |
| `run_stages` 表扩大后端变更范围 | 中 | 表结构简单（单表、无复杂关联），migration 低风险 |
| 三层导航增加页面深度，用户可能迷路 | 低 | Breadcrumb 组件 + 返回按钮 |
| AppLayout 重构影响所有现有路由 | 中 | 逐页迁移，每个页面迁移后验证功能正常 |
| React Flow canvas 懒加载可能增大首屏 bundle | 低 | `React.lazy()` + Suspense，不影响主路由首屏 |
