# project-secrets Specification

## Purpose
TBD - created by archiving change project-management. Update Purpose after archive.
## Requirements
### Requirement: 项目秘钥加密存储
系统 SHALL 为每个项目维护加密秘钥库，api_key SHALL 以 Fernet 对称认证加密后的密文持久化（`ProjectSecret.encrypted_value`），SHALL NOT 在任何持久化存储中保存明文 key；加密主密钥（KEK）SHALL 从环境变量读取，缺失时启动 SHALL fail-fast。

#### Scenario: 秘钥密文落盘
- **WHEN** 项目成员为项目保存一个 api_key
- **THEN** 持久化记录只存密文，不含明文 key

#### Scenario: KEK 缺失启动失败
- **WHEN** 服务启动时加密主密钥环境变量未配置
- **THEN** 启动 fail-fast 报错（与 JWT_SECRET 同模式），不进入运行态

#### Scenario: 永不落盘明文
- **WHEN** 任意时刻检查持久化存储
- **THEN** 不存在任何明文 api_key

### Requirement: 秘钥掩码可见与调用时内存解密
系统 SHALL 在 UI、API 响应、日志中对秘钥全程掩码（仅显末 4 位），成员 SHALL 只见掩码不可见明文；系统 SHALL 仅在 provider 调用时于内存中解密，SHALL NOT 将解密值持久化或返回给客户端。

#### Scenario: 成员只见掩码
- **WHEN** 项目成员查看项目秘钥列表
- **THEN** 系统仅返回掩码（如 ****1234），不返回明文

#### Scenario: 调用时内存解密
- **WHEN** provider 发起 LLM 调用需要 api_key
- **THEN** 系统在内存中解密对应 `ProjectSecret` 喂给 SDK，解密值不写回持久存储

#### Scenario: 解密值不外泄
- **WHEN** 任意 API 响应或日志涉及秘钥
- **THEN** 不出现明文 api_key，仅掩码或密文

