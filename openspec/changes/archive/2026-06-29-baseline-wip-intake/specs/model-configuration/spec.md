## MODIFIED Requirements

### Requirement: api_key 加密存储于项目秘钥库且全程掩码
系统 SHALL 允许项目成员以下两种方式之一为模型配置提供 api_key：（a）**绑定一个项目加密秘钥**（见 `project-secrets` 能力），或（b）在配置上**直接填写 AppKey**；两种方式 SHALL 均以 Fernet 密文持久化，运行时调用时在内存中解密。系统 SHALL NOT 在任何持久化存储、日志或响应中以明文保存或返回 key；UI、API 响应、日志 SHALL 对 key 全程掩码（仅显末 4 位）。provider 调用解析 key 时 SHALL 按 **AppKey 优先 → 绑定的项目秘钥 → 两者皆无则报错**的顺序解析，SHALL NOT 在两者皆无时静默降级为无 key 调用。

#### Scenario: 绑定项目秘钥密文落盘
- **WHEN** 项目成员保存一个 provider 配置并选择绑定一个项目秘钥
- **THEN** 配置记录持有该秘钥引用（`secret_id`），秘钥仅以密文（`ProjectSecret.encrypted_value`）存储，配置记录不含明文 key

#### Scenario: AppKey 直填密文落盘
- **WHEN** 项目成员保存一个 provider 配置并直接填写 AppKey
- **THEN** 系统 Fernet 加密 AppKey 后写入该配置的 `appkey_encrypted` 列，持久化记录不含明文 key

#### Scenario: AppKey 优先于绑定秘钥
- **WHEN** 一个配置同时填写了 AppKey 并绑定了项目秘钥
- **THEN** provider 调用使用由 AppKey 解密得到的 key

#### Scenario: 无 key 配置调用被拒
- **WHEN** 一个配置既未填 AppKey 也未绑定秘钥，且 provider 调用需要 key
- **THEN** 系统返回明确错误（不静默降级为无 key 调用）

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key；AppKey 与绑定秘钥均掩码

#### Scenario: 调用时内存解密不持久化
- **WHEN** provider 发起调用需要 api_key
- **THEN** 系统在内存中解密喂给 SDK，解密值不写回任何持久存储
