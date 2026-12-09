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
