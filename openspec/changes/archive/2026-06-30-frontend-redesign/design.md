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

**路由设计**：三个独立路由，页面间通过 `useNavigate()` 导航，`PipelineDetailPage` 展示只读 DAG（可用 React Flow 只读模式或 SVG 渲染），`PipelineEditPage` 为可编辑画布。

**理由**：
- 对齐 Demo 交互模式
- 详情页可展示运行历史、结果矩阵等元数据（只读）
- 编辑页专注画布操作，职责分离

**备选 B**（已否决）：保持现有画布直接编辑 — 缺少列表/详情中间层，无法满足 Demo 的完整交互流程。

### 5. 流水线执行视图

**方案**：`PipelineRunPage` — 5 阶段 Tab 页，展示某次 Pipeline 运行的完整生命周期。

5 阶段 Tab：分析 → 设计 → 执行 → 评估 → 归档

每个 Tab 内容：
- 阶段状态图标（pending/running/done/failed）
- 阶段日志/输出
- 阶段产物链接（如设计文档、测试报告）

**理由**：
- 后端已有完整的 PipelineRun / RunResult 数据模型
- API 已支持 run 状态查询和结果拉取
- 前端通过轮询（已有 RunsPage 中的轮询模式）更新阶段状态

### 6. 现有页面对齐策略

每个现有页面按以下顺序对齐 Demo：
1. 页面顶部：StatsCard 行（4 列统计）
2. 操作栏：搜索框 + Filter + 新建按钮
3. 内容区：卡片/表格/列表（按 Demo 样式）
4. Modal/Drawer：详情弹窗对齐 Demo 弹窗样式

## Risks / Trade-offs

- **[回归风险]** 全局 CSS 变量替换可能影响未测试的页面 → 替换后逐页验收
- **[画布恢复]** 前端画布编辑器之前被移除，需从 git history 恢复或重写 → 优先从 git history 查找 `workflow-orchestration` 归档前的 Canvas 代码，如不可恢复则重写
- **[导航复杂度]** 三层导航增加页面深度 → 面包屑组件确保用户不迷路
- **[性能]** React Flow 画布懒加载（`React.lazy`），避免增大主 bundle
