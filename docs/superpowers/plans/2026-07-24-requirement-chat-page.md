# Requirement Chat Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将需求共享对话从弹窗迁移为保留系统导航的独立 VibeFlow 风格页面。

**Architecture:** 新页面通过路由参数加载需求详情和共享对话历史，复用现有 requirements API。需求列表只负责导航；旧弹窗组件和列表状态被删除，避免双入口和两套状态。

**Tech Stack:** React 18、React Router 6、lucide-react、Vitest、Testing Library、现有 REST API。

## Global Constraints

- 路由固定为 `/projects/{pid}/requirements/{rid}/chat`。
- 页面保留 `AppLayout`，顶部必须明确展示当前需求 ID、标题、状态和测试负责人。
- Enter 发送，Shift+Enter 换行；失败保留草稿。
- 保留共享历史、Skill 标识、无模型提示、自动滚动和旧请求隔离。
- 列表对话图标只负责路由跳转，不再打开弹窗。

---

### Task 1: 创建独立需求对话页面

**Files:**
- Create: `frontend/src/pages/RequirementChatPage.jsx`
- Create: `frontend/src/pages/RequirementChatPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Consumes: `requirementsApi.get(pid, rid)`
- Consumes: `requirementsApi.listChatMessages(pid, rid)`
- Consumes: `requirementsApi.sendChatMessage(pid, rid, content)`
- Produces: default React component `RequirementChatPage`

- [ ] 编写失败测试，覆盖需求 ID/标题/状态/测试负责人、共享历史、Skill 标识、发送、Enter、Shift+Enter、错误保留草稿、自动滚动和卸载后旧请求隔离。
- [ ] 运行 `cd frontend && npm test -- --run src/pages/RequirementChatPage.test.jsx`，确认因页面缺失而失败。
- [ ] 创建页面，同时并行加载需求详情和历史；使用请求序号/卸载清理忽略晚到响应。
- [ ] 实现居中消息区、固定输入区、发送状态、错误提示和滚动到底部。
- [ ] `textarea` 的 `onKeyDown` 在 Enter 且未按 Shift 时阻止换行并提交；Shift+Enter 不拦截。
- [ ] 运行聚焦测试并确认通过。
- [ ] 提交 `feat: add requirement chat page`。

### Task 2: 接入路由并切换列表入口

**Files:**
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/App.test.jsx`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.test.jsx`
- Delete: `frontend/src/components/RequirementChatModal.jsx`
- Delete: `frontend/src/components/RequirementChatModal.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Adds lazy route component `RequirementChatPage`
- Navigates to `/projects/${pid}/requirements/${requirement.id}/chat`

- [ ] 更新失败测试：路由能渲染独立页面；点击列表 `需求对话` 图标会导航到新 URL；列表不挂载弹窗。
- [ ] 运行 `cd frontend && npm test -- --run src/App.test.jsx src/pages/RequirementsPage.test.jsx` 并确认失败。
- [ ] 在 `App.jsx` 添加受保护且位于 `AppLayout` 内的新路由。
- [ ] 删除 `chatRequirement` 状态、弹窗 import/mount；图标点击改为 `navigate(...)`。
- [ ] 删除旧弹窗组件、测试和仅服务于弹窗的 CSS。
- [ ] 运行 Task 1/2 所有聚焦测试并确认通过。
- [ ] 提交 `feat: navigate requirements to chat page`。

### Task 3: 全量验证与最终审查

**Files:**
- Modify only files implicated by a regression.

**Interfaces:**
- Consumes Task 1/2 outputs.

- [ ] 运行 `cd frontend && npm test -- --run`，预期全部通过。
- [ ] 运行 `cd frontend && npm run build`，预期成功。
- [ ] 运行 `git diff --check`，确认既有 runtime 脏路径未被暂存。
- [ ] 审查路由保护、需求身份展示、键盘交互、请求竞态和响应式布局。
- [ ] 如无回归，不创建空提交。
