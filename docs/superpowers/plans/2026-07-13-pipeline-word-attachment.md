# 流程编排 Word 附件支持 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在流程编排的运行调试和阶段对话中支持上传 `.docx`，并让现有 `read` 工具按原文顺序提取 Word 正文段落和表格文本供后续编排节点使用。

**Architecture:** 前端将重复的附件类型按钮抽取为共享 `AttachmentTypeButtons` 组件，两个入口共同使用并通过现有隐藏文件输入框选择 `.docx`。后端不新增上传 API，仅增强 `read.py` 的 `.docx` 块级遍历，通过 Word XML 顶层段落和表格顺序输出文本，上传路径继续沿现有 `attachments → AgentCore → read` 链路传递。

**Tech Stack:** React 18、Vitest、Testing Library、FastAPI、Python 3、python-docx 1.2、pytest。

## Global Constraints

- 仅支持 `.docx`，不支持旧版 `.doc`。
- 两个入口均显示 `📘Word`。
- Word 文件选择器 `accept` 必须为 `.docx`。
- 继续使用现有阶段上传接口和 `attachments` 参数。
- 不在上传阶段解析全文，不新增 API。
- Word 解析包括正文段落和表格文本。
- 段落和表格必须按 Word 原文中的相对顺序输出。
- 表格单元格内部多个非空段落使用单个空格连接。
- 空单元格保留列位置，全空行忽略。
- 不解析图片、批注、修订记录、页眉页脚和嵌入附件。
- MD、CSV、JSON、Excel、URL 现有行为保持不变。

---

## File Structure

- Create: `frontend/src/components/AttachmentTypeButtons.jsx` — 统一渲染 MD、CSV、JSON、Excel、Word、URL 附件入口。
- Create: `frontend/src/components/AttachmentTypeButtons.test.jsx` — 验证按钮集合和 Word `.docx` 选择参数。
- Modify: `frontend/src/components/StageChat.jsx` — 使用共享附件按钮，并使隐藏文件输入框正确应用选中的 accept。
- Modify: `frontend/src/pages/PipelineEditPage.jsx` — 使用共享附件按钮，保留现有文件选择与上传链路。
- Modify: `backend/app/agent/tools/read.py` — 实现 Word 段落与表格的顺序解析。
- Modify: `backend/tests/test_tools_read.py` — 增加 Word 表格、顺序、空值和损坏文件回归测试。

### Task 1: 创建共享附件类型按钮

**Files:**
- Create: `frontend/src/components/AttachmentTypeButtons.jsx`
- Create: `frontend/src/components/AttachmentTypeButtons.test.jsx`

**Interfaces:**
- Consumes: `onFileType(accept: string)`、`onUrl(): void`。
- Produces: 六个按钮，其中 Word 调用 `onFileType(".docx")`。

- [ ] **Step 1: 写 Word 按钮的失败测试**

Create `frontend/src/components/AttachmentTypeButtons.test.jsx`：

```jsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import AttachmentTypeButtons from "./AttachmentTypeButtons";

describe("AttachmentTypeButtons", () => {
  it("offers Word and requests docx files", async () => {
    const onFileType = vi.fn();
    const user = userEvent.setup();

    render(
      <AttachmentTypeButtons
        onFileType={onFileType}
        onUrl={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "📘Word" }));

    expect(onFileType).toHaveBeenCalledWith(".docx");
  });

  it("keeps the existing attachment actions", () => {
    render(
      <AttachmentTypeButtons
        onFileType={vi.fn()}
        onUrl={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "📄MD" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📊CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📋JSON" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📊Excel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "🔗URL" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/components/AttachmentTypeButtons.test.jsx`

Expected: FAIL，提示无法解析 `./AttachmentTypeButtons`。

- [ ] **Step 3: 实现共享按钮组件**

Create `frontend/src/components/AttachmentTypeButtons.jsx`：

```jsx
const FILE_TYPES = [
  { label: "📄MD", title: "Markdown", accept: ".md" },
  { label: "📊CSV", title: "CSV", accept: ".csv" },
  { label: "📋JSON", title: "JSON", accept: ".json" },
  { label: "📊Excel", title: "Excel", accept: ".xlsx,.xls" },
  { label: "📘Word", title: "Word", accept: ".docx" },
];

export default function AttachmentTypeButtons({ onFileType, onUrl }) {
  return (
    <>
      {FILE_TYPES.map((type) => (
        <button
          key={type.label}
          type="button"
          onClick={() => onFileType(type.accept)}
          title={type.title}
        >
          {type.label}
        </button>
      ))}
      <button type="button" onClick={onUrl} title="URL">
        🔗URL
      </button>
    </>
  );
}
```

- [ ] **Step 4: 运行共享组件测试**

Run: `cd frontend && npm test -- --run src/components/AttachmentTypeButtons.test.jsx`

Expected: PASS，2 个测试通过。

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/AttachmentTypeButtons.jsx frontend/src/components/AttachmentTypeButtons.test.jsx
git commit -m "feat: add shared Word attachment action"
```

### Task 2: 将两个编排入口接入共享按钮

**Files:**
- Modify: `frontend/src/components/StageChat.jsx`
- Modify: `frontend/src/pages/PipelineEditPage.jsx`
- Create: `frontend/src/utils/filePicker.js`
- Create: `frontend/src/utils/filePicker.test.js`

**Interfaces:**
- Consumes: `AttachmentTypeButtons`、`openFilePicker(input, accept)`。
- Produces: 两个页面点击 Word 后设置隐藏 input 的 `accept=".docx"` 并触发 click；现有 `handleFileSelected`、附件列表和上传代码不变。

- [ ] **Step 1: 写文件选择器行为的失败测试**

Create `frontend/src/utils/filePicker.test.js`：

```js
import { describe, expect, it, vi } from "vitest";
import { openFilePicker } from "./filePicker";

describe("openFilePicker", () => {
  it("sets the requested accept filter before opening", () => {
    const input = document.createElement("input");
    input.type = "file";
    input.click = vi.fn();

    openFilePicker(input, ".docx");

    expect(input.accept).toBe(".docx");
    expect(input.click).toHaveBeenCalledOnce();
  });

  it("does nothing when the input is unavailable", () => {
    expect(() => openFilePicker(null, ".docx")).not.toThrow();
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/utils/filePicker.test.js`

Expected: FAIL，提示无法解析 `./filePicker`。

- [ ] **Step 3: 实现文件选择器辅助函数**

Create `frontend/src/utils/filePicker.js`：

```js
export function openFilePicker(input, accept) {
  if (!input) return;
  input.accept = accept;
  input.click();
}
```

- [ ] **Step 4: 修改 StageChat 使用共享入口**

在 `frontend/src/components/StageChat.jsx` 导入：

```jsx
import AttachmentTypeButtons from "./AttachmentTypeButtons";
import { openFilePicker } from "../utils/filePicker";
```

将当前忽略 accept 的函数：

```js
function triggerFileUpload(/* accept */) {
  fileInputRef.current?.click();
}
```

替换为：

```js
function triggerFileUpload(accept) {
  openFilePicker(fileInputRef.current, accept);
}
```

将五个硬编码附件按钮替换为：

```jsx
<AttachmentTypeButtons
  onFileType={triggerFileUpload}
  onUrl={promptUrlAttachment}
/>
```

保留当前隐藏 `<input type="file">`、`handleFileSelected` 和附件展示逻辑。

- [ ] **Step 5: 修改 PipelineEditPage 使用共享入口**

在 `frontend/src/pages/PipelineEditPage.jsx` 导入：

```jsx
import AttachmentTypeButtons from "../components/AttachmentTypeButtons";
import { openFilePicker } from "../utils/filePicker";
```

将当前函数替换为：

```js
function triggerFileUpload(accept) {
  openFilePicker(fileInputRef.current, accept);
}
```

将五个硬编码附件按钮替换为：

```jsx
<AttachmentTypeButtons
  onFileType={triggerFileUpload}
  onUrl={promptUrlAttachment}
/>
```

不得修改 `handleFileSelected`、`api.uploadStageFile`、`uploadedPaths` 或 `attachments` 请求字段。

- [ ] **Step 6: 运行前端针对性测试和构建**

Run: `cd frontend && npm test -- --run src/components/AttachmentTypeButtons.test.jsx src/utils/filePicker.test.js`

Expected: PASS，4 个测试通过。

Run: `cd frontend && npm run build`

Expected: Vite production build 成功，StageChat 和 PipelineEditPage import 无错误。

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components/StageChat.jsx frontend/src/pages/PipelineEditPage.jsx frontend/src/utils/filePicker.js frontend/src/utils/filePicker.test.js
git commit -m "feat: enable Word upload in pipeline chats"
```

### Task 3: 按文档顺序解析 Word 段落和表格

**Files:**
- Modify: `backend/app/agent/tools/read.py`
- Modify: `backend/tests/test_tools_read.py`

**Interfaces:**
- Produces: `_iter_docx_blocks(document)` 依次返回 `Paragraph | Table`；`_extract_docx(path)` 返回换行连接的段落和表格行文本。
- Consumes: `python-docx` 的 `CT_P`、`CT_Tbl`、`Paragraph` 和 `Table`。

- [ ] **Step 1: 写段落与表格顺序的失败测试**

在 `backend/tests/test_tools_read.py` 的 `TestRead` 中增加：

```python
def test_read_docx_preserves_paragraph_table_order(self, tmp_path):
    from docx import Document

    ws = tmp_path / "workspace"
    ws.mkdir()
    doc = Document()
    doc.add_paragraph("需求说明")
    table = doc.add_table(rows=2, cols=3)
    table.cell(0, 0).text = "字段"
    table.cell(0, 1).text = "类型"
    table.cell(0, 2).text = "说明"
    table.cell(1, 0).text = "用户名"
    table.cell(1, 1).text = "string"
    table.cell(1, 2).text = "必填"
    doc.add_paragraph("结束说明")
    doc.save(str(ws / "ordered.docx"))

    text = read_file(ws, "ordered.docx")

    assert text.splitlines() == [
        "需求说明",
        "字段 | 类型 | 说明",
        "用户名 | string | 必填",
        "结束说明",
    ]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd backend && venv/Scripts/python.exe -m pytest tests/test_tools_read.py::TestRead::test_read_docx_preserves_paragraph_table_order -q`

Expected: FAIL，当前输出只包含两个正文段落，缺少表格行。

- [ ] **Step 3: 写单元格多段落和空值的失败测试**

在同一测试类增加：

```python
def test_read_docx_normalizes_table_cells(self, tmp_path):
    from docx import Document

    ws = tmp_path / "workspace"
    ws.mkdir()
    doc = Document()
    doc.add_paragraph("")
    table = doc.add_table(rows=2, cols=3)
    first_cell = table.cell(0, 0)
    first_cell.text = "第一段"
    first_cell.add_paragraph("第二段")
    table.cell(0, 1).text = ""
    table.cell(0, 2).text = "说明"
    table.cell(1, 0).text = ""
    table.cell(1, 1).text = ""
    table.cell(1, 2).text = ""
    doc.save(str(ws / "cells.docx"))

    text = read_file(ws, "cells.docx")

    assert text.splitlines() == ["第一段 第二段 |  | 说明"]
```

- [ ] **Step 4: 实现块级顺序遍历和表格格式化**

在 `backend/app/agent/tools/read.py` 中增加：

```python
def _iter_docx_blocks(document):
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _docx_cell_text(cell) -> str:
    return " ".join(
        paragraph.text.strip()
        for paragraph in cell.paragraphs
        if paragraph.text.strip()
    )
```

将 `_extract_docx()` 替换为：

```python
def _extract_docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(str(path))
    blocks: list[str] = []

    for block in _iter_docx_blocks(document):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                blocks.append(text)
            continue

        if isinstance(block, Table):
            for row in block.rows:
                cells = [_docx_cell_text(cell) for cell in row.cells]
                if any(cells):
                    blocks.append(" | ".join(cells))

    return "\n".join(blocks)
```

- [ ] **Step 5: 写损坏 Word 的回归测试**

在 `TestRead` 中增加：

```python
def test_corrupted_docx_friendly(self, tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "broken.docx").write_bytes(b"not a docx archive")

    with pytest.raises(UnsupportedFormatError) as error:
        read_file(ws, "broken.docx")

    assert "broken.docx" in str(error.value)
```

- [ ] **Step 6: 运行 read 工具全套测试**

Run: `cd backend && venv/Scripts/python.exe -m pytest tests/test_tools_read.py -q`

Expected: PASS，现有格式测试和新增 Word 测试全部通过。

- [ ] **Step 7: Commit**

```bash
git add backend/app/agent/tools/read.py backend/tests/test_tools_read.py
git commit -m "feat: parse Word tables in document order"
```

### Task 4: 完整链路验证

**Files:**
- Verify: `frontend/src/components/AttachmentTypeButtons.jsx`
- Verify: `frontend/src/components/StageChat.jsx`
- Verify: `frontend/src/pages/PipelineEditPage.jsx`
- Verify: `backend/app/agent/tools/read.py`
- Verify: `backend/app/agent/core.py`
- Verify: `backend/app/services/workflow_executor.py`
- Verify: `backend/app/routers/runs.py`

**Interfaces:**
- Produces: `.docx` 从两个入口进入现有上传、attachments、Agent read 和工作流节点链路。

- [ ] **Step 1: 运行前端全部测试**

Run: `cd frontend && npm test -- --run`

Expected: PASS，全部 Vitest 测试通过。

- [ ] **Step 2: 运行前端生产构建**

Run: `cd frontend && npm run build`

Expected: PASS，Vite production build 成功。

- [ ] **Step 3: 运行后端 read 与附件相关测试**

Run: `cd backend && venv/Scripts/python.exe -m pytest tests/test_tools_read.py tests/test_agent_core.py tests/test_runs_api.py -q`

Expected: PASS，Word 读取、附件提示和运行 API 测试通过。

- [ ] **Step 4: 检查附件链路未被改写**

Run: `rg -n "uploadStageFile|attachments: uploadedPaths|execute_workflow|attachments=payload.attachments|上传的文件" frontend/src backend/app`

Expected: 两个前端入口仍调用 `api.uploadStageFile`；请求仍发送 `attachments`；后端仍将其传给 `execute_workflow()` 和 `AgentCore.run()`。

- [ ] **Step 5: 检查格式与范围**

Run: `git diff --check`

Expected: 无尾随空格或冲突标记。

Run: `git diff --stat`

Expected: 修改仅涉及共享附件按钮、两个编排入口、Word 解析、测试和已确认的设计/计划文档。

- [ ] **Step 6: 手工验收**

1. 打开流程编辑页并点击“运行调试”。
2. 点击 `📘Word`，文件选择器只展示 `.docx`。
3. 选择包含“段落 → 表格 → 段落”的 Word 文件并发送。
4. 确认上传成功，附件标签正常显示。
5. 运行绑定了可调用 `read` 工具的编排节点，确认输出包含正文和表格，顺序正确。
6. 打开运行详情页的阶段对话，重复 Word 上传和读取验证。
7. 确认后续节点、流式输出、阶段审核和产物展示与其他附件一致。

- [ ] **Step 7: Final commit**

```bash
git add frontend backend docs/superpowers/specs/2026-07-13-pipeline-word-attachment-design.md docs/superpowers/plans/2026-07-13-pipeline-word-attachment.md
git commit -m "feat: support Word attachments in pipeline workflows"
```