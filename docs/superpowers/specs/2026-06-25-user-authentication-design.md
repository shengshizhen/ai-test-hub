---
comet_change: user-authentication
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-26-user-authentication
status: final
---

# 技术设计 — user-authentication

> 本文档是 HOW（实现方案）。WHAT（能力需求与验收场景）的权威源是 OpenSpec delta spec：
> - `openspec/changes/user-authentication/specs/user-authentication/spec.md`
> - `openspec/changes/user-authentication/specs/model-configuration/spec.md`
>
> 本文不重复需求，仅描述实现方案、数据流、错误处理、测试策略与对 delta spec 的补充（Spec Patch）。

## 1. 设计结论总览

为 AItesthub 引入账号体系与资源归属：开放注册、登录签发 JWT、JWT 鉴权保护受保护 API、资源按 owner 隔离、前端补登录态与路由守卫。所有实现建立在当前 FastAPI + SQLAlchemy 2.0（async，aiosqlite）后端与 React（react-router-dom）前端之上。

brainstorming 阶段对原 `design.md` 的四个 Open Questions 逐一澄清，并对两处高层决策做了**修订**（已回写 delta spec，见 §7）：

| 原决策 | 修订 | 原因 |
|--------|------|------|
| D2：JWT 存 localStorage + Authorization Bearer | **改为 httpOnly + SameSite=Lax cookie** | 探查确认前后端同源（dev vite proxy / prod nginx 均同源），后端 `allow_credentials=True` 已开，XSS 面低（react-markdown 转义、无 `dangerouslySetInnerHTML`/`eval`）。同源架构下 httpOnly cookie 的「跨域 cookie 配置 / CSRF」成本基本不成立，抗 XSS 窃取更强。 |
| D4：`/api/skills` 保持匿名只读 | **改为需登录** | 多用户场景下鉴权边界干净一致，公开面收窄。 |

其余决策（D1 技术栈、D3 数据模型、D5 错误语义、D6 前端守卫）与 `design.md` 一致，细节在下方展开。

## 2. 模块地图

```
backend/app/
├── auth.py                     [新增] 密码哈希(passlib bcrypt) + JWT(python-jose) + get_current_user 依赖
├── config.py                   [改]   增加 jwt_secret / jwt_ttl_seconds 配置项（读环境变量）
├── main.py                     [改]   挂载 auth router
├── db/
│   ├── models.py               [改]   新增 User；ModelConfig/Session 加 owner_id；partial unique index
│   └── session.py              [改]   init_db 改 drop_all + create_all（清空重来）
├── routers/
│   ├── auth.py                 [新增] register / login / logout / me
│   ├── configs.py              [改]   全端点加 Depends(get_current_user) + owner 过滤
│   ├── sessions.py             [改]   全端点加 Depends(get_current_user) + owner 过滤
│   └── skills.py               [改]   加 Depends(get_current_user)
└── services/
    └── model_repository.py     [改]   set_default/get_default 加 owner_id 参数，改 per-user

frontend/src/
├── App.jsx                     [改]   /login /register 公开；其余受 ProtectedRoute 包裹
├── api.js                      [改]   fetch 统一 credentials:'include'；401 跳 /login
├── components/ProtectedRoute.jsx [新增] 靠 GET /api/auth/me 判定登录态
├── pages/Login.jsx             [新增]
└── pages/Register.jsx          [新增]

backend/requirements.txt        [改]   + passlib[bcrypt] + python-jose[cryptography]
```

代码结构选择（确认）：auth 能力集中在 `app/auth.py`（pwd 哈希 + JWT + `get_current_user` 三合一）与 `app/routers/auth.py`（四个端点）；资源数据访问层通过给现有 `services/model_repository.py` 及 sessions 数据访问方法加 `owner_id` 参数实现 owner 感知，router 双依赖 `db=Depends(get_session), current_user=Depends(get_current_user)`。

## 3. 架构与数据模型

### 3.1 认证技术栈（沿用 D1）
- 密码哈希：`passlib[bcrypt]`（`CryptContext(schemes=["bcrypt"])`）。注册时 `hash(password)`，登录时 `verify(password, hash)`。bcrypt 自带盐、抗彩虹表、不可逆。
- JWT：`python-jose[cryptography]`。签发 `HS256`，payload `{sub: user_id, exp}`；校验过期 / 签名失败抛异常。
- 鉴权入口：FastAPI 依赖注入。`get_current_user` 优先读 cookie，兼容 `Authorization: Bearer` 供测试 / 编程客户端（可选项）。

### 3.2 配置项
- `jwt_secret`：读环境变量 `JWT_SECRET`（复用 `.env` 模式，同 `DEEPSEEK_API_KEY`）。**缺失则启动报错**（settings 校验期 fail-fast），杜绝使用弱默认值。
- `jwt_ttl_seconds`：7 天（`7*24*3600`）。

### 3.3 数据模型（沿用 D3 + 清空重来）
```
User
  id            Integer PK autoincrement
  username      String UNIQUE（应用层另以正则校验）
  password_hash String（bcrypt 哈希）
  created_at    DateTime default utcnow

ModelConfig   + owner_id  FK→users.id NOT NULL
Session       + owner_id  FK→users.id NOT NULL
Message       （不变，经 Session 间接归属，不加 owner_id）
SkillMeta     （不变，全局共享，不加 owner_id）
```

- `is_default` 从全局单值改为**用户内唯一**，采用 **DB 部分唯一索引 + 应用层事务内清零**双保险：
  - `ModelConfig.__table_args__` 增加 SQLite partial unique index：
    `CREATE UNIQUE INDEX ux_model_configs_default_per_owner ON model_configs(owner_id) WHERE is_default = 1`
  - `set_default(config_id, owner_id)` 在事务内先 `UPDATE ... WHERE owner_id=:owner AND is_default=1 SET is_default=False` 再设目标。DB 兜底防应用层并发 bug。
  - `get_default(owner_id)`（chat 端点取默认模型）同步改为按 owner 取。
- 清空重来：`init_db()` 由 `create_all` 改为 `drop_all` + `create_all`。原型阶段无生产数据，open 阶段已确认接受；partial unique index 随 `create_all` 一并建立。不引入 Alembic。
- 级联：删除用户本期不做；Session 删除 CASCADE 清 Message（保持现状）。

## 4. 数据流

### 4.1 注册 `POST /api/auth/register`
```
校验字段(username ^[A-Za-z0-9_]{3,32}$ / password >=8) ──不合法──▶ 422
        │合法
        ▼
查重 username ──已占用──▶ 409「用户名已被占用」
        │未占用
        ▼
bcrypt hash(password) → INSERT User → 201（不 set cookie、不自动登录）
        ▼
响应引导跳 /login
```

### 4.2 登录 `POST /api/auth/login`
```
username 查 User
        │存在                  │不存在
        ▼                      ▼
verify(password, hash)   dummy-hash verify（对齐耗时，抗时间枚举）
        │一致                   │（不一致）
        ▼                      ▼
签 JWT(sub=uid, exp=7d)         ┐
set_cookie(httponly,            ├──▶ 401「用户名或密码错误」（统一文案）
  samesite=lax, path=/)         │
        │成功                   │
        ▼ ◀────────────────────┘
200（返回 me 信息，不返回 token 串——token 只在 cookie）
```
关键：**用户不存在也走 dummy-hash verify**，使「用户名不存在」与「密码错误」两条路径耗时一致、文案一致，杜绝用户名枚举。

### 4.3 已认证请求
```
fetch(..., {credentials:'include'})  ──浏览器自动带 cookie──▶
        ▼
get_current_user: 读 cookie → decode JWT → 注入 current_user
        │无 cookie / 签名无效 / 过期
        ▼
401 ──▶ 前端 request() 捕获 401 → 跳 /login
```

### 4.4 跨用户隔离
- 列表：`SELECT ... WHERE owner_id = current_user.id`（天然隔离）。
- 单资源：`SELECT ... WHERE id = :id AND owner_id = current_user.id`；查不到（不存在或属他人）→ **403**（非 404，不泄露资源存在与否）。
- 创建：`owner_id = current_user.id` 强制写入。

### 4.5 登出 `POST /api/auth/logout`
- 服务端 `delete_cookie`（清同 path/域 cookie）→ 跳 /login。
- 已知限制：JWT 无状态，登出仅丢弃客户端 cookie，token 在过期前服务端无法强制失效。

### 4.6 前端登录态判定 `ProtectedRoute`
```
挂载 → GET /api/auth/me（cookie 自动带）
        ├─ 200 → 渲染受保护页（渲染期间持 loading 占位）
        └─ 401 → 重定向 /login
```

## 5. 错误处理

| 场景 | 状态码 | 说明 |
|------|--------|------|
| 无 / 无效 / 过期 token | 401 | 受保护资源统一拒绝 |
| 登录凭证错误（密码错或用户名不存在） | 401 | 统一「用户名或密码错误」，抗枚举 |
| 已认证但访问/修改他人资源 | 403 | 不泄露资源存在与否 |
| 注册用户名占用 | 409 | 「用户名已被占用」 |
| 注册/登录字段不合法 | 422 | Pydantic 字段校验 |
| chat 无默认模型 | 400 | 沿用现有语义 |

## 6. 测试策略

后端 pytest（async，复用现有 `app.dependency_overrides[get_session]` 模式）覆盖：

1. **注册**：成功 / 用户名重复 409 / 非法输入 422（用户名正则 + 密码 ≥8）/ 密码以 bcrypt 哈希无明文。
2. **登录**：成功签发 cookie / 密码错统一提示 / 用户名不存在统一提示 + **抗枚举断言**（两条失败路径响应文案相同、耗时差异不构成枚举信号）。
3. **身份**：`/api/auth/me` 返回当前用户、不含敏感字段；无 token 401 / token 无效过期 401。
4. **隔离**：列表只返自己资源 / 创建资源 owner 绑定 / 跨用户访问 403。
5. **model-configuration delta**：创建归属当前用户、默认配置用户内独立、未登录 401、跨用户隔离。
6. **登出**：清除 cookie。

前端：`npm run build` 通过；登录态/路由守卫/登出靠现有 e2e + 手动验收覆盖。
全量门禁：`bash scripts/build.sh`（pytest + 前端构建）全绿。

## 7. Spec Patch（已回写 delta spec）

brainstorming 对 delta spec 的补充（仅补充验收场景 / 明确判定，未改变范围结构）：

- `specs/user-authentication/spec.md`「受保护资源鉴权」：补充 `/api/skills` 未登录 → 401 的 scenario（澄清 3，偏离原 D4 匿名只读）。
- `specs/user-authentication/spec.md`「开放注册」「非法输入」scenario：明确用户名 `^[A-Za-z0-9_]{3,32}$`、密码 ≥8 → 422 的判定（澄清 5）。
- `specs/user-authentication/spec.md`「登录与 JWT 签发」「用户名不存在」scenario：强化——与密码错误完全相同的统一文案，且响应时间差异不构成枚举信号（dummy-hash，澄清 1 + 抗枚举）。
- `specs/model-configuration/spec.md`：**无需改动**——owner 绑定 / 默认用户内独立 / 未登录 401 / 跨用户隔离均已覆盖；澄清 2 的 DB partial unique index 属实现细节，本设计文档记录即可，不进 spec。

> JWT 存储由原 D2 的 localStorage 修订为 httpOnly cookie，这是传输/存储层实现选择，不改变 delta spec 中「签发 JWT 供后续请求鉴权」的能力要求，故 delta spec 无需为此新增 scenario。

## 8. 安全复核与已知限制

**复核项（须贯穿实现，违反即失败）：**
- 密码：bcrypt 哈希，无明文，不入日志 / 响应。
- api_key：仍只作 `key_env`（环境变量名）、全程掩码（仅末 4 位可见）。
- 无 exec / shell；workspace 上传沙箱防路径穿越不变；读取不支持格式返回友好错误。
- `JWT_SECRET` 环境变量缺失即启动报错。
- cookie HttpOnly + SameSite=Lax + Path=/。

**已知限制（接受，记录）：**
- JWT 无状态，登出仅客户端丢弃 cookie；过期前服务端无法强制失效。
- `key_env` 多用户共享同一进程环境变量，无法做到「每用户独立 key」——本期不改，留 `project-management` change 按项目隔离 key 时统一处理。
