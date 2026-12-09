## 1. 主题系统（CSS 变量 + 全局样式）

- [x] 1.1 替换 `index.css` 中的 `:root` CSS 变量：`--primary` 从 `#2f6feb` 改为 `#7c3aed`，新增 `--primary-hover: #6d28d9`、`--primary-light: #ede9fe`，对齐 Demo 色彩体系
- [x] 1.2 新增 6 色状态色系统变量（success/warning/error/info/pending/archived）和排版变量（字号/字重/行高）
- [x] 1.3 更新全局按钮样式（`.btn-primary` 等）、选中态、聚焦态使用新紫色变量
- [x] 1.4 验证：各页面在紫色主题下视觉正常，无色值硬编码遗漏

## 2. 全局布局（Sidebar + TopBar + AppLayout）

- [x] 2.1 创建 `Sidebar` 组件（220px 固定宽度，含 Logo + 项目切换器 + 导航菜单，路由感知高亮）
- [x] 2.2 创建 `TopBar` 组件（56px，含 Breadcrumb + SearchBox + 用户操作区）
- [x] 2.3 创建 `AppLayout` 组件（Sidebar + TopBar + `<Outlet/>` 内容区）
- [x] 2.4 修改 `App.jsx`：路由包裹在 AppLayout 内，移除旧版 NavBar 导航，确保现有所有路由在新布局下可用
- [x] 2.5 验证：所有页面在侧边栏布局下正常渲染，侧边栏切换不闪烁，面包屑正确

## 3. 核心可复用组件

- [x] 3.1 创建 `StatsCard` 组件（图标 + 数值 + 标签，4 列网格，千位分隔符，悬停微动效）
- [x] 3.2 创建 `StatusBadge` 组件（颜色圆点 + 状态文字，6 色映射，未知状态默认灰）
- [x] 3.3 创建 `Breadcrumb` 组件（接收 items 数组，`>` 分隔，末项纯文本，前项可点击）
- [x] 3.4 创建 `SearchBox` 组件（搜索图标 + 输入框 + 清除按钮，300ms 防抖）
- [x] 3.5 增强 `Toast` 组件：success 绿色变体（绿色图标 + 绿色边框 + 浅绿背景，3 秒自动消失）
- [x] 3.6 验证：各组件在 Storybook/页面中独立渲染正常，props 覆盖所有边界情况

## 4. 现有页面 UI 对齐

- [x] 4.1 `ProjectsPage` UI 对齐：顶部 StatsCard 行 + 搜索/新建操作栏 + 卡片网格对齐 Demo 样式
- [x] 4.2 `RequirementsPage` UI 对齐：顶部 StatsCard 行 + 搜索/筛选操作栏 + 列表/卡片对齐 Demo 样式
- [x] 4.3 `SkillsPage` UI 对齐：顶部 StatsCard 行 + 卡片网格对齐 Demo 样式
- [x] 4.4 `ConfigPage`（模型管理）UI 对齐：按 provider 分组展示模型卡片 + 连通性状态 Badge
- [x] 4.5 `ChatPage`、`SuitesPage`、`RunsPage` 整合到新布局并 UI 对齐
- [x] 4.6 验证：各页面功能正常（CRUD、搜索、筛选、Modal 等），视觉对齐 Demo 设计稿

## 5. 流程编排三层导航

- [x] 5.1 创建 `PipelineListPage`（`/pipelines`）：卡片网格 + 搜索 + 空状态引导 + 新建按钮
- [x] 5.2 创建 `PipelineDetailPage`（`/pipelines/:id`）：元数据展示 + DAG 只读可视化 + 历史运行列表 + 编辑/运行按钮
- [x] 5.3 恢复/重写 `PipelineEditPage`（`/pipelines/:id/edit`）：React Flow 画布编辑器（拖拽 4 类节点 + 有向连线 + 节点配置面板 + 保存）
- [x] 5.4 新建画布路由（`/pipelines/new`）：空白画布编辑器，保存后创建 Pipeline 并跳转详情
- [x] 5.5 验证：三层导航完整可用（列表→详情→编辑→返回），画布编辑保存/还原正常

## 6. 流水线执行视图

- [x] 6.1 创建 `PipelineRunPage`（`/pipelines/:id/runs/:runId`）：顶部运行摘要条 + 5 阶段 Tab
- [x] 6.2 实现阶段 Tab 状态展示（pending 灰圈 / running 蓝旋转 / done 绿勾 / failed 红叉）和 5s 轮询更新
- [x] 6.3 实现阶段内容区（日志/Markdown 输出 + 产物链接 + 耗时）
- [x] 6.4 验证：触发 run → 执行视图实时展示阶段进展 → 完成后显示全绿勾

## 7. 路由与导航整合

- [x] 7.1 在 Sidebar 添加"流程编排"导航项，链接到 `/pipelines`
- [x] 7.2 确保所有路由（现有 + 新增）在 AppLayout 下正确嵌套
- [x] 7.3 前端 `npm run build` 无错误
- [x] 7.4 验证：全站导航畅通，面包屑正确，无 404 或路由冲突
