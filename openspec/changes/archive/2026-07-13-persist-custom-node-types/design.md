# 设计：持久化流程模板自定义节点类型

## 数据结构

在现有 Pipeline `graph` 对象中增加可选集合：

```json
{
  "nodes": [],
  "edges": [],
  "custom_types": [
    {
      "id": "custom-review-uuid",
      "name": "评审阶段",
      "icon": "📋",
      "color": "#8b5cf6",
      "pipeline_type": "评估流程"
    }
  ]
}
```

后端为自定义节点类型增加明确的请求模型，并在 `Graph` 中以空数组作为默认值。这样旧模板读取时无需迁移，新请求经过 `model_dump()` 后也不会丢失该字段。

## 前端保存与恢复

- 保存时构造 `{ nodes, edges, custom_types: customTypes }`。
- 加载时读取 `pl.graph?.custom_types || []` 并写入 `customTypes` 状态。
- 删除类型后保存时，以当前 `customTypes` 为准覆盖持久化数据。
- 节点类型是否已被拖入画布不影响类型集合的保存。

## 兼容性

- 历史图数据没有 `custom_types` 时按空数组处理。
- `nodes` 和 `edges` 的现有校验及执行逻辑保持不变。
- 数据仍存放在数据库现有 JSON graph 字段中，无数据库 schema 变更。

## 测试

- 后端 API 测试覆盖创建、更新和读取时 `custom_types` 原样往返。
- 前端测试覆盖图数据序列化与恢复，包括缺失字段的历史数据。