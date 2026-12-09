# design.md — orthogonal-edge-routing

## 方案选型

| 方案 | 描述 | 选择 |
|------|------|------|
| SVG `path` 手算折线 | 在 JS 层计算正交路径点，生成 `M/L/Q` 命令 | ✅ **选中** |
| CSS `stroke-dasharray` + 拐弯装饰 | 无法改变路径方向 | ❌ |
| 第三方路由库（pathfinding.js / ngraph） | 引入额外依赖，过重 | ❌ |

选中方案：**纯 JS 计算正交路径点 → 生成 SVG path 字符串**，零依赖。

## 算法设计

### 输入

```
(x1, y1) = 源节点 out 口坐标（右侧边缘中心）
(x2, y2) = 目标节点 in 口坐标（左侧边缘中心）
r       = 圆角半径，默认 8px
```

### 输出

SVG path `d` 属性字符串。

### 路由逻辑

```
buildOrthogonalPath(x1, y1, x2, y2, r = 8):
  if x2 >= x1:
    前向 → L 型（2 段线，1 个转角）
    路径: 水平从 (x1,y1) 到 (x2,y1)，再垂直到 (x2,y2)
    转角: (x2, y1) 处用 Q 曲线圆角

  else:
    回向 → C 型（4 段线，3 个转角）
    padding = 60px
    midX = max(x1,x2) + padding
    midY = (y1+y2)/2
    路径: 水平右 → 垂直 → 水平左 → 垂直
    每个转角用 Q 曲线圆角
```

### 微圆角实现

使用 SVG `Q`（二次贝塞尔）命令替代直角：

```
// 直角转角 (x, y)，前一段水平、后一段垂直
... L x-r,y Q x,y x,y+r L ...  // 向下拐
... L x-r,y Q x,y x,y-r L ...  // 向上拐

// 直角转角 (x, y)，前一段垂直、后一段水平
... L x,y-r Q x,y x+r,y L ...  // 向右拐
... L x,y+r Q x,y x-r,y L ...  // 向左拐
```

## 修改点

### WorkflowDAG.jsx

| 位置 | 当前代码 | 改为 |
|------|---------|------|
| `edgePaths` 生成 (L228-247) | `d: \`M${x1},${y1} L${x2},${y2}\`` | `d: buildOrthogonalPath(x1,y1,x2,y2)` |
| 拖拽预览 (L424-431) | 贝塞尔 `C` 曲线 | `d: buildOrthogonalPath(x1,y1,x2,y2)` + 虚线样式 |
| 新增函数 | — | `buildOrthogonalPath(x1,y1,x2,y2,r)` |

### 预览线路径

预览线的 `x1,y1` 取自 `connectPreview` 中的起点屏幕坐标，`x2,y2` 取自鼠标实时坐标。复用同一 `buildOrthogonalPath` 函数，保持视觉一致性。

### 数据流

```
nodes/edges props
  ↓
edgePaths.map() 遍历 edges
  ↓
计算 (x1,y1) 源节点 out 口坐标、(x2,y2) 目标节点 in 口坐标
  ↓
buildOrthogonalPath() 生成正交 SVG path
  ↓
<path d={...} /> 渲染到 SVG layer
```

## 约束

- 仅修改 `WorkflowDAG.jsx` 一个文件
- 纯前端改动，不涉及 API/后端
- 尽可能复用现有节点坐标计算逻辑（`getNodeWidth`、`getNodeCenterY`）
- 异常退化为直线路径（当源目标和目标完全重叠或极端靠近时）
