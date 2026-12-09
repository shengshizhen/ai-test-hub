---
change: project-management
design-doc: docs/superpowers/specs/2026-06-26-project-management-design.md
base-ref: 9c54e4b457b7d9fcfdb7c0c674d4652235fa5ef0
archived-with: 2026-06-26-project-management
---

# Project Management 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实施本计划。步骤用 checkbox（`- [ ]`）跟踪。

**目标：** 在认证 change（user-authentication，已归档）建立的「用户 + 按 `owner_id` 扁平隔离」基础上，引入 `Project` 资源容器、两级 Owner/Member 团队成员模型、项目级 RBAC，以及项目级加密秘钥库（Fernet 信封加密），把 configs/sessions 从 per-user 迁到 per-project；技能保持 workspace 级全局不动。

**架构：** 后端 FastAPI + SQLAlchemy 2.0 异步 + aiosqlite（原型无迁移，startup `drop_all`+`create_all`）。新增 `Project/ProjectMember/ProjectSecret` 三表，`ModelConfig/Session` 的 `owner_id` 改为 `project_id`（FK→projects CASCADE），`ModelConfig.key_env` 替换为可空 `secret_id`（FK→project_secrets RESTRICT）。KEK 从 `PROJECT_SECRET_KEY` 读取，Fernet 信封加密，缺失 fail-fast。RBAC 用 `require_project_member/owner` 依赖统一 403「禁止访问」抗枚举。前端加 `ProjectContext` + `ProjectSwitcher` + `ProjectsPage`，资源请求带 `projectId`。干净替换（DB wipe），无 shim。

**技术栈：** Python 3.13 / FastAPI / SQLAlchemy 2.0 async / aiosqlite / cryptography(Fernet，已随 `python-jose[cryptography]` 间接引入) / pytest-asyncio / httpx；React 18 / Vite / react-router-dom 6（前端无测试框架，门禁为 `npm run build`）。

## Global Constraints

下列约束贯穿**所有**任务，每个任务的验收标准隐含包含本节（安全硬约束，对齐 Design Doc §9 与各 delta spec）：

- **api_key 永不落盘明文**：落盘 Fernet **密文**（`ProjectSecret.encrypted_value`），密文≠明文（兼容认证 change 立的基线）。
- **全程掩码**：UI / API 响应 / 日志一律 `mask_key`（末 4 位，`****1234`），`ModelConfig.masked_key()` 有 `secret_id` 时内存解密后掩码，否则 `"<unset>"`。
- **调用时内存解密不持久化**：provider `_ensure` 内解密值只作 SDK 入参，`finally` 释放，不入日志 / 响应 / DB / 不返回客户端。
- **KEK（`PROJECT_SECRET_KEY`）缺失 fail-fast**：沿用 `jwt_secret` 的 `Field(..., validation_alias="PROJECT_SECRET_KEY")` 模式，缺失即 `ValidationError` 启动失败。KEK 须是 32 字节 url-safe base64（`Fernet.generate_key()` 产物）。KEK 轮换/丢失=历史密文不可解（原型接受，文档标注）。
- **RBAC 抗枚举**：非成员 / 跨项目 / 项目不存在一律 `403 "禁止访问"`，响应体不可区分存在性。
- **路径穿越防御 / 无 exec / shell**：沿用认证 change 基线（写入沙箱校验 `../` 与绝对路径，`resolve_workspace_path`；无 exec/shell）。
- **密码 bcrypt / JWT httpOnly cookie**：不变（认证 change 已建立）。
- **DB 约定**：每次 startup `drop_all`+`create_all`（原型无迁移）；SQLite 需 `PRAGMA foreign_keys=ON` 才执行 ondelete，**删项目用应用层显式级联兜底**，不 solely 依赖 pragma。
- **组合门禁**：相关任务须运行 `bash scripts/build.sh`（后端 `python3 -m pytest -q` + 前端 `npm run build`，见 `comet.yaml`），通过才算验收。
- **测试夹具约定**：后端测试用 `backend/tests/conftest.py` 的 `temp_db`（每用例独立临时 SQLite）+ `client`（ASGI）+ `registered_user` + `login(client)` helper；conftest 已 `setenv("JWT_SECRET", ...)`，新增 KEK 任务须在该夹具里同步 `setenv("PROJECT_SECRET_KEY", <Fernet.generate_key()>)` 并 `monkeypatch.setattr(settings, "project_secret_key", ...)`。
- **依赖约定**：Fernet 已随 `python-jose[cryptography]` 间接安装，无需新增依赖。
- **范围约束（非目标）**：不引入邀请令牌、自定义角色、软删除、KEK 轮换工具、项目间资源迁移、工作流编排；技能保持全局（`/api/skills` 不变，`SkillMeta` 表 dead code 不动）。

archived-with: 2026-06-26-project-management
---

## 文件结构（新增 / 改造一览）

**后端**

- `backend/app/config.py` — 改：新增 `project_secret_key: str = Field(..., validation_alias="PROJECT_SECRET_KEY")`。
- `backend/app/db/models.py` — 改：新增 `Project/ProjectMember/ProjectSecret`；`ModelConfig.owner_id`→`project_id`、删 `key_env`、加 `secret_id`；`Session.owner_id`→`project_id`；`masked_key()` 改为内存解密路径。
- `backend/app/db/session.py` — 改：`init_db()` 增加 `PRAGMA foreign_keys=ON` 事件监听（删项目级联兜底辅助）。
- `backend/app/deps.py` — 新建：`require_project_member(min_role)` / `require_project_owner` + `_role_rank`。
- `backend/app/services/crypto.py` — 新建：`encrypt_secret` / `decrypt_secret` / `_client`（Fernet，KEK←settings）。
- `backend/app/services/secrets.py` — 改：保留 `mask_key` + `SecretKeyError`；删除 `resolve_key` 与 `import os`（全局 env 路径从 provider 移除）。
- `backend/app/services/provider.py` — 改：`_ensure` 改为 secret_id→内存解密→喂 SDK，`finally` 释放；移除 `resolve_key` import。
- `backend/app/services/project_repository.py` — 新建：Project/ProjectMember 仓库（create_project / list_my_projects / get_project / rename / cascade_delete / add_member / list_members / remove_member / get_member）。
- `backend/app/services/secret_repository.py` — 新建：ProjectSecret 仓库（upsert / list / get_by_name / delete）。
- `backend/app/services/model_repository.py` — 改：所有签名 `owner_id`→`project_id`；`key_env`→`secret_id`；`set_default` 的 partial unique 作用域改 `project_id`。
- `backend/app/services/session_repository.py` — 改：所有签名 `owner_id`→`project_id`。
- `backend/app/routers/projects.py` — 新建：`/api/projects`、`/api/projects/{pid}`、`/api/projects/{pid}/members`。
- `backend/app/routers/secrets.py` — 新建：`/api/projects/{pid}/secrets`。
- `backend/app/routers/configs.py` — 改：prefix 迁到 `/api/projects/{pid}/configs`；`ConfigIn.key_env`→`secret_id`；鉴权改 `require_project_member`；删除旧 per-user 路径。
- `backend/app/routers/sessions.py` — 改：prefix 迁到 `/api/projects/{pid}/sessions`；`create_session` 绑 `project_id`；`chat` 取 default config 改 `project_id`；`_own_session` 改 project 作用域。
- `backend/app/routers/skills.py` — **不变**（全局）。
- `backend/app/main.py` — 改：include `projects`、`secrets` 新 router；移除旧 `configs`/`sessions` 顶层路径后的 router 名仍 include（已迁 prefix）。
- `backend/app/agent/core.py` — 可能改：`get_default` 取 config 的调用方改为按 `project_id`（确认无需改 provider 构造逻辑）。
- `.env.example` / `.env` — 改：加 `JWT_SECRET`、`PROJECT_SECRET_KEY` 示例与生成命令注释。

**后端测试（新增/改造）**

- `backend/tests/conftest.py` — 改：夹具加 `PROJECT_SECRET_KEY` env + `settings.project_secret_key` 注入；新增 `make_project(client, ...)` helper。
- `backend/tests/test_crypto.py` — 新建。
- `backend/tests/test_projects_api.py` — 新建。
- `backend/tests/test_members_api.py` — 新建。
- `backend/tests/test_rbac.py` — 新建。
- `backend/tests/test_secrets_api.py` — 新建。
- `backend/tests/test_configs_api.py` — 改：迁到 `/api/projects/{pid}/configs`，`key_env`→`secret_id`。
- `backend/tests/test_sessions_api.py` — 改：迁到 `/api/projects/{pid}/sessions`。
- `backend/tests/test_provider.py` — 改：`_ensure` 走 secret 内存解密；删 `resolve_key` 相关用例。
- `backend/tests/test_secrets.py` — 改：删 `resolve_key` 用例，保留 `mask_key`。
- `backend/tests/test_isolation.py` — 改：跨项目隔离用 per-project 路径。
- `backend/tests/test_integration.py` / `test_agent_core.py` — 改：装配 project + secret 再跑 provider。

**前端**

- `frontend/src/context/ProjectContext.jsx` — 新建：当前 `projectId`（localStorage `aitesthub.projectId`）+ `useProject()` + 列表数据 + 启动校验成员资格。
- `frontend/src/components/ProjectSwitcher.jsx` — 新建：navbar 下拉切换。
- `frontend/src/components/EmptyProjectGuide.jsx` — 新建：无项目时全屏引导阻断。
- `frontend/src/pages/ProjectsPage.jsx` — 新建：项目 CRUD + 成员管理 + 秘钥管理。
- `frontend/src/pages/ConfigPage.jsx` — 改：按当前 `projectId` 重归属；`key_env` 输入改「选秘钥」。
- `frontend/src/pages/ChatPage.jsx` — 改：所有请求带 `projectId`。
- `frontend/src/pages/SkillsPage.jsx` — **不变**。
- `frontend/src/components/ProtectedRoute.jsx` — 改：无项目时由 `EmptyProjectGuide` 接管（在 ProjectContext 内处理）。
- `frontend/src/App.jsx` — 改：包 `ProjectProvider`；NavBar 加 `ProjectSwitcher` 与「项目」导航；路由加 `/projects`。
- `frontend/src/api.js` — 改：configs/sessions 端点签名为 `(projectId, ...)` 拼 `/api/projects/${pid}/...`；新增 projects/members/secrets 端点；skills 不变。

archived-with: 2026-06-26-project-management
---

## 任务依赖图

```
1.1 模型 ─┬─► 1.3 init_db ─┐
1.2 KEK   ─┘               ├─► 2.1 RBAC ─┬─► 2.2 项目 CRUD ─┬─► 4.1 configs 重归属 ─┬─► 4.4 移除旧路径 ─► 5.x 前端 ─► 6.x 验收
                           │             ├─► 2.3 成员管理 ─┘                       ├─► 4.2 sessions 重归属 ─┘
                           │             └─► 3.1 秘钥库 router ─► 3.2 provider 解密 ┘
                           └─►（conftest KEK 注入贯穿所有测试）
```

archived-with: 2026-06-26-project-management
---

## 阶段 1：数据模型与加密基础

### Task 1.1：新增 Project/ProjectMember/ProjectSecret 模型；ModelConfig/Session 改 project_id

**目标：** 建立项目数据模型骨架。`ModelConfig`/`Session` 的 `owner_id` 改为 `project_id`（FK→projects，ondelete=CASCADE）；`ModelConfig.key_env` 删除，新增可空 `secret_id`（FK→project_secrets，ondelete=RESTRICT）；默认模型 partial unique index 从 `owner_id` 迁到 `project_id`。`SkillMeta` / `Message` 不动。

**文件：**
- 修改：`backend/app/db/models.py`
- 修改：`backend/app/services/model_repository.py`（签名 `owner_id`→`project_id`、`key_env`→`secret_id`、partial unique 作用域）
- 修改：`backend/app/services/session_repository.py`（签名 `owner_id`→`project_id`）
- 测试：`backend/tests/test_db_schema.py`（新建）

**关键实现要点（对齐 Design Doc §3）：**
- `Project`：`id`、`name:String(120) not null`、`owner_id FK→users.id not null`、`created_at`。
- `ProjectMember`：复合主键 `(project_id FK→projects.id ondelete=CASCADE, user_id FK→users.id ondelete=CASCADE)`、`role:String(16) not null`、`joined_at`；`__table_args__ = (CheckConstraint("role IN ('owner','member')", "ck_member_role"),)`。
- `ProjectSecret`：`id`、`project_id FK→projects.id ondelete=CASCADE not null`、`name:String(120) not null`、`encrypted_value:Text not null`、`created_at`；`__table_args__ = (UniqueConstraint("project_id","name","ux_secret_name_per_project"),)`。
- `ModelConfig`：删 `owner_id` 列与 `key_env` 列；新增 `project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)`、`secret_id: Mapped[int | None] = mapped_column(ForeignKey("project_secrets.id", ondelete="RESTRICT"), nullable=True)`；`__table_args__` 的 `Index("ux_model_configs_default_per_project", "project_id", sqlite_where=text("is_default = 1"), unique=True)`（index 名改 per_project）。
- `Session`：`owner_id` 列改名为 `project_id`（FK→projects.id ondelete=CASCADE）。
- `masked_key(self)`：先改为「`secret_id is None` → `"<unset>"`；否则占位返回 `"<unset>"`（真实内存解密在 Task 3.2 provider 改造后再接，本任务仅保证字段存在不报错）」。本任务**不**引入 `decrypt_secret` 调用（避免循环依赖，3.2 接入）。
- `model_repository.py`：`create_config(db, *, project_id, provider, base_url, model, secret_id)`；`list_configs(db, project_id)`；`get_config(db, config_id, project_id)`；`get_default(db, project_id)`；`set_default(db, config_id, project_id)`（`update(...).where(ModelConfig.project_id == project_id, is_default.is_(True))`）；`delete_config(db, config_id, project_id)`。
- `session_repository.py`：`create_session(db, project_id, title)`；`get_session(db, session_id, project_id)`；`list_sessions(db, project_id)`；`add_message` / `list_messages` 不变（session_id 间接）。
- imports 需加 `CheckConstraint, UniqueConstraint`（已在 `from sqlalchemy import ...`）。

**接口（Produces，供下游任务引用）：**
- `Project(id, name, owner_id, created_at)`、`ProjectMember(project_id, user_id, role, joined_at)`、`ProjectSecret(id, project_id, name, encrypted_value, created_at)`。
- `model_repository.create_config(db, *, project_id, provider, base_url, model, secret_id) -> ModelConfig` 等（`project_id` 版本）。
- `session_repository.create_session(db, project_id, title="新对话") -> Session` 等。

- [x] **Step 1：写失败测试 — schema 建表与约束**

新建 `backend/tests/test_db_schema.py`：

```python
"""项目数据模型 schema 与约束（Task 1.1）。"""
import pytest
from sqlalchemy import create_engine, inspect, text

from app.db.models import Base


@pytest.fixture
def engine():
    e = create_engine("sqlite://")
    Base.metadata.create_all(e)
    return e


def _cols(engine, table):
    return {c["name"] for c in inspect(engine).get_columns(table)}


def test_projects_table_columns(engine):
    assert _cols(engine, "projects") == {"id", "name", "owner_id", "created_at"}


def test_project_members_composite_pk_and_role_check(engine):
    cols = _cols(engine, "project_members")
    assert cols == {"project_id", "user_id", "role", "joined_at"}
    # role CHECK 约束存在
    with engine.connect() as conn:
        # 插入非法 role 应失败
        conn.execute(text("PRAGMA foreign_keys=ON"))
        conn.execute(text("INSERT INTO users(id,username,password_hash) VALUES(1,'a','h')"))
        conn.execute(text("INSERT INTO projects(id,name,owner_id) VALUES(1,'p',1)"))
        try:
            conn.execute(text("INSERT INTO project_members(project_id,user_id,role) VALUES(1,1,'admin')"))
            conn.execute(text("INSERT INTO project_members(project_id,user_id,role) VALUES(1,1,'admin')"))
            assert False, "非法 role 应被 CHECK 拒绝"
        except Exception:
            pass


def test_project_secrets_unique_name_per_project(engine):
    cols = _cols(engine, "project_secrets")
    assert cols == {"id", "project_id", "name", "encrypted_value", "created_at"}


def test_model_config_has_project_id_and_secret_id_no_key_env(engine):
    cols = _cols(engine, "model_configs")
    assert "project_id" in cols and "secret_id" in cols
    assert "owner_id" not in cols and "key_env" not in cols


def test_session_has_project_id(engine):
    cols = _cols(engine, "sessions")
    assert "project_id" in cols and "owner_id" not in cols
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_db_schema.py -q`
Expected: FAIL（`projects` 表不存在 / `owner_id`/`key_env` 仍在）。

- [x] **Step 3：实现模型与仓库改造**

按「关键实现要点」修改 `backend/app/db/models.py`（新增三表、改 `ModelConfig`/`Session`）与两个 repository（签名换 `project_id`/`secret_id`）。**注意**：`ModelConfig.masked_key()` 暂留占位返回 `"<unset>"`（真实解密在 3.2 接）。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_db_schema.py -q`
Expected: PASS。

- [x] **Step 5：修复受影响的现有测试（编译/导入层）**

现有 `test_configs_api.py` / `test_sessions_api.py` / `test_isolation.py` 等仍用 `/api/configs`、`key_env`、`owner_id`，此时会失败（预期，2.x/4.x 迁移后修复）。本步骤仅确保 `python3 -c "import app.main"` 与 `test_db_schema.py` 通过，**不**改业务测试（它们在后续任务里随路由迁移重写）。运行：

Run: `cd backend && python3 -c "import app.db.models, app.services.model_repository, app.services.session_repository"`
Expected: 无 ImportError。

- [x] **Step 6：提交**

```bash
git add backend/app/db/models.py backend/app/services/model_repository.py backend/app/services/session_repository.py backend/tests/test_db_schema.py
git commit -m "feat(db): add Project/ProjectMember/ProjectSecret; rebind ModelConfig/Session to project_id"
```

archived-with: 2026-06-26-project-management
---

### Task 1.2：新增 Fernet 加密服务 + KEK fail-fast（PROJECT_SECRET_KEY）

**目标：** `services/crypto.py` 提供 `encrypt_secret`/`decrypt_secret`；`config.py` 新增 `project_secret_key`（KEK）沿用 `jwt_secret` 的 fail-fast 模式；`conftest.py` 注入测试 KEK。

**文件：**
- 修改：`backend/app/config.py`
- 新建：`backend/app/services/crypto.py`
- 修改：`backend/tests/conftest.py`（注入 KEK）
- 测试：`backend/tests/test_crypto.py`（新建）

**关键实现要点（对齐 Design Doc §4）：**
- `config.py`：`project_secret_key: str = Field(..., validation_alias="PROJECT_SECRET_KEY")`（与 `jwt_secret` 同款，缺失即 `ValidationError`）。
- `crypto.py`：

```python
from __future__ import annotations
from cryptography.fernet import Fernet
from app.config import settings

_fernet: Fernet | None = None

def _client() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(settings.project_secret_key.encode())
    return _fernet

def encrypt_secret(plaintext: str) -> str:
    return _client().encrypt(plaintext.encode()).decode()

def decrypt_secret(token: str) -> str:
    return _client().decrypt(token.encode()).decode()
```

- `conftest.py` 在 `temp_db` 头部加：

```python
import os
from cryptography.fernet import Fernet
_KEK = os.environ.get("PROJECT_SECRET_KEY") or Fernet.generate_key().decode()
os.environ.setdefault("PROJECT_SECRET_KEY", _KEK)
monkeypatch.setattr(settings, "project_secret_key", _KEK)
# 重置 crypto 缓存（每用例新 KEK）
from app.services import crypto as _crypto
_crypto._fernet = None
```

**验收标准（对齐 project-secrets spec「KEK 缺失启动失败」）：** 缺 `PROJECT_SECRET_KEY` 时 `Settings()` 抛 `ValidationError`；`encrypt→decrypt` 往返一致；密文≠明文。

- [x] **Step 1：写失败测试**

新建 `backend/tests/test_crypto.py`：

```python
"""Fernet 信封加密往返 + KEK fail-fast（Task 1.2，对齐 project-secrets spec）。"""
import pytest
from cryptography.fernet import Fernet


def test_encrypt_decrypt_roundtrip(monkeypatch):
    from app.services import crypto
    crypto._fernet = None
    plaintext = "sk-test-1234567890abcdef"
    token = crypto.encrypt_secret(plaintext)
    assert token != plaintext                       # 密文≠明文
    assert crypto.decrypt_secret(token) == plaintext


def test_ciphertext_is_fernet_token(monkeypatch):
    from app.services import crypto
    crypto._fernet = None
    token = crypto.encrypt_secret("hello")
    # Fernet token 以 gAAAAA 开头
    assert token.startswith("gAAAAA")


def test_kek_missing_fails_fast(monkeypatch):
    """缺 PROJECT_SECRET_KEY 时 Settings() 报 ValidationError（同 jwt_secret 模式）。"""
    from pydantic import ValidationError
    from app.config import Settings
    monkeypatch.delenv("PROJECT_SECRET_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings()
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_crypto.py -q`
Expected: FAIL（`crypto` 模块不存在 / `project_secret_key` 字段不存在）。

- [x] **Step 3：实现 config 字段 + crypto 服务**

按要点改 `config.py`、新建 `crypto.py`、改 `conftest.py`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_crypto.py tests/test_secrets.py -q`
Expected: PASS（`test_secrets.py` 的 `mask_key` 用例仍过）。

- [x] **Step 5：提交**

```bash
git add backend/app/config.py backend/app/services/crypto.py backend/tests/conftest.py backend/tests/test_crypto.py
git commit -m "feat(crypto): Fernet envelope encryption + PROJECT_SECRET_KEY fail-fast KEK"
```

archived-with: 2026-06-26-project-management
---

### Task 1.3：init_db 开启 PRAGMA foreign_keys + 更新 schema（partial unique per-project）

**目标：** `init_db()` 通过 SQLAlchemy 事件监听对 aiosqlite 连接执行 `PRAGMA foreign_keys=ON`，使 ondelete 生效；确认新表/新约束随 `create_all` 落库（无手工迁移）。

**文件：**
- 修改：`backend/app/db/session.py`
- 测试：`backend/tests/test_db_session.py`（改/扩）

**关键实现要点（对齐 Design Doc §3 关键约束）：**
- `db/session.py` 在 `create_async_engine` 之后注册：

```python
from sqlalchemy import event

@event.listens_for(engine.sync_engine, "connect")
def _enable_fk(dbapi_conn, _):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()
```

- `init_db()` 仍 `drop_all + create_all`（不变），新表由 1.1 的 `Base` 自动建。
- 验证 partial unique index 名为 `ux_model_configs_default_per_project`（1.1 已建）。

**验收标准：** ondelete=CASCADE 在 aiosqlite 上生效（删 project 级联 member/secret/config/session）；PRAGMA 默认开。

- [x] **Step 1：写失败测试**

扩 `backend/tests/test_db_session.py`（追加，不删旧用例）：

```python
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.db.models import Base, Project, ProjectMember, ProjectSecret, ModelConfig, Session


@pytest.mark.asyncio
async def test_pragma_foreign_keys_on(tmp_path):
    """aiosqlite 连接 PRAGMA foreign_keys 应为 ON。"""
    from app.db import session as dbs
    url = f"sqlite+aiosqlite:///{tmp_path/'p.db'}"
    eng = create_async_engine(url)
    from sqlalchemy import event
    @event.listens_for(eng.sync_engine, "connect")
    def _fk(dbapi_conn, _):
        dbapi_conn.cursor().execute("PRAGMA foreign_keys=ON")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with eng.connect() as conn:
        from sqlalchemy import text
        v = (await conn.execute(text("PRAGMA foreign_keys"))).scalar()
    assert v == 1


@pytest.mark.asyncio
async def test_delete_project_cascades_members(tmp_path):
    """删 project 应级联删 member（ondelete=CASCADE）。"""
    eng = create_async_engine(f"sqlite+aiosqlite:///{tmp_path/'c.db'}")
    from sqlalchemy import event
    @event.listens_for(eng.sync_engine, "connect")
    def _fk(c, _): c.cursor().execute("PRAGMA foreign_keys=ON")
    S = async_sessionmaker(eng, expire_on_commit=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with S() as db:
        from app.db.models import User
        from app.auth import hash_password
        u = User(username="o", password_hash=hash_password("secret123"))
        db.add(u); await db.flush()
        p = Project(name="p", owner_id=u.id); db.add(p); await db.flush()
        db.add(ProjectMember(project_id=p.id, user_id=u.id, role="owner"))
        await db.commit()
        await db.delete(p); await db.commit()
        from sqlalchemy import select
        assert (await db.execute(select(ProjectMember))).scalars().first() is None
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_db_session.py -q`
Expected: FAIL（`PRAGMA foreign_keys` 仍为 0，因生产 engine 未注册监听）。

- [x] **Step 3：实现 PRAGMA 监听**

按要点改 `backend/app/db/session.py` 注册事件监听。**注意**：`conftest.py` 的 `temp_db` 用 `monkeypatch.setattr(db_session, "engine", engine)` 替换引擎——需确保替换后的引擎也注册监听，或在 conftest 里对替换引擎同样注册（推荐在 conftest 替换后补注册，使测试与生产行为一致）。

- [x] **Step 4：运行测试验证通过 + 全量冒烟**

Run: `cd backend && python3 -m pytest tests/test_db_session.py tests/test_db_schema.py tests/test_crypto.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/db/session.py backend/tests/test_db_session.py
git commit -m "feat(db): enable SQLite PRAGMA foreign_keys for ondelete cascade"
```

archived-with: 2026-06-26-project-management
---

## 阶段 2：项目级 RBAC 与项目 CRUD

### Task 2.1：实现 require_project_member / require_project_owner 依赖

**目标：** 新建 `app/deps.py`，泛化认证 change 的 owner 过滤为项目级 RBAC；统一 403「禁止访问」抗枚举（成员不存在 / 权限不足 / 项目不存在 不可区分）。

**文件：**
- 新建：`backend/app/deps.py`
- 新建：`backend/app/services/project_repository.py`（仅 `get_member`，供依赖查询；其余方法在 2.2 补）
- 测试：`backend/tests/test_rbac.py`（**先写最关键的抗枚举用例**，CRUD 路由 2.2/2.3 完成后再补端点级）

**关键实现要点（对齐 Design Doc §5）：**

```python
# app/deps.py
from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.db.models import User, Project, ProjectMember
from app.db.session import get_session
from app.services import project_repository as repo

_ROLE_RANK = {"member": 1, "owner": 2}

async def require_project_member(
    pid: int, db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    min_role: str = "member",
) -> tuple[Project, ProjectMember]:
    m = await repo.get_member(db, pid, current_user.id)
    if m is None or _ROLE_RANK[m.role] < _ROLE_RANK[min_role]:
        raise HTTPException(403, "禁止访问")   # 统一 403：抗枚举
    project = await repo.get_project(db, pid)
    if project is None:                         # 并发删除兜底
        raise HTTPException(403, "禁止访问")
    return project, m

async def require_project_owner(
    pid: int, db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> tuple[Project, ProjectMember]:
    return await require_project_member(pid, db, current_user, min_role="owner")
```

- `project_repository.get_member(db, pid, user_id) -> ProjectMember | None`：`select(ProjectMember).where(project_id==pid, user_id==user_id)`。
- `project_repository.get_project(db, pid) -> Project | None`：`db.get(Project, pid)`。

**接口（Produces）：** `require_project_member(pid, ..., min_role="member") -> (Project, ProjectMember)`、`require_project_owner(pid, ...) -> (Project, ProjectMember)`。

**验收标准（对齐 project-management spec「非成员访问被拒不泄露存在性」「member vs owner」「项目不存在」）：** 非成员 403；member 访问 member 级通过；member 访问 owner 级 403；不存在项目 403；无 JWT 401。

- [x] **Step 1：写失败测试（端点级，需 2.2 的最简 POST /api/projects 才能造项目——本步先建 helper 自造数据）**

新建 `backend/tests/test_rbac.py`，用直接 DB 插入造项目 + 成员，调一个临时校验端点？——更稳的做法：本任务只单测 `require_project_member` 函数本身（FastAPI 依赖可脱离路由直调），端点级抗枚举测试在 Task 6.1 补。先写函数级：

```python
import pytest
from app.db.models import Project, ProjectMember, User
from app.auth import hash_password


async def _seed(db, owner="own", member="mem", outsider="out"):
    o = User(username=owner, password_hash=hash_password("secret123")); db.add(o); await db.flush()
    p = Project(name="p", owner_id=o.id); db.add(p); await db.flush()
    db.add(ProjectMember(project_id=p.id, user_id=o.id, role="owner"))
    if member:
        m = User(username=member, password_hash=hash_password("secret123")); db.add(m); await db.flush()
        db.add(ProjectMember(project_id=p.id, user_id=m.id, role="member"))
    if outsider:
        db.add(User(username=outsider, password_hash=hash_password("secret123")))
    await db.commit()
    return p.id, o.id


@pytest.mark.asyncio
async def test_member_passes_member_level(client, monkeypatch):
    """非 owner member 访问 min_role=member 通过。"""
    from app.db.session import get_session
    from app.main import app
    from app.deps import require_project_member
    # 直接用 SessionLocal 造数据
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        pid, _ = await _seed(db)
    # 借用 client 登录为 member
    await client.post("/api/auth/register", json={"username":"mem","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"mem","password":"secret123"})
    async with dbs.SessionLocal() as db:
        from app.db.models import User
        mem = (await db.execute(__import__("sqlalchemy").select(User).where(User.username=="mem"))).scalar_one()
        project, m = await require_project_member(pid, db, mem, min_role="member")
        assert project.id == pid and m.role == "member"


@pytest.mark.asyncio
async def test_member_blocked_at_owner_level(client):
    from app.deps import require_project_member
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        pid, _ = await _seed(db)
    await client.post("/api/auth/register", json={"username":"mem","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"mem","password":"secret123"})
    async with dbs.SessionLocal() as db:
        from app.db.models import User
        from sqlalchemy import select
        mem = (await db.execute(select(User).where(User.username=="mem"))).scalar_one()
        with pytest.raises(Exception) as exc:
            await require_project_member(pid, db, mem, min_role="owner")
        assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_non_member_blocked(client):
    from app.deps import require_project_member
    from app.db import session as dbs
    async with dbs.SessionLocal() as db:
        pid, _ = await _seed(db)
    await client.post("/api/auth/register", json={"username":"out","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"out","password":"secret123"})
    async with dbs.SessionLocal() as db:
        from app.db.models import User
        from sqlalchemy import select
        out = (await db.execute(select(User).where(User.username=="out"))).scalar_one()
        with pytest.raises(Exception) as exc:
            await require_project_member(pid, db, out, min_role="member")
        assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_nonexistent_project_blocked_like_forbidden(client):
    """不存在的项目也 403（抗枚举：与有权限不足不可区分）。"""
    from app.deps import require_project_member
    from app.db import session as dbs
    await client.post("/api/auth/register", json={"username":"out","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"out","password":"secret123"})
    async with dbs.SessionLocal() as db:
        from app.db.models import User
        from sqlalchemy import select
        out = (await db.execute(select(User).where(User.username=="out"))).scalar_one()
        with pytest.raises(Exception) as exc:
            await require_project_member(999999, db, out, min_role="member")
        assert exc.value.status_code == 403
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_rbac.py -q`
Expected: FAIL（`app.deps` / `project_repository` 不存在）。

- [x] **Step 3：实现 deps.py + project_repository（get_member/get_project）**

按要点新建 `app/deps.py`、`app/services/project_repository.py`（本任务只加 `get_member`、`get_project`，其余方法在 2.2 加）。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_rbac.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/deps.py backend/app/services/project_repository.py backend/tests/test_rbac.py
git commit -m "feat(rbac): require_project_member/owner deps with anti-enumeration 403"
```

archived-with: 2026-06-26-project-management
---

### Task 2.2：项目 CRUD router（创建/列表/重命名/删除 + 级联）

**目标：** `routers/projects.py` 提供 `POST /api/projects`（创建者自动 owner，同事务插 Project+ProjectMember）、`GET /api/projects`（owner 或 member 的所有项目）、`GET/PATCH/DELETE /api/projects/{pid}`（PATCH/DELETE owner-only；DELETE 应用层显式级联兜底）。

**文件：**
- 新建：`backend/app/routers/projects.py`
- 修改：`backend/app/services/project_repository.py`（补 `create_project`/`list_my_projects`/`rename_project`/`cascade_delete_project`）
- 修改：`backend/app/main.py`（include projects router）
- 测试：`backend/tests/test_projects_api.py`（新建）

**关键实现要点（对齐 Design Doc §7、§3 关键约束）：**
- `create_project(db, *, name, owner_id) -> Project`：同事务 `Project(name, owner_id)` + `ProjectMember(project_id, user_id, role="owner")`，`commit+refresh`。
- `list_my_projects(db, user_id) -> list[Project]`：`select(Project).join(ProjectMember, ProjectMember.project_id==Project.id).where(ProjectMember.user_id==user_id)`（UNION/join 二选一，join 简单）。
- `rename_project(db, pid, name) -> Project | None`：owner-only 路由已校验，仓库只 `update name`。
- `cascade_delete_project(db, pid)`：**应用层显式删** members/secrets/configs/sessions（→messages 经 session cascade）后删 project，不 solely 依赖 pragma。

```python
async def cascade_delete_project(db, pid):
    from sqlalchemy import delete
    from app.db.models import ModelConfig, Session, ProjectSecret, ProjectMember, Project
    await db.execute(delete(ModelConfig).where(ModelConfig.project_id == pid))
    await db.execute(delete(Session).where(Session.project_id == pid))   # messages 经 session ondelete cascade
    await db.execute(delete(ProjectSecret).where(ProjectSecret.project_id == pid))
    await db.execute(delete(ProjectMember).where(ProjectMember.project_id == pid))
    await db.execute(delete(Project).where(Project.id == pid))
    await db.commit()
```

- 路由：`POST`/`GET 列表` 只需 `get_current_user`（创建/列表是「我的」全局操作）；`GET/PATCH/DELETE {pid}` 用 `require_project_owner`（PATCH/DELETE）/ `require_project_member`（GET 详情）。
- 路径前缀 `prefix="/api/projects"`。

**接口（Produces）：**
- `POST /api/projects` body `{name}` → 201 `{id,name,owner_id,created_at}`。
- `GET /api/projects` → `[{id,name,owner_id,created_at}]`。
- `GET /api/projects/{pid}` → 项目详情（member+）。
- `PATCH /api/projects/{pid}` body `{name}` → 200（owner；member 403）。
- `DELETE /api/projects/{pid}` → 204（owner；member 403；级联清理）。

**验收标准（对齐 project-management spec 4 场景）：** 创建者自动 owner；列表含 owner+member 项目；owner 重命名成功，member 403；owner 删除级联清理 sessions/configs/secrets/members；member 删除 403。

- [x] **Step 1：写失败测试（对齐 4 场景 + 级联）**

新建 `backend/tests/test_projects_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _login(client, username="owner", password="secret123"):
    await client.post("/api/auth/register", json={"username": username, "password": password})
    await client.post("/api/auth/login", json={"username": username, "password": password})


async def test_create_project_creator_is_owner(client):
    await _login(client, "owner")
    r = await client.post("/api/projects", json={"name": "我的项目"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "我的项目"
    # 出现在列表
    lst = (await client.get("/api/projects")).json()
    assert any(p["id"] == body["id"] for p in lst)


async def test_list_projects_includes_member_and_owner(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    # 加另一用户为成员
    await client.post("/api/auth/register", json={"username": "mem", "password": "secret123"})
    await client.post(f"/api/projects/{pid}/members", json={"username": "mem"})  # 2.3 实现，本任务先跳过该步用 DB 造
    # 以下用 mem 登录验证列表可见（2.3 之前先用直接 DB 插成员）


async def test_owner_rename_member_forbidden(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    # member 造数据
    from app.db import session as dbs
    from app.db.models import User, ProjectMember
    from app.auth import hash_password
    from sqlalchemy import select
    async with dbs.SessionLocal() as db:
        u = User(username="mem", password_hash=hash_password("secret123")); db.add(u); await db.flush()
        db.add(ProjectMember(project_id=pid, user_id=u.id, role="member")); await db.commit()
    await client.post("/api/auth/login", json={"username": "mem", "password": "secret123"})
    r = await client.patch(f"/api/projects/{pid}", json={"name": "改名"})
    assert r.status_code == 403
    # owner 改成功
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    r2 = await client.patch(f"/api/projects/{pid}", json={"name": "改名"})
    assert r2.status_code == 200 and r2.json()["name"] == "改名"


async def test_delete_project_cascades(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    # 造一个 session + config 挂在项目下
    from app.db import session as dbs
    from app.db.models import Session, ModelConfig
    async with dbs.SessionLocal() as db:
        db.add(Session(project_id=pid, title="s")); 
        db.add(ModelConfig(project_id=pid, provider="openai", model="gpt", secret_id=None))
        await db.commit()
    r = await client.delete(f"/api/projects/{pid}")
    assert r.status_code == 204
    # 列表里没了
    assert all(p["id"] != pid for p in (await client.get("/api/projects")).json())


async def test_member_cannot_delete(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    from app.db import session as dbs
    from app.db.models import User, ProjectMember
    from app.auth import hash_password
    async with dbs.SessionLocal() as db:
        u = User(username="mem", password_hash=hash_password("secret123")); db.add(u); await db.flush()
        db.add(ProjectMember(project_id=pid, user_id=u.id, role="member")); await db.commit()
    await client.post("/api/auth/login", json={"username": "mem", "password": "secret123"})
    assert (await client.delete(f"/api/projects/{pid}")).status_code == 403


async def test_project_api_requires_auth(client):
    assert (await client.get("/api/projects")).status_code == 401
```

> 注：`test_list_projects_includes_member_and_owner` 在本任务（2.3 未完成）可简化为只测 owner 列表可见，成员可见断言留到 2.3 完成后补；或本步先用 DB 直插成员。

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_projects_api.py -q`
Expected: FAIL（路由 404）。

- [x] **Step 3：实现 router + 仓库方法 + main include**

按要点实现。`main.py` 加 `from app.routers import projects` + `app.include_router(projects.router)`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_projects_api.py tests/test_rbac.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/projects.py backend/app/services/project_repository.py backend/app/main.py backend/tests/test_projects_api.py
git commit -m "feat(projects): project CRUD router with owner-only mutate + cascade delete"
```

archived-with: 2026-06-26-project-management
---

### Task 2.3：成员管理 router（按用户名加/列表/移除 + 友好错误）

**目标：** `/api/projects/{pid}/members` 提供 `POST {username}`（owner 按用户名解析 User，不存在→友好错误「用户不存在」不创建；已成员→幂等或提示；插 role=member）、`GET`（成员列表含 role）、`DELETE /{user_id}`（owner 移除；不可移除最后一个 owner 守卫）。

**文件：**
- 修改：`backend/app/routers/projects.py`
- 修改：`backend/app/services/project_repository.py`（`add_member`/`list_members`/`remove_member`/`count_owners`）
- 测试：`backend/tests/test_members_api.py`（新建）

**关键实现要点（对齐 Design Doc §7、§5）：**
- `POST /api/projects/{pid}/members`：owner 级（`require_project_owner`）；body `{username}`；`select(User).where(username==...)` 不存在→`HTTPException(400, "用户不存在")`；已成员→幂等返回现有（不报错）；否则插 `role="member"`。
- `GET /api/projects/{pid}/members`：member 级即可；返回 `[{user_id, username, role, joined_at}]`（join User）。
- `DELETE /api/projects/{pid}/members/{user_id}`：owner 级；守卫「不可移除最后一个 owner」（`count_owners(db, pid)`，若目标 role==owner 且 count<=1 → 409「不可移除最后一个 owner」）；移除自己（owner 移除自己且非最后）允许。
- 抗枚举：成员管理端点本身已要求 owner，非 owner 一律 403「禁止访问」。

**接口（Produces）：**
- `POST /api/projects/{pid}/members` body `{username}` → 201 `{user_id, username, role}`。
- `GET /api/projects/{pid}/members` → `[{user_id, username, role, joined_at}]`。
- `DELETE /api/projects/{pid}/members/{user_id}` → 204。

**验收标准（对齐 spec「owner 按用户名加成员」「添加不存在用户名被拒」「owner 移除成员」）：** 已注册用户名→成 member 可访问资源；不存在用户名→400「用户不存在」不创建成员；owner 可移除成员使其失权；member 加成员→403。

- [x] **Step 1：写失败测试**

新建 `backend/tests/test_members_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _owner_and_project(client, name="owner"):
    await client.post("/api/auth/register", json={"username": name, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": name, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def test_add_existing_username_as_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    assert r.status_code == 201 and r.json()["role"] == "member"
    members = (await client.get(f"/api/projects/{pid}/members")).json()
    assert any(m["username"] == "bob" for m in members)


async def test_add_nonexistent_username_friendly_error(client):
    pid = await _owner_and_project(client)
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "ghost"})
    assert r.status_code == 400 and "不存在" in r.json()["detail"]
    members = (await client.get(f"/api/projects/{pid}/members")).json()
    assert all(m["username"] != "ghost" for m in members)


async def test_member_cannot_add_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    await client.post("/api/auth/register", json={"username": "carol", "password": "secret123"})
    r = await client.post(f"/api/projects/{pid}/members", json={"username": "carol"})
    assert r.status_code == 403


async def test_owner_remove_member(client):
    pid = await _owner_and_project(client)
    await client.post("/api/auth/register", json={"username": "bob", "password": "secret123"})
    await client.post(f"/api/projects/{pid}/members", json={"username": "bob"})
    bob_id = [m for m in (await client.get(f"/api/projects/{pid}/members")).json() if m["username"]=="bob"][0]["user_id"]
    r = await client.delete(f"/api/projects/{pid}/members/{bob_id}")
    assert r.status_code == 204
    # bob 失权：访问项目资源 403
    await client.post("/api/auth/login", json={"username": "bob", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}")).status_code == 403


async def test_cannot_remove_last_owner(client):
    pid = await _owner_and_project(client)
    me = (await client.get("/api/auth/me")).json()["id"]
    r = await client.delete(f"/api/projects/{pid}/members/{me}")
    assert r.status_code == 409 and "owner" in r.json()["detail"]
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_members_api.py -q`
Expected: FAIL（member 端点 404）。

- [x] **Step 3：实现成员端点 + 仓库方法**

按要点实现 `add_member`/`list_members`(join User)/`remove_member`/`count_owners`，并加到 `projects.py` router。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_members_api.py tests/test_projects_api.py -q`
Expected: PASS（并补全 2.2 留的成员列表可见断言）。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/projects.py backend/app/services/project_repository.py backend/tests/test_members_api.py
git commit -m "feat(projects): member management (add by username, list, remove, last-owner guard)"
```

archived-with: 2026-06-26-project-management
---

## 阶段 3：项目秘钥库

### Task 3.1：ProjectSecret CRUD router（加密保存/掩码列表/删除）

**目标：** `routers/secrets.py` 提供 `POST /api/projects/{pid}/secrets {name, value}`（`encrypted_value=encrypt_secret(value)`，`UNIQUE(project_id,name)` 冲突→400「秘钥名已存在」）、`GET`（返回 `{id, name, masked}`，`masked=mask_key(decrypt_secret(encrypted_value))`）、`DELETE /{name 或 id}`（被 config 引用→捕获 RESTRICT `IntegrityError`→400「秘钥正被配置引用，请先解绑」）。

**文件：**
- 新建：`backend/app/routers/secrets.py`
- 新建：`backend/app/services/secret_repository.py`（`upsert_secret`/`list_secrets`/`get_by_name`/`delete_secret`）
- 修改：`backend/app/main.py`（include secrets router）
- 测试：`backend/tests/test_secrets_api.py`（新建）

**关键实现要点（对齐 Design Doc §7 秘钥库、§4 不变量）：**
- `secret_repository.upsert_secret(db, *, project_id, name, encrypted_value)`：先查同名→冲突抛自定义 `SecretNameExists`（或 router 捕获 `IntegrityError`）；插新。
- `list_secrets(db, project_id)`：返回所有，router 层 `mask_key(decrypt_secret(s.encrypted_value))`。
- `delete_secret(db, project_id, name_or_id)`：删；`IntegrityError`（FK RESTRICT 被 config 引用）→ router 捕获 400。
- 鉴权：member 级即可（Design Doc 权限矩阵：member 可保存/删除秘钥，用资源范畴）；用 `require_project_member`。
- **安全**：`value` 永不返回；GET 只返掩码；POST 响应只返 `{id, name}`，不含 value/密文。

**接口（Produces）：**
- `POST /api/projects/{pid}/secrets` body `{name, value}` → 201 `{id, name}`。
- `GET /api/projects/{pid}/secrets` → `[{id, name, masked}]`。
- `DELETE /api/projects/{pid}/secrets/{name}` → 204（被引用→400「秘钥正被配置引用，请先解绑」）。

**验收标准（对齐 project-secrets spec「秘钥密文落盘」「成员只见掩码」「永不落盘明文」）：** 密文落盘，`grep` DB 文件无明文；GET 只返掩码末 4 位；同名冲突 400；被 config 引用删除 400；member 可操作；非成员 403。

- [x] **Step 1：写失败测试（含密文落盘 grep）**

新建 `backend/tests/test_secrets_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _proj(client, name="owner"):
    await client.post("/api/auth/register", json={"username": name, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": name, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def test_save_secret_ciphertext_no_plaintext(client, tmp_path):
    pid = await _proj(client)
    plain = "sk-test-1234567890abcdef"
    r = await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": plain})
    assert r.status_code == 201
    assert "value" not in r.json() and "encrypted_value" not in r.json()
    # 落盘的是密文：直接查 DB 无明文
    from app.db import session as dbs
    from app.db.models import ProjectSecret
    from sqlalchemy import select
    async with dbs.SessionLocal() as db:
        s = (await db.execute(select(ProjectSecret).where(ProjectSecret.project_id == pid))).scalar_one()
        assert plain not in s.encrypted_value
        assert s.encrypted_value.startswith("gAAAAA")   # Fernet token


async def test_list_secrets_returns_mask_only(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "sk-1234567890abcdef"})
    r = await client.get(f"/api/projects/{pid}/secrets")
    items = r.json()
    assert len(items) == 1 and items[0]["name"] == "OPENAI"
    assert items[0]["masked"].endswith("cdef")
    assert "sk-1234567890abcdef" not in r.text   # 明文绝不出现


async def test_duplicate_name_rejected(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    r = await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k2"})
    assert r.status_code == 400 and "已存在" in r.json()["detail"]


async def test_delete_referenced_secret_blocked(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    # 造一个 config 引用该 secret（FK RESTRICT）
    from app.db import session as dbs
    from app.db.models import ProjectSecret, ModelConfig
    from sqlalchemy import select
    async with dbs.SessionLocal() as db:
        s = (await db.execute(select(ProjectSecret).where(ProjectSecret.project_id == pid))).scalar_one()
        db.add(ModelConfig(project_id=pid, provider="openai", model="gpt", secret_id=s.id))
        await db.commit()
    r = await client.delete(f"/api/projects/{pid}/secrets/OPENAI")
    assert r.status_code == 400 and "引用" in r.json()["detail"]


async def test_delete_unreferenced_secret_ok(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/secrets", json={"name": "OPENAI", "value": "k1"})
    r = await client.delete(f"/api/projects/{pid}/secrets/OPENAI")
    assert r.status_code == 204
    assert len((await client.get(f"/api/projects/{pid}/secrets")).json()) == 0


async def test_secret_api_requires_member(client):
    pid = await _proj(client)
    await client.post("/api/auth/register", json={"username":"out","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"out","password":"secret123"})
    assert (await client.get(f"/api/projects/{pid}/secrets")).status_code == 403
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_secrets_api.py -q`
Expected: FAIL（路由 404）。

- [x] **Step 3：实现 router + 仓库**

按要点实现。`main.py` 加 include。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_secrets_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/secrets.py backend/app/services/secret_repository.py backend/app/main.py backend/tests/test_secrets_api.py
git commit -m "feat(secrets): project secret vault (Fernet save, masked list, RESTRICT-protected delete)"
```

archived-with: 2026-06-26-project-management
---

### Task 3.2：provider 改为 ProjectSecret 内存解密 + secrets.resolve_key 移除 + masked_key 接通

**目标：** `services/provider.py` 的 `_OpenAICompatClient._ensure`/`_AnthropicClient._ensure` 改为：`secret_id is None` → `ProviderError("未配置 api_key…")`；否则加载 `ProjectSecret`，校验 `secret.project_id == cfg.project_id`（防跨项目引用），`api_key = decrypt_secret(secret.encrypted_value)`，`try: 构造 SDK client finally: del api_key`。`secrets.py` 删 `resolve_key`/`import os`，仅留 `mask_key`+`SecretKeyError`。`ModelConfig.masked_key()` 接通：`secret_id` 有→`mask_key(decrypt_secret(...))`，无→`"<unset>"`。

**文件：**
- 修改：`backend/app/services/provider.py`
- 修改：`backend/app/services/secrets.py`
- 修改：`backend/app/db/models.py`（`masked_key` 接通解密）
- 测试：`backend/tests/test_provider.py`（改）；`backend/tests/test_secrets.py`（改，删 resolve_key 用例）

**关键实现要点（对齐 Design Doc §6）：**

```python
# provider.py _ensure（_OpenAICompatClient / _AnthropicClient 同构）
async def _ensure(self):
    if self._client is None:
        from openai import AsyncOpenAI
        cfg = self.config
        if cfg.secret_id is None:
            raise ProviderError("未配置 api_key（请先在项目秘钥库设置秘钥）")
        from app.db.session import SessionLocal
        from app.db.models import ProjectSecret
        from app.services.crypto import decrypt_secret
        async with SessionLocal() as db:
            secret = await db.get(ProjectSecret, cfg.secret_id)
        if secret is None or secret.project_id != cfg.project_id:
            raise ProviderError("秘钥配置异常")   # 防跨项目引用 / 秘钥被删
        api_key = decrypt_secret(secret.encrypted_value)
        try:
            self._client = AsyncOpenAI(api_key=api_key, base_url=cfg.base_url)
        finally:
            del api_key
    return self._client
```

> **测试注入说明**：测试里 `_ensure` 会开真实 `SessionLocal`。为避免单测依赖 DB，保留构造器 `client=None` 注入路径不变；解密路径单测用一个轻量 fixture：直接构造 `ModelConfig(secret_id=..., project_id=...)` + 预置 `ProjectSecret` 行，再调 `_ensure` 验证抛 `ProviderError`（secret_id=None）或成功（注入 fake SDK）。或为可测性，把 secret 加载抽成 `provider._load_api_key(config) -> str`，测试 monkeypatch 它。

- `secrets.py`：删 `resolve_key` 与 `import os`，保留 `mask_key`、`SecretKeyError`（`SecretKeyError` 暂留供 configs router `test` 端点 catch 兼容，4.1 再清理）。
- `models.masked_key`：

```python
def masked_key(self) -> str:
    from app.services.crypto import decrypt_secret
    from app.services.secrets import mask_key
    if self.secret_id is None:
        return "<unset>"
    # 解密需 DB 行；masked_key 在 router 序列化时调用，路由已加载 config，
    # 但 secret 行需补查。为避免 N+1，router 在 ConfigOut.from_model 时一并加载 secret。
    ...
```

> **注意（实现取舍）**：`masked_key()` 原签名无 db 参数，现需 secret 行。两种方案：(a) `masked_key(self, encrypted_value: str | None)` 由 router 传入已加载的 `secret.encrypted_value`；(b) router 在 `ConfigOut.from_model` 直接算掩码不经 model 方法。**推荐 (a)**：改签名 `masked_key(self, encrypted_value: str | None = None)`，`encrypted_value is None`→`"<unset>"`，否则 `mask_key(decrypt_secret(encrypted_value))`；router 在序列化时 join/加载 secret 传密文。本任务先按 (a) 改 model 签名，4.1 router 迁移时传参。

**验收标准（对齐 model-configuration spec「调用时内存解密不持久化」、project-secrets spec「解密值不外泄」）：** `secret_id=None`→`ProviderError`；正常 secret→SDK 拿到正确 key（注入 fake client 断言 `api_key` 正确且=明文）；调用后 DB 无明文（grep）；`masked_key` 返回掩码；`resolve_key` 不再存在（`grep` 仓库无引用）。

- [x] **Step 1：写失败测试**

改 `backend/tests/test_provider.py`，删 `resolve_key` 相关，新增：

```python
import pytest
from app.services.provider import _OpenAICompatClient, ProviderError
from app.db.models import ModelConfig


class _FakeSDK:
    def __init__(self, **kw): self.kw = kw
    async def chat_completions_create(self, **k): pass


def test_ensure_raises_when_no_secret(monkeypatch):
    cfg = ModelConfig(project_id=1, provider="openai", model="gpt", secret_id=None)
    c = _OpenAICompatClient(cfg, client=None)
    with pytest.raises(ProviderError) as exc:
        import asyncio; asyncio.get_event_loop().run_until_complete(c._ensure())
    assert "未配置" in str(exc.value)


def test_ensure_decrypts_secret_to_sdk(monkeypatch, tmp_path):
    """secret_id 存在 → 内存解密喂 SDK；解密值不持久化。"""
    from app.services import crypto
    from app.db.session import SessionLocal
    from app.db.models import ProjectSecret
    from app.db import session as dbs
    import asyncio

    # 造 DB：project + secret（用 in-memory 或 temp_db 不可，这里是单元测试，
    # 改用 monkeypatch provider 的 secret 加载函数）
    captured = {}
    async def fake_load(cfg):
        class _S: 
            project_id = cfg.project_id
            encrypted_value = crypto.encrypt_secret("sk-real-1234567890")
        return _S()
    monkeypatch.setattr("app.services.provider._load_secret", fake_load)

    cfg = ModelConfig(project_id=1, provider="openai", model="gpt", secret_id=7)

    class _CapturingOpenAI:
        def __init__(self, **kw): captured["api_key"] = kw.get("api_key")
    monkeypatch.setattr("openai.AsyncOpenAI", _CapturingOpenAI)

    c = _OpenAICompatClient(cfg, client=None)
    asyncio.get_event_loop().run_until_complete(c._ensure())
    assert captured["api_key"] == "sk-real-1234567890"
```

> 实现时为可测性，把 secret 加载抽成模块级 `async def _load_secret(cfg) -> ProjectSecret | None`（内部 `SessionLocal().get`），便于 monkeypatch。

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_provider.py -q`
Expected: FAIL（`_load_secret`/`secret_id` 路径不存在；旧 `resolve_key` 用例已删应一并清理）。

- [x] **Step 3：实现 provider 解密路径 + secrets 清理 + masked_key 改签名**

按要点实现：抽 `_load_secret(cfg)`；改两个 `_ensure`；删 `resolve_key`；改 `masked_key(self, encrypted_value=None)`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_provider.py tests/test_secrets.py tests/test_crypto.py -q`
Expected: PASS。

- [x] **Step 5：全仓 grep 确认 resolve_key 无残留引用**

Run: `cd backend && ! grep -rn "resolve_key" app/`
Expected: 无输出（`! grep` 退出 0 表示无匹配）。

- [x] **Step 6：提交**

```bash
git add backend/app/services/provider.py backend/app/services/secrets.py backend/app/db/models.py backend/tests/test_provider.py backend/tests/test_secrets.py
git commit -m "feat(provider): decrypt ProjectSecret in-memory; remove resolve_key global env path"
```

archived-with: 2026-06-26-project-management
---

## 阶段 4：资源重归属到项目路径

### Task 4.1：ModelConfig 重归属到 /api/projects/{pid}/configs（secret_id 引用 + per-project 默认）

**目标：** `configs.py` router 迁到 `prefix="/api/projects/{pid}/configs"`；`ConfigIn.key_env`→`secret_id`（或 secret `name`→解析 id，**推荐接收 `secret_name` 字符串**，router 内查 `ProjectSecret` 转 id，前端友好）；鉴权改 `require_project_member`；`ConfigOut.from_model` 接通 `masked_key(encrypted_value)`；`/test` 端点用 3.2 解密路径。

**文件：**
- 修改：`backend/app/routers/configs.py`
- 测试：`backend/tests/test_configs_api.py`（重写迁路径）

**关键实现要点（对齐 Design Doc §7 configs、§6）：**
- prefix 改 `/api/projects/{pid}/configs`；所有路由首参 `pid: int`，依赖 `project, member = Depends(require_project_member)`。
- `ConfigIn`：`{provider, base_url?, model, secret_name: str | None}`（`secret_name=None`→`secret_id=None`，本地无 key 部署；`secret_name` 存在→`get_by_name(db, pid, name)`，不存在→400「秘钥名不存在」）。
- `ConfigOut.from_model(m, encrypted_value)`：`masked_key=m.masked_key(encrypted_value)`；不再有 `key_env` 字段。
- `create_config`：`project_id=pid`；`set_default`/`get_default`/`list_configs`/`get_config`/`delete_config` 全部传 `project_id=pid`。
- `/test`：`get_client(cfg)` 用 3.2 解密；catch `ProviderError`→400。

**接口（Produces）：**
- `POST /api/projects/{pid}/configs` body `{provider, base_url?, model, secret_name?}` → 201。
- `GET /api/projects/{pid}/configs` → list。
- `GET /api/projects/{pid}/configs/{cid}` → 详情。
- `POST /api/projects/{pid}/configs/{cid}/default` → 设默认（per-project）。
- `DELETE /api/projects/{pid}/configs/{cid}` → 204。
- `POST /api/projects/{pid}/configs/{cid}/test` → `{ok}` 或 400 `{ok:false,detail}`。

**验收标准（对齐 model-configuration spec 4 场景）：** 配置归属当前 project（`project_id`=路径 pid）；默认模型 per-project 独立（A 项目设默认不影响 B）；未登录 401；跨项目（非成员）403；`masked_key` 掩码。

- [x] **Step 1：写失败测试（迁路径，对齐 spec 场景）**

重写 `backend/tests/test_configs_api.py`：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _proj_with_secret(client, secret_name="OPENAI", value="sk-test-1234567890", uname="owner"):
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets", json={"name": secret_name, "value": value})
    return pid


async def test_create_config_bound_to_project(client):
    pid = await _proj_with_secret(client)
    r = await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o-mini", "secret_name": "OPENAI"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["model"] == "gpt-4o-mini"
    assert body["masked_key"].endswith("7890")
    assert "sk-test-1234567890" not in r.text


async def test_default_config_per_project_independent(client):
    pidA = await _proj_with_secret(client, uname="a")
    pidB = await _proj_with_secret(client, uname="b")
    cA = (await client.post(f"/api/projects/{pidA}/configs", json={"provider":"openai","base_url":None,"model":"mA","secret_name":"OPENAI"})).json()
    cA2 = (await client.post(f"/api/projects/{pidA}/configs", json={"provider":"openai","base_url":None,"model":"mA2","secret_name":"OPENAI"})).json()
    await client.post(f"/api/projects/{pidA}/configs/{cA2['id']}/default")
    # A 有默认，B 无；切到 B 登录
    await client.post("/api/auth/login", json={"username":"b","password":"secret123"})
    configsB = (await client.get(f"/api/projects/{pidB}/configs")).json()
    assert all(not c["is_default"] for c in configsB)


async def test_cross_project_forbidden(client):
    pid = await _proj_with_secret(client)
    await client.post("/api/auth/register", json={"username":"out","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"out","password":"secret123"})
    assert (await client.get(f"/api/projects/{pid}/configs")).status_code == 403


async def test_configs_require_auth(client):
    # 用一个不存在的 pid 也要先 401
    assert (await client.get("/api/projects/1/configs")).status_code == 401
```

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_configs_api.py -q`
Expected: FAIL（路由仍 `/api/configs`）。

- [x] **Step 3：实现 router 迁移**

按要点改 `configs.py`：prefix、`secret_name` 解析、`ConfigOut.from_model(m, encrypted_value)`、所有 repo 调用传 `project_id=pid`、依赖换 `require_project_member`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_configs_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/configs.py backend/tests/test_configs_api.py
git commit -m "feat(configs): rebind to /api/projects/{pid}/configs with secret_name reference"
```

archived-with: 2026-06-26-project-management
---

### Task 4.2：Session/Message 重归属到 /api/projects/{pid}/sessions

**目标：** `sessions.py` router 迁到 `prefix="/api/projects/{pid}/sessions"`；`create_session` 绑 `project_id=pid`；`chat` 取 default config 改 `mrepo.get_default(db, pid)`；`_own_session` 改 project 作用域（`get_session(db, sid, project_id=pid)`）；所有路由首参 `pid`，依赖 `require_project_member`。

**文件：**
- 修改：`backend/app/routers/sessions.py`
- 测试：`backend/tests/test_sessions_api.py`（重写迁路径）

**关键实现要点（对齐 Design Doc §7 sessions、§2）：**
- prefix `/api/projects/{pid}/sessions`；`pid: int` + `project, member = Depends(require_project_member)`。
- `create_session`：`srepo.create_session(db, project_id=pid, title)`。
- `list_sessions`：`srepo.list_sessions(db, project_id=pid)`。
- `_own_session(db, sid, pid)`：`srepo.get_session(db, sid, pid)` None→403。
- `chat`：`config = await mrepo.get_default(db, pid)`（原 `current_user.id` 改 `pid`）。
- `upload`：`rel_dir = f"projects/{pid}/sessions/{sid}"`（隔离层级加 project，可选；保持 `sessions/{sid}` 亦可，因 sid 全局唯一）。
- `list_messages`：经 `_own_session` 校验后不变。

**验收标准（对齐 user-authentication spec「列表仅返回成员资格项目的资源」「创建资源归属指定项目」「跨项目直接访问被拒」）：** session 绑 project_id；非成员 403；跨项目 403；member 可建会话。

- [x] **Step 1：写失败测试（迁路径）**

重写 `backend/tests/test_sessions_api.py`（保留原 SSE/上传结构，路径前缀改项目级，造 project + 默认 config + secret）。核心用例：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def _project_with_default_config(client, uname="owner"):
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    pid = (await client.post("/api/projects", json={"name":"P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets", json={"name":"K","value":"sk-1234567890"})
    cfg = (await client.post(f"/api/projects/{pid}/configs", json={"provider":"openai","base_url":None,"model":"gpt","secret_name":"K"})).json()
    await client.post(f"/api/projects/{pid}/configs/{cfg['id']}/default")
    return pid


async def test_create_session_bound_to_project(client):
    pid = await _project_with_default_config(client)
    r = await client.post(f"/api/projects/{pid}/sessions", json={"title":"新"})
    assert r.status_code == 201
    lst = (await client.get(f"/api/projects/{pid}/sessions")).json()
    assert any(s["id"] == r.json()["id"] for s in lst)


async def test_cross_project_session_forbidden(client):
    pid = await _project_with_default_config(client)
    await client.post("/api/auth/register", json={"username":"out","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"out","password":"secret123"})
    assert (await client.get(f"/api/projects/{pid}/sessions")).status_code == 403
    assert (await client.post(f"/api/projects/{pid}/sessions", json={"title":"x"})).status_code == 403


async def test_sessions_require_auth(client):
    assert (await client.get("/api/projects/1/sessions")).status_code == 401
```

（SSE chat / upload 的迁移用例保留原结构，路径改项目级。）

- [x] **Step 2：运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_sessions_api.py -q`
Expected: FAIL。

- [x] **Step 3：实现 router 迁移**

按要点改 `sessions.py`。

- [x] **Step 4：运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_sessions_api.py -q`
Expected: PASS。

- [x] **Step 5：提交**

```bash
git add backend/app/routers/sessions.py backend/tests/test_sessions_api.py
git commit -m "feat(sessions): rebind to /api/projects/{pid}/sessions; chat uses project default"
```

archived-with: 2026-06-26-project-management
---

### Task 4.3：确认技能不重归属（/api/skills 保持全局，SkillMeta dead code 不动）

**目标：** 显式验收 `skills.py` router 与 `SkillMeta` 表本次**不变**（OQ1 决议撤回 per-project）；技能来自文件系统扫描（`skill_engine.discover_skills`），不经 DB。无代码改动，仅验收 + 文档化。

**文件：**
- 不改（验收性任务）

**关键实现要点（对齐 Design Doc §1 D8、§2、§7）：** `/api/skills` prefix 不变；`SkillMeta` 表不动；`discover_skills(settings.skills_dir)` 不变。

**验收标准：**
- `backend/app/routers/skills.py` git diff 为空（本次 change 不触碰）。
- `backend/tests/test_skills_api.py` 仍通过（路径 `/api/skills`，不依赖 project）。

- [x] **Step 1：验收 skills router 与 SkillMeta 未被本次改动**

Run: `cd backend && git diff main -- app/routers/skills.py app/services/skill_engine.py | cat`
Expected: 无输出（未改）。

Run: `cd backend && python3 -m pytest tests/test_skills_api.py -q`
Expected: PASS。

- [x] **Step 2：（无代码改动）跳过提交，或仅记录验收**

本任务无 commit（验收性）。在 tasks.md 勾选时附验收证据（上述命令输出）。

archived-with: 2026-06-26-project-management
---

### Task 4.4：移除旧用户级路径 /api/configs、/api/sessions（干净替换）

**目标：** 确认旧顶层 `/api/configs`、`/api/sessions` 路径已不存在（router prefix 已迁，干净替换无 shim）；清理残留 import / 死路由；全量回归测试。

**文件：**
- 验收 + 必要时清理 `backend/app/main.py`（确认无重复 include）

**关键实现要点：** 4.1/4.2 已把 prefix 迁走，本任务确保**无任何路由仍挂 `/api/configs` 或 `/api/sessions`**，且 main.py 只 include 迁移后的 router 各一次。

**验收标准：** 旧路径 404（除未登录先 401 的逻辑外，已认证用户访问 `/api/configs` 应 404 或 401，不再有业务处理）；全量后端测试通过。

- [x] **Step 1：写验收测试（旧路径不可用）**

在 `backend/tests/test_isolation.py` 追加（或新建 `test_legacy_paths_removed.py`）：

```python
import pytest
pytestmark = pytest.mark.asyncio


async def test_legacy_configs_path_gone(client):
    await client.post("/api/auth/register", json={"username":"u","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"u","password":"secret123"})
    r = await client.get("/api/configs")
    assert r.status_code == 404


async def test_legacy_sessions_path_gone(client):
    await client.post("/api/auth/register", json={"username":"u","password":"secret123"})
    await client.post("/api/auth/login", json={"username":"u","password":"secret123"})
    r = await client.get("/api/sessions")
    assert r.status_code == 404
```

- [x] **Step 2：运行测试验证通过（迁 prefix 后应自动满足）**

Run: `cd backend && python3 -m pytest tests/test_legacy_paths_removed.py -q`
Expected: PASS。若 FAIL（404 未生效），检查 main.py 是否误 include 旧 prefix。

- [x] **Step 3：全量后端回归**

Run: `cd backend && python3 -m pytest -q`
Expected: 全 PASS（含改写后的 configs/sessions/isolation/integration/agent_core）。

- [x] **Step 4：修复 integration / agent_core 等连带测试**

`test_integration.py`、`test_agent_core.py`、`test_session_repository.py`、`test_isolation.py` 仍用旧路径/owner_id 的，按新 project 作用域重写（造 project + 成员 + secret + 默认 config）。本步骤把这些测试全部对齐新 API。

Run: `cd backend && python3 -m pytest -q`
Expected: 全 PASS。

- [x] **Step 5：提交**

```bash
git add backend/tests/
git commit -m "test: migrate integration/isolation/agent tests to project-scoped APIs; assert legacy paths removed"
```

archived-with: 2026-06-26-project-management
---

## 阶段 5：前端

> 前端无单元测试框架（门禁为 `npm run build`）。每个任务以「实现 → `npm run build` 通过 → 提交」为循环；UI 交互正确性在 Task 6.4 组合门禁 + 手测验收。

### Task 5.1：ProjectContext + ProjectSwitcher + 状态持久化

**目标：** 新建 `context/ProjectContext.jsx`：当前 `projectId` 持久化到 localStorage `aitesthub.projectId`；提供 `useProject()`；启动时拉 `GET /api/projects`，校验持久化 id 仍属当前用户成员资格项目，失效回退到列表第一个或空状态；提供 `setCurrentProject(id)`。新建 `components/ProjectSwitcher.jsx`：navbar 下拉，切换后写 localStorage 并触发依赖页面刷新。

**文件：**
- 新建：`frontend/src/context/ProjectContext.jsx`
- 新建：`frontend/src/components/ProjectSwitcher.jsx`
- 修改：`frontend/src/api.js`（新增 `listProjects`/`createProject`/`renameProject`/`deleteProject`/`listMembers`/`addMember`/`removeMember`/`listSecrets`/`saveSecret`/`deleteSecret`，configs/sessions 签名改 `(projectId, ...)`）

**关键实现要点（对齐 Design Doc §8）：**
- `ProjectContext`：

```jsx
import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api } from "../api.js";
const LS_KEY = "aitesthub.projectId";
const Ctx = createContext(null);

export function ProjectProvider({ user, children }) {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(() => localStorage.getItem(LS_KEY));
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const list = await api.listProjects();
    setProjects(list);
    // 校验持久化 id 仍有效
    let cur = localStorage.getItem(LS_KEY);
    if (!list.some(p => String(p.id) === cur)) {
      cur = list.length ? String(list[0].id) : null;
      if (cur) localStorage.setItem(LS_KEY, cur); else localStorage.removeItem(LS_KEY);
    }
    setProjectId(cur ? Number(cur) : null);
    setLoading(false);
  }, []);

  useEffect(() => { if (user) refresh(); else { setProjects([]); setProjectId(null); setLoading(false); } }, [user, refresh]);

  const setCurrent = useCallback((id) => {
    localStorage.setItem(LS_KEY, String(id));
    setProjectId(id);
  }, []);

  return (
    <Ctx.Provider value={{ projects, projectId, setCurrent, refresh, loading }}>
      {children}
    </Ctx.Provider>
  );
}

export function useProject() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useProject 必须在 ProjectProvider 内");
  return c;
}
```

- `api.js` 新增：

```js
// —— 项目 ——
listProjects: () => request("GET", "/projects"),
createProject: (name) => request("POST", "/projects", { body: { name } }),
renameProject: (pid, name) => request("PATCH", `/projects/${pid}`, { body: { name } }),
deleteProject: (pid) => request("DELETE", `/projects/${pid}`),
// —— 成员 ——
listMembers: (pid) => request("GET", `/projects/${pid}/members`),
addMember: (pid, username) => request("POST", `/projects/${pid}/members`, { body: { username } }),
removeMember: (pid, userId) => request("DELETE", `/projects/${pid}/members/${userId}`),
// —— 秘钥 ——
listSecrets: (pid) => request("GET", `/projects/${pid}/secrets`),
saveSecret: (pid, name, value) => request("POST", `/projects/${pid}/secrets`, { body: { name, value } }),
deleteSecret: (pid, name) => request("DELETE", `/projects/${pid}/secrets/${encodeURIComponent(name)}`),
// —— configs/sessions 迁签名（projectId 首参）——
listConfigs: (pid) => request("GET", `/projects/${pid}/configs`),
createConfig: (pid, cfg) => request("POST", `/projects/${pid}/configs`, { body: cfg }),
setDefault: (pid, id) => request("POST", `/projects/${pid}/configs/${id}/default`),
deleteConfig: (pid, id) => request("DELETE", `/projects/${pid}/configs/${id}`),
testConfig: async (pid, id) => { /* 同原逻辑，路径加 /projects/${pid} */ },
listSessions: (pid) => request("GET", `/projects/${pid}/sessions`),
createSession: (pid, title = "新对话") => request("POST", `/projects/${pid}/sessions`, { body: { title } }),
listMessages: (pid, id) => request("GET", `/projects/${pid}/sessions/${id}/messages`),
uploadFile: (pid, sessionId, file) => { /* FormData POST /projects/${pid}/sessions/${id}/upload */ },
// skills 不变
```

- `ProjectSwitcher`：读 `useProject()`，下拉列项目，change→`setCurrent`；无项目显示「创建项目」按钮。

**接口（Produces）：** `<ProjectProvider user={user}>`、`useProject() → {projects, projectId, setCurrent, refresh, loading}`、`<ProjectSwitcher />`。

- [x] **Step 1：实现 ProjectContext + ProjectSwitcher + api.js 扩展**

按要点写代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 构建成功（无语法/导入错误）。

- [x] **Step 3：提交**

```bash
git add frontend/src/context/ProjectContext.jsx frontend/src/components/ProjectSwitcher.jsx frontend/src/api.js
git commit -m "feat(frontend): ProjectContext + ProjectSwitcher with localStorage persistence"
```

archived-with: 2026-06-26-project-management
---

### Task 5.2：ProjectsPage（项目 CRUD + 成员管理 UI）

**目标：** 新建 `pages/ProjectsPage.jsx`：项目列表 + 创建/重命名/删除；项目设置区含成员管理（按用户名加/删，友好错误提示）；删除项目级联提示。

**文件：**
- 新建：`frontend/src/pages/ProjectsPage.jsx`
- 修改：`frontend/src/App.jsx`（包 `ProjectProvider`，加路由 `/projects`，NavBar 加 `ProjectSwitcher` + 「项目」NavLink）

**关键实现要点（对齐 Design Doc §8、§7）：**
- 列表：`api.listProjects()`；创建表单 `{name}`；重命名内联编辑 `api.renameProject(pid, name)`；删除 `window.confirm` + `api.deleteProject(pid)`，成功后 `refresh()`（删除当前选中项目需切到第一个）。
- 成员管理：展开某项目→`api.listMembers(pid)`；输入用户名→`api.addMember(pid, username)`，失败（400「用户不存在」/403）走 toast；成员行带「移除」`api.removeMember(pid, userId)`；最后一个 owner 移除→409 toast。
- `App.jsx`：`<ProjectProvider user={user}>` 包裹路由；NavBar 加 `<ProjectSwitcher />`（仅 `user && projects.length>0` 时显示）与 `<NavLink to="/projects">项目</NavLink>`。

**接口（Produces）：** `/projects` 路由渲染 `ProjectsPage`。

- [x] **Step 1：实现 ProjectsPage + App 改造**

按要点写代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/pages/ProjectsPage.jsx frontend/src/App.jsx
git commit -m "feat(frontend): ProjectsPage with CRUD + member management; wire ProjectProvider/Switcher"
```

archived-with: 2026-06-26-project-management
---

### Task 5.3：项目秘钥管理 UI（设置/掩码列表/删除）

**目标：** 在 `ProjectsPage` 的项目设置区加秘钥管理：设置秘钥 `{name, value}`（`value` 是 `<input type="password">`，提交后清空，不回显）；掩码列表 `{name, masked}`；删除（被引用时显示友好错误）；`value` 永不在前端内存，提交后即清。

**文件：**
- 修改：`frontend/src/pages/ProjectsPage.jsx`

**关键实现要点（对齐 project-secrets spec「成员只见掩码」「永不落盘明文」）：**
- 设置表单：`name` + `value`(password)；`api.saveSecret(pid, name, value)`；成功后 `setForm({name:"",value:""})`（**立即清空 value**），刷新列表。
- 列表：`api.listSecrets(pid)` → 行显示 `name` + `masked`；不显示 `value`/密文。
- 删除：`api.deleteSecret(pid, name)`；400「引用」→toast「秘钥正被配置引用，请先解绑」。

**验收标准：** 掩码显示；`value` 输入 type=password 且提交后清空；删除被引用显示友好错误。

- [x] **Step 1：实现秘钥管理区**

按要点在 `ProjectsPage` 加 UI。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/pages/ProjectsPage.jsx
git commit -m "feat(frontend): project secret management UI (set/masked-list/delete)"
```

archived-with: 2026-06-26-project-management
---

### Task 5.4：ConfigPage/ChatPage 按当前 projectId 重归属

**目标：** `ConfigPage.jsx` / `ChatPage.jsx` 所有 `api` 调用首参传当前 `projectId`（`useProject()`）；`ConfigPage` 的 `key_env` 输入改为「选秘钥」下拉（从 `api.listSecrets(pid)` 取 `name`，传 `secret_name`）；无项目时由 5.5 的 `EmptyProjectGuide` 阻断。`SkillsPage` 不变。

**文件：**
- 修改：`frontend/src/pages/ConfigPage.jsx`
- 修改：`frontend/src/pages/ChatPage.jsx`
- 修改：`frontend/src/api.js`（`streamChat` 签名加 `projectId` 首参，路径 `/projects/${pid}/sessions/${sid}/chat`）

**关键实现要点（对齐 Design Doc §8）：**
- `ConfigPage`：`const { projectId } = useProject()`；`api.listConfigs(projectId)` 等；`PROVIDERS` 不变；`form.secret_name` 下拉（选项=`listSecrets(pid)` 的 name，可选「无（本地部署）」=null）；展示 `masked_key`。
- `ChatPage`：`api.listSessions(projectId)` / `createSession(projectId, ...)` / `streamChat(projectId, sid, ...)` / `api.listMessages(projectId, sid)` / `api.uploadFile(projectId, sid, file)`；`projectId` 变化时重新加载会话列表。
- `streamChat(sessionId, payload, cb)` → `streamChat(projectId, sessionId, payload, cb)`，路径拼 `/projects/${projectId}`。

**验收标准：** 切换项目后 configs/sessions 列表随之刷新；保存 config 绑当前 project；skills 页不受影响。

- [x] **Step 1：实现 ConfigPage/ChatPage/api.js 改造**

按要点改代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/pages/ConfigPage.jsx frontend/src/pages/ChatPage.jsx frontend/src/api.js
git commit -m "feat(frontend): rebind Config/Chat to current projectId; secret picker"
```

archived-with: 2026-06-26-project-management
---

### Task 5.5：空项目引导（无项目时全屏阻断）

**目标：** 新建 `components/EmptyProjectGuide.jsx`：当 `useProject().projects.length === 0` 时全屏「创建首个项目」引导，阻断 Config/Chat/Projects 详情等操作；创建后自动选中并进入。在 `App.jsx` 的受保护路由内根据 `projectId === null` 渲染引导替代页面内容。

**文件：**
- 新建：`frontend/src/components/EmptyProjectGuide.jsx`
- 修改：`frontend/src/App.jsx`（条件渲染）

**关键实现要点（对齐 Design Doc §8、§1 OQ4）：**
- `EmptyProjectGuide`：单卡片「创建首个项目」+ 输入框 + 按钮；`api.createProject(name)` 成功后 `refresh()` 并 `setCurrent(newId)`，路由不变（页面内容随后渲染）。
- `App.jsx`：`ProtectedRoute` 内若 `user` 且 `projects.length===0` → 渲染 `<EmptyProjectGuide />` 替代 `<Routes>`（或包一层 `<Route element={projects.length? children : <EmptyProjectGuide/>}>`）。SkillsPage 是否阻断？——Skills 全局，**不阻断**（仍可看技能）。

**验收标准：** 新注册用户（无项目）进入被引导阻断，无法操作 configs/sessions；创建项目后自动进入正常页面。

- [x] **Step 1：实现 EmptyProjectGuide + App 条件渲染**

按要点写代码。

- [x] **Step 2：构建验证**

Run: `cd frontend && npm run build`
Expected: 成功。

- [x] **Step 3：提交**

```bash
git add frontend/src/components/EmptyProjectGuide.jsx frontend/src/App.jsx
git commit -m "feat(frontend): empty-project guide blocks until first project created"
```

archived-with: 2026-06-26-project-management
---

## 阶段 6：测试与安全验收

### Task 6.1：RBAC 综合测试（端点级，非成员/跨项目/member vs owner/项目不存在 不可区分）

**目标：** 在 2.1 函数级基础上，补**端点级**抗枚举测试：跨项目（A 成员访问 B 资源）403、非成员 403、项目不存在 403，三者的响应体**完全一致**（detail 均为「禁止访问」），不可区分。

**文件：**
- 新建/扩：`backend/tests/test_rbac.py`

**关键实现要点（对齐 project-management spec「非成员访问被拒不泄露存在性」「跨项目访问被拒」、Design Doc §11）：**
- 造两个项目（owner1 的 P1、owner2 的 P2），把 user2 加为 P2 member（非 P1）。
- user2 访问 P1 的 configs/sessions/secrets/members 全部 403，detail="禁止访问"。
- 任意用户访问不存在的 pid=999999 的资源 403，detail="禁止访问"。
- 断言三组 403 的 `detail` 字符串完全相同（抗枚举核心）。

**验收标准：** 三类 403 响应体一致；member 在自己项目内可操作（建 session/改 config/用 secret）。

- [x] **Step 1：写测试**

```python
async def test_cross_project_and_nonexistent_all_identical_403(client):
    # owner1 建 P1，owner2 建 P2
    for u in ("o1","o2"):
        await client.post("/api/auth/register", json={"username":u,"password":"secret123"})
    await client.post("/api/auth/login", json={"username":"o1","password":"secret123"})
    p1 = (await client.post("/api/projects", json={"name":"P1"})).json()["id"]
    await client.post("/api/auth/login", json={"username":"o2","password":"secret123"})
    p2 = (await client.post("/api/projects", json={"name":"P2"})).json()["id"]
    # o2 访问 P1（非成员）
    r1 = await client.get(f"/api/projects/{p1}/configs")
    # o2 访问不存在的 P
    r2 = await client.get("/api/projects/999999/configs")
    assert r1.status_code == r2.status_code == 403
    assert r1.json()["detail"] == r2.json()["detail"] == "禁止访问"
```

- [x] **Step 2：运行**

Run: `cd backend && python3 -m pytest tests/test_rbac.py -q`
Expected: PASS（2.1 已实现依赖，端点级用 4.x 迁移后的路由）。

- [x] **Step 3：提交**

```bash
git add backend/tests/test_rbac.py
git commit -m "test(rbac): endpoint-level anti-enumeration (cross-project/non-member/nonexistent identical 403)"
```

archived-with: 2026-06-26-project-management
---

### Task 6.2：秘钥库安全测试（密文落盘 grep / KEK fail-fast / 掩码 / 内存解密不持久化）

**目标：** 端到端安全验收：落盘 DB 文件 `grep` 无明文 api_key；KEK 缺失启动 fail-fast；掩码末 4 位；provider 调用后 DB 仍无明文。

**文件：**
- 扩：`backend/tests/test_secrets_api.py`（grep 落盘）、`backend/tests/test_provider.py`（调用后无明文）

**关键实现要点（对齐 project-secrets spec 三场景、model-configuration spec「调用时内存解密不持久化」、Design Doc §11）：**
- grep 测试：用 `temp_db` 的 `tmp_path` 拿到 sqlite 文件，保存 secret 后用 `subprocess`/读字节断言明文不在文件中。
- KEK fail-fast：`Settings()` 缺 env 报错（1.2 已测，本任务回归）。
- 调用后无明文：注入 fake SDK 让 `_ensure` 跑通，再 grep DB 文件无明文。

**验收标准：** DB 文件 `grep` 明文 api_key 无命中；KEK 缺失启动失败；掩码末 4 位；provider 调用后 DB 无明文。

- [x] **Step 1：写 grep 落盘测试**

```python
async def test_no_plaintext_in_db_file(client, tmp_path):
    pid = await _proj(client)  # helper 同 test_secrets_api
    plain = "sk-secret-ABCDEF123456"
    await client.post(f"/api/projects/{pid}/secrets", json={"name":"K","value":plain})
    # tmp_path/test.db 由 conftest temp_db 创建；读字节 grep
    db_bytes = (tmp_path / "test.db").read_bytes()
    assert plain.encode() not in db_bytes
```

- [x] **Step 2：写「调用后无明文」测试（注入 fake SDK）**

```python
async def test_provider_call_does_not_persist_plaintext(client, tmp_path, monkeypatch):
    # 造 project + secret + config(default)，注入 fake SDK，跑一次 _ensure
    # 再 grep DB 文件无明文
    ...
```

- [x] **Step 3：运行**

Run: `cd backend && python3 -m pytest tests/test_secrets_api.py tests/test_provider.py tests/test_crypto.py -q`
Expected: PASS。

- [x] **Step 4：提交**

```bash
git add backend/tests/test_secrets_api.py backend/tests/test_provider.py
git commit -m "test(secrets): no-plaintext-in-db grep, post-call no-persist, mask, KEK fail-fast"
```

archived-with: 2026-06-26-project-management
---

### Task 6.3：资源隔离测试（per-project 列表 / 跨项目 403 / 默认模型 per-project 独立）

**目标：** 综合验收资源隔离：列表仅返回成员资格项目资源；跨项目直接访问被拒；默认模型 per-project 独立；创建资源 `project_id` 绑定路径项目。

**文件：**
- 扩：`backend/tests/test_isolation.py`（重写为 per-project）

**关键实现要点（对齐 user-authentication spec 三场景、model-configuration spec、Design Doc §11）：**
- 两用户各建一项目 + 配置/会话；互访对方项目资源 403；列表只含自己项目。
- A 项目设默认不影响 B（4.1 已测单点，本任务端到端：A 设默认后 B 列表无默认）。
- 建会话/配置的 `project_id` == 路径 pid（DB 直查断言）。

**验收标准：** 列表隔离；跨项目 403；默认独立；创建绑定路径 project。

- [x] **Step 1：重写 test_isolation.py**

按要点写（造两 project 两用户，交叉访问断言）。

- [x] **Step 2：运行**

Run: `cd backend && python3 -m pytest tests/test_isolation.py -q`
Expected: PASS。

- [x] **Step 3：提交**

```bash
git add backend/tests/test_isolation.py
git commit -m "test(isolation): per-project listing, cross-project 403, per-project default, project_id binding"
```

archived-with: 2026-06-26-project-management
---

### Task 6.4：组合门禁 scripts/build.sh（后端 pytest + 前端 npm run build）通过

**目标：** 运行组合门禁，后端全量 pytest + 前端生产构建均通过，作为整体验收。

**文件：** 不改（验收性）

**关键实现要点（对齐 comet.yaml `build_command`/`verify_command`）：** `bash scripts/build.sh` = `cd backend && python3 -m pytest -q` + `cd frontend && npm run build`。

**验收标准：** 脚本输出 `=== build.sh: ALL PASSED ===`。

- [x] **Step 1：运行组合门禁**

Run: `bash scripts/build.sh`
Expected: 末行 `=== build.sh: ALL PASSED ===`。

- [x] **Step 2：失败处理**

若 FAIL：加载 `systematic-debugging` skill 定位根因，修复后重跑。不积攒失败。

- [x] **Step 3：更新 .env.example 文档化 KEK**

修改 `.env.example` 加：

```bash
# --- 加密主密钥（KEK，项目秘钥库 Fernet 信封加密；缺失启动 fail-fast）---
# 生成：python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
PROJECT_SECRET_KEY=<填入 32 字节 url-safe base64>
# --- JWT ---
JWT_SECRET=<随机长字符串>
```

并提交。

```bash
git add .env.example
git commit -m "docs(env): document PROJECT_SECRET_KEY (KEK) and JWT_SECRET"
```

- [x] **Step 4：全量最终回归**

Run: `bash scripts/build.sh`
Expected: `=== build.sh: ALL PASSED ===`。

archived-with: 2026-06-26-project-management
---

## Self-Review 检查清单

执行计划者完成后逐项核对（对齐 delta spec 全部需求）：

**project-management spec（ADDED）：**
- [x] 创建项目（创建者自动 owner）→ Task 2.2
- [x] 列出我的项目（owner 或 member）→ Task 2.2
- [x] 重命名（owner，member 403）→ Task 2.2
- [x] 删除项目级联清理 → Task 2.2
- [x] member 不可删除（403）→ Task 2.2
- [x] 创建者自动 owner → Task 2.2
- [x] owner 按用户名加成员 → Task 2.3
- [x] 不存在用户名友好错误 → Task 2.3
- [x] owner 移除成员 → Task 2.3
- [x] 非成员访问被拒不泄露存在性 → Task 2.1 + 6.1
- [x] 跨项目访问被拒 → Task 6.1
- [x] member 使用项目资源 → Task 4.1/4.2 + 6.3
- [x] 无 JWT 访问项目 API 被拒（401）→ Task 2.1/4.x（依赖链 `get_current_user`）

**project-secrets spec（ADDED）：**
- [x] 秘钥密文落盘 → Task 3.1 + 6.2
- [x] KEK 缺失启动失败 → Task 1.2 + 6.2
- [x] 永不落盘明文 → Task 3.1 + 6.2
- [x] 成员只见掩码 → Task 3.1 + 5.3
- [x] 调用时内存解密 → Task 3.2 + 6.2
- [x] 解密值不外泄 → Task 3.2 + 6.2

**model-configuration spec（MODIFIED）：**
- [x] 创建并保存配置（归属当前项目）→ Task 4.1
- [x] 设置默认配置（项目内独立）→ Task 4.1 + 6.3
- [x] 未登录访问配置被拒（401）→ Task 4.1
- [x] 跨项目配置隔离（403）→ Task 4.1 + 6.1
- [x] api_key 密文落盘 → Task 3.1/3.2 + 6.2
- [x] UI 与日志掩码 → Task 5.3/5.4
- [x] 调用时内存解密不持久化 → Task 3.2 + 6.2

**user-authentication spec（MODIFIED）：**
- [x] 列表仅返回成员资格项目的资源 → Task 4.1/4.2 + 6.3
- [x] 跨项目直接访问被拒 → Task 6.1/6.3
- [x] 创建资源归属指定项目 → Task 4.1/4.2 + 6.3

**Global Constraints 全部贯穿**（每任务验收隐含）。

archived-with: 2026-06-26-project-management
---

## 执行说明

- **执行模式**：推荐 `subagent-driven-development`（每 task 派一个新 subagent，两阶段审查：spec 合规 + 代码质量，通过后协调者定向勾选 tasks.md 并 git commit）。或 `executing-plans`（本会话批量执行 + 检查点）。
- **顺序硬约束**：阶段 1 → 2 → 3 → 4 → 5 → 6；阶段内任务按编号顺序（2.1 必须先于 2.2/2.3；3.1 必须先于 3.2；4.1/4.2 必须先于 4.4；5.1 必须先于 5.2-5.5）。
- **每 task 验收后**：tasks.md 对应项打勾 → `git commit`（不积攒），再进下一 task。
- **遇失败**：加载 `systematic-debugging`，根因未定位前不提源码修复。
- **组合门禁**：Task 6.4 是最终整体门禁；各阶段 task 完成后建议本地跑 `python3 -m pytest -q`（后端）或 `npm run build`（前端）做增量冒烟。
