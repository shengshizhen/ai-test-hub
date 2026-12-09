---
comet_change: orthogonal-edge-routing
role: technical-design
canonical_spec: openspec
---

# Design Doc: 画布连线正交路由

## 概要

将 WorkflowDAG 画布的连线从直线（SVG `L`）改为正交路由（曼哈顿路由），所有连线仅由水平/垂直段组成、转角 90° 带微圆角（~8px）。

## 算法

### `buildOrthogonalPath(x1, y1, x2, y2, r = 8)`

纯函数，返回 SVG path `d` 字符串。

**前向（`x2 >= x1`）**—— L 型（2 段线，1 个转角）：

```
M x1,y1
L x2-r,y1
Q x2,y1 x2,y1±r
L x2,y2
```

**回向（`x2 < x1`）**—— C 型（4 段线，3 个转角）：

```
padding = 60
midX = max(x1,x2) + padding
midY = (y1+y2)/2

M x1,y1
L midX-r,y1
Q midX,y1 midX,y1±r       // 转角1：水平→垂直
L midX,midY∓r
Q midX,midY midX∓r,midY   // 转角2：垂直→水平
L x2+r,midY
Q x2,midY x2,midY±r       // 转角3：水平→垂直
L x2,y2
```

**圆角方向**——根据前后两段方向选择 Q 控制点偏移：

| 前一方向 | 后一方向 | Q 曲线 |
|---------|---------|--------|
| 水平→ | ↓ 垂直 | `Q x,y x,y+r` |
| 水平→ | ↑ 垂直 | `Q x,y x,y-r` |
| ↑ 垂直 | → 水平 | `Q x,y x+r,y` |
| ↓ 垂直 | → 水平 | `Q x,y x+r,y` |
| → 水平 | ↓ 垂直 | `Q x,y x,y+r` |
| ← 水平 | ↑/↓ 垂直 | `Q x,y x,y±r` |
| ↑/↓ 垂直 | ← 水平 | `Q x,y x-r,y` |

**退化条件**：当 `|x2-x1| < r*2 && |y2-y1| < r*2` 时，直接回退直线 `M x1,y1 L x2,y2`。

## 修改文件

只改 `frontend/src/components/WorkflowDAG.jsx`：

| 位置 | 当前 | 改为 |
|------|------|------|
| edgePaths (L228-247) | `d: \`M${x1},${y1} L${x2},${y2}\`` | `d: buildOrthogonalPath(...)` |
| 拖拽预览线 (L424-431) | 贝塞尔 `C` 曲线 | `d: buildOrthogonalPath(...)` + 虚线 |
| 新增函数 | — | `buildOrthogonalPath()` 模块级纯函数 |

## 边界条件

- 节点完全重叠/极端靠近 → 退化直线
- 拖拽过程中预览线实时跟随鼠标 → 每帧调用 `buildOrthogonalPath`，性能无压力（纯数值计算）
- 已有保存的 edge 数据格式（`{source,target}` 对象 / `[source,target]` 数组）→ 不变，只改渲染
- 只读模式 → 同样生效，edgePaths 走同一函数
