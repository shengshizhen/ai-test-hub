# 修复方案

## 方案描述

### 1. Start 节点
- 前端 `WorkflowDAG.jsx` 新增 `START_NODE_DEF` 常量（id: "start", icon: "🚀", 绿色）
- `PipelineEditPage.jsx` 新建流水线时自动预置 start 节点（`isNew` 检测）
- start 节点仅保留 port-out（输出口），无 port-in，无删除按钮
- 后端 `NodeType` 追加 `"start"` 以通过 Pydantic 校验
- `run_repository.py` 过滤 start 节点避免生成多余 RunStage

### 2. 箭头标记
- SVG `<defs>` 中添加 `<marker>` 箭头定义（紫色三角形）
- 除连接预览线虚线外，所有渲染边添加 `markerEnd="url(#arrow)"`

### 涉及的模块
- 前端：WorkflowDAG.jsx, PipelineEditPage.jsx, PropertyPanel.jsx, index.css
- 后端：pipelines.py, run_repository.py
