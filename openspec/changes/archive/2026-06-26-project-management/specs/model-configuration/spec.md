## MODIFIED Requirements

### Requirement: 模型 Provider 配置管理
系统 SHALL 允许已认证用户在所属项目内配置 LLM provider（类型、base_url、模型名），持久化保存并重启后保留；每条配置 SHALL 归属一个项目（`project_id`），访问和管理遵循项目成员资格与角色（见 `project-management` 能力）；所有配置 API SHALL 强制 JWT 鉴权。默认配置 SHALL 以项目为作用域，不同项目的默认配置互相独立。

#### Scenario: 创建并保存配置（归属当前项目）
- **WHEN** 已登录的项目成员在配置页填写 provider 类型、base_url、模型名并保存
- **THEN** 系统持久化该配置（SQLite）且 `project_id` 绑定为当前项目，重启后配置仍在

#### Scenario: 设置默认配置（项目内独立）
- **WHEN** 某项目拥有多条配置时选择一条设为默认
- **THEN** 后续该项目的 skill 调用使用其默认配置对应的模型；另一项目的默认配置互不影响

#### Scenario: 未登录访问配置被拒
- **WHEN** 未携带有效 JWT 请求任意配置 API
- **THEN** 系统返回 401，不暴露任何配置数据

#### Scenario: 跨项目配置隔离
- **WHEN** 已认证用户请求查看或修改自己非成员资格项目的配置
- **THEN** 系统拒绝访问（403），不返回该项目配置数据

## REMOVED Requirements

### Requirement: api_key 通过环境变量注入且全程掩码
多用户 BYOK 隔离遗留：`key_env` 仅存环境变量名、真实 key 从全局 `os.environ` 取，多用户引用同一 `key_env` 时拿到 operator 配的同一把 key，per-user 秘密隔离不存在。本 change 以项目级加密秘钥库取代（见 ADDED 「api_key 加密存储于项目秘钥库且全程掩码」）。

## ADDED Requirements

### Requirement: api_key 加密存储于项目秘钥库且全程掩码
系统 SHALL 将 api_key 以密文形式持久化在所属项目的加密秘钥库中（见 `project-secrets` 能力），运行时调用时在内存中解密，SHALL NOT 在任何持久化存储、日志或响应中以明文保存或返回 key；UI、API 响应、日志 SHALL 对 key 全程掩码（仅显末 4 位）。

#### Scenario: api_key 密文落盘
- **WHEN** 项目成员保存一个 provider 配置（含 api_key）
- **THEN** 持久化记录中只存密文（`ProjectSecret.encrypted_value`）与配置引用，不含明文 key

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key

#### Scenario: 调用时内存解密不持久化
- **WHEN** provider 发起调用需要 api_key
- **THEN** 系统在内存中从项目秘钥库解密喂给 SDK，解密值不写回任何持久存储
