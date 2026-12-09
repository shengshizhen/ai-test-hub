# Comet Design Handoff

- Change: persist-custom-node-types
- Phase: design
- Mode: compact
- Context hash: a5987b5136dde1481427e63fbf97ac43af3ab04624529436a230b563db3dfebd

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/persist-custom-node-types/proposal.md

- Source: openspec/changes/persist-custom-node-types/proposal.md
- Lines: 1-24
- SHA256: c0377c79a9eae7e117fd7439da8bfdc51bf544fab9b8530e85e82cadf249b3f7

```md
# 持久化流程模板自定义节点类型

## 问题

流程编排编辑页允许在左侧节点面板中新建节点类型，但这些类型仅保存在页面内存中。保存模板时 `graph` 只提交 `nodes` 与 `edges`，重新打开编辑页后自定义节点类型丢失；未拖入画布的类型无法从节点数据反推恢复。

## 根因

- 前端保存流程图时没有提交自定义节点类型集合。
- 前端加载流程图时没有恢复自定义节点类型集合。
- 后端 `Graph` 请求模型只定义 `nodes` 与 `edges`，未知字段会在持久化前被丢弃。

## 目标

- 将模板级自定义节点类型保存到 `graph.custom_types`。
- 新建和更新模板时均持久化自定义节点类型。
- 再次打开编辑页时完整恢复左侧自定义节点类型列表。
- 即使自定义类型尚未拖入画布，也必须能够保存和恢复。
- 保持没有 `custom_types` 的历史模板兼容。

## 非目标

- 不新增数据库字段或执行数据库迁移。
- 不改变工作流执行逻辑。
- 不改变自定义节点类型的创建、删除和拖拽交互。```

## openspec/changes/persist-custom-node-types/design.md

- Source: openspec/changes/persist-custom-node-types/design.md
- Lines: 1-40
- SHA256: 42f5ec5d9144a2994bcd64a49cb9a0c3f93c1f3c5a714ae6bd11421cb3c21be1

```md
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
- 前端测试覆盖图数据序列化与恢复，包括缺失字段的历史数据。```

## openspec/changes/persist-custom-node-types/tasks.md

- Source: openspec/changes/persist-custom-node-types/tasks.md
- Lines: 1-5
- SHA256: 88c1cce3ca4d8bf5546be5935f82dee42c920a43a9ae84fecbfafa9c0078ca05

```md
# 实施任务

- [ ] 扩展后端 Graph 模型并增加 API 往返测试
- [ ] 增加前端自定义类型图数据序列化与恢复测试
- [ ] 编辑页保存和加载 `graph.custom_types`
- [ ] 运行前后端针对性测试与前端生产构建```

## openspec/changes/persist-custom-node-types/specs/pipeline-navigation/spec.md

- Source: openspec/changes/persist-custom-node-types/specs/pipeline-navigation/spec.md
- Lines: 1-26
- SHA256: 938b38c0cc55237356123491a92932eb2ec5d79cebd07938cc0e65b64afeef1a

```md
# pipeline-navigation Delta Specification

## MODIFIED Requirements

### Requirement: Pipeline 编辑页

系统 SHALL 在 Pipeline 编辑页维护模板级自定义节点类型集合，并将该集合与画布节点、连线一起持久化；自定义节点类型是否已被拖入画布，不得影响其保存和恢复。

#### Scenario: 保存自定义节点类型

- **WHEN** 用户在 Pipeline 编辑页新建自定义节点类型并点击保存
- **THEN** 系统调用创建或更新 Pipeline API，并在 `graph.custom_types` 中提交该模板当前全部自定义节点类型

#### Scenario: 恢复未使用的自定义节点类型

- **WHEN** 自定义节点类型已保存但尚未拖入画布，用户再次打开 Pipeline 编辑页
- **THEN** 左侧 NodePalette 仍显示该自定义节点类型，并保留名称、图标、颜色和流程类型

#### Scenario: 兼容历史模板

- **WHEN** 用户打开不包含 `graph.custom_types` 的历史 Pipeline
- **THEN** 编辑页按空自定义类型集合加载，节点和连线仍正常显示与编辑

#### Scenario: 保存删除结果

- **WHEN** 用户删除一个自定义节点类型并再次保存 Pipeline
- **THEN** 后续重新打开编辑页时不再显示该自定义节点类型```
