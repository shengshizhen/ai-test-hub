---
change: frontend-redesign
design-doc: docs/superpowers/specs/2026-06-30-frontend-redesign-design.md
base-ref: c6dd897f01c151578791234cee732ef2ca7562e6
archived-with: 2026-06-30-frontend-redesign
---

# AItesthub 前端改版 + 流水线执行视图 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将 AItesthub 前端从蓝色顶栏布局全局改版为紫色侧边栏 + 顶栏布局，新增流水线三层导航（列表/详情画布/编辑）与执行视图（5 阶段 Tab），后端新增 run_stages 子表支撑阶段级粒度的执行追踪。

**Architecture:** 采用 AppLayout（Sidebar + TopBar + Outlet）嵌套路由模式，独立全屏页面（登录/注册）不套 AppLayout。后端新增 RunStage 模型（run_stages 子表）与 `GET /api/runs/{run_id}/stages` 端点，前端执行视图通过 5s 轮询此端点获取阶段级状态。画布编辑器复用 React Flow (`reactflow` 11.x 已在 dependencies)。

**Tech Stack:** React 18 + React Router 6 + Vite / FastAPI + SQLAlchemy (aiosqlite) / React Flow 11.x / CSS 变量主题系统

## Global Constraints

- `--primary` 主色必须为 `#7c3aed`，hover 为 `#6d28d9`
- 所有新组件使用 CSS 变量引用颜色，禁止硬编码色值
- 登录/注册页独立全屏，不套 AppLayout，仅共用紫色 CSS 变量
- 侧边栏需项目上下文的路由项（需求管理、用例集、流程编排、Run 历史）在无选中项目时灰显
- `GET /api/runs/{run_id}/stages` 轮询间隔固定 5s
- 后端新表通过 `init_db()` 幂等 `_ensure_*` 函数创建，遵循现有 pattern
- 前端 `npm run build` 必须在每个 Phase 完成后通过

archived-with: 2026-06-30-frontend-redesign
---

### Task 1: 后端 — RunStage 模型 + stages API 端点

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/routers/runs.py`
- Modify: `backend/app/services/run_repository.py`
- Modify: `frontend/src/api.js`

- [x] **Step 1: Add RunStage model to models.py** — 追加 RunStage 类（run_stages 表），字段：id, run_id (FK→pipeline_runs.id CASCADE), stage_name, status, started_at, finished_at, log, artifacts
- [x] **Step 2: Add PipelineRun.stages relationship** — 在 PipelineRun 类中新增 `stages` relationship (back_populates="run", cascade="all, delete-orphan")
- [x] **Step 3: Add _ensure_run_stages_table to session.py** — 幂等创建 run_stages 表，并在 init_db() 中调用
- [x] **Step 4: Add create_run_stages helper to run_repository.py** — `create_run_stages(db, run_id)` 插入 5 条 pending 阶段记录
- [x] **Step 5: Wire create_run_stages into trigger_run** — 在 runs.py 的 create_run 后调用 create_run_stages
- [x] **Step 6: Add GET /runs/{rid}/stages endpoint** — 返回 RunStagesOut: {run_id, stages: [{id, stage_name, status, started_at, finished_at, log, artifacts}]}
- [x] **Step 7: Add list_stages helper to run_repository.py** — 按 id 排序查询 run_stages
- [x] **Step 8: Add getRunStages to frontend api.js**
- [x] **Step 9: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 2: CSS 主题系统 — 变量替换 + 状态色 + 排版变量

**Files:**
- Modify: `frontend/src/index.css`

- [x] **Step 1: Replace :root CSS variables block** — --primary: #7c3aed, --primary-hover: #6d28d9, --primary-light: #ede9fe, 6 色状态系统, 排版变量
- [x] **Step 2: Update hardcoded blue references** — rgba(47, 111, 235 → rgba(124, 58, 237, 0.12), auth 页面蓝色 → 紫色
- [x] **Step 3: Verify auth page CSS switches to purple** — .auth-btn, .auth-field, .auth-switch a
- [x] **Step 4: Verify build passes** — `cd frontend && npm run build`
- [x] **Step 5: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 3: 全局布局组件 — Sidebar + TopBar + AppLayout

**Files:**
- Create: `frontend/src/components/Sidebar.jsx`
- Create: `frontend/src/components/TopBar.jsx`
- Create: `frontend/src/components/AppLayout.jsx`
- Modify: `frontend/src/index.css`

- [x] **Step 1: Create Sidebar.jsx** — 220px 侧边栏，Logo + 项目切换器 + 导航（主导航/测试工作流两组），路由感知高亮，项目感知灰显
- [x] **Step 2: Create TopBar.jsx** — 56px 顶栏，Breadcrumb 占位 + SearchBox 占位 + 用户区
- [x] **Step 3: Create AppLayout.jsx** — Sidebar + TopBar + Outlet 布局
- [x] **Step 4: Add layout CSS to index.css** — .app-layout, .sidebar, .main-area, .topbar, .content
- [x] **Step 5: Verify build passes**
- [x] **Step 6: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 4: 核心可复用组件 — StatsCard / StatusBadge / Breadcrumb / SearchBox / Toast 增强

**Files:**
- Create: `frontend/src/components/StatsCard.jsx`
- Create: `frontend/src/components/StatusBadge.jsx`
- Create: `frontend/src/components/Breadcrumb.jsx`
- Create: `frontend/src/components/SearchBox.jsx`
- Modify: `frontend/src/components/Toast.jsx`
- Modify: `frontend/src/index.css`

- [x] **Step 1: Create StatsCard.jsx** — icon, value (千位分隔符), label, color props
- [x] **Step 2: Create StatusBadge.jsx** — 6 色状态映射 + 别名（running/done/failed/pass/fail），未知状态灰色回退
- [x] **Step 3: Create Breadcrumb.jsx** — items 数组，`>` 分隔，末项纯文本
- [x] **Step 4: Create SearchBox.jsx** — 搜索图标 + 输入框 + 清除按钮，300ms 防抖
- [x] **Step 5: Update Toast.jsx** — success 变体绿色样式增强
- [x] **Step 6: Add component CSS to index.css** — .stat-card-revamp, .status-badge-revamp, .breadcrumb, .search-box
- [x] **Step 7: Verify build passes**
- [x] **Step 8: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 5: 路由重构 — App.jsx 改为嵌套路由

**Files:**
- Modify: `frontend/src/App.jsx`
- Create: `frontend/src/pages/PipelineListPage.jsx` (stub)
- Create: `frontend/src/pages/PipelineDetailPage.jsx` (stub)
- Create: `frontend/src/pages/PipelineEditPage.jsx` (stub)
- Create: `frontend/src/pages/PipelineRunPage.jsx` (stub)

- [x] **Step 1: Rewrite App.jsx** — Routes 重构：login/register 独立路由，其余嵌套在 AppLayout 下，新增 pipeline 路由
- [x] **Step 2: Remove old NavBar and .app/.app-header references** — 移除旧布局代码
- [x] **Step 3: Create pipeline page stubs** — 4 个占位页面组件（简单占位 UI）
- [x] **Step 4: Verify all routes functional** — build + manual check
- [x] **Step 5: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 6: 现有页面 UI 对齐

**Files:**
- Modify: `frontend/src/pages/ProjectsPage.jsx`
- Modify: `frontend/src/pages/SkillsPage.jsx`
- Modify: `frontend/src/pages/ConfigPage.jsx`
- Modify: `frontend/src/pages/SuitesPage.jsx`
- Modify: `frontend/src/pages/RunsPage.jsx`
- Modify: `frontend/src/pages/ChatPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/Login.jsx`
- Modify: `frontend/src/pages/Register.jsx`

- [x] **Step 1: Update ProjectsPage.jsx** — 顶部 StatsCard 行 + SearchBox + 项目卡片网格
- [x] **Step 2: Update SkillsPage.jsx** — StatsCard 行 + SearchBox 过滤
- [x] **Step 3: Update ConfigPage.jsx** — StatusBadge 替换内联标签
- [x] **Step 4: Update SuitesPage.jsx** — StatsCard 行 + StatusBadge
- [x] **Step 5: Update RunsPage.jsx** — StatsCard + StatusBadge
- [x] **Step 6: Update ChatPage.jsx** — 适配新布局高度
- [x] **Step 7: Update RequirementsPage.jsx** — StatsCard + SearchBox + StatusBadge
- [x] **Step 8: Auth page theme check** — Login/Register 紫色对齐
- [x] **Step 9: Verify build passes after each page update**
- [x] **Step 10: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 7: 流程编排三层导航 — PipelineListPage / PipelineDetailPage / PipelineEditPage

**Files:**
- Overwrite stubs: `frontend/src/pages/PipelineListPage.jsx`
- Overwrite stubs: `frontend/src/pages/PipelineDetailPage.jsx`
- Overwrite stubs: `frontend/src/pages/PipelineEditPage.jsx`
- Create: `frontend/src/components/PipelineDAGViewer.jsx`
- Create: `frontend/src/components/ReactFlowCanvas.jsx`
- Create: `frontend/src/components/CanvasToolbar.jsx`
- Create: `frontend/src/components/NodeConfigPanel.jsx`
- Create: `frontend/src/components/nodes/DatasetNode.jsx`
- Create: `frontend/src/components/nodes/ModelNode.jsx`
- Create: `frontend/src/components/nodes/RuleNode.jsx`
- Create: `frontend/src/components/nodes/RunNode.jsx`
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/index.css`

- [x] **Step 1: Add Pipeline API methods to api.js** — listPipelines, getPipeline, createPipeline, updatePipeline, deletePipeline
- [x] **Step 2: Create PipelineListPage.jsx** — 卡片网格 + 搜索 + 空状态引导 + 新建/删除按钮
- [x] **Step 3: Create custom React Flow node components** — DatasetNode (蓝), ModelNode (绿), RuleNode (橙), RunNode (紫)
- [x] **Step 4: Create ReactFlowCanvas.jsx** — 核心画布组件，readOnly/editable 双模式
- [x] **Step 5: Create PipelineDAGViewer.jsx** — 只读 DAG 渲染（复用 ReactFlowCanvas readOnly=true）
- [x] **Step 6: Create CanvasToolbar.jsx** — 添加节点按钮 + 保存 + 返回
- [x] **Step 7: Create NodeConfigPanel.jsx** — 侧边配置面板（根据节点类型显示不同配置项）
- [x] **Step 8: Create PipelineDetailPage.jsx** — 元数据 + 只读 DAG + 历史运行列表 + 编辑/运行按钮
- [x] **Step 9: Create PipelineEditPage.jsx** — 画布编辑器主页面（集成 CanvasToolbar + ReactFlowCanvas + NodeConfigPanel）
- [x] **Step 10: Add pipeline node CSS** — .pipeline-node, .dataset-node, .model-node, .rule-node, .run-node, .node-config-panel
- [x] **Step 11: Verify build passes**
- [x] **Step 12: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 8: 流水线执行视图 — PipelineRunPage

**Files:**
- Overwrite stub: `frontend/src/pages/PipelineRunPage.jsx`
- Modify: `frontend/src/index.css`

- [x] **Step 1: Create PipelineRunPage.jsx** — 顶部运行摘要条 + 5 阶段 Tab + 阶段内容区（日志/产物/耗时），5s 轮询 `GET /runs/:rid/stages`
- [x] **Step 2: Add stage tab CSS** — .stage-tabs, .stage-tab, .stage-icon-*, spin animation
- [x] **Step 3: Verify build passes**
- [x] **Step 4: Commit**

archived-with: 2026-06-30-frontend-redesign
---

### Task 9: 集成验证与收尾

- [x] **Step 1: Full build verification** — `cd frontend && npm run build` (zero errors)
- [x] **Step 2: CSS cleanup** — 移除旧 .app/.app-header/.app-main 样式，确认无残留引用
- [x] **Step 3: Route coverage check** — 验证 15 个路由全覆盖
- [x] **Step 4: Sidebar project-aware navigation check** — 无项目时需求项灰显
- [x] **Step 5: Backend startup verification** — RunStage 模型、init_db、runs router 无 import 错误
- [x] **Step 6: Backend tests** — `cd backend && python -m pytest backend/tests/ -x -q`
- [x] **Step 7: Final commit**

archived-with: 2026-06-30-frontend-redesign
---

## Implementation Order

```
Task 1 (Backend RunStage) ──┐
                            ├──> Task 5 (Route Restructure) ──> Task 6 (Page Alignment)
Task 2 (CSS Variables) ─────┤                                      │
                            │                                      ▼
Task 3 (Layout Components)──┤                               Task 7 (Pipeline Pages)
                            │                                      │
Task 4 (Core Components) ───┘                                      ▼
                                                             Task 8 (Execution View)
                                                                      │
                                                                      ▼
                                                               Task 9 (Integration Verify)
```

- Tasks 1-4 can be done in parallel (different files, no conflicts)
- Task 5 depends on Tasks 3-4 (needs AppLayout and components)
- Task 6 depends on Tasks 4-5 (pages use new layout and components)
- Task 7 depends on Tasks 1-6 (needs backend API, layout, all components)
- Task 8 depends on Tasks 1, 4, 5 (needs RunStage API, StatusBadge, AppLayout)
- Task 9 depends on all preceding tasks
