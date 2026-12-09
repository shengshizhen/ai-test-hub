---
change: orthogonal-edge-routing
design-doc: docs/superpowers/specs/2026-07-13-orthogonal-edge-routing-design.md
base-ref: d1cdfe3e7787edd69acc21af8b5023c5404d0034
---

# 正交路由 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将 WorkflowDAG 画布连线从直线改为正交路由（曼哈顿路由），水平+垂直线段、90°转角带 ~8px Q 曲线微圆角。

**Architecture:** 在 WorkflowDAG.jsx 中新增纯函数 `buildOrthogonalPath()` 生成 SVG path d 字符串，替换现有 edgePaths 和拖拽预览线的路径生成逻辑。该函数接收源/目标坐标和圆角半径，按前向/回向分别走 L 型或 C 型路由。

**Tech Stack:** React + SVG（纯前端，零新依赖）

---

### Task 1: 实现 `buildOrthogonalPath()` 纯函数

**Files:**
- Modify: `frontend/src/components/WorkflowDAG.jsx:228-247`

- [x] **Step 1: 在 WorkflowDAG.jsx 中新增 buildOrthogonalPath 函数**

在文件顶部 `getNodeCenterY` 函数之后、`export default function WorkflowDAG` 之前，插入以下函数：

```js
/**
 * 生成正交路由（曼哈顿路由）SVG path d 字符串。
 * 前向 L 型（2 段 1 转角），回向 C 型（4 段 3 转角），
 * 转角处用 Q 曲线做 ~8px 微圆角。
 *
 * @param {number} x1 - 源节点 out 口 x（右侧边缘）
 * @param {number} y1 - 源节点 out 口 y（垂直中心）
 * @param {number} x2 - 目标节点 in 口 x（左侧边缘）
 * @param {number} y2 - 目标节点 in 口 y（垂直中心）
 * @param {number} r  - 圆角半径，默认 8
 * @returns {string} SVG path d
 */
function buildOrthogonalPath(x1, y1, x2, y2, r = 8) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const absDx = Math.abs(dx);
  const absDy = Math.abs(dy);

  // 极端靠近 → 退化直线
  if (absDx < r * 2 && absDy < r * 2) {
    return `M${x1},${y1} L${x2},${y2}`;
  }

  if (dx >= 0) {
    // — 前向 L 型 —
    if (absDy < 2) {
      // 水平对齐：一条直线
      return `M${x1},${y1} L${x2},${y2}`;
    }
    const cx = x2;
    const cy = y1;
    const bendR = Math.min(r, absDx, absDy);
    if (dy > 0) {
      // 水平→垂直向下
      return `M${x1},${y1} L${cx - bendR},${cy} Q${cx},${cy} ${cx},${cy + bendR} L${cx},${y2}`;
    } else {
      // 水平→垂直向上
      return `M${x1},${y1} L${cx - bendR},${cy} Q${cx},${cy} ${cx},${cy - bendR} L${cx},${y2}`;
    }
  } else {
    // — 回向 C 型（4 段 3 转角）—
    const PADDING = 60;
    const midX = Math.max(x1, x2) + PADDING;
    const midY = (y1 + y2) / 2;
    const seg1Len = midX - x1;   // 第一段水平长度
    const seg2Len = Math.abs(midY - y1); // 第二段垂直长度
    const seg3Len = midX - x2;   // 第三段水平长度
    const seg4Len = Math.abs(y2 - midY); // 第四段垂直长度
    const cr = Math.min(r, seg1Len / 2, seg2Len / 2, seg3Len / 2, seg4Len / 2);
    const effR = Math.max(2, cr); // 最小 2px

    const dir2 = midY >= y1 ? 1 : -1; // 第二段垂直方向
    const dir4 = y2 >= midY ? 1 : -1; // 第四段垂直方向

    // 转角1：水平→垂直（在 midX, y1 处）
    const t1x = midX;
    const t1y = y1;
    // 转角2：垂直→水平（在 midX, midY 处）
    const t2x = midX;
    const t2y = midY;
    // 转角3：水平→垂直（在 x2, midY 处）
    const t3x = x2;
    const t3y = midY;

    let d = `M${x1},${y1}`;

    // → 水平到转角1前
    d += ` L${t1x - effR},${t1y}`;
    // Q 转角1：水平→垂直
    d += ` Q${t1x},${t1y} ${t1x},${t1y + dir2 * effR}`;

    // → 垂直到转角2前
    d += ` L${t2x},${t2y - dir2 * effR}`;
    // Q 转角2：垂直→水平
    d += ` Q${t2x},${t2y} ${t2x - effR},${t2y}`;

    // → 水平到转角3前
    d += ` L${t3x + effR},${t3y}`;
    // Q 转角3：水平→垂直
    d += ` Q${t3x},${t3y} ${t3x},${t3y + dir4 * effR}`;

    // → 垂直到目标
    d += ` L${t3x},${y2}`;

    return d;
  }
}
```

- [x] **Step 2: 确认函数逻辑无误**

检查要点：
- 前向 `dx >= 0` 时走 L 型，转角用 Q
- 回向 `dx < 0` 时走 C 型，三段转角 Q
- `effR` 根据各段长度自动缩小，防止路径折叠
- 极端靠近时退化直线

---

### Task 2: 替换 edgePaths 渲染为正交路径

**Files:**
- Modify: `frontend/src/components/WorkflowDAG.jsx:242-245`

- [x] **Step 1: 替换 edgePaths 生成逻辑**

找到现有代码（约 L242）：
```js
return {
  key: edge.id || `${fromId}-${toId}`,
  d: `M${x1},${y1} L${x2},${y2}`,
};
```

改为：
```js
return {
  key: edge.id || `${fromId}-${toId}`,
  d: buildOrthogonalPath(x1, y1, x2, y2),
};
```

- [x] **Step 2: 确认替换位置**

确保 `edgePaths` 数组的 `map` 回调中，`buildOrthogonalPath` 的入参 `(x1,y1,x2,y2)` 与之前 `L` 命令的坐标一致：`x1,y1` = 源右侧中心，`x2,y2` = 目标左侧中心。

---

### Task 3: 替换拖拽预览线为正交路径

**Files:**
- Modify: `frontend/src/components/WorkflowDAG.jsx:424-431`

- [x] **Step 1: 替换拖拽预览线的路径**

找到拖拽预览的 SVG `<path>`（约 L424-431）：
```jsx
<path
  d={`M${connectPreview.x1},${connectPreview.y1} C${(connectPreview.x1 + connectPreview.x2) / 2},${connectPreview.y1} ${(connectPreview.x1 + connectPreview.x2) / 2},${connectPreview.y2} ${connectPreview.x2},${connectPreview.y2}`}
  stroke="var(--primary, #7c3aed)"
  strokeWidth="1.5"
  strokeDasharray="5,4"
  fill="none"
  markerEnd="url(#arrow)"
/>
```

改为：
```jsx
<path
  d={buildOrthogonalPath(connectPreview.x1, connectPreview.y1, connectPreview.x2, connectPreview.y2)}
  stroke="var(--primary, #7c3aed)"
  strokeWidth="1.5"
  strokeDasharray="5,4"
  fill="none"
  markerEnd="url(#arrow)"
/>
```

预览线的 `x1,y1` = 端口屏幕坐标，`x2,y2` = 鼠标实时位置。复用同一 `buildOrthogonalPath`，预览虚线也会走正交路径，与实际连线视觉一致。

---

### Task 4: 全局验证正交路由效果

- [x] **Step 1: 前端构建检查**

Run: `cd frontend && npx vite build 2>&1 | tail -20`
Expected: 构建无报错

- [x] **Step 2: 打开画布，拖入两个节点，前向连线验证**

操作：打开流水线编辑页 → 拖入节点 A、B（B 在 A 右侧）→ 从 A 的 out 口拖线到 B 的 in 口
Expected：连线显示为 L 型直角折线，水平从 A 拉出 → 直角折向 B，转角微圆角

- [x] **Step 3: 回向连线验证**

操作：在已有连线基础上，再拖一个节点 C 到 A 左侧 → 从 A 的 out 口拖线到 C 的 in 口
Expected：连线走 C 型——水平右延 → 垂直折回 → 水平左折入 C，无对角线

- [x] **Step 4: 拖拽预览验证**

操作：从端口拖出时观察虚线预览
Expected：预览线与实际连线风格一致，也走正交路径

- [x] **Step 5: 只读视图验证**

操作：保存流水线 → 进入只读详情页
Expected：只读视图下的连线同样为正交折线

- [x] **Step 6: 提交**

```bash
git add frontend/src/components/WorkflowDAG.jsx
git commit -m "feat: implement orthogonal (Manhattan) edge routing for DAG canvas

Replace straight-line SVG edges with orthogonal routing:
- Forward (x2 >= x1): L-shaped path (horizontal → vertical)
- Backward (x2 < x1): C-shaped detour (extend right → vertical → back left)
- All corners use Q-curve for ~8px micro rounded corners
- Drag preview line also uses orthogonal path

Change: orthogonal-edge-routing"
```
