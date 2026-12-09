---
change: user-authentication
design-doc: docs/superpowers/specs/2026-06-25-user-authentication-design.md
base-ref: ae8bef6ff5b2dad3ff76d1968a7f96eaebcf6bd9
archived-with: 2026-06-26-user-authentication
---

# user-authentication 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: 使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 按任务逐个实现。步骤用 `- [ ]` 复选框追踪。

**目标：** 为 AItesthub 引入账号体系与资源归属——开放注册、登录签发 JWT、JWT 鉴权保护受保护 API、资源按 owner 隔离、前端补登录态与路由守卫。

**架构：** FastAPI + SQLAlchemy 2.0（async，aiosqlite）后端 + React（react-router-dom）前端。认证三件套（密码哈希/JWT/`get_current_user` 依赖）集中在 `backend/app/auth.py`；四个端点集中在 `backend/app/routers/auth.py`。资源 router 双依赖 `db=Depends(get_session)` 与 `current_user=Depends(get_current_user)`，数据访问层 `model_repository` / `session_repository` 加 `owner_id` 参数实现隔离。JWT 存 httpOnly + SameSite=Lax + Path=/ cookie，前端 fetch 统一 `credentials:'include'`。

**Tech Stack:** FastAPI, SQLAlchemy 2.0 (aiosqlite), pydantic v2, passlib[bcrypt], python-jose[cryptography], pytest, pytest-asyncio, httpx.ASGITransport；React, react-router-dom, Vite。

## 全局约束

- 密码：bcrypt 加盐哈希，无明文；不入日志、不入响应。验证用 `passlib.CryptContext(schemes=["bcrypt"])`。
- api_key：仍只作 `key_env`（环境变量名），全程经 `masked_key()` 掩码（仅末 4 位可见）；本期不改多用户语义。
- 无 exec / shell；workspace 上传沙箱化防路径穿越不变；不支持读取格式返回友好错误不变。
- `JWT_SECRET` 环境变量缺失即启动报错（settings 校验期 fail-fast），不允许弱默认。
- cookie：HttpOnly + SameSite=Lax + Path=/；登录成功 `Response.set_cookie`，登出 `Response.delete_cookie`。
- 用户名校验：`^[A-Za-z0-9_]{3,32}$`；密码 ≥8 字符；不合法 → 422（Pydantic）。
- 登录失败统一文案「用户名或密码错误」，不区分「用户名不存在」与「密码错误」；用户名不存在时执行 dummy-hash verify 对齐耗时，抗枚举。
- 鉴权失败：无 / 无效 / 过期 token → 401；已认证但访问/修改他人资源 → 403（不泄露存在与否）。
- `is_default` 改为用户内唯一：DB partial unique index + 应用层事务内先清零双保险。
- `init_db()` 改 `drop_all` + `create_all`（清空重来）。
- 全量门禁：`bash scripts/build.sh`（backend `python3 -m pytest -q` + frontend `npm run build`）须全绿。
- 测试库沿用 `conftest.py` 的 `temp_db` + `app.dependency_overrides[get_session]` 模式；JWT_SECRET 通过 monkeypatch 注入，cookie 经 httpx `client.cookies` 流转。

**测试 fixture 约定（贯穿全部后端任务）：**
- `JWT_SECRET` 必须 monkeypatch：在 `conftest.py` 的 `temp_db` 内追加 `monkeypatch.setenv("JWT_SECRET", "test-secret-xxxxxxxxxxxx")`（见 Task 1.5）。否则 settings 校验抛错。
- 登录后的客户端：写一个共享 helper `login(client, username, password)` 返回登录后的同一 client（cookie 自动保存于 `client.cookies`），见 Task 4 步骤 1。
- 受保护资源断言 401/403 时用未登录 client / 跨用户 client。

**base-ref：** 实现前 git HEAD = `ae8bef6ff5b2dad3ff76d1968a7f96eaebcf6bd9`。

archived-with: 2026-06-26-user-authentication
---

## 文件结构总览

```
backend/
├── requirements.txt                        [改] +passlib[bcrypt] +python-jose[cryptography]
├── app/
│   ├── config.py                           [改] +jwt_secret +jwt_ttl_seconds +jwt_cookie_name
│   ├── auth.py                             [新增] pwd 哈希 + JWT 签发/校验 + get_current_user
│   ├── main.py                             [改] 挂载 auth router
│   ├── db/
│   │   ├── models.py                       [改] +User；ModelConfig/Session +owner_id；partial unique index
│   │   └── session.py                      [改] init_db 改 drop_all + create_all
│   ├── routers/
│   │   ├── auth.py                         [新增] register / login / logout / me
│   │   ├── configs.py                      [改] +get_current_user +owner 过滤/绑定/403
│   │   ├── sessions.py                     [改] +get_current_user +owner 过滤/绑定/403
│   │   └── skills.py                       [改] +get_current_user（需登录）
│   └── services/
│       ├── model_repository.py             [改] 所有 fn +owner_id；set_default/get_default per-user
│       └── session_repository.py           [改] 所有 fn +owner_id；create 写 owner
└── tests/
    ├── conftest.py                         [改] +JWT_SECRET env；+login helper
    ├── test_auth_core.py                   [新增] 哈希/JWT 单元
    ├── test_auth_api.py                    [新增] register/login/logout/me
    └── test_isolation.py                   [新增] 跨用户隔离 + per-user is_default + skills 鉴权

frontend/src/
├── api.js                                  [改] request/streamChat/uploadFile/testConfig +credentials:'include' + 401 跳 /login
├── App.jsx                                 [改] /login /register 公开；其余 ProtectedRoute 包裹；导航栏用户名+登出
├── components/ProtectedRoute.jsx           [新增] GET /api/auth/me 判定
├── pages/Login.jsx                         [新增]
└── pages/Register.jsx                      [新增]
```

archived-with: 2026-06-26-user-authentication
---

## Task 1：依赖、数据模型与配置基础

**对应 tasks.md：** 1.1, 1.2, 1.3, 1.4 + 2.x 所需的 config 基础。

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/app/config.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/tests/conftest.py`（追加 JWT_SECRET env）

**Interfaces:**
- Produces: `User` 模型；`ModelConfig.owner_id` / `Session.owner_id`；`settings.jwt_secret` / `settings.jwt_ttl_seconds` / `settings.jwt_cookie_name`；`init_db()` 改 drop_all+create_all。

- [x] **Step 1：改 requirements.txt**

```diff
 pypdf>=4.2
 httpx>=0.27
+passlib[bcrypt]>=1.7
+bcrypt>=4.0
+python-jose[cryptography]>=3.3
 pytest>=8.0
 pytest-asyncio>=0.23
```

> 显式加 `bcrypt>=4.0` 是因为 passlib 对 bcrypt 4.x 有 deprecation 警告，但功能正常；显式版本固定行为。

- [x] **Step 2：安装新依赖**

```bash
cd backend && pip install -r requirements.txt
```

预期：passlib、bcrypt、python-jose 安装成功。

- [x] **Step 3：改 config.py 增加 jwt 配置**

在 `Settings` 类中（紧跟 `cors_origins` 之后）追加：

```python
    # JWT 配置（jwt_secret 缺失即启动报错，杜绝弱默认）
    jwt_secret: str  # 必填：未设 JWT_SECRET 环境变量时 pydantic-settings 校验抛错
    jwt_ttl_seconds: int = 7 * 24 * 3600  # 7 天
    jwt_cookie_name: str = "aitesthub_token"
```

> `jwt_secret: str`（无默认）+ `env_prefix="AITESTHUB_"`：环境变量名为 `AITESTHUB_JWT_SECRET`。但 design 文档说读 `JWT_SECRET`。为对齐 design「读环境变量 JWT_SECRET」，给该字段加 `validation_alias`：

实际写入：

```python
from pydantic import Field
from pydantic_settings import SettingsConfigDict
    # ...
    jwt_secret: str = Field(..., validation_alias="JWT_SECRET")
    jwt_ttl_seconds: int = 7 * 24 * 3600
    jwt_cookie_name: str = "aitesthub_token"
```

未设 `JWT_SECRET` → `Settings()` 实例化抛 `ValidationError`，启动即失败。

- [x] **Step 4：改 models.py 增加 User 与 owner_id**

在 `models.py` 顶部 import 处增加 `Index`，并新增 `User` 类、给 `ModelConfig` / `Session` 加 `owner_id`：

```python
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))   # bcrypt 哈希，无明文
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

`ModelConfig` 改动（增加 `owner_id` + `__table_args__`）：

```python
class ModelConfig(Base):
    __tablename__ = "model_configs"
    __table_args__ = (
        # SQLite partial unique index：每用户最多一条 is_default=1，DB 兜底防应用层并发 bug
        Index(
            "ux_model_configs_default_per_owner",
            "owner_id",
            sqlite_where=text("is_default = 1"),
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(64))
    base_url: Mapped[str | None] = mapped_column(String(256), nullable=True)
    model: Mapped[str] = mapped_column(String(128))
    key_env: Mapped[str] = mapped_column(String(128))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def masked_key(self) -> str:
        # ... 保持不变
```

> `text` 需 `from sqlalchemy import text`。`sqlite_where` 是 SQLAlchemy 2.0 表达 partial index 的方式（生成 `CREATE UNIQUE INDEX ... ON model_configs(owner_id) WHERE is_default = 1`）。`create_all` 会一并建立。

`Session` 类改动：

```python
class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(256), default="新对话")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    messages: Mapped[list["Message"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Message.id"
    )
```

`Message` / `SkillMeta` 不变。

- [x] **Step 5：改 session.py 的 init_db 为 drop_all + create_all**

```python
async def init_db() -> None:
    """清空重来：drop_all + create_all（原型阶段无生产数据，open 已确认接受）。"""
    ensure_db_parent_dir(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
```

> 注意：conftest 用同步 `Base.metadata.create_all(sync_engine)` 建表，不走 `init_db`，故测试不受 drop_all 影响。

- [x] **Step 6：改 conftest.py 注入 JWT_SECRET**

在 `temp_db` fixture 内 `monkeypatch.setattr(settings, "database_url", url)` 之后追加：

```python
    monkeypatch.setenv("JWT_SECRET", "test-secret-0123456789abcdef")
    # settings 在导入时已实例化，jwt_secret 已绑旧值；强制重载
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-0123456789abcdef")
```

> 因 `settings = Settings()` 在模块导入期执行，`monkeypatch.setenv` 不会重新触发；故同时 `setattr(settings, "jwt_secret", ...)` 保证运行期值正确。

- [x] **Step 7：跑现有测试确认未回归**

```bash
cd backend && python3 -m pytest -q
```

预期：现有测试因 `ModelConfig`/`Session` 新增 NOT NULL `owner_id`、且现存测试代码（如 `test_configs_api.py` 直接 POST `/api/configs` 不带 owner）会失败——**这是预期的，后续 Task 3/4 会修测试与新接口对齐**。本步只需确认「import 不报错、数据库表结构含 users/owner_id/索引」。

写一个最小 smoke 测试确认表结构：

```bash
cd backend && python3 -c "
import asyncio
from sqlalchemy import create_engine
from app.db.models import Base, User, ModelConfig, Session
e = create_engine('sqlite:///:memory:')
Base.metadata.create_all(e)
from sqlalchemy import inspect
ix = inspect(e).get_indexes('model_configs')
print('users table:', 'users' in inspect(e).get_table_names())
print('owner_id on model_configs:', 'owner_id' in [c['name'] for c in inspect(e).get_columns('model_configs')])
print('partial unique index:', [i for i in ix if i['name']=='ux_model_configs_default_per_owner'])
"
```

预期输出含 `users table: True`、`owner_id on model_configs: True`、partial unique index 列出该索引且 `unique=True`。

- [x] **Step 8：Commit**

```bash
git add backend/requirements.txt backend/app/config.py backend/app/db/models.py backend/app/db/session.py backend/tests/conftest.py
git commit -m "feat(db): add User model, owner_id, per-user default index, jwt config"
```

archived-with: 2026-06-26-user-authentication
---

## Task 2：后端认证核心（auth.py + auth router）

**对应 tasks.md：** 2.1, 2.2, 2.3, 2.4, 2.5。覆盖 delta spec「开放注册」「密码安全存储」「登录与 JWT 签发」「受保护资源鉴权」的 me/无 token/token 无效场景。

**Files:**
- Create: `backend/app/auth.py`
- Create: `backend/app/routers/auth.py`
- Modify: `backend/app/main.py`（挂载 auth router）
- Test: `backend/tests/test_auth_core.py`（新建）
- Test: `backend/tests/test_auth_api.py`（新建）

**Interfaces:**
- Consumes: `settings.jwt_secret` / `jwt_ttl_seconds` / `jwt_cookie_name`；`User` 模型；`get_session`。
- Produces: `auth.hash_password(pw)->str`、`auth.verify_password(pw, hash)->bool`、`auth.create_access_token(user_id)->str`、`auth.get_current_user(...)`（FastAPI 依赖，返回 `User`）、`auth.DUMMY_HASH`（用于抗枚举）；router 端点 `POST /api/auth/register|login|logout`、`GET /api/auth/me`。

- [x] **Step 1：写 auth.py 失败测试（test_auth_core.py）**

```python
"""密码哈希与 JWT 工具的单元测试。"""
import time
import pytest

pytestmark = pytest.mark.asyncio


def test_hash_and_verify_password():
    from app.auth import hash_password, verify_password
    h = hash_password("supersecret")
    assert h != "supersecret"
    assert verify_password("supersecret", h) is True
    assert verify_password("wrong", h) is False


def test_hash_is_bcrypt_format():
    from app.auth import hash_password
    h = hash_password("anotherpw12")
    assert h.startswith("$2")  # bcrypt 前缀


def test_create_and_decode_token():
    from app.auth import create_access_token, decode_access_token
    tok = create_access_token(user_id=42)
    payload = decode_access_token(tok)
    assert payload is not None
    assert payload["sub"] == "42"


def test_decode_invalid_token_returns_none():
    from app.auth import decode_access_token
    assert decode_access_token("not.a.jwt") is None
    assert decode_access_token("") is None


def test_decode_expired_token_returns_none():
    from app.auth import create_access_token, decode_access_token
    # 强制 exp 已过：直接构造过期 payload
    import jwt as _jwt  # 若用 jose 则改 from jose import jwt
```

> 若选 python-jose：用 `from jose import jwt`；下面 auth.py 实现统一用 jose。

- [x] **Step 2：跑测试确认失败**

```bash
cd backend && python3 -m pytest tests/test_auth_core.py -q
```

预期：`ModuleNotFoundError: app.auth`。

- [x] **Step 3：实现 auth.py**

```python
"""认证三件套：bcrypt 密码哈希 + JWT 签发/校验 + FastAPI get_current_user 依赖。

cookie 优先、兼容 Authorization: Bearer（供测试/编程客户端）。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import User
from app.db.session import get_session

ALGORITHM = "HS256"

# bcrypt 上下文。bcrypt 自带盐、抗彩虹表、不可逆。
_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 抗用户名枚举：用户名不存在时对此固定 hash 做 verify，对齐耗时。
# 这是一个真实随机密码的 bcrypt 哈希，verify 永远返回 False，但耗时与真用户一致。
DUMMY_HASH = _pwd.hash("aitesthub-dummy-do-not-match-9f8a7c6b")


def hash_password(password: str) -> str:
    return _pwd.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _pwd.verify(password, password_hash)


def create_access_token(*, user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=settings.jwt_ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except JWTError:
        return None


# auto_error=False：让依赖内自行统一返回 401（避免 OAuth2 默认 401 + WWW-Authenticate 噪声）
_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def get_current_user(
    request: Request,
    token: str | None = Depends(_oauth2),
    db: AsyncSession = Depends(get_session),
) -> User:
    """优先读 cookie，其次读 Authorization: Bearer。无/无效/过期 → 401。"""
    if token is None:
        token = request.cookies.get(settings.jwt_cookie_name)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未认证")
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未认证")
    try:
        uid = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未认证")
    user = await db.get(User, uid)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未认证")
    return user
```

- [x] **Step 4：跑 core 测试确认通过**

```bash
cd backend && python3 -m pytest tests/test_auth_core.py -q
```

预期：全部 PASS。（删掉 test_auth_core.py 末尾那个未完成的 `test_decode_expired_token_returns_none` 占位段，或补全为：直接调用 `jwt.encode` 用过期 exp + `decode_access_token` 断言 None。）

补全过期测试：

```python
def test_decode_expired_token_returns_none():
    from app.auth import decode_access_token
    from jose import jwt as _jwt
    from app.config import settings
    tok = _jwt.encode(
        {"sub": "1", "exp": 1},  # 1970 年即过期
        settings.jwt_secret, algorithm="HS256",
    )
    assert decode_access_token(tok) is None
```

- [x] **Step 5：写 auth router 失败测试（test_auth_api.py）**

```python
"""注册/登录/me/登出 API 测试。"""
import pytest

pytestmark = pytest.mark.asyncio


async def test_register_success(client):
    resp = await client.post("/api/auth/register", json={
        "username": "alice", "password": "secret123",
    })
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["username"] == "alice"
    assert "password" not in resp.text
    assert "password_hash" not in resp.text
    # 注册不自动登录：无 cookie
    assert resp.cookies.get("aitesthub_token") is None


async def test_register_duplicate_username(client):
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    resp = await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    assert resp.status_code == 409
    assert "占用" in resp.json()["detail"]


async def test_register_invalid_username(client):
    # 太短
    r1 = await client.post("/api/auth/register", json={"username": "ab", "password": "secret123"})
    assert r1.status_code == 422
    # 非法字符
    r2 = await client.post("/api/auth/register", json={"username": "bad name!", "password": "secret123"})
    assert r2.status_code == 422


async def test_register_short_password(client):
    r = await client.post("/api/auth/register", json={"username": "carol", "password": "1234567"})
    assert r.status_code == 422


async def test_password_hashed_no_plaintext(client):
    await client.post("/api/auth/register", json={"username": "dave", "password": "secret123"})
    # 直接查库确认 bcrypt 哈希、无明文
    from app.db.session import SessionLocal
    from app.db.models import User
    from sqlalchemy import select
    async with SessionLocal() as db:
        u = (await db.execute(select(User).where(User.username == "dave"))).scalar_one()
        assert u.password_hash.startswith("$2")
        assert "secret123" not in u.password_hash


async def test_login_success_sets_cookie(client):
    await client.post("/api/auth/register", json={"username": "eve", "password": "secret123"})
    resp = await client.post("/api/auth/login", json={"username": "eve", "password": "secret123"})
    assert resp.status_code == 200, resp.text
    assert resp.cookies.get("aitesthub_token") is not None
    body = resp.json()
    assert body["username"] == "eve"
    assert "password" not in resp.text


async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json={"username": "frank", "password": "secret123"})
    resp = await client.post("/api/auth/login", json={"username": "frank", "password": "WRONG"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"
    assert resp.cookies.get("aitesthub_token") is None


async def test_login_unknown_username_same_message(client):
    resp = await client.post("/api/auth/login", json={"username": "ghost", "password": "whatever"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"   # 与密码错完全一致


async def test_me_returns_current_user_without_sensitive(client):
    await client.post("/api/auth/register", json={"username": "grace", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "grace", "password": "secret123"})
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "grace"
    assert "password_hash" not in body
    assert "password" not in body


async def test_me_without_token_returns_401(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


async def test_me_with_invalid_token_returns_401(client):
    resp = await client.get("/api/auth/me", cookies={"aitesthub_token": "garbage"})
    assert resp.status_code == 401


async def test_logout_deletes_cookie(client):
    await client.post("/api/auth/register", json={"username": "heidi", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "heidi", "password": "secret123"})
    resp = await client.post("/api/auth/logout")
    assert resp.status_code == 200
    # cookie 被服务端删除（Set-Cookie expires=0 / Max-Age=0）
    sc = resp.headers.get("set-cookie", "")
    assert "aitesthub_token=" in sc and ("Max-Age=0" in sc or "expires=" in sc.lower())
```

- [x] **Step 6：跑测试确认失败**

```bash
cd backend && python3 -m pytest tests/test_auth_api.py -q
```

预期：404（路由不存在）。

- [x] **Step 7：实现 auth router**

`backend/app/routers/auth.py`：

```python
"""认证端点：register / login / logout / me。

注册不自动登录；登录成功 set httpOnly cookie；登出 delete_cookie。
登录失败统一「用户名或密码错误」，用户名不存在时走 dummy-hash verify 对齐耗时。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    DUMMY_HASH,
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.config import settings
from app.db.models import User
from app.db.session import get_session

router = APIRouter(prefix="/api/auth", tags=["auth"])

_USERNAME_RE = __import__("re").compile(r"^[A-Za-z0-9_]{3,32}$")


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def _check_username(cls, v: str) -> str:
        if not _USERNAME_RE.match(v):
            raise ValueError("用户名只能包含字母、数字、下划线，长度 3-32")
        return v


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    created_at: datetime


def _set_token_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(
        key=settings.jwt_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,   # dev 同源 http；prod 经 nginx 同源 https 时改 True
        path="/",
        max_age=settings.jwt_ttl_seconds,
    )


@router.post("/register", response_model=UserOut, status_code=201)
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_session)):
    existing = await db.execute(select(User).where(User.username == payload.username))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(409, "用户名已被占用")
    user = User(username=payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserOut(id=user.id, username=user.username, created_at=user.created_at)


@router.post("/login", response_model=UserOut)
async def login(payload: LoginIn, resp: Response, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if user is None:
        # 抗枚举：对 dummy hash 跑一次 verify 对齐耗时，但结果必为 False
        verify_password(payload.password, DUMMY_HASH)
        raise HTTPException(401, "用户名或密码错误")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "用户名或密码错误")
    token = create_access_token(user_id=user.id)
    _set_token_cookie(resp, token)
    return UserOut(id=user.id, username=user.username, created_at=user.created_at)


@router.post("/logout")
async def logout(resp: Response):
    resp.delete_cookie(key=settings.jwt_cookie_name, path="/")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return UserOut(id=current_user.id, username=current_user.username, created_at=current_user.created_at)
```

- [x] **Step 8：挂载 auth router 到 main.py**

在 `main.py` 增加：

```python
from app.routers import auth as auth_router
# ...
app.include_router(auth_router.router)
```

- [x] **Step 9：跑测试确认通过**

```bash
cd backend && python3 -m pytest tests/test_auth_api.py tests/test_auth_core.py -q
```

预期：全部 PASS。

- [x] **Step 10：Commit**

```bash
git add backend/app/auth.py backend/app/routers/auth.py backend/app/main.py backend/tests/test_auth_core.py backend/tests/test_auth_api.py
git commit -m "feat(auth): bcrypt hashing, JWT in httpOnly cookie, register/login/logout/me endpoints"
```

archived-with: 2026-06-26-user-authentication
---

## Task 3：资源仓库层加 owner 感知（model_repository / session_repository）

**对应 tasks.md：** 3.1, 3.2, 3.4 的数据层基础。为 router 层提供 per-owner 的 CRUD 与 per-user default。

**Files:**
- Modify: `backend/app/services/model_repository.py`
- Modify: `backend/app/services/session_repository.py`
- Test: 直接由 Task 4 的 router 测试覆盖（数据层无独立单测，避免重复）。

**Interfaces:**
- Consumes: `ModelConfig.owner_id` / `Session.owner_id`；partial unique index。
- Produces: 所有签名加 `owner_id: int`：
  - `model_repository.create_config(db, *, owner_id, provider, base_url, model, key_env)`
  - `model_repository.list_configs(db, owner_id)` / `get_config(db, config_id, owner_id)` / `get_default(db, owner_id)` / `set_default(db, config_id, owner_id)` / `delete_config(db, config_id, owner_id)`
  - `session_repository.create_session(db, owner_id, title)` / `get_session(db, session_id, owner_id)` / `list_sessions(db, owner_id)` / `add_message(db, session_id, ...)`（不变，归属经 session 间接） / `list_messages(db, session_id)`（不变）

- [x] **Step 1：改 model_repository.py**

替换为：

```python
"""模型配置的异步 CRUD（per-owner）。api_key 只在读取时经 masked_key() 掩码。"""
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelConfig


async def create_config(db: AsyncSession, *, owner_id: int, provider: str,
                        base_url: str | None, model: str, key_env: str) -> ModelConfig:
    cfg = ModelConfig(owner_id=owner_id, provider=provider, base_url=base_url,
                      model=model, key_env=key_env)
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return cfg


async def list_configs(db: AsyncSession, owner_id: int) -> list[ModelConfig]:
    result = await db.execute(
        select(ModelConfig).where(ModelConfig.owner_id == owner_id).order_by(ModelConfig.id)
    )
    return list(result.scalars())


async def get_config(db: AsyncSession, config_id: int, owner_id: int) -> ModelConfig | None:
    """按 id+owner 查；不存在或属他人都返回 None（router 决定 403/404 语义）。"""
    result = await db.execute(
        select(ModelConfig).where(
            ModelConfig.id == config_id, ModelConfig.owner_id == owner_id
        )
    )
    return result.scalars().first()


async def get_default(db: AsyncSession, owner_id: int) -> ModelConfig | None:
    result = await db.execute(
        select(ModelConfig).where(
            ModelConfig.owner_id == owner_id, ModelConfig.is_default.is_(True)
        )
    )
    return result.scalars().first()


async def set_default(db: AsyncSession, config_id: int, owner_id: int) -> ModelConfig | None:
    """事务内先清同 owner 其他默认，再置目标。返回更新后的对象；找不到返回 None。"""
    cfg = await get_config(db, config_id, owner_id)
    if cfg is None:
        return None
    await db.execute(
        update(ModelConfig)
        .where(ModelConfig.owner_id == owner_id, ModelConfig.is_default.is_(True))
        .values(is_default=False)
    )
    cfg.is_default = True
    await db.commit()
    await db.refresh(cfg)
    return cfg


async def delete_config(db: AsyncSession, config_id: int, owner_id: int) -> bool:
    cfg = await get_config(db, config_id, owner_id)
    if cfg is None:
        return False
    await db.delete(cfg)
    await db.commit()
    return True
```

- [x] **Step 2：改 session_repository.py**

```python
"""会话与消息仓库（per-owner CRUD）。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Message, Session


async def create_session(db: AsyncSession, owner_id: int, title: str = "新对话") -> Session:
    s = Session(owner_id=owner_id, title=title)
    db.add(s)
    await db.flush()
    return s


async def get_session(db: AsyncSession, session_id: int, owner_id: int) -> Session | None:
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.owner_id == owner_id)
    )
    return result.scalars().first()


async def list_sessions(db: AsyncSession, owner_id: int) -> list[Session]:
    res = await db.execute(
        select(Session).where(Session.owner_id == owner_id).order_by(Session.id.desc())
    )
    return list(res.scalars().all())


async def add_message(db: AsyncSession, session_id: int, role: str, content: str) -> Message:
    # 不变：归属经 session 间接判定（router 先校验 session 归属）
    m = Message(session_id=session_id, role=role, content=content)
    db.add(m)
    await db.flush()
    return m


async def list_messages(db: AsyncSession, session_id: int) -> list[Message]:
    res = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.id)
    )
    return list(res.scalars().all())
```

- [x] **Step 3：Commit（暂时不跑测试，下一 Task 一起对齐 router）**

```bash
git add backend/app/services/model_repository.py backend/app/services/session_repository.py
git commit -m "feat(repo): add owner_id to model/session repository for per-user isolation"
```

archived-with: 2026-06-26-user-authentication
---

## Task 4：资源 router 加鉴权与隔离 + 既有测试对齐

**对应 tasks.md：** 3.1, 3.2, 3.3, 3.5。覆盖 delta spec「受保护资源鉴权」全场景、「用户间数据隔离」全场景、model-configuration delta 全场景。

**Files:**
- Modify: `backend/app/routers/configs.py`
- Modify: `backend/app/routers/sessions.py`
- Modify: `backend/app/routers/skills.py`
- Modify: `backend/tests/conftest.py`（加 `login` helper）
- Modify: `backend/tests/test_configs_api.py`、`test_sessions_api.py`、`test_skills_api.py`（既有匿名调用 → 改为登录后调用）
- Test: `backend/tests/test_isolation.py`（新建）

**Interfaces:**
- Consumes: Task 2 的 `get_current_user`；Task 3 的 owner-aware repository。
- Produces: 受保护端点统一 `current_user: User = Depends(get_current_user)`；单资源按 id+owner 查，查不到 → 403；列表按 owner 过滤；创建强制写 owner_id。

- [x] **Step 1：conftest.py 加 login helper**

在 conftest.py 末尾追加：

```python
@pytest_asyncio.fixture
async def registered_user(client):
    """注册并返回 (username, password)。"""
    username, password = "tester", "secret123"
    r = await client.post("/api/auth/register", json={"username": username, "password": password})
    assert r.status_code == 201, r.text
    return {"username": username, "password": password}


async def login(client, username="tester", password="secret123"):
    """登录并返回同一 client（cookie 保存于 client.cookies）。"""
    r = await client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return client
```

- [x] **Step 2：改 configs.py 全端点加鉴权 + owner**

完整替换 configs.py 端点部分（保留 `ConfigIn`/`ConfigOut` 不变，给 `ConfigOut.from_model` 不变）：

```python
"""模型配置 API（已认证、per-owner）。响应中 api_key 全程掩码。"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db.models import User
from app.db.session import get_session
from app.services import model_repository as repo
from app.services.provider import ProviderError, get_client
from app.services.secrets import SecretKeyError

router = APIRouter(prefix="/api/configs", tags=["configs"])


class ConfigIn(BaseModel):
    provider: str
    base_url: str | None = None
    model: str
    key_env: str


class ConfigOut(BaseModel):
    id: int
    provider: str
    base_url: str | None
    model: str
    key_env: str
    is_default: bool
    masked_key: str
    created_at: datetime

    @classmethod
    def from_model(cls, m) -> "ConfigOut":
        return cls(
            id=m.id, provider=m.provider, base_url=m.base_url, model=m.model,
            key_env=m.key_env, is_default=m.is_default, masked_key=m.masked_key(),
            created_at=m.created_at,
        )


@router.post("", status_code=201, response_model=ConfigOut)
async def create_config(payload: ConfigIn, db: AsyncSession = Depends(get_session),
                        current_user: User = Depends(get_current_user)):
    cfg = await repo.create_config(
        db, owner_id=current_user.id, provider=payload.provider,
        base_url=payload.base_url, model=payload.model, key_env=payload.key_env,
    )
    return ConfigOut.from_model(cfg)


@router.get("", response_model=list[ConfigOut])
async def list_configs(db: AsyncSession = Depends(get_session),
                       current_user: User = Depends(get_current_user)):
    return [ConfigOut.from_model(c) for c in await repo.list_configs(db, current_user.id)]


@router.get("/{config_id}", response_model=ConfigOut)
async def get_config(config_id: int, db: AsyncSession = Depends(get_session),
                     current_user: User = Depends(get_current_user)):
    cfg = await repo.get_config(db, config_id, current_user.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")   # 不泄露存在与否
    return ConfigOut.from_model(cfg)


@router.post("/{config_id}/default", response_model=ConfigOut)
async def set_default(config_id: int, db: AsyncSession = Depends(get_session),
                      current_user: User = Depends(get_current_user)):
    cfg = await repo.set_default(db, config_id, current_user.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")
    return ConfigOut.from_model(cfg)


@router.delete("/{config_id}", status_code=204)
async def delete_config(config_id: int, db: AsyncSession = Depends(get_session),
                        current_user: User = Depends(get_current_user)):
    ok = await repo.delete_config(db, config_id, current_user.id)
    if not ok:
        raise HTTPException(403, "禁止访问")
    return None


@router.post("/{config_id}/test")
async def test_connection(config_id: int, db: AsyncSession = Depends(get_session),
                          current_user: User = Depends(get_current_user)):
    cfg = await repo.get_config(db, config_id, current_user.id)
    if cfg is None:
        raise HTTPException(403, "禁止访问")
    client = get_client(cfg)
    try:
        await client.test_connection()
        return {"ok": True}
    except (ProviderError, SecretKeyError) as e:
        return JSONResponse(status_code=400, content={"ok": False, "detail": str(e)})
```

- [x] **Step 3：改 sessions.py 全端点加鉴权 + owner**

关键改动点（不重写整文件，标注 diff）：

a) import 增加：
```python
from app.auth import get_current_user
from app.db.models import User
```

b) `create_session`：
```python
@router.post("", response_model=SessionOut, status_code=201)
async def create_session(payload: dict | None = None, db: AsyncSession = Depends(get_session),
                         current_user: User = Depends(get_current_user)):
    title = (payload or {}).get("title", "新对话")
    s = await srepo.create_session(db, current_user.id, title)
    await db.commit()
    await db.refresh(s)
    return SessionOut(id=s.id, title=s.title, created_at=s.created_at)
```

c) `list_sessions`：
```python
@router.get("", response_model=list[SessionOut])
async def list_sessions(db: AsyncSession = Depends(get_session),
                        current_user: User = Depends(get_current_user)):
    sessions = await srepo.list_sessions(db, current_user.id)
    return [SessionOut(id=s.id, title=s.title, created_at=s.created_at) for s in sessions]
```

d) `list_messages`、`chat`、`upload` 三个端点都改为按 owner 校验 session 归属，否则 403：
```python
async def _own_session(db, session_id, current_user):
    s = await srepo.get_session(db, session_id, current_user.id)
    if s is None:
        raise HTTPException(403, "禁止访问")
    return s


@router.get("/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(session_id: int, db: AsyncSession = Depends(get_session),
                        current_user: User = Depends(get_current_user)):
    await _own_session(db, session_id, current_user)
    msgs = await srepo.list_messages(db, session_id)
    return [MessageOut(id=m.id, role=m.role, content=m.content, created_at=m.created_at) for m in msgs]


@router.post("/{session_id}/chat")
async def chat(session_id: int, payload: ChatIn, db: AsyncSession = Depends(get_session),
               current_user: User = Depends(get_current_user)):
    await _own_session(db, session_id, current_user)
    config = await mrepo.get_default(db, current_user.id)
    if config is None:
        raise HTTPException(400, "未配置模型，请先在配置页添加并设为默认")
    # ... 其余 chat 逻辑不变（history、persist user、stream、persist assistant）


@router.post("/{session_id}/upload", status_code=201)
async def upload(session_id: int, file: UploadFile, db: AsyncSession = Depends(get_session),
                 current_user: User = Depends(get_current_user)):
    await _own_session(db, session_id, current_user)
    # ... 其余 upload 沙箱逻辑不变
```

> chat 内 `mrepo.get_default(db)` 必须改为 `mrepo.get_default(db, current_user.id)`（已在上面体现）。

- [x] **Step 4：改 skills.py 加 get_current_user（需登录）**

```python
from app.auth import get_current_user
from app.db.models import User
from fastapi import Depends
# ...
@router.get("", response_model=list[SkillSummary])
async def list_skills(current_user: User = Depends(get_current_user)):
    return [
        SkillSummary(name=s.name, description=s.description, prompt_version=s.prompt_version,
                     valid=s.valid, error=s.error)
        for s in discover_skills(settings.skills_dir)
    ]


@router.get("/{name}", response_model=SkillDetail)
async def get_skill(name: str, current_user: User = Depends(get_current_user)):
    # ... 校验与解析逻辑不变
```

- [x] **Step 5：对齐既有测试 test_configs_api.py**

把每个匿名调用改为「注册 + 登录后调用」。在每个 test 函数体内首行加：

```python
await client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
await client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
```

并新增无 token 401 测试：

```python
async def test_configs_require_auth(client):
    # 未登录
    r = await client.get("/api/configs")
    assert r.status_code == 401
```

把原有 `test_set_default_config` 的 set_default 断言保留（per-user 行为不变），并补 per-user 独立性测试放到 test_isolation.py。

- [x] **Step 6：对齐既有测试 test_sessions_api.py / test_skills_api.py**

同样在每个 test 内先注册 + 登录。新增：

```python
async def test_sessions_require_auth(client):
    assert (await client.get("/api/sessions")).status_code == 401

async def test_skills_require_auth(client):
    assert (await client.get("/api/skills")).status_code == 401
```

> `test_agent_core.py` / `test_provider*.py` 等纯单元测试不经 router，无需改。

- [x] **Step 7：写隔离测试 test_isolation.py**

```python
"""跨用户隔离、per-user is_default、owner 绑定测试。"""
import pytest

pytestmark = pytest.mark.asyncio


async def _new_user(client, username):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    return client


async def test_config_list_only_returns_own(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890")
    # 用户 A 创建一条
    await _new_user(client, "alice")
    await client.post("/api/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "key_env": "OPENAI_API_KEY",
    })
    # 用户 B 登录（同一 client，cookie 被覆盖）
    await _new_user(client, "bob")
    resp = await client.get("/api/configs")
    assert resp.status_code == 200
    assert resp.json() == []   # B 看不到 A 的


async def test_config_cross_user_access_returns_403(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890")
    await _new_user(client, "alice")
    r = await client.post("/api/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "key_env": "OPENAI_API_KEY",
    })
    alice_id = r.json()["id"]
    await _new_user(client, "bob")
    assert (await client.get(f"/api/configs/{alice_id}")).status_code == 403
    assert (await client.post(f"/api/configs/{alice_id}/default")).status_code == 403
    assert (await client.delete(f"/api/configs/{alice_id}")).status_code == 403


async def test_config_create_binds_owner(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890")
    await _new_user(client, "alice")
    r = await client.post("/api/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "key_env": "OPENAI_API_KEY",
    })
    # 直接查库确认 owner 绑定
    from app.db.session import SessionLocal
    from app.db.models import User, ModelConfig
    from sqlalchemy import select
    async with SessionLocal() as db:
        u = (await db.execute(select(User).where(User.username == "alice"))).scalar_one()
        c = (await db.execute(select(ModelConfig).where(ModelConfig.id == r.json()["id"]))).scalar_one()
        assert c.owner_id == u.id


async def test_is_default_per_user_independent(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-abcdefgh")
    # alice 两条，设第二条为默认
    await _new_user(client, "alice")
    a1 = (await client.post("/api/configs", json={"provider": "openai", "base_url": None, "model": "gpt-4o-mini", "key_env": "OPENAI_API_KEY"})).json()
    a2 = (await client.post("/api/configs", json={"provider": "anthropic", "base_url": None, "model": "claude", "key_env": "ANTHROPIC_API_KEY"})).json()
    assert (await client.post(f"/api/configs/{a2['id']}/default")).status_code == 200
    # bob 一条，设为默认——不应影响 alice
    await _new_user(client, "bob")
    b1 = (await client.post("/api/configs", json={"provider": "openai", "base_url": None, "model": "gpt-4o", "key_env": "OPENAI_API_KEY"})).json()
    assert (await client.post(f"/api/configs/{b1['id']}/default")).status_code == 200
    # alice 再登录查：她的默认仍是 a2
    await _new_user(client, "alice")
    listing = (await client.get("/api/configs")).json()
    defaults = [c for c in listing if c["is_default"]]
    assert len(defaults) == 1 and defaults[0]["id"] == a2["id"]


async def test_session_isolation(client):
    await _new_user(client, "alice")
    r = await client.post("/api/sessions", json={"title": "A的会话"})
    sid = r.json()["id"]
    await _new_user(client, "bob")
    assert (await client.get("/api/sessions")).json() == []
    assert (await client.get(f"/api/sessions/{sid}/messages")).status_code == 403


async def test_skills_require_login(client):
    assert (await client.get("/api/skills")).status_code == 401
    await _new_user(client, "alice")
    assert (await client.get("/api/skills")).status_code == 200
```

- [x] **Step 8：跑全部后端测试**

```bash
cd backend && python3 -m pytest -q
```

预期：全部 PASS。若有失败，定位（典型：某既有测试忘记登录 → 401；某 owner 校验漏改 → 500）。

- [x] **Step 9：Commit**

```bash
git add backend/app/routers/ backend/tests/
git commit -m "feat(routers): enforce auth + owner isolation on configs/sessions/skills"
```

archived-with: 2026-06-26-user-authentication
---

## Task 5：前端登录态（api.js / 登录注册页 / ProtectedRoute / App.jsx）

**对应 tasks.md：** 4.1 ~ 4.6。前端 `npm run build` 通过；登录态/路由守卫/登出靠现有 e2e + 手动验收。

**Files:**
- Modify: `frontend/src/api.js`
- Create: `frontend/src/components/ProtectedRoute.jsx`
- Create: `frontend/src/pages/Login.jsx`
- Create: `frontend/src/pages/Register.jsx`
- Modify: `frontend/src/App.jsx`

**Interfaces:**
- Consumes: `POST /api/auth/register|login|logout`、`GET /api/auth/me`（均 cookie 鉴权）。
- Produces: `api.register/login/logout/me`；`ProtectedRoute`（靠 `GET /api/auth/me`）；Login/Register 页；导航栏用户名+登出。

> 关键修订点（对齐 design D2 修订）：**JWT 存 httpOnly cookie，前端不接触 token 串**。故 tasks.md 4.1 的「Authorization: Bearer 注入」改为「`credentials:'include'`」；401 拦截器改为「跳 /login」（无需清 localStorage，cookie 由后端 delete 或浏览器过期）。

- [x] **Step 1：改 api.js 统一 credentials + 401 跳转 + 认证端点**

a) `request` 内 `fetch` opts 加 `credentials: "include"`，并在 401 时跳 `/login`：

```javascript
async function request(method, path, { body, signal } = {}) {
  const opts = { method, headers: {}, signal, credentials: "include" };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(BASE + path, opts);
  if (resp.status === 401 && !path.startsWith("/auth/")) {
    // 受保护资源 401：跳登录页（cookie 由后端管理，无需清 localStorage）
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new ApiError("未登录", 401);
  }
  if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
  if (resp.status === 204) return null;
  const text = await resp.text();
  return text ? JSON.parse(text) : null;
}
```

b) `testConfig` 的 fetch 加 `credentials: "include"`。

c) `streamChat` 的 fetch opts 加 `credentials: "include"`，并在 `!resp.ok` 且 401 时跳 `/login`：

```javascript
  if (!resp.ok) {
    if (resp.status === 401) {
      if (typeof window !== "undefined") window.location.href = "/login";
      cb.onError?.({ detail: "未登录", retryable: false });
      return;
    }
    cb.onError?.({ detail: await readDetail(resp), retryable: false });
    return;
  }
```

d) `uploadFile` 的 fetch 加 `credentials: "include"`。

e) api 对象增加认证端点：

```javascript
  // —— 认证 ——
  register: (username, password) => request("POST", "/auth/register", { body: { username, password } }),
  login: (username, password) => request("POST", "/auth/login", { body: { username, password } }),
  logout: () => request("POST", "/auth/logout"),
  me: () => request("GET", "/auth/me"),
```

> 注意 `/auth/*` 不在 401 跳转白名单内（已在 path 判断中排除）。

- [x] **Step 2：写 ProtectedRoute.jsx**

```jsx
import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function ProtectedRoute({ children }) {
  const [state, setState] = useState("loading"); // loading | ok | unauth

  useEffect(() => {
    let alive = true;
    api
      .me()
      .then(() => alive && setState("ok"))
      .catch((e) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 401) setState("unauth");
        else setState("unauth"); // 网络异常也按未登录处理，避免阻塞
      });
    return () => { alive = false; };
  }, []);

  if (state === "loading") return <div className="app-main">加载中…</div>;
  if (state === "unauth") return <Navigate to="/login" replace />;
  return children;
}
```

- [x] **Step 3：写 Login.jsx**

```jsx
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.login(username, password);
      nav("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "登录失败");
    }
  }

  return (
    <div className="auth-page">
      <h2>登录</h2>
      <form onSubmit={submit}>
        <input value={username} onChange={(e) => setUsername(e.target.value)}
               placeholder="用户名" autoComplete="username" />
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
               placeholder="密码" autoComplete="current-password" />
        <button type="submit">登录</button>
      </form>
      {error && <p className="error">{error}</p>}
      <p>没有账号？<Link to="/register">注册</Link></p>
    </div>
  );
}
```

- [x] **Step 4：写 Register.jsx**

```jsx
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function Register() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState(false);
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.register(username, password);
      setOk(true);
      setTimeout(() => nav("/login"), 800);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "注册失败");
    }
  }

  return (
    <div className="auth-page">
      <h2>注册</h2>
      <form onSubmit={submit}>
        <input value={username} onChange={(e) => setUsername(e.target.value)}
               placeholder="用户名（3-32 位字母/数字/下划线）" autoComplete="username" />
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
               placeholder="密码（至少 8 位）" autoComplete="new-password" />
        <button type="submit">注册</button>
      </form>
      {ok && <p>注册成功，即将跳转登录…</p>}
      {error && <p className="error">{error}</p>}
      <p>已有账号？<Link to="/login">登录</Link></p>
    </div>
  );
}
```

- [x] **Step 5：改 App.jsx 路由 + 导航栏用户名/登出**

```jsx
import { useEffect, useState } from "react";
import { Routes, Route, Link, NavLink, useNavigate } from "react-router-dom";
import ConfigPage from "./pages/ConfigPage.jsx";
import SkillsPage from "./pages/SkillsPage.jsx";
import ChatPage from "./pages/ChatPage.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import { api, ApiError } from "./api.js";

const navItem = ({ isActive }) => "nav-item" + (isActive ? " active" : "");

function NavBar({ user, onLogout }) {
  return (
    <header className="app-header">
      <span className="logo">AI Test Hub</span>
      <nav>
        <NavLink to="/" end className={navItem}>对话</NavLink>
        <NavLink to="/skills" className={navItem}>技能</NavLink>
        <NavLink to="/config" className={navItem}>模型配置</NavLink>
      </nav>
      {user && (
        <div className="user-box">
          <span>{user.username}</span>
          <button onClick={onLogout}>登出</button>
        </div>
      )}
    </header>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const nav = useNavigate();

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null));
  }, []);

  async function onLogout() {
    try { await api.logout(); } catch { /* ignore */ }
    setUser(null);
    nav("/login");
  }

  return (
    <div className="app">
      <NavBar user={user} onLogout={onLogout} />
      <main className="app-main">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/" element={<ProtectedRoute><ChatPage /></ProtectedRoute>} />
          <Route path="/skills" element={<ProtectedRoute><SkillsPage /></ProtectedRoute>} />
          <Route path="/config" element={<ProtectedRoute><ConfigPage /></ProtectedRoute>} />
        </Routes>
      </main>
    </div>
  );
}
```

- [x] **Step 6：跑前端构建**

```bash
cd frontend && npm run build
```

预期：构建成功，无 ESLint/TS 报错。

- [x] **Step 7：Commit**

```bash
git add frontend/src/
git commit -m "feat(frontend): httpOnly cookie auth, login/register pages, ProtectedRoute, navbar logout"
```

archived-with: 2026-06-26-user-authentication
---

## Task 6：全量门禁与安全复核

**对应 tasks.md：** 5.1 ~ 5.5。汇总验收。

**Files:**
- 无新增文件（仅运行门禁与复核）。

- [x] **Step 1：跑后端全量 pytest**

```bash
cd backend && python3 -m pytest -q
```

预期：全部 PASS。覆盖率核对（人工对照测试清单）：
- 注册：成功 / 重复 409 / 非法用户名 422 / 短密码 422 / bcrypt 无明文 ✓（test_auth_api + test_auth_core）
- 登录：成功 set cookie / 密码错统一文案 / 用户名不存在同文案 ✓
- me：200 无敏感字段 / 无 token 401 / 无效 token 401 ✓
- 隔离：列表只返自己 / 跨用户 403 / owner 绑定 ✓（test_isolation）
- per-user is_default 独立 ✓（test_isolation）
- skills 需登录 ✓
- 登出 delete cookie ✓

- [x] **Step 2：跑前端构建**

```bash
cd frontend && npm run build
```

预期：ALL PASSED。

- [x] **Step 3：跑全量门禁**

```bash
bash scripts/build.sh
```

预期：`=== build.sh: ALL PASSED ===`。

- [x] **Step 4：安全复核（grep 体检）**

```bash
cd backend
# 1) 响应/模型不含 password_hash 明文暴露：UserOut 无 password_hash 字段
grep -n "password_hash" app/routers/auth.py   # 应只在 register/login 内部使用，UserOut 不含
# 2) 无 eval/exec/shell 新增
grep -rnE "subprocess|os\.system|eval\(|exec\(" app/ | grep -v "test_" || echo "no shell/exec"
# 3) api_key 仍只 key_env + masked_key
grep -n "key_env\|masked_key\|api_key" app/db/models.py
```

预期：
- `UserOut` 不含 `password_hash`；`password_hash` 仅出现在 register 写入与（隐式）登录校验。
- 无新增 subprocess/os.system/eval/exec。
- `models.py` 仍只 `key_env`，无明文 key 字段。

- [x] **Step 5：启动期 JWT_SECRET fail-fast 复核**

```bash
cd backend && (unset JWT_SECRET; python3 -c "from app.config import settings" 2>&1 | head -5)
```

> 注：若 shell 已 export JWT_SECRET，`unset` 仅影响子 shell。预期：未设 JWT_SECRET 时 `Settings()` 抛 ValidationError（pydantic 缺必填字段）。

- [x] **Step 6：Commit（如有 lint/小修）**

```bash
git add -A
git commit -m "chore: pass full build.sh gate + security review for user-authentication" --allow-empty
```

archived-with: 2026-06-26-user-authentication
---

## Self-Review

**1. Spec coverage：**

| delta spec 场景 | 覆盖任务 |
|---|---|
| 开放注册·注册成功 | Task 2 `test_register_success` |
| 开放注册·用户名重复 409 | Task 2 `test_register_duplicate_username` |
| 开放注册·非法输入 422 | Task 2 `test_register_invalid_username` / `test_register_short_password` |
| 密码安全·bcrypt 哈希存储 | Task 2 `test_password_hashed_no_plaintext` |
| 密码安全·日志/响应无明文 | Task 2（UserOut 无 password 字段）+ Task 6 grep 复核 |
| 登录·成功签发 token | Task 2 `test_login_success_sets_cookie` |
| 登录·密码错误统一文案 | Task 2 `test_login_wrong_password` |
| 登录·用户名不存在同文案抗枚举 | Task 2 `test_login_unknown_username_same_message` + DUMMY_HASH 实现 |
| 受保护资源·无 token 401 | Task 2 `test_me_without_token`、Task 4 `test_configs/sessions/skills_require_auth` |
| 受保护资源·token 无效/过期 401 | Task 2 `test_me_with_invalid_token`、`test_decode_expired_token` |
| 受保护资源·me 返回身份无敏感字段 | Task 2 `test_me_returns_current_user_without_sensitive` |
| 受保护资源·skills 未登录 401 | Task 4 `test_skills_require_login` / `test_skills_require_auth` |
| 用户间隔离·列表只返自己 | Task 4 `test_config_list_only_returns_own` / `test_session_isolation` |
| 用户间隔离·跨用户直接访问 403 | Task 4 `test_config_cross_user_access_returns_403` / `test_session_isolation` |
| 用户间隔离·创建归属当前用户 | Task 4 `test_config_create_binds_owner` |
| model-configuration·创建归属当前用户 | Task 4 `test_config_create_binds_owner` |
| model-configuration·默认用户内独立 | Task 4 `test_is_default_per_user_independent` |
| model-configuration·未登录 401 | Task 4 `test_configs_require_auth` |
| model-configuration·跨用户隔离 | Task 4 `test_config_cross_user_access_returns_403` |

无遗漏。

**2. Placeholder 扫描：** 无 TBD/TODO；每个代码步骤均含完整代码。sessions.py 的 chat/upload 因非鉴权部分不变，用 `_own_session` 守卫 + 注释指明其余逻辑不变，属可执行指引（非占位）。

**3. Type/命名一致性：**
- `get_current_user` 在 auth.py / configs.py / sessions.py / skills.py / auth router 的 me 端点签名一致（均 `Depends(get_current_user)`）。
- `repo.create_config(db, *, owner_id, ...)` / `repo.set_default(db, config_id, owner_id)` / `repo.get_default(db, owner_id)` 跨 model_repository.py 与 configs.py / sessions.py chat 调用一致。
- `srepo.create_session(db, owner_id, title)` / `srepo.get_session(db, session_id, owner_id)` / `srepo.list_sessions(db, owner_id)` 跨 session_repository.py 与 sessions.py 一致。
- cookie 名 `settings.jwt_cookie_name`（默认 `aitesthub_token`）在 auth.py set/delete、auth router、conftest 测试、前端（不直接用名，靠浏览器）一致。
- `UserOut` 字段（id/username/created_at）在 register/login/me 一致，不含 password_hash。

archived-with: 2026-06-26-user-authentication
---

## 执行交接

计划已保存至 `docs/superpowers/plans/2026-06-25-user-authentication.md`。两种执行方式：

1. **Subagent-Driven（推荐）** — 每个 task 派发独立 subagent，task 间审查，迭代快。
2. **Inline Execution** — 本会话内按 executing-plans 批量执行，检查点处评审。

请选择执行方式。
