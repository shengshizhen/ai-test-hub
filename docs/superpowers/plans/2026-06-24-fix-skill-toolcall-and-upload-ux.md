---
change: fix-skill-toolcall-and-upload-ux
design-doc: docs/superpowers/specs/2026-06-24-fix-skill-toolcall-and-upload-ux-design.md
base-ref: 38828b14d863e9a8f8762bc19bccc505383373b9
archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

# fix-skill-toolcall-and-upload-ux 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把两处已在 main 落地并验证的行为（tool_call 消息 OpenAI 兼容格式、上传文档自动回填引用路径）补录为正式 delta requirement，并完成代码/测试/文档一致性验证与构建门禁。

**Architecture:** 这是一个「先修复、后补规格」的回写型 change（workflow=full）。两处代码修复已提交进 main 且位于 base_ref `38828b1` 之前：
- `1de3970` fix(agent-core): add type=function to assistant tool_call messages
- `fc3e191` fix(chat): auto-insert doc path into input on upload/drop

本 change 的实际新工作 = **delta spec 落地确认 + 代码/测试/文档一致性验证 + 构建验证**。不重新实现代码。任务以「确认 + 验证 + 提交勾选」为主，每个任务有独立可测的 done 判据。

**Tech Stack:** OpenSpec delta spec（`## ADDED Requirements`）、Python pytest（后端）、npm build（前端 Vite/React）、`bash scripts/build.sh` 一致性门禁。

## Global Constraints

- 代码已修复：禁止在本 change 内重写 `backend/app/agent/core.py` 或 `frontend/src/pages/ChatPage.jsx` 的实现逻辑；如验证发现实际状态与 design doc 描述不符，回 build 按「中改」走 brainstorming，不得在验证任务里顺手改代码。
- delta 形式：全部 `## ADDED Requirements`，不重写既有 requirement（design §3 D3）。
- 归属：tool_call 兼容 → `skill-execution`；上传回填 → `test-case-generation`；不新建 session/attachment capability（design §3 D1/D2）。
- 一致性门禁唯一入口：`bash scripts/build.sh`（pytest + 前端构建，任一失败即整体失败）。
- TDD 保留：`test_assistant_tool_call_message_has_type_field` 必须始终存在于测试套件且绿。
- 安全约定不变：api_key 仅作 `key_env`、始终掩码；sessions.py 上传用 basename 沙箱化。

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 1: 确认 skill-execution delta requirement 落地

**Files:**
- Verify: `openspec/changes/fix-skill-toolcall-and-upload-ux/specs/skill-execution/spec.md`
- Reference: `docs/superpowers/specs/2026-06-24-fix-skill-toolcall-and-upload-ux-design.md` §2.1

**Interfaces:**
- Consumes: design §2.1 的 tool_call 结构契约（`type:"function"` + `function.arguments` JSON 字符串）。
- Produces: 一份已验证的 delta spec，其 requirement 标题与 3 个 scenario 覆盖 design §2.1 全部要点，供 Task 3/5 一致性检查引用。

**Done 判据：** delta 文件以 `## ADDED Requirements` 开头，含 1 个 requirement「tool_call 消息需符合 OpenAI 兼容格式」，且覆盖严格 provider 续轮 / 标准兼容 / arguments 序列化 3 个 scenario，每个 scenario 都能在代码事实中找到对应落点。

- [x] **Step 1: 读 delta spec 文件，确认结构正确**

读：`openspec/changes/fix-skill-toolcall-and-upload-ux/specs/skill-execution/spec.md`

Expected:
- 第 1 行为 `## ADDED Requirements`（非 MODIFIED，符合 design §3 D3）。
- 存在 `### Requirement: tool_call 消息需符合 OpenAI 兼容格式`。
- SHALL 用词要求每个 tool_call 元素含顶层 `type: "function"` 与 `function: { name, arguments(json-string) }`，`arguments` MUST 为合法 JSON 字符串。

- [x] **Step 2: 确认 3 个 scenario 齐全且与 design 对齐**

逐条核对 scenario：
1. 「严格 OpenAI 兼容 provider 接受 tool_call 续轮」— 对应 design §1 DeepSeek 400 场景。
2. 「标准 OpenAI 同样兼容」— 对应 design §2.1 兼容性说明。
3. 「arguments 序列化为合法 JSON 字串」— 对应 `ensure_ascii=False` 中文处理。

Expected: 3 scenario 全部存在，WHEN/THEN 描述与 design §2.1 无矛盾。

- [x] **Step 3: 记录验证结果并勾选 tasks.md**

在 `openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md` 勾选 `1.1`。
若任意一项不符，停止并在最终报告标注「需回 build 补 delta」，**不得**在验证任务里直接编辑 delta。

- [x] **Step 4: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): confirm skill-execution delta requirement (task 1.1)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 2: 确认 test-case-generation delta requirement 落地

**Files:**
- Verify: `openspec/changes/fix-skill-toolcall-and-upload-ux/specs/test-case-generation/spec.md`
- Reference: `docs/superpowers/specs/2026-06-24-fix-skill-toolcall-and-upload-ux-design.md` §2.2

**Interfaces:**
- Consumes: design §2.2 的 onFiles 分支契约（文档回填 / 图片走 vision / chip 可点击）。
- Produces: 一份已验证的 delta spec，其 requirement 与 4 个 scenario 覆盖 design §2.2 全部要点，供 Task 3/5 引用。

**Done 判据：** delta 文件含 1 个 requirement「上传需求文档自动回填引用路径」，覆盖上传 / 拖拽 / 图片不回填 / 再次插入 4 个 scenario，全部能在代码事实中找到对应落点。

- [x] **Step 1: 读 delta spec 文件，确认结构正确**

读：`openspec/changes/fix-skill-toolcall-and-upload-ux/specs/test-case-generation/spec.md`

Expected:
- 第 1 行为 `## ADDED Requirements`。
- 存在 `### Requirement: 上传需求文档自动回填引用路径`。
- SHALL 要求非图片文档上传后自动把 workspace 相对路径插入输入框；图片 SHALL 作 vision 输入不回填；SHALL 允许点击路径条再次插入。

- [x] **Step 2: 确认 4 个 scenario 齐全且与 design 对齐**

逐条核对 scenario：
1. 「上传非图片文档自动填路径」— 对应 onFiles 文档分支 `insertDocPath`。
2. 「拖拽上传同样自动回填」— 对应 composer `onDrop` → `onFiles`。
3. 「图片附件不回填路径」— 对应 IMAGE_EXT 分支走 `setImages`。
4. 「路径条可点击再次插入」— 对应 docs chip `onClick={() => insertDocPath(d.path)}`。

Expected: 4 scenario 全部存在，与 design §2.2 无矛盾。

- [x] **Step 3: 记录验证结果并勾选 tasks.md**

在 `tasks.md` 勾选 `1.2`。若不符，停止并标注「需回 build 补 delta」，不在验证任务里编辑 delta。

- [x] **Step 4: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): confirm test-case-generation delta requirement (task 1.2)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 3: 代码/测试一致性验证 — tool_call 消息格式

**Files:**
- Verify: `backend/app/agent/core.py:139-145`（tool_calls 构造）
- Verify: `backend/app/agent/core.py:152`（tool 结果消息 tool_call_id）
- Verify: `backend/tests/test_agent_core.py:94-117`（`test_assistant_tool_call_message_has_type_field`）

**Interfaces:**
- Consumes: Task 1 确认的 delta requirement（3 scenario）。
- Produces: 一份「代码事实 ↔ delta scenario」双向映射表，证明每个 scenario 有代码/测试落点。供 Task 5 一致性门禁复用。

**Done 判据：** `core.py:139-145` 的 `tool_calls` 列表每个元素含 `id` / `type:"function"` / `function.{name, arguments}`，且 `arguments = json.dumps(tc.tool_args, ensure_ascii=False)`；测试 `test_assistant_tool_call_message_has_type_field` 存在并断言 `type=="function"` 与 `function.name/arguments`。

- [x] **Step 1: 确认 core.py 实现与 design §2.1 / delta 完全一致**

读 `backend/app/agent/core.py` 的 `_turn_loop`（约 136-145 行）。Expected 与下完全一致：

```python
"tool_calls": [
    {"id": tc.tool_id, "type": "function",
     "function": {"name": tc.tool_name,
                  "arguments": json.dumps(tc.tool_args, ensure_ascii=False)}}
    for tc in tool_calls
],
```

核对项：
- 顶层 `type: "function"` 存在 → 满足 delta scenario 1（严格 provider 续轮）。
- `arguments` 为 `json.dumps(..., ensure_ascii=False)` 字符串 → 满足 delta scenario 3（非 ASCII 中文）。
- 标准 OpenAI 同时兼容（同结构属标准规范）→ 满足 delta scenario 2。

- [x] **Step 2: 确认 tool 结果消息仍含 tool_call_id（相关但无需变更项）**

读 `core.py:152`。Expected：

```python
messages.append({"role": "tool", "tool_call_id": tc.tool_id, "content": result.content})
```

确认 `tool_call_id` 存在（design §2.1 注：此为相关但无需变更项，仅记录一致性）。

- [x] **Step 3: 确认测试存在且断言正确**

读 `backend/tests/test_agent_core.py:94-117`。Expected 测试：
- 构造 `read` 工具调用后 finish 的脚本，跑完整 `core.run`。
- 取第二轮 `fake.received[1]`，断言 assistant tool_call 消息每个元素 `tc.get("type") == "function"` 且 `function` 含 `name` / `arguments`。

- [x] **Step 4: 单独跑该测试确认绿**

Run:
```bash
cd backend && python3 -m pytest tests/test_agent_core.py::test_assistant_tool_call_message_has_type_field -v
```
Expected: `PASSED`（1 passed）。若 FAIL，停止并按 systematic-debugging 定位根因（很可能是环境/依赖问题，而非代码——代码已在 main 验证过），不得直接改实现。

- [x] **Step 5: 记录映射并勾选 tasks.md**

在 `tasks.md` 勾选 `2.1`。记录「3 scenario 全部有代码 + 测试落点」到最终验证报告素材。

- [x] **Step 6: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): verify tool_call message format consistency (task 2.1)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 4: 代码一致性验证 — 上传文档自动回填路径

**Files:**
- Verify: `frontend/src/pages/ChatPage.jsx:73-93`（`onFiles` 分支）
- Verify: `frontend/src/pages/ChatPage.jsx:102-104`（`insertDocPath`）
- Verify: `frontend/src/pages/ChatPage.jsx:284-293`（docs chip 点击）
- Verify: `backend/app/routers/sessions.py:140-158`（上传返回 path，basename 沙箱化）
- Verify: `docs/api-contract.md:87,93`（§4.1 attachments 路径形式）

**Interfaces:**
- Consumes: Task 2 确认的 delta requirement（4 scenario）。
- Produces: 「前端/后端/契约 ↔ delta scenario」映射，供 Task 5 复用。

**Done 判据：** `onFiles` 文档分支调 `insertDocPath(r.path)`，图片分支走 `setImages` 不回填；`insertDocPath` 追加路径到 input；docs chip `onClick` 再次调用 `insertDocPath`；sessions 上传返回 `path = sessions/{id}/{name}` 且 basename 沙箱化；api-contract §4.1 示例为路径形式。

- [x] **Step 1: 确认 onFiles 分支逻辑（scenario 1 上传 + scenario 3 图片不回填）**

读 `frontend/src/pages/ChatPage.jsx:73-93`。Expected 核对：
- `IMAGE_EXT = [".png", ".jpg", ".jpeg", ".gif", ".webp"]`（顶部第 6 行）。
- `if (r.kind === "image" || IMAGE_EXT.includes(ext))` → `setImages(...)`，**不**调 `insertDocPath`。→ 满足 scenario 3（图片不回填）。
- `else` → `setDocs(...)` 后立即 `insertDocPath(r.path)`。→ 满足 scenario 1（上传自动填）。

- [x] **Step 2: 确认拖拽同样进入 onFiles（scenario 2）**

读 `frontend/src/pages/ChatPage.jsx:250-262`（composer 的 `onDragOver` / `onDrop`）。Expected：`onDrop` 调 `onFiles(e.dataTransfer.files)`，与附件按钮走同一 `onFiles`。→ 满足 scenario 2（拖拽同样回填）。

- [x] **Step 3: 确认 insertDocPath 与 docs chip 点击（scenario 4 再次插入）**

读 `ChatPage.jsx:102-104` 与 `284-293`。Expected：
- `insertDocPath(path)` = `setInput((prev) => (prev.trim() ? \`${prev.trim()} ${path}\` : path))`。
- docs chip：`onClick={() => insertDocPath(d.path)}` + `title="点击再次把路径插入到输入框"`。→ 满足 scenario 4。

- [x] **Step 4: 确认后端上传返回 workspace 相对路径且 basename 沙箱化**

读 `backend/app/routers/sessions.py:140-158`。Expected 核对：
- 取 basename 剥离目录分隔符，再经 `resolve_workspace_path` 沙箱化（defense in depth）。
- `rel_path = f"sessions/{session_id}/{safe_name}"`。
- 返回 `{"name": safe_name, "path": rel_path, "kind": kind}`。
确认前端 `insertDocPath(r.path)` 收到的正是 `sessions/{id}/{name}`。

- [x] **Step 5: 确认 api-contract §4.1 示例为路径形式（task 3.1）**

读 `docs/api-contract.md` 第 87、93 行附近。Expected：
- `POST /api/sessions/{id}/upload` → 201 `{ name, path, kind }`。
- chat 请求体示例 `"attachments": ["sessions/2/req.md"]`（workspace 相对路径形式）。
确认契约文档与实现一致，无需改动。

- [x] **Step 6: 记录映射并勾选 tasks.md**

在 `tasks.md` 勾选 `2.2` 与 `3.1`。记录「4 scenario 全部有前端/后端/契约落点」。

- [x] **Step 7: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): verify upload doc path backfill consistency (tasks 2.2, 3.1)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 5: 构建门禁 — `bash scripts/build.sh` 全绿

**Files:**
- Run: `scripts/build.sh`（后端 pytest + 前端 `npm run build`）

**Interfaces:**
- Consumes: Task 1-4 的一致性结论（代码/测试/契约均与 delta 对齐）。
- Produces: 一次全绿构建运行，作为 verify 阶段 `verify_result` 的硬证据。

**Done 判据：** `bash scripts/build.sh` 输出 `=== build.sh: ALL PASSED ===`；后端 pytest 无 failure，前端生产构建成功。

- [x] **Step 1: 运行统一构建入口**

Run:
```bash
bash scripts/build.sh
```
Expected:
- `=== [1/2] backend: pytest ===` 段：所有测试 PASSED（含 `test_assistant_tool_call_message_has_type_field`、sessions 上传/路径穿越/空文件名相关测试）。
- `=== [2/2] frontend: npm run build ===` 段：Vite 生产构建成功，无 error。
- 末行 `=== build.sh: ALL PASSED ===`。

- [x] **Step 2: 失败处理（仅在失败时执行）**

若任一段失败：停止，加载 `systematic-debugging` skill 定位根因。
- 因代码已 base_ref 前修复且验证过，failure 极可能是环境（依赖缺失、node_modules 未装、Python 包未装）。
- 禁止在本任务直接改 `core.py` / `ChatPage.jsx` 实现。如确属代码缺陷，回 build 走「中改」流程，不在验证任务里夹带修改。

- [x] **Step 3: 勾选 tasks.md**

在 `tasks.md` 勾选 `4.1`。记录构建输出末行作为证据。

- [x] **Step 4: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): build gate green (task 4.1)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

### Task 6: delta 与 design 一致性终检

**Files:**
- Review: `openspec/changes/fix-skill-toolcall-and-upload-ux/specs/skill-execution/spec.md`
- Review: `openspec/changes/fix-skill-toolcall-and-upload-ux/specs/test-case-generation/spec.md`
- Review: `docs/superpowers/specs/2026-06-24-fix-skill-toolcall-and-upload-ux-design.md`

**Interfaces:**
- Consumes: Task 1-5 的全部结论与映射表。
- Produces: 一份终检结论：delta 与 design doc 无矛盾、两 requirement 全部 scenario 被代码/测试覆盖、无遗留漂移。供 verify 阶段直接采信。

**Done 判据：** 逐条核对 design §2.1/§2.2 每个要点 → 都能在 delta 找到对应 requirement/scenario → 都能在代码/测试找到落点（Task 3/4 映射）；无矛盾项；非目标（design §6）未被越界。

- [x] **Step 1: 逐条核对 design 要点 ↔ delta ↔ 代码落点**

整理三栏映射（要点 | delta scenario | 代码/测试落点），核对无遗漏：

| design 要点 | delta scenario | 落点 |
|---|---|---|
| tool_call 顶层 type=function | skill-execution scenario 1 | `core.py:140` + `test_agent_core.py:116` |
| 标准 OpenAI 兼容 | skill-execution scenario 2 | 同结构属标准规范（推理项） |
| arguments JSON 字符串 ensure_ascii=False | skill-execution scenario 3 | `core.py:142` |
| 上传非图片文档回填路径 | test-case-generation scenario 1 | `ChatPage.jsx:85-87` |
| 拖拽同样回填 | test-case-generation scenario 2 | `ChatPage.jsx:260` (onDrop→onFiles) |
| 图片不回填走 vision | test-case-generation scenario 3 | `ChatPage.jsx:82-83` |
| 路径条可点击再次插入 | test-case-generation scenario 4 | `ChatPage.jsx:289` |

Expected: 7 行全部填满，无空缺。

- [x] **Step 2: 核对非目标未被越界（design §6）**

确认本 change 未引入：新 API 契约、新 capability、provider 抽象重做、exec/shell、api_key 作明文/非掩码、回溯重写既有 requirement。
Expected: 全部未越界。

- [x] **Step 3: 勾选 tasks.md 并收尾**

在 `tasks.md` 勾选 `4.2`。所有 9 个子任务（1.1/1.2/2.1/2.2/3.1/4.1/4.2）此时应全部 `[x]`。
产出终检结论文字（供 verify 阶段 `verification_report` 使用）。

- [x] **Step 4: Commit**

```bash
git add openspec/changes/fix-skill-toolcall-and-upload-ux/tasks.md
git commit -m "docs(change): final delta/design consistency check (task 4.2)"
```

archived-with: 2026-06-24-fix-skill-toolcall-and-upload-ux
---

## Self-Review

**1. Spec 覆盖：**
- design §2.1（tool_call 格式）→ Task 1（delta）+ Task 3（代码/测试）。覆盖。
- design §2.2（上传回填）→ Task 2（delta）+ Task 4（前端/后端/契约）。覆盖。
- design §4（测试策略：后端断言 + 前端 build + 一致性门禁）→ Task 3.4 + Task 4 + Task 5。覆盖。
- tasks.md 9 个子任务 → Task 1-6 逐项映射（1.1→T1, 1.2→T2, 2.1→T3, 2.2/3.1→T4, 4.1→T5, 4.2→T6）。全覆盖，无遗漏。

**2. Placeholder 扫描：** 无 TBD/TODO/「适当处理」类占位。所有代码核对均给出确切行号与期望文本；构建命令为确切 `bash scripts/build.sh` 并给出期望末行。

**3. 类型/命名一致性：** `insertDocPath` / `onFiles` / `setDocs` / `setImages` / `IMAGE_EXT` / `tool_call_id` / `ensure_ascii=False` 在所有任务中命名一致，与实际源码一致。

**张力声明（诚实标注）：** 本 plan 与标准 writing-plans 的 TDD「写失败测试→实现」节奏不同——这是回写型 change，代码已存在，故任务以「确认已绿测试仍绿 + 一致性验证」替代「先红后绿」。Task 3.4 保留单测运行作为防回归，Task 5 保留全量构建作为硬门禁。
