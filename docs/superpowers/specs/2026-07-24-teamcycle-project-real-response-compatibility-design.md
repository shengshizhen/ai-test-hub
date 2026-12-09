# TeamCycle 项目真实响应兼容修复设计

## 背景

`GET /api/projects` 调用 TeamCycle `project_list` 成功，但本地项目同步仍按旧字段结构解析，导致真实数据触发 `ValueError`，最终返回 502 `TeamCycle 上游响应格式异常`。

真实响应与旧结构的主要差异：

- `managerId` 是逗号分隔的登录名字符串，而非数字 ID。
- 项目描述字段为 `projectDesc`，旧字段为 `description`。
- 流程模板字段为 `processTemplateId`，旧字段为 `templateId`。
- QA 统计字段为 `qaStatistics`（`0`/`1`），旧字段为 `isQa`（布尔值）。

## 设计

字段标准化继续由 `teamcycle_sync` 负责，并采用真实字段优先、旧字段回退的兼容策略：

- `manager_id` 保存字符串形式的登录名列表，兼容旧数字值并转为字符串。
- `description` 读取 `projectDesc`，缺失时回退 `description`。
- `template_id` 读取 `processTemplateId`，缺失时回退 `templateId`，统一校验为正整数。
- `is_qa` 读取 `qaStatistics`，接受 `0`/`1` 并转换为布尔值；缺失时回退 `isQa`。

字段缺失时保留现有严格校验：必要字段缺失或类型非法仍返回 502，避免将畸形上游数据写入本地影子表。

## 测试

使用用户提供的真实 `project_list` 单条记录结构增加同步层回归测试，先验证旧实现失败，再修复至通过。同步更新 API 测试样例，确认：

- `/api/projects` 返回 200。
- 项目 ID、名称、Key、负责人等字段正确。
- `manager_id`、描述、模板 ID 和 QA 标记正确写入外部元数据。
- 旧字段结构仍然兼容。

最后运行 TeamCycle 同步、项目 API 相关测试以及后端全量测试。
