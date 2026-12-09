# 实施任务

- [x] 扩展后端 Graph 模型并增加 API 往返测试
- [x] 增加前端自定义类型图数据序列化与恢复测试
- [x] 编辑页保存和加载 `graph.custom_types`
- [x] 运行前后端针对性测试与前端生产构建
## 代码审查

本变更按 `.comet.yaml` 的 `review_mode: off` 执行；原因是改动集中在已测试的 Pydantic graph 模型、纯函数和两处页面接线，已通过针对性测试与生产构建验证。
