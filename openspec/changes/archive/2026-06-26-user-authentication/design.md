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
- `is_default` 用 DB 用户级唯一索引还是应用层「设默认时先清零」（brainstorming 定）。
- `/api/skills` 是否需要登录才能访问（倾向保持匿名只读，brainstorming 复核）。
- JWT secret 的管理方式（倾向复用 `.env` 环境变量模式，同 `DEEPSEEK_API_KEY`，brainstorming 定）。
