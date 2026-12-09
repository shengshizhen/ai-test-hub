## MODIFIED Requirements

### Requirement: 用户间数据隔离
系统 SHALL 将模型配置、会话、消息等资源归属到项目（`project_id`），访问与操作遵循项目成员资格与角色（见 `project-management` 能力）：项目成员可访问和操作所属项目的资源；非该项目成员的已认证用户 SHALL 被拒绝（403）且 SHALL NOT 泄露资源存在性。

#### Scenario: 列表仅返回成员资格项目的资源
- **WHEN** 已登录用户请求列表类资源（如 `GET /api/projects/{pid}/sessions`）
- **THEN** 仅当其为该项目成员时返回该项目资源；非成员返回 403

#### Scenario: 跨项目直接访问被拒
- **WHEN** 已认证用户请求访问或修改非自己成员资格项目的资源（如另一项目某会话的 id）
- **THEN** 系统拒绝访问（返回 403），不返回该项目资源数据

#### Scenario: 创建资源归属指定项目
- **WHEN** 已登录的项目成员创建会话或模型配置
- **THEN** 新资源的 `project_id` 绑定为路径中的当前项目
