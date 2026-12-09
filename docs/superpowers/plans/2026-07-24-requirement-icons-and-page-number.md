# Requirement Icons and Page Number Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 使用 Lucide 公共图标优化需求列表操作，并修复 TeamCycle 需求分页字段。

**Architecture:** 前端仅替换按钮内容并复用现有紧凑按钮样式；后端仅改变 TeamCycle 客户端上游 payload 的字段名。本地 API 继续使用 `page`/`page_size`，避免影响现有页面与响应格式。

**Tech Stack:** React、lucide-react、FastAPI client、Vitest、pytest。

## Global Constraints

- 上传使用 `Upload` 图标，对话使用 `MessageCircle` 图标。
- 图标按钮必须保留 `title` 和 `aria-label`。
- TeamCycle `requirement_list_page` payload 必须使用 `pageNo`，不得发送 `page`。
- 不修改现有上传、对话、分页组件和本地 API 参数。

---

### Task 1: 修复 TeamCycle 上游分页字段

**Files:**
- Modify: `backend/app/services/teamcycle_client.py`
- Modify: `backend/tests/test_teamcycle_client.py`

**Interfaces:**
- Preserves: `list_requirements_page(project_id: int, page: int, page_size: int)`
- Changes upstream payload to: `{"projectId": id, "pageSize": size, "pageNo": page}`

- [ ] 更新测试断言 payload 包含 `pageNo: 2` 且不包含 `page`。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_teamcycle_client.py -q`，确认测试先失败。
- [ ] 将客户端 payload 的 `"page": page` 改为 `"pageNo": page`。
- [ ] 重跑测试并确认通过。
- [ ] 提交 `fix: use TeamCycle pageNo pagination`。

### Task 2: 使用 Lucide 图标组件

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`
- Modify: `frontend/src/pages/RequirementsPage.jsx`
- Modify: `frontend/src/pages/RequirementsPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Imports: `Upload`, `MessageCircle` from `lucide-react`
- Preserves accessible names: `上传主需求文档`/`替换主需求文档` and `需求对话`

- [ ] 更新页面测试，断言上传和对话操作具有可访问名称且不显示 `↑` 或“需求对话”可见文案。
- [ ] 运行 `cd frontend && npm test -- --run src/pages/RequirementsPage.test.jsx`，确认测试先失败。
- [ ] 安装 `lucide-react`，导入 `Upload`、`MessageCircle`。
- [ ] 上传按钮渲染 `<Upload aria-hidden="true" size={16} />`；上传中保留现有加载字符。
- [ ] 对话按钮改为紧凑图标按钮，渲染 `<MessageCircle aria-hidden="true" size={16} />`，保留 `title="需求对话"` 和 `aria-label="需求对话"`。
- [ ] 统一图标按钮 hover/focus/disabled 样式，不改变事件处理。
- [ ] 运行页面测试、前端全量测试和 `npm run build`。
- [ ] 提交 `feat: use shared icons for requirement actions`。

### Task 3: 集成验证

**Files:**
- Modify only files implicated by a regression.

**Interfaces:**
- Consumes Task 1 and Task 2 outputs.

- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_teamcycle_client.py backend/tests/test_requirements.py -q`。
- [ ] 运行 `cd frontend && npm test -- --run`。
- [ ] 运行 `cd frontend && npm run build`。
- [ ] 运行 `git diff --check` 并确认三个既有运行时脏路径未被暂存。
- [ ] 如无失败，不创建额外空提交。
