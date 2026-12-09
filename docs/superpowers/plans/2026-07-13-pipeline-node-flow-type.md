# 流程编排新增节点流程类型 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在流程编排的新建节点类型弹窗中增加必填流程类型，并允许在节点属性面板中修改，数据保存为 `node.data.pipeline_type`。

**Architecture:** 将五种流程类型抽取到前端共享常量模块，模板表单、节点类型创建弹窗和节点属性面板共同引用。自定义节点类型定义携带 `pipeline_type`，拖入画布时现有节点构造逻辑将类型定义数据复制到节点 `data`；节点后续修改继续通过 `PropertyPanel.onUpdate` 和现有 Pipeline graph 保存链路持久化。

**Tech Stack:** React 18、Vite 5、Vitest、Testing Library、现有 Pipeline graph JSON API。

## Global Constraints

- 流程类型选项固定为：分析流程、设计流程、执行流程、评估流程、归档流程。
- 新增节点时流程类型必须选择，默认值为空。
- 节点流程类型保存为 `node.data.pipeline_type`。
- 普通业务节点允许在右侧属性面板修改流程类型。
- Start、End 特殊节点不增加可编辑流程类型。
- 不新增数据库字段，不修改后端 Pipeline API。
- 历史节点缺少 `pipeline_type` 时仍可加载和编辑其他属性。
- 不根据 Pipeline 模板类型自动填充节点类型。

---

## File Structure

- Create: `frontend/src/constants/pipelineTypes.js` — 唯一维护流程类型值和下拉选项。
- Create: `frontend/src/components/NodePalette.test.jsx` — 覆盖新建节点类型流程类型必填和输出数据。
- Create: `frontend/src/components/PropertyPanel.test.jsx` — 覆盖流程类型回显、修改和历史节点兼容。
- Modify: `frontend/package.json` — 增加 Vitest 测试命令及测试依赖。
- Modify: `frontend/package-lock.json` — 锁定测试依赖。
- Modify: `frontend/src/pages/PipelineListPage.jsx` — 模板流程类型改用共享选项。
- Modify: `frontend/src/components/NodePalette.jsx` — 新建节点类型表单增加必填流程类型并输出 `pipeline_type`。
- Modify: `frontend/src/components/PropertyPanel.jsx` — 普通节点增加流程类型编辑字段。
- Modify: `frontend/src/pages/PipelineEditPage.jsx` — 确保自定义类型拖入画布时将 `pipeline_type` 写入节点 `data`；若现有构造逻辑已复制该字段，则只补充显式契约或最小调整。

### Task 1: 建立前端组件测试设施

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

**Interfaces:**
- Produces: `npm test -- --run` 命令，使用 jsdom 环境执行 `*.test.jsx`。

- [ ] **Step 1: 在 package.json 添加测试命令和依赖声明**

将 scripts 增加：

```json
"test": "vitest"
```

将 devDependencies 增加：

```json
"@testing-library/jest-dom": "^6.6.3",
"@testing-library/react": "^16.1.0",
"@testing-library/user-event": "^14.5.2",
"jsdom": "^25.0.1",
"vitest": "^2.1.8"
```

并在 package.json 顶层增加：

```json
"vitest": {
  "environment": "jsdom",
  "setupFiles": ["./src/test/setup.js"]
}
```

- [ ] **Step 2: 创建测试初始化文件**

Create `frontend/src/test/setup.js`：

```js
import "@testing-library/jest-dom/vitest";
```

- [ ] **Step 3: 安装依赖并更新 lockfile**

Run: `cd frontend && npm install`

Expected: 命令成功，`package-lock.json` 包含 Vitest、Testing Library 和 jsdom。

- [ ] **Step 4: 验证测试运行器可启动**

Run: `cd frontend && npm test -- --run --passWithNoTests`

Expected: PASS，输出无测试文件但进程退出码为 0。

- [ ] **Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/test/setup.js
git commit -m "test: add frontend component test setup"
```

### Task 2: 统一流程类型选项

**Files:**
- Create: `frontend/src/constants/pipelineTypes.js`
- Create: `frontend/src/constants/pipelineTypes.test.js`
- Modify: `frontend/src/pages/PipelineListPage.jsx`

**Interfaces:**
- Produces: `PIPELINE_TYPES: readonly string[]` 和 `PIPELINE_TYPE_OPTIONS: readonly { value: string, label: string }[]`。
- Consumes: 新建模板表单现有的五种中文流程类型。

- [ ] **Step 1: 写共享选项的失败测试**

Create `frontend/src/constants/pipelineTypes.test.js`：

```js
import { describe, expect, it } from "vitest";
import { PIPELINE_TYPES, PIPELINE_TYPE_OPTIONS } from "./pipelineTypes";

describe("pipelineTypes", () => {
  it("exposes the five supported pipeline types in display order", () => {
    expect(PIPELINE_TYPES).toEqual([
      "分析流程",
      "设计流程",
      "执行流程",
      "评估流程",
      "归档流程",
    ]);
    expect(PIPELINE_TYPE_OPTIONS).toEqual(
      PIPELINE_TYPES.map((value) => ({ value, label: value })),
    );
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/constants/pipelineTypes.test.js`

Expected: FAIL，提示无法解析 `./pipelineTypes`。

- [ ] **Step 3: 实现共享常量**

Create `frontend/src/constants/pipelineTypes.js`：

```js
export const PIPELINE_TYPES = Object.freeze([
  "分析流程",
  "设计流程",
  "执行流程",
  "评估流程",
  "归档流程",
]);

export const PIPELINE_TYPE_OPTIONS = Object.freeze(
  PIPELINE_TYPES.map((value) => Object.freeze({ value, label: value })),
);
```

- [ ] **Step 4: 将新增模板表单改为引用共享选项**

在 `frontend/src/pages/PipelineListPage.jsx` 导入：

```js
import { PIPELINE_TYPE_OPTIONS } from "../constants/pipelineTypes";
```

将模板流程类型 `<select>` 中硬编码的五个 `<option>` 替换为：

```jsx
{PIPELINE_TYPE_OPTIONS.map((option) => (
  <option key={option.value} value={option.value}>
    {option.label}
  </option>
))}
```

保留现有空选项、value、onChange 和校验行为。

- [ ] **Step 5: 运行测试和构建**

Run: `cd frontend && npm test -- --run src/constants/pipelineTypes.test.js`

Expected: PASS，1 个测试通过。

Run: `cd frontend && npm run build`

Expected: Vite production build 成功。

- [ ] **Step 6: Commit**

```bash
git add frontend/src/constants/pipelineTypes.js frontend/src/constants/pipelineTypes.test.js frontend/src/pages/PipelineListPage.jsx
git commit -m "refactor: share pipeline type options"
```

### Task 3: 新建节点类型时强制选择流程类型

**Files:**
- Create: `frontend/src/components/NodePalette.test.jsx`
- Modify: `frontend/src/components/NodePalette.jsx`

**Interfaces:**
- Consumes: `PIPELINE_TYPE_OPTIONS`。
- Produces: `onAddCustomType({ id, name, icon, color, pipeline_type })`。

- [ ] **Step 1: 写未选择流程类型不能创建的失败测试**

Create `frontend/src/components/NodePalette.test.jsx`：

```jsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import NodePalette from "./NodePalette";

async function openCreateDialog() {
  const user = userEvent.setup();
  render(<NodePalette nodeTypes={[]} onAddCustomType={vi.fn()} />);
  await user.click(screen.getByText(/新建节点类型/));
  return user;
}

describe("NodePalette custom node type", () => {
  it("requires a pipeline type before creation", async () => {
    const onAddCustomType = vi.fn();
    const user = userEvent.setup();
    render(<NodePalette nodeTypes={[]} onAddCustomType={onAddCustomType} />);

    await user.click(screen.getByText(/新建节点类型/));
    await user.type(screen.getByLabelText(/节点名称/), "安全检查");
    await user.click(screen.getByRole("button", { name: /创建/ }));

    expect(onAddCustomType).not.toHaveBeenCalled();
    expect(screen.getByText("请选择流程类型")).toBeInTheDocument();
  });
});
```

注：若现有按钮文案不是“创建”，测试应使用页面现有确认按钮的可访问名称，但断言行为保持不变。

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/components/NodePalette.test.jsx`

Expected: FAIL，页面不存在流程类型必填提示，或创建回调被调用。

- [ ] **Step 3: 写选择流程类型后输出字段的失败测试**

在同一测试文件增加：

```jsx
it("includes pipeline_type in the created custom type", async () => {
  const onAddCustomType = vi.fn();
  const user = userEvent.setup();
  render(<NodePalette nodeTypes={[]} onAddCustomType={onAddCustomType} />);

  await user.click(screen.getByText(/新建节点类型/));
  await user.type(screen.getByLabelText(/节点名称/), "安全检查");
  await user.selectOptions(screen.getByLabelText(/流程类型/), "评估流程");
  await user.click(screen.getByRole("button", { name: /创建/ }));

  expect(onAddCustomType).toHaveBeenCalledWith(
    expect.objectContaining({
      name: "安全检查",
      pipeline_type: "评估流程",
    }),
  );
});
```

- [ ] **Step 4: 实现最小表单状态和校验**

在 `NodePalette.jsx`：

```jsx
import { PIPELINE_TYPE_OPTIONS } from "../constants/pipelineTypes";
```

增加状态：

```js
const [ntPipelineType, setNtPipelineType] = useState("");
const [validationError, setValidationError] = useState("");
```

`openModal` 重置：

```js
setNtPipelineType("");
setValidationError("");
```

`handleCreate` 在名称校验之后增加：

```js
if (!ntPipelineType) {
  setValidationError("请选择流程类型");
  return;
}
```

创建值改为：

```js
const typeDef = {
  id,
  name,
  icon: ntIcon,
  color: ntColor,
  pipeline_type: ntPipelineType,
};
```

在名称字段后增加：

```jsx
<div className="form-group">
  <label htmlFor="node-pipeline-type">
    流程类型 <span className="required">*</span>
  </label>
  <select
    id="node-pipeline-type"
    className="form-input"
    value={ntPipelineType}
    onChange={(event) => {
      setNtPipelineType(event.target.value);
      setValidationError("");
    }}
  >
    <option value="">请选择流程类型</option>
    {PIPELINE_TYPE_OPTIONS.map((option) => (
      <option key={option.value} value={option.value}>
        {option.label}
      </option>
    ))}
  </select>
  {validationError && <div className="inline-error">{validationError}</div>}
</div>
```

- [ ] **Step 5: 运行节点弹窗测试**

Run: `cd frontend && npm test -- --run src/components/NodePalette.test.jsx`

Expected: PASS，2 个测试通过。

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/NodePalette.jsx frontend/src/components/NodePalette.test.jsx
git commit -m "feat: require pipeline type for new nodes"
```

### Task 4: 将节点类型流程类型带入画布节点数据

**Files:**
- Create: `frontend/src/utils/pipelineNodes.js`
- Create: `frontend/src/utils/pipelineNodes.test.js`
- Modify: `frontend/src/pages/PipelineEditPage.jsx`

**Interfaces:**
- Consumes: 自定义类型对象 `{ id, name, icon, color, pipeline_type }`。
- Produces: `createNodeData(typeDef): { label: string, pipeline_type?: string, ... }`。

- [ ] **Step 1: 写节点数据映射失败测试**

Create `frontend/src/utils/pipelineNodes.test.js`：

```js
import { describe, expect, it } from "vitest";
import { createNodeData } from "./pipelineNodes";

describe("createNodeData", () => {
  it("copies the custom type pipeline_type into node data", () => {
    expect(
      createNodeData({
        id: "custom-security-check",
        name: "安全检查",
        pipeline_type: "评估流程",
      }),
    ).toEqual(
      expect.objectContaining({
        label: "安全检查",
        pipeline_type: "评估流程",
      }),
    );
  });

  it("keeps legacy type definitions without pipeline_type compatible", () => {
    expect(createNodeData({ id: "legacy", name: "旧节点" })).toEqual(
      expect.objectContaining({ label: "旧节点" }),
    );
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/utils/pipelineNodes.test.js`

Expected: FAIL，提示无法解析 `./pipelineNodes`。

- [ ] **Step 3: 实现节点数据构造函数**

Create `frontend/src/utils/pipelineNodes.js`：

```js
export function createNodeData(typeDef) {
  return {
    label: typeDef.name,
    description: "",
    skill: "",
    timeout_minutes: null,
    ...(typeDef.pipeline_type
      ? { pipeline_type: typeDef.pipeline_type }
      : {}),
  };
}
```

- [ ] **Step 4: 在拖入画布逻辑中使用构造函数**

在 `PipelineEditPage.jsx` 导入：

```js
import { createNodeData } from "../utils/pipelineNodes";
```

找到根据拖拽 `typeDef` 创建新节点的代码，将手工构造的 `data` 替换为：

```js
data: createNodeData(typeDef),
```

如果原逻辑还写入额外字段，则以现有字段为准扩展 `createNodeData`，但必须保留 `pipeline_type` 的条件复制和历史类型兼容。

- [ ] **Step 5: 运行映射测试和节点弹窗测试**

Run: `cd frontend && npm test -- --run src/utils/pipelineNodes.test.js src/components/NodePalette.test.jsx`

Expected: PASS，全部测试通过。

- [ ] **Step 6: Commit**

```bash
git add frontend/src/utils/pipelineNodes.js frontend/src/utils/pipelineNodes.test.js frontend/src/pages/PipelineEditPage.jsx
git commit -m "feat: persist node pipeline type in graph data"
```

### Task 5: 在节点属性面板中修改流程类型

**Files:**
- Create: `frontend/src/components/PropertyPanel.test.jsx`
- Modify: `frontend/src/components/PropertyPanel.jsx`

**Interfaces:**
- Consumes: `node.data.pipeline_type`、`PIPELINE_TYPE_OPTIONS`。
- Produces: `onUpdate(node.id, { data: { ...existingData, pipeline_type } })`。

- [ ] **Step 1: 写回显和修改的失败测试**

Create `frontend/src/components/PropertyPanel.test.jsx`：

```jsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import PropertyPanel from "./PropertyPanel";

const node = {
  id: "node-1",
  type: "custom-security-check",
  data: {
    label: "安全检查",
    skill: "security-audit",
    pipeline_type: "评估流程",
  },
};

describe("PropertyPanel pipeline type", () => {
  it("shows and updates the node pipeline type", async () => {
    const onUpdate = vi.fn();
    const user = userEvent.setup();
    render(<PropertyPanel node={node} onUpdate={onUpdate} />);

    const select = screen.getByLabelText(/流程类型/);
    expect(select).toHaveValue("评估流程");

    await user.selectOptions(select, "执行流程");

    expect(onUpdate).toHaveBeenCalledWith("node-1", {
      data: {
        ...node.data,
        pipeline_type: "执行流程",
      },
    });
  });

  it("renders legacy nodes with an empty pipeline type", () => {
    render(
      <PropertyPanel
        node={{ id: "legacy", type: "rule", data: { label: "旧节点" } }}
        onUpdate={vi.fn()}
      />,
    );

    expect(screen.getByLabelText(/流程类型/)).toHaveValue("");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd frontend && npm test -- --run src/components/PropertyPanel.test.jsx`

Expected: FAIL，找不到“流程类型”字段。

- [ ] **Step 3: 实现属性面板字段**

在 `PropertyPanel.jsx` 导入：

```js
import { PIPELINE_TYPE_OPTIONS } from "../constants/pipelineTypes";
```

在普通节点属性表单、绑定技能字段之前增加：

```jsx
<div className="property-field">
  <label htmlFor={`node-pipeline-type-${node.id}`}>流程类型</label>
  <select
    id={`node-pipeline-type-${node.id}`}
    value={data.pipeline_type || ""}
    onChange={(event) => patch("pipeline_type", event.target.value)}
  >
    <option value="">请选择流程类型</option>
    {PIPELINE_TYPE_OPTIONS.map((option) => (
      <option key={option.value} value={option.value}>
        {option.label}
      </option>
    ))}
  </select>
</div>
```

保持 Start 和 End 节点的提前 return，因此这两类节点不会出现该字段。

- [ ] **Step 4: 运行属性面板测试**

Run: `cd frontend && npm test -- --run src/components/PropertyPanel.test.jsx`

Expected: PASS，2 个测试通过。

- [ ] **Step 5: 运行全部前端测试**

Run: `cd frontend && npm test -- --run`

Expected: PASS，所有测试通过且无未处理异常。

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/PropertyPanel.jsx frontend/src/components/PropertyPanel.test.jsx
git commit -m "feat: edit node pipeline type in property panel"
```

### Task 6: 完整验证与文档一致性检查

**Files:**
- Verify: `frontend/src/constants/pipelineTypes.js`
- Verify: `frontend/src/components/NodePalette.jsx`
- Verify: `frontend/src/components/PropertyPanel.jsx`
- Verify: `frontend/src/pages/PipelineEditPage.jsx`
- Verify: `frontend/src/pages/PipelineListPage.jsx`
- Verify: `docs/superpowers/specs/2026-07-13-pipeline-node-flow-type-design.md`

**Interfaces:**
- Produces: 可构建、测试通过、兼容旧 graph 的前端实现。

- [ ] **Step 1: 运行全部前端测试**

Run: `cd frontend && npm test -- --run`

Expected: PASS，所有 Vitest 测试通过。

- [ ] **Step 2: 运行前端生产构建**

Run: `cd frontend && npm run build`

Expected: PASS，Vite 输出生产资源，无编译错误。

- [ ] **Step 3: 检查流程类型字符串只有共享模块维护**

Run: `rg -n '分析流程|设计流程|执行流程|评估流程|归档流程' frontend/src`

Expected: 五种选项的完整列表只出现在 `constants/pipelineTypes.js` 和测试断言中；业务组件通过 import 使用共享选项。与默认起始变量映射有关的键允许继续使用相同字符串。

- [ ] **Step 4: 检查差异和格式问题**

Run: `git diff --check`

Expected: 无尾随空格或冲突标记。

Run: `git diff -- frontend/src frontend/package.json frontend/package-lock.json`

Expected: 仅包含本功能和测试设施相关修改。

- [ ] **Step 5: 手工验收关键路径**

启动前端和后端后验证：

1. 打开流程编排编辑页。
2. 点击“新建节点类型”。
3. 只填写名称并确认，界面提示“请选择流程类型”，节点不创建。
4. 选择“评估流程”后创建并拖入画布。
5. 选中节点，属性面板回显“评估流程”。
6. 修改为“执行流程”，保存 Pipeline 后刷新页面。
7. 节点属性面板仍回显“执行流程”。
8. 打开旧 Pipeline，缺少流程类型的节点仍能显示和编辑其他属性。

- [ ] **Step 6: Final commit**

```bash
git add frontend docs/superpowers/specs/2026-07-13-pipeline-node-flow-type-design.md docs/superpowers/plans/2026-07-13-pipeline-node-flow-type.md
git commit -m "feat: add pipeline type to workflow nodes"
```
