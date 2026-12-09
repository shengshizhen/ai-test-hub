---
comet_change: persist-custom-node-types
role: technical-design
canonical_spec: openspec
archived-with: 2026-07-13-persist-custom-node-types
status: final
---

# 流程模板自定义节点类型持久化设计

## 背景

流程编排编辑页允许用户创建自定义节点类型，并配置名称、图标、颜色和流程类型。当前 `customTypes` 只存在于 `PipelineEditPage` 页面状态中，保存时 `graph` 仅包含 `nodes` 与 `edges`。因此刷新或重新进入编辑页后，自定义类型会丢失；如果该类型尚未拖入画布，则没有任何节点数据可用于恢复。

## 目标

- 模板保存后能够恢复全部自定义节点类型。
- 未拖入画布的自定义节点类型也能保存。
- 新建与编辑 Pipeline 使用一致的持久化行为。
- 不包含自定义类型字段的历史模板继续正常工作。
- 不改变节点执行、连线或运行调试逻辑。

## 方案决策

将模板级自定义节点类型集合存入现有 Pipeline JSON graph 的 `custom_types` 字段：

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

该方案复用现有 JSON graph 数据库字段，不需要数据库迁移，并且可以独立于画布节点保存类型定义。

## 后端设计

在 Pipeline API 的 `Graph` Pydantic 模型中增加 `custom_types` 字段，默认值为空数组。每个类型定义包含：

- `id`：自定义类型唯一标识，必须使用 `custom-` 前缀。
- `name`：节点类型显示名称。
- `icon`：节点类型图标。
- `color`：节点类型颜色。
- `pipeline_type`：节点所属流程类型。

创建和更新 Pipeline 时，现有 `payload.graph.model_dump()` 将该字段写入数据库 JSON graph；读取详情时通过现有 `PipelineOut` 原样返回。

## 前端设计

`PipelineEditPage` 继续使用 `customTypes` 作为编辑态来源：

- 加载详情后执行 `setCustomTypes(pl.graph?.custom_types || [])`。
- 保存时构造 `{ nodes, edges, custom_types: customTypes }`。
- 新建但未拖入画布的类型仍存在于 `customTypes`，因此可以正常提交。
- 删除类型会从 `customTypes` 移除；再次保存后，服务端 graph 中的集合被新值覆盖。

为避免保存和恢复规则散落在页面中，前端可以在 `pipelineNodes.js` 中提供小型纯函数构造和读取 graph，页面只负责调用。这些函数同时作为前端回归测试的稳定边界。

## 兼容性与错误处理

- 历史 graph 不含 `custom_types` 时返回空数组。
- 空 `custom_types` 是合法数据。
- 现有 `nodes`、`edges` 必填校验保持不变。
- 不修改数据库 schema，也不迁移历史记录。
- 不从节点反向补全已丢失的旧自定义类型，因为旧数据没有可靠的图标和颜色来源。

## 测试策略

### 后端

- 创建 Pipeline 时提交 `custom_types`，响应和后续详情读取应保持一致。
- 更新 Pipeline 的 `custom_types` 后，详情读取应返回更新后的集合。
- 未提交 `custom_types` 的历史格式仍被接受，并保存为空数组。

### 前端

- graph 构造函数包含当前自定义类型集合。
- graph 恢复函数读取 `custom_types`。
- 缺少 `custom_types` 时恢复为空数组。
- 页面保存与加载路径使用上述规则。

完成后运行后端 Pipeline API 针对性测试、前端相关 Vitest 和前端生产构建。

## 验收标准

- 新建自定义节点类型后无需拖入画布，保存并重新进入编辑页仍可见。
- 名称、图标、颜色和流程类型均正确恢复。
- 删除自定义类型并保存后，重新进入编辑页不再显示该类型。
- 老模板可正常打开和保存。
- Pipeline 既有节点、连线和运行能力不受影响。
