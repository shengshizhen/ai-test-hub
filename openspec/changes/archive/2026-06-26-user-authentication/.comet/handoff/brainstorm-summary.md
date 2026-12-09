# Brainstorm Summary

- Change: user-authentication
- Date: 2026-06-25

> 本文件是 brainstorming 过程的恢复检查点（增量更新）。未确认内容标注为「待确认/候选」。
> 已确认的事实经用户逐题澄清（澄清问题 1–5）。设计方案分段呈现尚在进行（见末尾「待确认」）。

## 已确认事实（来自澄清问题 1–5）

### 澄清 1 — JWT 存储与传输
- **决策：httpOnly + SameSite=Lax + Path=/ 的 cookie**（翻转原 design.md D2 的 localStorage）。
- 依据（探查）：前端 dev（vite proxy）/ prod（nginx）均同源；后端 `allow_credentials=True` 已开；XSS 面当前低（react-markdown 转义 HTML、无 dangerouslySetInnerHTML/eval）。httpOnly cookie 的「跨域 cookie 配置/CSRF」成本在此架构下基本不成立。
- 下游影响：
  - 后端 login/register 成功用 `Response.set_cookie` 写 cookie；新增 `POST /api/auth/logout` 清 cookie（服务端）。
  - `get_current_user` 读 cookie（可兼容 Authorization header 供测试/编程客户端，作为可选项）。
  - 前端 `request()` / `streamChat()` 的 fetch 统一加 `credentials: 'include'`。
  - `ProtectedRoute` 靠 `GET /api/auth/me`（cookie 自动带）判定登录态；无 localStorage token，401 直接跳 `/login`。

### 澄清 2 — is_default 多用户唯一性
- **决策：DB 部分唯一索引 + 应用层事务内清零**。
- `__table_args__` 增加 `UNIQUE INDEX ON model_configs(owner_id) WHERE is_default = 1`。
- `set_default(config_id, owner_id)` 在事务内先 `UPDATE WHERE owner_id=current AND is_default=1 SET False` 再设目标。
- `get_default(owner_id)`（chat 端点取默认模型）同步改为按 owner 取。
- 依据：「每用户最多一条 default」是正确性硬约束（skill 调用依赖默认模型）；DB 兜底防应用层 bug。清空重来下索引随 create_all 一起建。

### 澦清 3 — /api/skills 与 /skills 页鉴权
- **决策：/api/skills 改为需登录（Depends(get_current_user)）；前端 /skills 被 ProtectedRoute 包裹**（偏离原 D4「保留匿名只读」）。
- 依据：多用户场景下鉴权边界干净一致，公开面收窄。
- 公开面仅：`/login`、`/register`、`/api/auth/*`、`/api/health`。
- **Spec Patch 候选**：原 design.md D4 标注 skills 匿名只读，需在 Design Doc 标注变更；delta spec 中 user-authentication 的「受保护资源鉴权」requirement 已覆盖 configs/sessions，skills 鉴权可在该 requirement 补一条 scenario 或在 design doc 标注（分段呈现阶段确定）。

### 澄清 4 — token TTL + JWT secret
- **决策：access token TTL = 7 天**（无 refresh token，过期重登）。
- **决策：JWT secret = 环境变量 `JWT_SECRET`**（复用 .env 模式，同 DEEPSEEK_API_KEY）；缺失则启动报错。

### 澄清 5 — 用户名规则 + key_env 多用户语义
- **决策：用户名 `^[A-Za-z0-9_]{3,32}$`、密码 ≥8 字符**（决定注册 422 校验场景判定）。
- **决策：key_env 多用户共享语义本期不改（Non-Goals），仅文档记录为已知限制，不加 UI 提示**（留给 project-management change 按项目隔离 key 时统一处理）。

## 探查事实（来自 Step 1b-1，为方案提供依据）

### 后端
- `backend/app/db/models.py`：4 模型（ModelConfig/Session/Message/SkillMeta）均无 owner 字段；业务主键 int 自增（SkillMeta 用 name 主键）。`ModelConfig.key_env` 只存环境变量名、`masked_key()` 从 env 取再掩码。
- `backend/app/db/session.py`：`async def get_session() -> AsyncSession`（:36）是路由依赖工厂，`yield session`；`init_db()` 幂等 create_all；测试用 `app.dependency_overrides[get_session]` 覆盖。
- `backend/app/routers/configs.py`（prefix `/api/configs`）：POST""/GET""/GET"/{id}"/POST"/{id}/default"/DELETE"/{id}"/POST"/{id}/test"，全部仅 `Depends(get_session)` 无鉴权。
- `backend/app/services/model_repository.py:31` `set_default()`：全局清零再设（`UPDATE model_configs SET is_default=False` 全表）→ 必须改 per-user。
- `backend/app/routers/sessions.py`（prefix `/api/sessions`）：POST""/GET""/GET"/{id}/messages"/POST"/{id}/chat"(SSE)/POST"/{id}/upload"，全部仅 get_session 无鉴权；chat 用 `get_default(db)` 取全局默认模型。
- `backend/app/main.py`：`app=FastAPI(...lifespan=lifespan)`，lifespan 内 `init_db()`；CORS `allow_origins=settings.cors_origins`（默认 5173）、**`allow_credentials=True`**、methods/headers `["*"]`；mount configs/skills/sessions router；`GET /api/health`。
- `backend/requirements.txt`：无 passlib/bcrypt/python-jose/PyJWT；**有 python-multipart**（可用 OAuth2PasswordForm）；有 pytest/pytest-asyncio。
- `backend/app/routers/skills.py`（prefix `/api/skills`）：只读、无 DB、无鉴权，从 `settings.skills_dir` 文件系统读；`NAME_RE` 防 `../`。

### 前端
- `frontend/src/`，react-router-dom `^6.23.0`，react 18.3。
- `App.jsx`：路由 `/`(ChatPage)、`/skills`(SkillsPage)、`/config`(ConfigPage)；无 /login、无守卫。
- `frontend/src/api.js`：原生 fetch，`const BASE="/api"`，`request(method,path,{body,signal})`(:21) 统一封装、`!resp.ok` 抛 `ApiError(detail,status)`；`streamChat()`(:73) 手解 SSE；`uploadFile`(:56) FormData。**无任何 token 逻辑**。注入点：request()+streamChat() 的 fetch opts。
- XSS 面：grep `dangerouslySetInnerHTML`/`eval(`/`new Function` 0 命中；模型输出经 `react-markdown@^9.0.1`（Markdown.jsx）渲染，默认转义 HTML；**无 rehype-sanitize/DOMPurify**（未来若渲染 HTML 需补）。
- 同源：dev vite(5173) proxy `/api`→127.0.0.1:8000；prod nginx :80→对外 8080，`location /api/` proxy_pass backend:8000（SSE 关 buffering）。浏览器侧同源。

## 设计方案（已分段呈现并获用户确认 ✅）

### 代码结构（选择 A + A）
- `app/auth.py`（pwd 哈希 + JWT + `get_current_user` 三合一）+ `app/routers/auth.py`（register/login/logout/me）。
- 扩展 `services/model_repository.py` 与 sessions 数据访问层成 owner 感知（方法加 `owner_id` 参数）；router 双依赖 `db=Depends(get_session), current_user=Depends(get_current_user)`。

### 第 1 段：架构与数据模型（已认可）
- 模块地图：新增 `auth.py`/`routers/auth.py`/`components/ProtectedRoute.jsx`/`pages/{Login,Register}.jsx`；改 `models.py`/`config.py`/`configs.py`/`sessions.py`/`skills.py`/`model_repository.py`/`main.py`/`api.js`/`App.jsx`。
- 数据模型：新增 `User(id, username UNIQUE, password_hash, created_at)`；`ModelConfig`/`Session` 加 `owner_id FK→users.id NOT NULL`；`Message` 经 Session 间接归属（不加 owner_id）；`SkillMeta` 全局共享（不加 owner_id）。
- `ModelConfig.__table_args__` 加 SQLite partial unique index `WHERE is_default=1`。
- 清空重来：lifespan `init_db()` 改 `drop_all`+`create_all`（不用 Alembic）。

### 第 2 段：数据流（已认可）
- 注册：校验→查重 409→bcrypt hash→INSERT→201（不自动登录、不 set cookie）→引导跳 /login。
- 登录：username 查 User；**用户不存在也走 dummy-hash verify** 对齐耗时；成功签 JWT(sub,exp=7d) → `set_cookie(httponly,samesite=lax,path=/)`；失败 401 统一「用户名或密码错误」。
- 已认证请求：fetch `credentials:'include'` 自动带 cookie；`get_current_user` 读 cookie→decode→注入；无/无效/过期 401→前端跳 /login。
- 跨用户隔离：repo 按 `id+owner` 联合查，他人资源查不到→**403**（非 404）；列表按 owner 天然隔离。
- 登出：`POST /api/auth/logout` → `delete_cookie` → 跳 /login（JWT 无状态，已知限制）。
- ProtectedRoute：`GET /api/auth/me` 判定，200 渲染 / 401 重定向 /login，首次 loading 占位。

### 第 3 段：错误处理 + 测试 + Spec Patch（已认可）
- 错误码：401(无/无效/过期 token、登录凭证错统一文案) / 403(已认证访问他人资源) / 409(注册用户名占用) / 422(字段不合法) / 400(chat 无默认模型)。
- 安全复核：bcrypt 无明文 / api_key 仍 key_env+掩码 / 无 exec/shell / JWT_SECRET 环境变量缺失报错 / cookie HttpOnly+SameSite=Lax。已知限制：JWT 无状态登出、key_env 多用户共享。
- 测试：后端 pytest 覆盖 register/login（含抗枚举断言）/me/protected/owner_isolation/is_default_per_user/logout；前端 `npm run build`；门禁 `scripts/build.sh`。

## Spec Patch（已确认，创建 Design Doc 时回写 delta spec）

- `specs/user-authentication/spec.md`：
  - 「受保护资源鉴权」requirement：补充 /api/skills 也需登录的 scenario（澄清 3 偏离 D4）。
  - 「开放注册」requirement：在 scenario「非法输入」明确用户名 `^[A-Za-z0-_]{3,32}$`、密码 ≥8 的判定（澄清 5）。
- `specs/model-configuration/spec.md`：现有已覆盖 owner 绑定/默认用户内独立/未登录 401/跨用户隔离，**无需再改**（澄清 2 的 DB 索引是实现细节，design doc 记录即可，不进 spec）。

## 用户确认状态

- **Step 1c 已通过**：用户明确确认完整设计方案（架构/数据模型/数据流/错误处理/测试/Spec Patch），三段逐段认可。
- **用户选择「认可但暂不推进」**：设计方案已定稿，但**暂不创建 Design Doc**。
- 当前 phase 仍为 `design`，未运行 design guard，未写 `design_doc`，未回写 delta spec。
- **恢复方式**：从本文件 + `design-context.md` 恢复，直接进入 comet-design Step 2（创建 Design Doc + 回写 delta spec），无需重新 brainstorming。
- 落地时 Design Doc 路径：`docs/superpowers/specs/2026-06-25-user-authentication-design.md`（frontmatter 最小化 `comet_change`/`role: technical-design`/`canonical_spec: openspec`）。
