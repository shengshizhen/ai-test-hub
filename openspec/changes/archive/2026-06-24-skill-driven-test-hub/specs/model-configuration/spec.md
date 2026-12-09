## ADDED Requirements

### Requirement: 模型 Provider 配置管理
系统 SHALL 允许用户配置 LLM provider（类型、base_url、模型名），并持久化保存，重启后保留。

#### Scenario: 创建并保存配置
- **WHEN** 用户在配置页填写 provider 类型、base_url、模型名并保存
- **THEN** 系统持久化该配置（SQLite），重启后配置仍在

#### Scenario: 设置默认配置
- **WHEN** 存在多条配置时用户选择一条设为默认
- **THEN** 后续 skill 调用使用该默认配置对应的模型

### Requirement: api_key 通过环境变量注入且全程掩码
系统 SHALL 仅从环境变量读取 api_key，不在任何持久化存储中保存明文，并在 UI、日志、错误信息中对 key 全程掩码（仅显末 4 位）。

#### Scenario: api_key 不落盘明文
- **WHEN** 用户保存一个 provider 配置
- **THEN** 持久化记录中只存环境变量名，不含明文 key

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key

### Requirement: 模型连通性校验
系统 SHALL 在用户请求时对配置的 provider 发起一次最小调用以校验可用性，并返回明确的成功/失败反馈。

#### Scenario: 校验成功
- **WHEN** 用户对一个已正确配置 key 的 provider 触发校验
- **THEN** 系统返回成功，提示该配置可用

#### Scenario: 校验失败
- **WHEN** api_key 错误或网络不可达时触发校验
- **THEN** 系统返回友好的失败原因，不崩溃
