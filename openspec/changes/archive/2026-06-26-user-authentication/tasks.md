# Tasks — user-authentication

> 任务边界清单。实施细节由 build 阶段的 plan 展开。每个任务可独立验收。

## 1. 依赖与数据模型基础

- [x] 1.1 `requirements.txt` 增加认证依赖：`passlib[bcrypt]`、`python-jose[cryptography]`
- [x] 1.2 `app/db/models.py` 新增 `User` 模型（id, username UNIQUE, password_hash, created_at）
- [x] 1.3 `ModelConfig`、`Session` 新增 `owner_id` 外键（→ users.id）
- [x] 1.4 启动初始化改为 drop_all + create_all（清空重来），确认旧表被重建、`User`/`owner_id` 就位

## 2. 后端认证核心

- [x] 2.1 新增密码哈希工具（passlib bcrypt）：注册时哈希、登录时校验，封装到独立模块
- [x] 2.2 新增 JWT 签发与校验工具（python-jose）：签发 access token、解析校验（过期/签名失败抛异常）
- [x] 2.3 新增 `get_current_user` 依赖（OAuth2PasswordBearer + 解析 token 返回 User），无/无效 token 返回 401
- [x] 2.4 新增 auth router：`POST /api/auth/register`（开放注册、用户名唯一、422 校验）、`POST /api/auth/login`（凭证正确签发 JWT，错误返回统一「用户名或密码错误」）、`GET /api/auth/me`（返回当前用户，不含敏感字段）
- [x] 2.5 `main.py` 挂载 auth router

## 3. 资源鉴权与数据隔离

- [x] 3.1 `configs.py` router 全部端点加 `Depends(get_current_user)`：创建写入 owner_id、列表按 owner 过滤、单资源按 id+owner 查
- [x] 3.2 `sessions.py` router 全部端点加 `Depends(get_current_user)`：同上 owner 过滤；上传/聊天等子操作同样校验会话归属
- [x] 3.3 已认证但访问/修改他人资源 → 403（不泄露资源存在与否）
- [x] 3.4 `is_default` 改为用户内唯一：设默认时先把同 owner 其他记录置 false（或用户级唯一约束），加测试覆盖歧义场景
- [x] 3.5 确认 `/api/skills` 保持匿名只读（design 决策，本期不加鉴权）或按 brainstorming 结论调整

## 4. 前端登录态

- [x] 4.1 `api.js` 新增 token 注入拦截器（Authorization: Bearer）+ 401 响应拦截（清 token、跳 /login）
- [x] 4.2 新增登录页（用户名+密码，调 /api/auth/login 存 token）
- [x] 4.3 新增注册页（用户名+密码，调 /api/auth/register，成功后引导登录）
- [x] 4.4 新增 `ProtectedRoute` 守卫：未登录访问受保护路由重定向 /login
- [x] 4.5 导航栏：登录后显示用户名（调 /api/auth/me）+ 登出按钮（清 token 跳登录页）
- [x] 4.6 调整 `App.jsx` 路由：/login、/register 公开，其余受 ProtectedRoute 包裹

## 5. 测试与验收

- [x] 5.1 后端测试：注册成功 / 用户名重复 / 非法输入 / 密码 bcrypt 哈希无明文 / 登录成功签发 token / 密码错统一提示 / 用户名不存在统一提示
- [x] 5.2 后端测试：无 token 401 / token 无效或过期 401 / me 返回当前用户 / 列表只返回自己资源 / 跨用户访问 403 / 创建资源 owner 绑定
- [x] 5.3 后端测试：model-configuration delta 场景（创建归属当前用户、默认配置用户内独立、未登录 401、跨用户隔离）
- [x] 5.4 前端 `npm run build` 通过（逻辑靠现有 e2e + 手动验收覆盖登录态/路由守卫/登出）
- [x] 5.5 全量门禁 `bash scripts/build.sh`（pytest + 前端构建）全绿；安全复核（无明文密钥、api_key 仍 key_env+掩码、无 exec/shell、上传沙箱不变）
