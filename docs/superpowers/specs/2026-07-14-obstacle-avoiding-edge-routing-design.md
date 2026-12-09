---
comet_change: obstacle-avoiding-edge-routing
role: technical-design
canonical_spec: openspec
---

# Design Doc: 画布连线碰撞检测与自动绕行

## 概要

将 `buildOrthogonalPath` 从固定 3 段线升级为三级递进曼哈顿路由：无阻挡走快速路径，有阻挡自适应扫描转折点，整区间被阻挡时从上方/下方绕行。所有线段水平/垂直，最后一段始终水平进入目标 in 口，严禁穿过任何节点。

## 算法

### 输入

```
x1, y1    — 源节点 out 口坐标（右侧中心）
x2, y2    — 目标节点 in 口坐标（左侧中心）
nodes     — 画布全量节点数组（用于碰撞检测）
sourceId  — 源节点 ID（排除自身）
targetId  — 目标节点 ID（排除自身）
r         — 圆角半径，默认 8
```

### 新增工具函数

```js
getNodeHeight(node)
  → node.type === "start" || "end" ? NARROW_HEIGHT(40) : NODE_HEIGHT(70)

lineIntersectsRect(x, y1, y2, rect)
  → 检查垂直线段是否与矩形相交

getNodeRect(node)
  → { x: node.x||0, y: node.y||0, width: getNodeWidth(node), height: getNodeHeight(node) }
```

### 三级递进

**Level 1 — 快速路径（3 段线）**

计算默认 `turnX = dx>=0 ? max(x1+PAD, x2-PAD) : max(x1,x2)+PAD`。检测垂直线段 `(turnX, y1→y2)` 是否与任何非源非目标节点相交。无相交 → 返回当前 3 段线路径。

**Level 2 — 自适应扫描**

被阻挡时，在 `[x1+PAD, x2-PAD]`（前向）或 `[x2+PAD, x1-PAD]`（回向）区间内从右向左以 10px 步长扫描，找第一个无碰撞的 `turnX`。找到 → 3 段线 + 新 turnX。

**Level 3 — 5 段线绕行**

整区间被阻挡时：
1. 收集在 y 方向阻挡 `[min(y1,y2), max(y1,y2)]` 的所有节点
2. 计算阻挡群的上边界（`min(ny)`）和下边界（`max(ny+nh)`）
3. 选择偏移量少的方向：`y1` 到上边界的距离 vs 到下边界的距离
4. 绕行路径（5 段线 4 转角）：

```
M x1,y1
L bypassX,y1             水平右到绕行位
Q ...                    转角（水平→垂直）
L bypassX,clearY         垂直到净空 Y（阻挡群上方/下方）
Q ...                    转角（垂直→水平）
L turnX,clearY           水平回到转折点
Q ...                    转角（水平→垂直）
L turnX,y2               垂直到目标 Y
Q ...                    转角（垂直→水平）
L x2,y2                  水平进入目标（左→右）
```

### 碰撞检测

```js
function lineIntersectsRect(x, y1, y2, rect) {
  // 垂直线段 (x, y1)→(x, y2) 与矩形相交？
  return x >= rect.x && x <= rect.x + rect.width
    && Math.min(y1, y2) < rect.y + rect.height
    && Math.max(y1, y2) > rect.y;
}
```

5 段线路径需额外验证：
- 水平段 `(bypassX, y1→turnX, y1)` 是否穿过节点
- 水平段 `(bypassX, clearY→turnX, clearY)` 是否穿过节点
- 垂直段 `(bypassX, y1→bypassX, clearY)` 是否穿过节点

## 修改文件

只改 `frontend/src/components/WorkflowDAG.jsx`：

| 位置 | 改动 |
|------|------|
| `buildOrthogonalPath` | 重命名为 `manhattanRoute`，新增 `nodes/sourceId/targetId` 参数 |
| 新增 `getNodeHeight` | 模块级函数 |
| 新增 `lineIntersectsRect` | 模块级函数 |
| 新增 `getNodeRect` | 模块级函数 |
| `edgePaths` map (L280-298) | 传入 `nodes`、`fn.id`、`tn.id` |
| 拖拽预览线 | 同步传参（预览线无需碰撞检测，但复用同一函数签名） |

## 边界条件

- 源/目标相邻无阻挡 → Level 1 快速路径
- 单个节点在中间阻挡 → Level 2 自适应扫描
- 多节点纵向排列阻挡整个区间 → Level 3 绕行
- 节点完全覆盖路径空间 → 选择偏移最小的方向上方/下方绕行
- 所有线段全程不穿过任何节点
