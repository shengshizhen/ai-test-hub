## MODIFIED Requirements

### Requirement: 模型 Provider 配置管理
系统 SHALL 允许已认证用户配置归属于该用户的 LLM provider（类型、base_url、模型名），持久化保存并重启后保留；每条配置 SHALL 归属一个用户（owner_id），用户只能访问和管理自己的配置；所有配置 API SHALL 强制 JWT 鉴权。默认配置 SHALL 以用户为作用域，不同用户的默认配置互相独立。

#### Scenario: 创建并保存配置（归属当前用户）
- **WHEN** 已登录用户在配置页填写 provider 类型、base_url、模型名并保存
- **THEN** 系统持久化该配置（SQLite）且 owner_id 绑定为当前用户，重启后配置仍在

#### Scenario: 设置默认配置（用户内独立）
- **WHEN** 某用户拥有多条配置时选择一条设为默认
- **THEN** 后续该用户的 skill 调用使用其默认配置对应的模型；另一用户的默认配置互不影响

#### Scenario: 未登录访问配置被拒
- **WHEN** 未携带有效 JWT 请求任意配置 API
- **THEN** 系统返回 401，不暴露任何配置数据

#### Scenario: 跨用户配置隔离
- **WHEN** 已认证用户请求查看或修改不属于自己的配置
- **THEN** 系统拒绝访问，不返回他人配置数据
