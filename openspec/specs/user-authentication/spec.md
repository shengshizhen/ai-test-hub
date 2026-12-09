# user-authentication Specification

## Purpose
TBD - created by archiving change user-authentication. Update Purpose after archive.
## Requirements
### Requirement: 开放注册
系统 SHALL 允许任意访问者通过用户名 + 密码自助注册账号；用户名唯一，重复用户名注册 SHALL 被拒绝并返回友好错误。注册成功后 SHALL 不自动登录，由用户在登录页登录。

#### Scenario: 注册成功
- **WHEN** 访问者用尚未被占用的用户名和合法密码提交注册
- **THEN** 系统创建该用户账号，并提示注册成功、引导去登录

#### Scenario: 用户名重复
- **WHEN** 访问者用一个已被占用的用户名提交注册
- **THEN** 系统拒绝注册并返回友好的「用户名已被占用」错误，不创建账号

#### Scenario: 非法输入
- **WHEN** 访问者提交不满足 `^[A-Za-z0-9_]{3,32}$` 的用户名，或少于 8 字符的密码等不合法输入
- **THEN** 系统拒绝注册并返回 422 字段校验错误（指明违反规则的字段），不创建账号

### Requirement: 密码安全存储
系统 SHALL 使用 bcrypt 对用户密码加盐哈希后存储，SHALL NOT 在任何持久化存储、日志或响应中以明文保存或返回密码。

#### Scenario: 密码以 bcrypt 哈希存储
- **WHEN** 用户提交注册或任何密码变更
- **THEN** 数据库中只存 bcrypt 哈希值，不存在明文密码

#### Scenario: 日志与响应不含明文密码
- **WHEN** 系统处理登录、注册或异常路径
- **THEN** 任何日志、错误信息或 API 响应都不出现明文密码

### Requirement: 登录与 JWT 签发
系统 SHALL 提供用户名 + 密码登录；凭证正确时 SHALL 签发 JWT 供后续请求鉴权；凭证错误时 SHALL 返回统一的认证失败提示，SHALL NOT 泄露「用户名是否存在」这一信息。

#### Scenario: 登录成功并签发 token
- **WHEN** 用户用正确的用户名和密码登录
- **THEN** 系统返回一个有效 JWT，前端据此进入登录态

#### Scenario: 密码错误
- **WHEN** 用户用已存在的用户名但错误密码登录
- **THEN** 系统返回统一的「用户名或密码错误」提示，不单独提示用户名不存在

#### Scenario: 用户名不存在
- **WHEN** 用户用一个未注册的用户名登录
- **THEN** 系统返回与密码错误完全相同的统一提示；两条失败路径（用户名不存在 / 密码错误）的响应文案一致，且响应时间差异不构成用户名枚举信号（对未注册用户名执行等价哈希校验以对齐耗时），不泄露该用户名不存在

### Requirement: 受保护资源鉴权
系统 SHALL 对受保护 API 强制 JWT 鉴权；未携带 token、token 签名无效或已过期的请求 SHALL 被拒绝并返回 401。系统 SHALL 提供 `/api/auth/me` 返回当前 token 对应的用户身份。

#### Scenario: 无 token 访问受保护资源
- **WHEN** 请求未携带 Authorization token 的受保护资源（如 /api/configs、/api/sessions、/api/skills）
- **THEN** 系统返回 401，不返回任何受保护数据

#### Scenario: token 无效或过期
- **WHEN** 请求携带的 JWT 签名无效或已过期
- **THEN** 系统返回 401，前端重定向到登录页

#### Scenario: 获取当前用户身份
- **WHEN** 前端携带有效 token 请求 /api/auth/me
- **THEN** 系统返回该 token 对应用户的身份信息（如用户名），不返回敏感字段

#### Scenario: 未登录访问技能列表
- **WHEN** 未携带有效 JWT 请求只读技能资源 `/api/skills`
- **THEN** 系统返回 401，不返回任何技能数据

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

