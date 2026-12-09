# tasks.md — orthogonal-edge-routing

## 任务列表

- [x] **Task 1: 实现 `buildOrthogonalPath()` 工具函数**
  - 接收 (x1,y1,x2,y2,r) 参数，返回 SVG path d 字符串
  - 前向 L 型路由（x2 >= x1），转角 Q 曲线圆角
  - 回向 C 型路由（x2 < x1），三步转角 Q 曲线圆角
  - 极端靠近时退化回直线
  - 放在 WorkflowDAG.jsx 中作为模块级函数

- [x] **Task 2: 替换 edgePaths 渲染为正交路径**
  - 将 `d: \`M${x1},${y1} L${x2},${y2}\`` 改为 `d: buildOrthogonalPath(x1,y1,x2,y2)`

- [x] **Task 3: 替换拖拽预览线为正交路径**
  - 将预览线的贝塞尔 `C` 路径替换为 `buildOrthogonalPath()`
  - 保持虚线样式（stroke-dasharray）不变

- [x] **Task 4: 验证验收场景**
  - 前向连线显示 L 型直角折线
  - 回向连线显示 C 型绕行
  - 同层对齐仅一个直角转折
  - 微圆角效果可见
  - 拖拽预览线同步正交
  - 只读视图同样生效
