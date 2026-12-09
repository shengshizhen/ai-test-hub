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
| `buildOrthogonalPath` 函数 | 重写为 `manhattanRoute`，新增 `nodes`/`sourceId`/`targetId` 参数 |
| `getNodeHeight` 工具函数 | 新增，返回节点高度 |
| `edgePaths` map (L280-298) | 传入 `nodes`、`fn.id`、`tn.id` |
| 拖拽预览线 | 同步传参使用新函数 |
