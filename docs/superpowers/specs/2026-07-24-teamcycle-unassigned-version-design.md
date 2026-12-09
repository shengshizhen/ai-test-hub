# TeamCycle 未分配需求版本兼容设计

## 问题

`requirement_list_page` 的真实第一页包含 `versionName: "-"`、`versionId: -1` 的未分配版本需求。当前同步逻辑要求 `versionId` 为正整数，因此整页同步失败并使 `/api/projects/{pid}/requirements` 返回 502。

## 设计

- 正整数 `versionId` 按现有方式保存。
- `versionId == -1` 视为 TeamCycle 的“未分配版本”哨兵值，标准化为 `None`。
- `0`、小于 `-1`、布尔值和非法字符串继续拒绝。
- API 对未分配版本返回 `version_id: null`。
- 分页、工作流绑定和本地影子需求标识不变。

## 验证

增加真实字段形状的同步层和 API 回归测试，验证同一页同时包含正版本 ID 与 `-1` 时能够返回完整记录；随后运行需求、同步相关测试与后端全量测试。
