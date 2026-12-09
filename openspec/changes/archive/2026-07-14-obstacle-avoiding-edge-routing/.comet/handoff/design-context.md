# Comet Design Handoff

- Change: obstacle-avoiding-edge-routing
- Phase: design
- Mode: compact
- Context hash: f9039d3422ffdaab6058b25c9e5dda0e82bb671171e3e8b452d2d97210387854

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/obstacle-avoiding-edge-routing/proposal.md

- Source: openspec/changes/obstacle-avoiding-edge-routing/proposal.md
- Lines: 1-33
- SHA256: 2dbf567ec9616bdf8f9cafbad8b67fc1d6520ddee207f4e9caea080d9d55b96c

```md
# proposal.md — obstacle-avoiding-edge-routing

## 问题背景

当前 `buildOrthogonalPath` 使用固定 3 段线结构，仅依赖源/目标节点坐标计算转折点，**不感知中间其他节点的位置**。当两个节点之间有第三个节点时，垂直段会直接穿过中间节点本体，视觉上产生连线"穿模"。

## 目标

为画布连线增加**碰撞检测与自动绕行**能力，在保持正交路由（仅水平/垂直线段）的前提下，确保连线不穿过任何节点。

**关键目标：**
- 垂直段检测：检查转折点处的垂直线段是否与中间节点相交
- 自适应转折：被阻挡时自动调整转折点位置或绕行
- 保持快速路径：无阻挡时沿用现在的 3 段线结构
- 最后一段始终水平进入目标端口

## 范围

**包含：**
- `WorkflowDAG.jsx` 的 `buildOrthogonalPath` 函数重写
- `edgePaths` map 调用处传入 `nodes` 数组
- 拖拽预览线同步使用带绕障的路径

**不包含：**
- 第三方路径库依赖
- 节点布局算法改动
- 后端数据格式变更

## 非目标

- 不引入 A* 网格寻路
- 不改动节点渲染、端口交互、拖拽行为
- 不修改 CSS
```

## openspec/changes/obstacle-avoiding-edge-routing/design.md

- Source: openspec/changes/obstacle-avoiding-edge-routing/design.md
- Lines: 1-84
- SHA256: 008c62d3d0437c57e768fdf0b178bf94025557fe15b04664351c521a72b6cd37

[TRUNCATED]

```md
# design.md — obstacle-avoiding-edge-routing

## 方案选型

| 方案 | 说明 | 选择 |
|------|------|------|
| 碰撞检测 + 自适应转折 | 在 3 段线基础上检测节点碰撞并绕行 | ✅ |
| A* 网格寻路 | 将画布栅格化后寻路 | ❌ 过重 |
| 第三方路由库 | dagre / pathfinding.js | ❌ 增加依赖 |

## 算法设计

### 数据结构

每个节点提供碰撞矩形：
```
{ x, y, width: getNodeWidth(node), height: getNodeHeight(node) }
```

其中 `getNodeHeight` 新增工具函数：普通节点 70px，start/end 40px。

### 核心流程

```
manhattanRoute(x1, y1, x2, y2, nodes, sourceId, targetId, r = 8):
  1. 计算默认 turnX
  2. 检查 (turnX, min(y1,y2)) → (turnX, max(y1,y2)) 垂直线段
     是否与任何非源非目标节点相交
  3. 若无相交 → 快速路径（3 段线，同现在）
  4. 若有相交:
     a. 在 [x1+PAD, x2-PAD] 范围内左右扫描找到无碰撞的 turnX
     b. 若找到 → 3 段线 + 新 turnX
     c. 若找不到（整个区间被阻挡）:
        - 确定阻挡节点群的上下边界
        - 选择偏移较少的绕行方向（上方或下方）
        - 构建 5 段线路径：水平→垂直→水平（绕行）→垂直→水平进入目标
```

### 碰撞检测

```js
function lineIntersectsRect(x, y1, y2, rect) {
  // 检查垂直线段 (x, y1)→(x, y2) 是否与矩形相交
  return x >= rect.x && x <= rect.x + rect.width
    && Math.min(y1, y2) < rect.y + rect.height
    && Math.max(y1, y2) > rect.y;
}
```

### 绕行路径（5 段线）

当垂直段被阻挡且无法在区间内找到无碰撞位置时：

```
源 ● →──────┐
            │  ↑ 绕行垂直段（绕过阻挡群上方）
            │
       ┌────┘  ← 绕行水平段
       │
目标 ● ┘      ← 最后一段水平进入
```

SVG path：
```
M x1,y1
L bypassX,y1          水平右到绕行点
Q 转角
L bypassX,clearY      垂直通过阻挡群上方/下方
Q 转角
L turnX,clearY        水平回到转折点
Q 转角
L turnX,y2            垂直回到目标 Y
Q 转角
L x2,y2               水平进入目标（最后一段）
```

## 修改点

| 位置 | 改动 |
|------|------|
```

Full source: openspec/changes/obstacle-avoiding-edge-routing/design.md

## openspec/changes/obstacle-avoiding-edge-routing/tasks.md

- Source: openspec/changes/obstacle-avoiding-edge-routing/tasks.md
- Lines: 1-29
- SHA256: d9dc5762b649e74dc63267be3925ac3f645b220c39a13f1a2f764881e57e42c9

```md
# tasks.md — obstacle-avoiding-edge-routing

## 任务列表

- [ ] **Task 1: 新增工具函数与碰撞检测**
  - 新增 `getNodeHeight(node)` 模块级函数
  - 实现 `lineIntersectsRect(x, y1, y2, rect)` 碰撞检测
  - 实现 `findBlockedNodes(verticalX, y1, y2, nodes, excludeIds)` 查找阻挡节点

- [ ] **Task 2: 实现自适应转折扫描**
  - 在 `[x1+PAD, x2-PAD]` 范围内从右向左扫描无碰撞的 turnX
  - 找到则返回该 turnX + 快速路径标记

- [ ] **Task 3: 实现绕行路径生成**
  - 扫描失败时确定阻挡群边界
  - 选择绕行方向（上方/下方，优先偏移量少的方向）
  - 生成 5 段线绕行路径 + Q 曲线转角

- [ ] **Task 4: 替换 buildOrthogonalPath 调用**
  - `edgePaths` map 中传入 `nodes`/`sourceId`/`targetId`
  - 拖拽预览线同步传入
  - 构建验证通过

- [ ] **Task 5: 验收场景验证**
  - 无阻挡 → 快速路径（3 段线）
  - 单个节点阻挡 → 自适应扫描找到新 turnX
  - 多节点连续阻挡 → 绕行路径
  - 最后一段水平进入目标
  - 拖拽预览线同步绕障
```

