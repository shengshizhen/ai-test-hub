# tasks.md — obstacle-avoiding-edge-routing

## 任务列表

- [x] **Task 1: 新增工具函数与碰撞检测**
  - 新增 `getNodeHeight(node)` 模块级函数
  - 实现 `lineIntersectsRect(x, y1, y2, rect)` 碰撞检测
  - 实现 `findBlockedNodes(verticalX, y1, y2, nodes, excludeIds)` 查找阻挡节点

- [x] **Task 2: 实现自适应转折扫描**
  - 在 `[x1+PAD, x2-PAD]` 范围内从右向左扫描无碰撞的 turnX
  - 找到则返回该 turnX + 快速路径标记

- [x] **Task 3: 实现绕行路径生成**
  - 扫描失败时确定阻挡群边界
  - 选择绕行方向（上方/下方，优先偏移量少的方向）
  - 生成 5 段线绕行路径 + Q 曲线转角

- [x] **Task 4: 替换 buildOrthogonalPath 调用**
  - `edgePaths` map 中传入 `nodes`/`sourceId`/`targetId`
  - 拖拽预览线同步传入
  - 构建验证通过

- [x] **Task 5: 验收场景验证**
  - 无阻挡 → 快速路径（3 段线）
  - 单个节点阻挡 → 自适应扫描找到新 turnX
  - 多节点连续阻挡 → 绕行路径
  - 最后一段水平进入目标
  - 拖拽预览线同步绕障
