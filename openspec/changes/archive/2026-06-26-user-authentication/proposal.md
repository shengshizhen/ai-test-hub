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
