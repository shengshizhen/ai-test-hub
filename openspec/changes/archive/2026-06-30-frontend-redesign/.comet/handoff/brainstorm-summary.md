# Brainstorm Summary

- Change: frontend-redesign
- Date: 2026-06-30

## 确认的技术方案

### 布局架构
- React Router v6 嵌套路由 + AppLayout（Sidebar + TopBar + `<Outlet/>`）
- 侧边栏 220px 固定宽，顶栏 56px，页面切换时侧边栏保持挂载
- 登录/注册页独立全屏（不套 AppLayout），仅换紫色主题
- 侧边栏导航项目感知：无项目时灰显/隐藏需项目的导航项

### 主题系统
- CSS 自定义属性（`:root` 级变量），替换现有 `--primary` 为 `#7c3aed`
- 新增 6 色状态色系统 + 排版变量

### 画布编辑器
- 全新重写（不从 git history 恢复旧代码），参考旧代码和 Demo HTML 思路
- React Flow 只读模式渲染 DAG 详情页（与编辑页共享节点渲染逻辑）

### 流水线执行视图
- **范围扩展**：新增后端 `run_stages` 子表（`run_id`, `stage_name`, `status`, `started_at`, `finished_at`, `log`）
- 每个 PipelineRun 创建时自动生成 5 条阶段记录（analyze/design/execute/evaluate/archive）
- 前端 5 阶段 Tab 展示，轮询更新各阶段真实状态/日志/耗时
- **突破原"不涉及后端"约束**，需回写 proposal/spec 反映范围变更

### 搜索框
- 页面级搜索：搜索行为随当前页面变化（需求页搜需求、Pipeline页搜Pipeline）

### 范围变更（需回写 delta spec）
- `frontend-redesign` 范围从纯前端扩展为前端 + 后端 `run_stages` 表 + 阶段执行逻辑
- proposal.md 的 Impact 需加后端变更
- pipeline-execution-view spec 需更新：阶段数据源从"轮询 run status"改为"轮询 run_stages 表"

## 关键取舍与风险

- **取舍**：画布重写策略选择了代码清洁度（重写）而非速度（恢复旧代码）
- **取舍**：执行视图选择了数据真实性（后端补阶段支持）而非最小范围（纯前端模拟）
- **风险**：后端 `run_stages` 表 + 阶段执行逻辑扩大了范围，可能影响 build 阶段工期
- **风险**：画布从零重写，React Flow 节点/连线交互逻辑需要充分测试

## 测试策略

- 前端组件单元测试：StatsCard、StatusBadge、Breadcrumb、SearchBox、Toast
- 前端布局集成测试：AppLayout 嵌套路由渲染、侧边栏导航高亮
- 画布编辑器 E2E：拖拽节点→连线→配置→保存→还原
- 流水线执行视图：5 阶段 Tab 状态转换、轮询更新
- 后端 `run_stages` 单元测试：阶段创建、状态转换、日志写入
- 全站视觉回归：各页面对比 Demo HTML 截图
