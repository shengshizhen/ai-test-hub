# Comet Design Handoff

- Change: user-authentication
- Phase: design
- Mode: compact
- Context hash: 130c7d0788ad8b54735eac6d8b4c426314c7e324de938c59dff08bda13509385

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/user-authentication/proposal.md

- Source: openspec/changes/user-authentication/proposal.md
- Lines: 1-38
- SHA256: 53a14bcf22f0c470ef102ab7a21c23c0e438d70948fd984e5bc5bfcad75b88b5

```md
## Why

AItesthub 目前是单用户原型：所有模型配置、会话、消息全局共享、无任何鉴权，任意访问者可读写全部资源。要演进为可交付的多用户系统，必须先建立身份认证与资源归属边界——这也是后续「项目管理」「流程编排」两个 change 的前置地基（项目需要 owner、编排需要项目容器）。本 change 引入账号密码注册登录与 JWT 鉴权，把现有资源绑定为归属某个用户，并为前端补登录态与路由守卫。

## What Changes

- 后端新增 `/api/auth/register`（注册）、`/api/auth/login`（登录并签发 JWT）、`/api/auth/me`（当前用户）三个接口
- 后端新增 JWT 鉴权依赖：`ModelConfig` / `Session` 相关 API 强制登录，并按 owner 过滤数据
- 数据模型：新增 `User` 表（密码以 bcrypt 哈希存储，不存明文）；`ModelConfig` / `Session` 新增 `owner_id` 外键
- 引入认证相关依赖（bcrypt 密码哈希 + JWT 签发/校验库，具体选型在 design 阶段确定）
- 上线时清空既有数据（DROP 现有 configs/sessions/messages），无需 owner_id 回填迁移
- 前端新增登录页、注册页；新增 token 存储与请求拦截器（统一注入 Authorization）；新增路由守卫，未登录重定向登录页；导航栏显示用户名 + 登出
- 开放注册（任何人可注册账号）
- 安全约定保持不变：api_key 仍只作 `key_env`（环境变量名）且始终掩码（仅末 4 位可见）；workspace 仍沙箱化防路径穿越；不引入 exec/shell；读取不支持的格式仍返回友好错误

**BREAKING：**
- 所有 `/api/configs`、`/api/sessions` 接口从匿名可访问变为必须登录，未携带或携带无效 token 返回 401
- 现有数据库数据被清空（不保留历史会话/配置）

## Capabilities

### New Capabilities

- `user-authentication`: 用户注册（开放注册）、登录签发 JWT、token 校验、当前用户身份、用户间数据隔离（每个用户只能访问归属自己的资源）

### Modified Capabilities

- `model-configuration`: 模型配置管理从全局匿名共享改为「归属已认证用户 + 需登录访问」，配置 API 增加鉴权与 owner 过滤

> 说明：Session / Message 同样新增 `owner_id` 与鉴权；因 sessions 尚无独立 capability spec，其归属隔离由 `user-authentication` 的数据隔离 requirement 覆盖，不在本 change 新建 sessions capability。

## Impact

- **代码**：后端 `app/db/models.py`（新增 `User`、`owner_id`）、新增 auth router 与 JWT 依赖、`configs.py` / `sessions.py` router 加鉴权与 owner 过滤、`main.py` 挂载 auth router；前端 `App.jsx`（路由守卫）、新增登录/注册页、`api.js`（token 拦截器）、导航栏用户态
- **API**：`/api/auth/*` 新增；`/api/configs`、`/api/sessions` 鉴权与 owner 语义变化（BREAKING）
- **依赖**：`requirements.txt` 新增 bcrypt 密码哈希库 + JWT 库
- **数据**：清空现有 SQLite 数据（open 决策：清空重来），schema 新增 `User` 表 + `owner_id`；前端无新增依赖
- **关联 change**：本 change 是后续 `project-management`（项目容器 + 资源迁到 project 下）与 `workflow-orchestration`（可视化编排画布）的前置地基
```

## openspec/changes/user-authentication/design.md

- Source: openspec/changes/user-authentication/design.md
- Lines: 1-83
- SHA256: ed144dd64fab73c148c18d66090fe408579dc16f79c969f639edc2bb518db083

[TRUNCATED]

```md
## Context

AItesthub 后端为 FastAPI + SQLAlchemy 2.0（async，aiosqlite），前端为 React（react-router-dom）。当前数据模型（`app/db/models.py`）中 `ModelConfig`、`Session`、`Message` 均为全局记录、无 owner 概念；所有 router（`configs.py`、`sessions.py`）均为匿名可访问，无任何鉴权依赖。`SkillMeta` 为对 workspace 的全局文件扫描。前端有对话/技能/模型配置三页，无登录页、无路由守卫。

依赖现状：`requirements.txt` 无任何认证库。安全约定：api_key 仅以 `key_env`（环境变量名）存储、全程掩码；workspace 上传沙箱化防路径穿越；无 exec/shell；不支持的读取格式返回友好错误。

本 change 是 `project-management`（资源迁到 project 下）与 `workflow-orchestration`（可视化编排画布）的前置地基——必须先有「用户」这个归属主体。

## Goals / Non-Goals

**Goals:**
- 引入用户身份：注册（开放注册）、登录签发 JWT、当前用户身份
- 把 `ModelConfig`、`Session`/`Message` 资源归属到用户（owner_id）
- 受保护 API 强制 JWT 鉴权 + owner 过滤，实现用户间数据隔离
- 前端补登录态：登录/注册页、token 存储与请求拦截、路由守卫、登出
- 保持既有安全约定不变（key_env + 掩码、沙箱、无 exec、友好错误）

**Non-Goals:**
- OAuth/SSO、第三方登录
- 角色权限、管理员、授权矩阵
- 项目管理、流程编排（→ 后续两个 change）
- 密码找回 / 邮箱验证 / 找回邮箱
- Refresh Token 体系（本期仅 access token，过期重登）
- `SkillMeta` / `Skill` 的归属迁移（本期 skill 仍全局；多用户 skill 归属属 project-management change）
- `key_env` 的多用户语义（多用户共享同一进程环境变量读 key，本期不改；design 标注为后续问题）
- 现有数据迁移（open 决策：清空重来）

## Decisions

### D1：认证技术栈 = passlib[bcrypt] + python-jose + FastAPI 依赖注入
- 密码哈希用 `passlib` 的 bcrypt（加盐、抗彩虹表）；JWT 签发与校验用 `python-jose`；登录态校验通过 FastAPI 的 `OAuth2PasswordBearer` + `Depends`。
- 备选：`bcrypt` 原生库 + `PyJWT`。选 passlib+jose 因其贴合 FastAPI 官方安全教程范式，依赖注入天然契合现有 router 的 `Depends` 用法，迁移成本最低。
- `bcrypt` 哈希不可逆，满足「密码不存明文」；登录时用 `passlib` 校验。

### D2：JWT 存储与传输 = 前端 localStorage + Authorization: Bearer
- 登录成功后前端把 JWT 存 localStorage，由 `api.js` 请求拦截器统一注入 `Authorization: Bearer <token>`。
- 备选：httpOnly Cookie（更抗 XSS 窃取 token，但需处理 CSRF、跨域前后端 cookie 配置）。
- 权衡：本期为前后端分离 SPA 原型，localStorage 方案实现简单、与现有 fetch 封装契合、无需 CSRF 中间件。代价是 token 对页面 JS 可见（XSS 可窃取）——通过保持现有无 eval/无 exec 的工具沙箱、对用户内容做净化来缓解。该取舍在 design 阶段 brainstorming 复核。
- token 签发时校验失败 / 过期 → 后端 401 → 前端拦截器清 token 并重定向登录页。

### D3：数据模型变更 = 新增 User 表 + owner_id 外键 + 清空重来
- 新增 `User`（id, username UNIQUE, password_hash, created_at）。
- `ModelConfig`、`Session` 新增 `owner_id` FK → `users.id`；`Message` 经 `Session` 间接归属（无需单独加 owner_id）。
- open 决策为「清空重来」：上线时 DROP 现有数据并重建表，故无需 owner_id 回填迁移脚本。`is_default` 从全局单值变为「用户内唯一」——通过应用层「设默认时先把同 owner 的其他记录置 false」或用户级唯一索引约束（具体在 brainstorming 定）。
- 关系级联：删除用户暂不在本期（无删用户功能）；Session 删除已有 CASCADE 清 Message（保持现状）。

### D4：鉴权与隔离实现 = 依赖项 `get_current_user` + router 内 owner 过滤
- 新增 `get_current_user(token=Depends(oauth2_scheme))` 依赖：解析校验 JWT，返回 `User`；失败抛 401。
- 受保护 router 依赖 `get_current_user`：创建时写入 `owner_id=current_user.id`；列表查询 `where(owner_id == current_user.id)`；单资源访问先按 id+owner 查，查不到或归属他人 → 403。
- `skills.py`（只读全局 skill 列表）暂不加鉴权——skill 本期是全局只读资源，不影响隔离目标；是否需登录访问在 brainstorming 复核（倾向保持现状，降低与 SkillMeta 全局扫描的耦合）。

### D5：错误响应语义 = 401 / 403 / 422 区分
- 无 token / token 无效或过期 → 401。
- 已认证但访问/修改他人资源 → 403（不泄露资源是否存在与否）。
- 注册/登录字段不合法 → 422（Pydantic 校验）。
- 登录凭证错误（密码错或用户名不存在）→ 401 且文案统一「用户名或密码错误」，杜绝用户名枚举。

### D6：前端登录态 = ProtectedRoute 守卫 + api 拦截器 + 导航栏登出
- 新增 `ProtectedRoute`：未登录访问受保护路由 → 重定向 `/login`。
- `api.js` 拦截器：每次请求注入 Bearer；响应 401 → 清 localStorage token + 跳 `/login`。
- 导航栏：登录后显示用户名 + 登出按钮（登出 = 前端清 token 并跳登录页；JWT 无状态，登出靠前端丢弃）。

## Risks / Trade-offs

- [localStorage 存储 JWT 对 XSS 敏感] → 维持现有工具沙箱（无 exec/shell/eval）、对会话内容净化；design 阶段评估是否上 CSP。接受此原型取舍。
- [清空重来导致现有数据丢失] → open 已确认接受（原型阶段，无生产数据）。不可逆，上线前在 build 阶段以 drop_all/create_all 一次性执行。
- [is_default 多用户语义] → 必须保证「每个用户最多一条 default」，否则 skill 调用取默认模型会歧义。缓解：用户级唯一约束或在「设默认」时同 owner 先清零。需测试覆盖。
- [JWT 无状态登出无法服务端失效] → 本期接受（登出=前端丢 token）；token 过期前无法强制踢出。记为已知限制。
- [key_env 多用户语义未解决] → 多用户共享同一进程环境变量，无法做到「每用户独立 key」。本期保留现状，design 文档标注，留 project-management change 处理（按项目隔离 key）。

## Migration Plan

- 后端：requirements.txt 增 `passlib[bcrypt]`、`python-jose[cryptography]`；`models.py` 加 `User` + `owner_id`；新增 auth router 与 `get_current_user`；configs/sessions router 加依赖与 owner 过滤；`main.py` 挂载 auth router。
- 数据库：上线首次启动 `drop_all` + `create_all`（清空重来），无需 Alembic 迁移。
- 前端：新增 login/register 页与 `ProtectedRoute`；`api.js` 加 token 注入与 401 拦截；导航栏加用户名/登出；App 路由调整。
- 回滚：因清空重来已破坏旧数据，回滚即恢复到无鉴权的旧代码 + 旧库（数据已丢，无渐进回滚）。原型阶段可接受。

## Open Questions

- Access token 的精确 TTL（倾向 7 天原型可用，design brainstorming 定稿）。
```

Full source: openspec/changes/user-authentication/design.md

## openspec/changes/user-authentication/tasks.md

- Source: openspec/changes/user-authentication/tasks.md
- Lines: 1-43
- SHA256: 20f8e12dae5a7177fd1a2b1dce395b992b5fec4e3c99592bffb40b9980b7760d

```md
# Tasks — user-authentication

> 任务边界清单。实施细节由 build 阶段的 plan 展开。每个任务可独立验收。

## 1. 依赖与数据模型基础

- [ ] 1.1 `requirements.txt` 增加认证依赖：`passlib[bcrypt]`、`python-jose[cryptography]`
- [ ] 1.2 `app/db/models.py` 新增 `User` 模型（id, username UNIQUE, password_hash, created_at）
- [ ] 1.3 `ModelConfig`、`Session` 新增 `owner_id` 外键（→ users.id）
- [ ] 1.4 启动初始化改为 drop_all + create_all（清空重来），确认旧表被重建、`User`/`owner_id` 就位

## 2. 后端认证核心

- [ ] 2.1 新增密码哈希工具（passlib bcrypt）：注册时哈希、登录时校验，封装到独立模块
- [ ] 2.2 新增 JWT 签发与校验工具（python-jose）：签发 access token、解析校验（过期/签名失败抛异常）
- [ ] 2.3 新增 `get_current_user` 依赖（OAuth2PasswordBearer + 解析 token 返回 User），无/无效 token 返回 401
- [ ] 2.4 新增 auth router：`POST /api/auth/register`（开放注册、用户名唯一、422 校验）、`POST /api/auth/login`（凭证正确签发 JWT，错误返回统一「用户名或密码错误」）、`GET /api/auth/me`（返回当前用户，不含敏感字段）
- [ ] 2.5 `main.py` 挂载 auth router

## 3. 资源鉴权与数据隔离

- [ ] 3.1 `configs.py` router 全部端点加 `Depends(get_current_user)`：创建写入 owner_id、列表按 owner 过滤、单资源按 id+owner 查
- [ ] 3.2 `sessions.py` router 全部端点加 `Depends(get_current_user)`：同上 owner 过滤；上传/聊天等子操作同样校验会话归属
- [ ] 3.3 已认证但访问/修改他人资源 → 403（不泄露资源存在与否）
- [ ] 3.4 `is_default` 改为用户内唯一：设默认时先把同 owner 其他记录置 false（或用户级唯一约束），加测试覆盖歧义场景
- [ ] 3.5 确认 `/api/skills` 保持匿名只读（design 决策，本期不加鉴权）或按 brainstorming 结论调整

## 4. 前端登录态

- [ ] 4.1 `api.js` 新增 token 注入拦截器（Authorization: Bearer）+ 401 响应拦截（清 token、跳 /login）
- [ ] 4.2 新增登录页（用户名+密码，调 /api/auth/login 存 token）
- [ ] 4.3 新增注册页（用户名+密码，调 /api/auth/register，成功后引导登录）
- [ ] 4.4 新增 `ProtectedRoute` 守卫：未登录访问受保护路由重定向 /login
- [ ] 4.5 导航栏：登录后显示用户名（调 /api/auth/me）+ 登出按钮（清 token 跳登录页）
- [ ] 4.6 调整 `App.jsx` 路由：/login、/register 公开，其余受 ProtectedRoute 包裹

## 5. 测试与验收

- [ ] 5.1 后端测试：注册成功 / 用户名重复 / 非法输入 / 密码 bcrypt 哈希无明文 / 登录成功签发 token / 密码错统一提示 / 用户名不存在统一提示
- [ ] 5.2 后端测试：无 token 401 / token 无效或过期 401 / me 返回当前用户 / 列表只返回自己资源 / 跨用户访问 403 / 创建资源 owner 绑定
- [ ] 5.3 后端测试：model-configuration delta 场景（创建归属当前用户、默认配置用户内独立、未登录 401、跨用户隔离）
- [ ] 5.4 前端 `npm run build` 通过（逻辑靠现有 e2e + 手动验收覆盖登录态/路由守卫/登出）
- [ ] 5.5 全量门禁 `bash scripts/build.sh`（pytest + 前端构建）全绿；安全复核（无明文密钥、api_key 仍 key_env+掩码、无 exec/shell、上传沙箱不变）
```

## openspec/changes/user-authentication/specs/model-configuration/spec.md

- Source: openspec/changes/user-authentication/specs/model-configuration/spec.md
- Lines: 1-20
- SHA256: 782a0c73ddbf2c8d7e97241e9b3f9e4030f4b61f6f7424704d684b811b3310e1

```md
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
```

## openspec/changes/user-authentication/specs/user-authentication/spec.md

- Source: openspec/changes/user-authentication/specs/user-authentication/spec.md
- Lines: 1-76
- SHA256: 3178a42646968f681fe59521dec39438f4fe9f87e7b8eb01e64ef8effc220496

```md
## ADDED Requirements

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
系统 SHALL 将模型配置、会话、消息等资源归属到某个用户（owner_id），并保证已认证用户只能访问和操作归属自己的资源；一个用户的资源 SHALL NOT 对其他用户可见或可操作。

#### Scenario: 列表只返回自己的资源
- **WHEN** 已登录用户请求列表类资源（如 GET /api/sessions、GET /api/configs）
- **THEN** 系统只返回该用户拥有的资源，不包含其他用户的资源

#### Scenario: 跨用户直接访问被拒
- **WHEN** 已认证用户请求访问或修改一个不属于自己的资源（如另一个用户某会话的 id）
- **THEN** 系统拒绝访问（返回 403），不返回他人资源数据

#### Scenario: 创建资源归属当前用户
- **WHEN** 已登录用户创建会话或模型配置
- **THEN** 新资源的 owner_id 自动绑定为当前用户
```

