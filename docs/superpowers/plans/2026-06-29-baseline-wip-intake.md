---
change: baseline-wip-intake
design-doc: docs/superpowers/specs/2026-06-29-baseline-wip-intake-design.md
base-ref: 5a84ff2d730cf8fc3661d7510d8a05a3dfcffee1
archived-with: 2026-06-29-baseline-wip-intake
---

# baseline-wip-intake 实施计划（WIP 收编）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 收编 main 工作区已实现的 24 文件 WIP——核对实现符合新规格、补齐幂等迁移/测试/死代码清理缺口，使其成为可验收的正式规格产物。

**Architecture:** 本 change 是**收编型**：多数代码已在工作区未提交（base-ref `5a84ff2d730cf8fc3661d7510d8a05a3dfcffee1` 是 WIP 前最后干净提交）。任务主体是「核对已实现代码是否符合 delta spec」，仅 4 处真正需新写代码（init_db 幂等加列、AppKey 路径测试、迁移测试、api.js 清死代码）。绝不重写既有实现。

**Tech Stack:** FastAPI + async SQLAlchemy/aiosqlite（`data/app.db`，**无 alembic**）+ React/Vite；Fernet 加密；pytest（async）；Vite build。

## Global Constraints

- 运行环境：用 `python3`（3.14）；**禁止** `python` / `python3.11` / `.venv`；**禁止** `pip install`。
- 后端全量测试前必须 `mv backend/.env backend/.env.bak`（否则本地 `.env` 注入 KEK 致 `test_kek_missing_fails_fast` 环境假失败），跑完 `mv backend/.env.bak backend/.env` 还原。
- 测试命令：后端 `cd backend && python3 -m pytest -q`（全量前先移 .env）；前端 `cd frontend && npm run build`。
- schema 仅 `create_all` 建新表 + 启动期幂等 ALTER 加列，**不引入 alembic**（YAGNI）。
- AppKey 与 secret_id 双源共存、**AppKey 优先**；两者均 Fernet 加密、内存解密、全程掩码（仅显末 4 位，未设返 `<unset>`）。
- 画布移除是**前端 only**：删 CanvasPage/路由/导航/ProjectSwitcher；**保留**后端 pipelines/runs API（仅文案中文化）。
- 每个任务标注【核对已实现】或【新写】，明确收编性质。

archived-with: 2026-06-29-baseline-wip-intake
---

## File Structure

| 文件 | 责任 | 本计划动作 |
|------|------|-----------|
| `backend/app/db/session.py` | 引擎/会话工厂 + `init_db` 建表 | **新写**：`init_db` 内加幂等加列 |
| `backend/tests/test_db_migration.py` | 迁移测试（新建） | **新写**：缺列补/新库/幂等跳过 |
| `backend/tests/test_appkey.py` | AppKey 路径测试（新建） | **新写**：落盘/优先级/皆无报错/掩码 |
| `backend/app/db/models.py` | `ModelConfig` + `masked_appkey()` | 【核对已实现】 |
| `backend/app/services/provider.py` | 双源 key 解析（AppKey→secret→报错） | 【核对已实现】 |
| `backend/app/routers/configs.py` | `ConfigIn.appkey`→加密落盘→`ConfigOut.masked_appkey` | 【核对已实现】 |
| `backend/app/services/model_repository.py` | `create_config` 接受 `appkey_encrypted` | 【核对已实现】 |
| `frontend/src/api.js` | API 客户端 | **新写**：删 5 个画布死代码函数 |
| `frontend/src/App.jsx` | 路由/导航（无 canvas） | 【核对已实现】 |
| `frontend/src/context/ProjectContext.jsx` | 持久 id 失效清空 | 【核对已实现】 |
| `frontend/src/pages/ConfigPage.jsx` | AppKey 输入框 + 掩码展示 | 【核对已实现】 |

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 1: 【新写】init_db 幂等加列迁移

**Files:**
- Modify: `backend/app/db/session.py:49-58`（`init_db` 函数）

**Interfaces:**
- Consumes: `app.config.settings.database_url`、`app.db.models.Base`
- Produces: `init_db()` 在 `create_all` 后调用内部幂等加列逻辑；既有库缺 `model_configs.appkey_encrypted` 列时自动 `ALTER TABLE ... ADD COLUMN appkey_encrypted TEXT`，已存在则跳过

**背景：** 当前 `init_db`（session.py:49-53）只做 `create_all`，无幂等加列——这正是事故根因（既有库缺列致保存 500）。本任务补上启动期幂等 ALTER。

- [x] **Step 1: 写失败测试（迁移：缺列库启动后补列）**

创建 `backend/tests/test_db_migration.py`：

```python
"""init_db 启动期幂等加列：既有库缺 appkey_encrypted 列时自动补，已存在则跳过。"""
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.db import models as dbm  # noqa: F401  (触发 Base.metadata 注册)
from app.db.models import Base


def _legacy_model_configs_sql() -> str:
    """构造一张「旧 schema」model_configs（无 appkey_encrypted 列），模拟漂移库。

    其余表由 create_all 建；本表先 drop 再用裸 SQL 建（缺目标列）。
    """
    return (
        "CREATE TABLE model_configs ("
        "id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL, "
        "provider VARCHAR(64), base_url VARCHAR(256), model VARCHAR(128), "
        "secret_id INTEGER, is_default BOOLEAN DEFAULT 0, created_at DATETIME "
        "DEFAULT CURRENT_TIMESTAMP)"
    )


@pytest.mark.asyncio
async def test_init_db_adds_missing_appkey_column(tmp_path, monkeypatch):
    """既有库缺 appkey_encrypted → init_db 启动后自动 ALTER 补列（nullable，无默认）。"""
    from app.config import settings
    from app.db import session as dbs

    db_file = tmp_path / "legacy.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", url)

    # 1) 建一个「旧 schema」库：先 create_all，再 drop 旧 model_configs、建缺列版本
    sync = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(sync)
    with sync.connect() as conn:
        conn.execute(text("DROP TABLE model_configs"))
        conn.execute(text(_legacy_model_configs_sql()))
        conn.commit()
    sync.dispose()

    # 2) 替换生产引擎指向该库
    async_engine = create_async_engine(url)
    monkeypatch.setattr(dbs, "engine", async_engine)

    # 3) 跑 init_db
    await dbs.init_db()

    # 4) 断言：列已补上，nullable
    sync2 = create_engine(f"sqlite:///{db_file}")
    cols = {c["name"]: c for c in inspect(sync2).get_columns("model_configs")}
    sync2.dispose()
    assert "appkey_encrypted" in cols, "缺列库启动后应自动补 appkey_encrypted"
    assert cols["appkey_encrypted"]["nullable"] is True, "appkey_encrypted 应 nullable"
```

- [x] **Step 2: 运行测试验证失败**

Run: `cd backend && python3 -m pytest tests/test_db_migration.py::test_init_db_adds_missing_appkey_column -q`
Expected: FAIL（`init_db` 未加列，断言 `"appkey_encrypted" in cols` 不成立）

- [x] **Step 3: 实现 init_db 幂等加列**

修改 `backend/app/db/session.py`，在 `init_db` 的 `create_all` 之后加幂等加列。新增模块级 helper `_ensure_column` 与 `init_db` 改造：

```python
from sqlalchemy import inspect, text


def _ensure_column(conn, table: str, column: str, ddl_type: str = "TEXT") -> None:
    """幂等加列：PRAGMA table_info 查无该列则 ALTER TABLE ADD COLUMN。

    SQLite 的 PRAGMA table_info 经 SQLAlchemy inspect 反射取列名集合。
    已存在则跳过；DDL 类型默认 TEXT（与 ModelConfig.appkey_encrypted 的 Text 一致，
    nullable 无默认）。放启动钩子（与 create_all 同处），零额外运维。
    """
    existing = {c["name"] for c in inspect(conn).get_columns(table)}
    if column not in existing:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))
```

把 `init_db` 改为：

```python
async def init_db() -> None:
    """Create tables if missing, then idempotently add appkey_encrypted column.

    create_all 保留既有数据（不再 drop_all）。启动钩子幂等补 model_configs.appkey_encrypted
    列（PRAGMA table_info 检测，缺则 ALTER ADD COLUMN TEXT nullable）。杜绝漂移复现。
    """
    ensure_db_parent_dir(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # 幂等加列放启动钩子：与 create_all 同处，零额外运维（Design D2）
        def _migrate(sync_conn):
            _ensure_column(sync_conn, "model_configs", "appkey_encrypted", "TEXT")
        await conn.run_sync(_migrate)
```

注意 `inspect` 与 `text` 在文件顶部 import 区新增（文件已有 `from sqlalchemy import event`，扩展为 `from sqlalchemy import event, inspect, text`）。

- [x] **Step 4: 运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_db_migration.py::test_init_db_adds_missing_appkey_column -q`
Expected: PASS

- [x] **Step 5: 补齐迁移测试的另两个场景（新库 + 幂等跳过）**

在 `test_db_migration.py` 追加：

```python
@pytest.mark.asyncio
async def test_init_db_fresh_db_has_column(tmp_path, monkeypatch):
    """新库：create_all 直接建出 appkey_encrypted，幂等加列检测已存在则跳过（不报错）。"""
    from app.config import settings
    from app.db import session as dbs

    db_file = tmp_path / "fresh.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", url)
    async_engine = create_async_engine(url)
    monkeypatch.setattr(dbs, "engine", async_engine)

    await dbs.init_db()  # 不应抛任何异常

    sync = create_engine(f"sqlite:///{db_file}")
    cols = {c["name"] for c in inspect(sync).get_columns("model_configs")}
    sync.dispose()
    assert "appkey_encrypted" in cols


@pytest.mark.asyncio
async def test_init_db_idempotent_when_column_exists(tmp_path, monkeypatch):
    """已加列库：再次 init_db 幂等跳过（ALTER 不重复执行，不报错）。"""
    from app.config import settings
    from app.db import session as dbs

    db_file = tmp_path / "existing.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", url)
    async_engine = create_async_engine(url)
    monkeypatch.setattr(dbs, "engine", async_engine)

    await dbs.init_db()   # 首次建表 + 补列
    await dbs.init_db()   # 二次：幂等跳过，不报错

    sync = create_engine(f"sqlite:///{db_file}")
    cols = [c["name"] for c in inspect(sync).get_columns("model_configs")]
    sync.dispose()
    assert cols.count("appkey_encrypted") == 1, "幂等：列不应被重复添加"
```

- [x] **Step 6: 运行全部迁移测试**

Run: `cd backend && python3 -m pytest tests/test_db_migration.py -q`
Expected: PASS（3 个测试全过）

- [x] **Step 7: 提交**

```bash
cd backend
git add app/db/session.py tests/test_db_migration.py
git commit -m "feat(db): init_db 启动期幂等加 appkey_encrypted 列（杜绝漂移）"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 2: 【核对已实现】AppKey 直填链路（models / configs / repository / provider）

**Files:**
- Read/核对: `backend/app/db/models.py:74-123`（`ModelConfig` + `masked_appkey`）
- Read/核对: `backend/app/routers/configs.py:38-137`（`ConfigIn.appkey` → 加密落盘 → `ConfigOut.masked_appkey`）
- Read/核对: `backend/app/services/model_repository.py:8-16`（`create_config` 接受 `appkey_encrypted`）
- Read/核对: `backend/app/services/provider.py:69-88, 214-233`（双源 key 解析）

**Interfaces:**
- Consumes: `app.services.crypto.encrypt_secret` / `decrypt_secret`、`app.services.secrets.mask_key`
- Produces（已实现）：`ModelConfig.appkey_encrypted` 列、`masked_appkey()` 方法、`ConfigIn.appkey` 字段、`ConfigOut.masked_appkey` 字段、provider `_ensure` 双源解析

**核对清单（对齐 `model-configuration` delta spec 的 7 个 Scenario）：** 只读核对，不写代码。如发现实现与下列任一项不符，停下来报告（属异常，因 WIP 已实现）。

- [x] **Step 1: 核对 ModelConfig 列与掩码（Scenario: AppKey 直填密文落盘 / UI 与日志掩码）**

核对 `models.py:96-123`：
- `appkey_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)` 存在（密文落盘）。
- `masked_appkey()`：`self.appkey_encrypted is None` → 返 `"<unset>"`；否则 `mask_key(decrypt_secret(self.appkey_encrypted))`（末 4 位掩码）。

Run: `cd backend && python3 -c "from app.db.models import ModelConfig; import inspect; src=inspect.getsource(ModelConfig.masked_appkey); assert '<unset>' in src and 'mask_key' in src; print('OK')"`
Expected: 输出 `OK`

- [x] **Step 2: 核对 configs.py 加密落盘 + 透出（Scenario: AppKey 直填密文落盘）**

核对 `configs.py`：
- `ConfigIn` 有 `appkey: str | None = None`（行 44）。
- `create_config`：`appkey_encrypted = encrypt_secret(payload.appkey) if payload.appkey else None`（行 121），传给 `repo.create_config(..., appkey_encrypted=...)`，`finally: del appkey_encrypted`（行 129，内存即弃）。
- `ConfigOut` 有 `masked_appkey: str` 字段（行 53），`from_model` 调 `m.masked_appkey()`（行 66）。

Run: `cd backend && python3 -c "from app.routers.configs import ConfigIn, ConfigOut; assert 'appkey' in ConfigIn.model_fields; assert 'masked_appkey' in ConfigOut.model_fields; print('OK')"`
Expected: 输出 `OK`

- [x] **Step 3: 核对 model_repository 接受 appkey_encrypted（Scenario: AppKey 直填密文落盘）**

核对 `model_repository.py:8-16`：`create_config` 签名含 `appkey_encrypted: str | None = None`，`ModelConfig(..., appkey_encrypted=appkey_encrypted)`。

Run: `cd backend && python3 -c "import inspect; from app.services import model_repository as r; src=inspect.getsource(r.create_config); assert 'appkey_encrypted' in src; print('OK')"`
Expected: 输出 `OK`

- [x] **Step 4: 核对 provider 双源解析（Scenario: AppKey 优先于绑定秘钥 / 无 key 配置调用被拒）**

核对 `provider.py` 的 `_OpenAICompatClient._ensure`（行 69-88）与 `_AnthropicClient._ensure`（行 214-233），两者对称：
1. `cfg.appkey_encrypted is not None` → `decrypt_secret(cfg.appkey_encrypted)`（**AppKey 优先**）。
2. `elif cfg.secret_id is not None` → `_load_secret` + 跨项目校验 + `decrypt_secret(secret.encrypted_value)`。
3. `else` → `raise ProviderError("未配置 api_key…")`（**不静默降级**）。

Run: `cd backend && python3 -c "import inspect; from app.services.provider import _OpenAICompatClient as O, _AnthropicClient as A; so=inspect.getsource(O._ensure); sa=inspect.getsource(A._ensure); assert so.count('appkey_encrypted')>=1 and sa.count('appkey_encrypted')>=1; assert 'ProviderError' in so and 'ProviderError' in sa; print('OK')"`
Expected: 输出 `OK`

- [x] **Step 5: 若核对全过，提交核对记录（无代码改动则空提交标记，或直接进入下个任务）**

如本任务未改代码，无需提交；在任务进度中标记核对完成。如核对发现偏差并修正了，则：

```bash
cd backend && git add -A && git commit -m "fix(appkey): 核对修正 AppKey 链路与 spec 偏差"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 3: 【新写】AppKey 路径测试

**Files:**
- Test: `backend/tests/test_appkey.py`（新建）

**Interfaces:**
- Consumes: `conftest.py` 的 `client` / `registered_user` / `login` 夹具、`app.services.crypto`
- Produces: 覆盖 delta spec 的 AppKey 4 个 Scenario（落盘 / 优先级 / 皆无报错 / 掩码）

**背景：** AppKey 后端已实现但**零测试覆盖**（`test_configs_api.py` 与 `test_provider.py` 均无 appkey 测试）。本任务补全。

- [x] **Step 1: 写测试文件（4 个 Scenario）**

创建 `backend/tests/test_appkey.py`：

```python
"""AppKey 直填路径测试（model-configuration delta spec 4 个 Scenario）。

覆盖：直填密文落盘 / AppKey 优先于绑定秘钥 / 两者皆无调用报错 / 全程掩码。
"""
import pytest

from app.services import crypto


@pytest.mark.asyncio
async def test_appkey_plaintext_not_persisted(client, registered_user):
    """Scenario「AppKey 直填密文落盘」：保存后落盘的是 Fernet 密文，非明文。"""
    await login(client, **registered_user)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    plain = "sk-APPKEY-plaintext-1234567890"

    r = await client.post(
        f"/api/projects/{pid}/configs",
        json={"provider": "openai", "model": "gpt-4o", "appkey": plain},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    # 响应只给掩码，绝无明文
    assert plain not in r.text
    assert body["masked_appkey"].endswith(plain[-4:])
    assert body["masked_appkey"].startswith("****")

    # 落盘的是密文（Fernet token 前缀 gAAAAA），非明文
    from app.db import session as dbs
    from sqlalchemy import select
    from app.db.models import ModelConfig
    async with dbs.SessionLocal() as db:
        cfg = (await db.execute(select(ModelConfig).where(ModelConfig.project_id == pid))).scalar_one()
    assert cfg.appkey_encrypted.startswith("gAAAAA")
    assert plain not in cfg.appkey_encrypted


@pytest.mark.asyncio
async def test_appkey_takes_priority_over_secret(client, registered_user, monkeypatch):
    """Scenario「AppKey 优先于绑定秘钥」：同时填 AppKey + 绑定 secret → _ensure 用 AppKey 解出的 key。"""
    await login(client, **registered_user)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    # 建一个 secret（绑定路径的 key）
    await client.post(
        f"/api/projects/{pid}/secrets",
        json={"name": "ENVKEY", "value": "sk-SECRET-should-not-be-used"},
    )

    appkey_plain = "sk-APPKEY-priority-9999"
    r = await client.post(
        f"/api/projects/{pid}/configs",
        json={
            "provider": "openai", "model": "gpt-4o",
            "secret_name": "ENVKEY", "appkey": appkey_plain,
        },
    )
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    # 注入 fake SDK 拦截 _ensure 喂给 SDK 的 api_key
    captured = {}

    class _FakeCompletions:
        async def create(self, **kw):
            return {"ok": True}

    class _FakeChat:
        def __init__(self):
            self.completions = _FakeCompletions()

    class _FakeOpenAI:
        def __init__(self, **kw):
            captured["api_key"] = kw.get("api_key")
            self.chat = _FakeChat()

    monkeypatch.setattr("openai.AsyncOpenAI", _FakeOpenAI)

    # /test 端点触发 _ensure
    tr = await client.post(f"/api/projects/{pid}/configs/{cid}/test")
    assert tr.status_code == 200 and tr.json()["ok"] is True
    # 用的是 AppKey 解出的 key，非 secret 的
    assert captured["api_key"] == appkey_plain
    assert captured["api_key"] != "sk-SECRET-should-not-be-used"


@pytest.mark.asyncio
async def test_no_key_config_call_rejected(client, registered_user, monkeypatch):
    """Scenario「无 key 配置调用被拒」：既无 AppKey 也无 secret → _ensure 抛 ProviderError，/test 返 400。"""
    await login(client, **registered_user)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    # 不填 appkey、不绑 secret_name（secret_name 默认 None）
    r = await client.post(
        f"/api/projects/{pid}/configs",
        json={"provider": "openai", "model": "gpt-4o"},
    )
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    # /test → _ensure 走到 else 分支 → ProviderError → 400 {ok:false,detail}
    tr = await client.post(f"/api/projects/{pid}/configs/{cid}/test")
    assert tr.status_code == 400
    assert tr.json()["ok"] is False
    assert "未配置" in tr.json()["detail"] or "api_key" in tr.json()["detail"]


@pytest.mark.asyncio
async def test_masked_appkey_in_list_and_detail(client, registered_user):
    """Scenario「UI 与日志掩码」：list / detail 端点的 masked_appkey 均为掩码（末 4 位），无明文。"""
    await login(client, **registered_user)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    plain = "sk-MASK-abcdef1234"

    r = await client.post(
        f"/api/projects/{pid}/configs",
        json={"provider": "openai", "model": "gpt-4o", "appkey": plain},
    )
    assert r.status_code == 201, r.text
    cid = r.json()["id"]

    # list 掩码
    lst = (await client.get(f"/api/projects/{pid}/configs")).json()
    item = [c for c in lst if c["id"] == cid][0]
    assert item["masked_appkey"] == "****1234"
    assert plain not in str(lst)

    # detail 掩码
    det = (await client.get(f"/api/projects/{pid}/configs/{cid}")).json()
    assert det["masked_appkey"] == "****1234"
    assert plain not in r.text and plain not in str(det)


# 复用 conftest 的 login helper
from tests.conftest import login  # noqa: E402
```

- [x] **Step 2: 运行测试验证通过**

Run: `cd backend && python3 -m pytest tests/test_appkey.py -q`
Expected: PASS（4 个测试全过——实现已就绪，测试应一次通过；若失败说明核对阶段漏看偏差，回 Task 2 修正）

- [x] **Step 3: 提交**

```bash
cd backend
git add tests/test_appkey.py
git commit -m "test(appkey): 补 AppKey 路径 4 场景（落盘/优先级/皆无报错/掩码）"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 4: 【核对已实现】画布移除 + 项目优先前端骨架

**Files:**
- Read/核对: `frontend/src/App.jsx`（路由/导航）
- Read/核对: `frontend/src/pages/CanvasPage.jsx`（应已删除）
- Read/核对: `frontend/src/components/ProjectSwitcher.jsx`（应已删除）
- Read/核对: `frontend/src/context/ProjectContext.jsx`（持久 id 失效清空）

**Interfaces:**
- Produces（已实现）：`/` = ProjectsPage、`/chat` 对话、无 `/canvas` 路由、NavBar 自取 user、未选项目收缩导航、`ProjectContext` 失效清空

**核对清单（对齐 `pipeline-canvas` delta spec 的 Scenario「前端不再提供可视化画布编辑器」）：**

- [x] **Step 1: 核对 CanvasPage / ProjectSwitcher 已删除**

Run: `cd frontend && (ls src/pages/CanvasPage.jsx 2>&1 | grep -q "No such" && echo "CanvasPage: DELETED OK"); (ls src/components/ProjectSwitcher.jsx 2>&1 | grep -q "No such" && echo "ProjectSwitcher: DELETED OK")`
Expected: 两行均输出 `... DELETED OK`

- [x] **Step 2: 核对 App.jsx 无 canvas 路由/导航/懒加载，首页=项目，对话在 /chat**

Run: `cd frontend && grep -c "canvas\|Canvas" src/App.jsx; echo "---routes---"; grep -n 'path="/"\|path="/chat"\|path="/canvas"' src/App.jsx`
Expected: `grep -c` 输出 `0`；`path="/"` 与 `path="/chat"` 存在，`path="/canvas"` 不存在。

- [x] **Step 3: 核对 ProjectContext 失效清空（不自动选首个）**

Run: `cd frontend && grep -n "removeItem\|setProjectId(null)\|不自动" src/context/ProjectContext.jsx`
Expected: 命中 `localStorage.removeItem(LS_KEY)` 与 `setProjectId(null)`（持久 id 失效时清空，非自动选首个）。

- [x] **Step 4: 若全过则标记完成（无代码改动）**

如本任务未改代码，无需提交；标记核对完成。

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 5: 【新写】清理 api.js 中 5 个画布死代码函数

**Files:**
- Modify: `frontend/src/api.js:121-128`（删画布 CRUD 5 函数）

**Interfaces:**
- Consumes: 无（纯删除）
- Produces: `api.js` 只保留 RunsPage 用的 `triggerRun` / `getRun` / `listRuns`；删除 `listPipelines` / `createPipeline` / `getPipeline` / `updatePipeline` / `deletePipeline`

**背景：** 画布前端移除后，这 5 个画布 CRUD 函数已无调用方（已验证：`grep` 全 `frontend/src` 仅 `api.js` 自身命中，零外部调用方）。`triggerRun`/`getRun`/`listRuns` 被 `RunsPage.jsx` 使用，**必须保留**。

- [x] **Step 1: 先验证 5 个函数确无外部调用方（死代码确认）**

Run: `cd frontend && grep -rn "listPipelines\|createPipeline\|getPipeline\|updatePipeline\|deletePipeline" src/ | grep -v "src/api.js:"`
Expected: 无输出（零调用方）。若出现调用方，**停止**——说明判断有误，需保留对应函数。

- [x] **Step 2: 反向验证 triggerRun/getRun/listRuns 有调用方（必须保留）**

Run: `cd frontend && grep -rn "triggerRun\|getRun\|listRuns" src/ | grep -v "src/api.js:"`
Expected: 命中 `src/pages/RunsPage.jsx`（确认保留正确）。

- [x] **Step 3: 删除 5 个画布死代码函数**

在 `frontend/src/api.js` 中删除（含其上方注释行 `// —— 画布 Pipeline ——`）：

```javascript
  // —— 画布 Pipeline ——
  listPipelines: (pid) => request("GET", `/projects/${pid}/pipelines`),
  createPipeline: (pid, name, graph) =>
    request("POST", `/projects/${pid}/pipelines`, { body: { name, graph } }),
  getPipeline: (pid, plid) => request("GET", `/projects/${pid}/pipelines/${plid}`),
  updatePipeline: (pid, plid, { name, graph }) =>
    request("PATCH", `/projects/${pid}/pipelines/${plid}`, { body: { name, graph } }),
  deletePipeline: (pid, plid) => request("DELETE", `/projects/${pid}/pipelines/${plid}`),
```

**保留** 紧随其后的 `// —— Run ——` 段（`triggerRun`/`getRun`/`listRuns`）。

- [x] **Step 4: 验证删除后无残留引用**

Run: `cd frontend && grep -rn "listPipelines\|createPipeline\|getPipeline\|updatePipeline\|deletePipeline" src/`
Expected: 无输出。

- [x] **Step 5: 提交**

```bash
cd frontend
git add src/api.js
git commit -m "chore(api): 清理 5 个画布 CRUD 死代码（保留 run 三函数）"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 6: 【核对已实现】i18n / 错误体验打磨

**Files:**
- Read/核对: `frontend/src/api.js:12-56`（`_translate` + `readDetail`）
- Read/核对: 后端各 router + `auth.py` 的中文错误文案

**Interfaces:**
- Produces（已实现）：后端直返中文错误串；前端 `_translate` 翻译 pydantic 校验错误数组 + 友好回退

**核对清单（Design D5，实现级、不产生新 spec）：**

- [x] **Step 1: 核对前端 `_translate` 与 `readDetail` 处理校验错误数组**

Run: `cd frontend && grep -n "_translate\|Array.isArray(body.detail)\|请求失败" src/api.js`
Expected: 命中 `_translate` 函数、`Array.isArray(body.detail)` 分支（拼接 `field：msg`）、回退 `"请求失败，请稍后重试"`。

- [x] **Step 2: 核对后端中文错误文案抽样（matcher 可用值 / 秘钥名不存在）**

Run: `cd backend && grep -rn "不存在\|可用值\|秘钥名\|请填写\|禁止访问" app/routers/ app/auth.py | head -10`
Expected: 多处命中中文错误串（如 configs.py「所选环境变量不存在」、各 router「禁止访问」等）。

- [x] **Step 3: 若全过则标记完成（无代码改动）**

无需提交；标记核对完成。

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 7: 【核对已实现】ConfigPage.jsx AppKey 输入 + 掩码展示

**Files:**
- Read/核对: `frontend/src/pages/ConfigPage.jsx`

**核对清单（前端 AppKey UI）：**

- [x] **Step 1: 核对 appkey 输入框（password 类型）+ 已配置区展示 masked_appkey**

Run: `cd frontend && grep -n 'type="password"\|appkey\|masked_appkey' src/pages/ConfigPage.jsx`
Expected: 命中 `appkey` 输入框、提交时 `appkey: form.appkey.trim() || null`、已配置区 `c.masked_appkey && c.masked_appkey !== "<unset>"` 展示。

- [x] **Step 2: 若全过则标记完成（无代码改动）**

无需提交；标记核对完成。

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 8: 前端 build 全量验证

**Files:**
- 验证: `frontend/`（Vite 构建，确认无 canvas / ProjectSwitcher / 死代码残留引用）

- [x] **Step 1: 运行前端 build**

Run: `cd frontend && npm run build`
Expected: 构建成功（exit 0），无 `Unresolved reference` / `is not defined` / canvas / ProjectSwitcher 相关错误。

- [x] **Step 2: 若 build 因残留引用失败**

仅当 Step 1 失败时：根据报错定位残留引用文件，清理后重跑 build。若失败与 canvas/死代码无关（如环境问题），记录后继续。

- [x] **Step 3: 提交（如有 build 相关修复）**

```bash
cd frontend && git add -A && git commit -m "fix(frontend): 清理 build 残留引用" || echo "无改动，跳过提交"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 9: 后端全量测试（含 .env 处理）

**Files:**
- 验证: `backend/tests/`（全量 pytest）

**约束：** 本地 `backend/.env` 注入 KEK 会让 `test_kek_missing_fails_fast` 环境假失败（见 memory）。跑前必须移走 `.env`，跑完还原。

- [x] **Step 1: 移走 .env**

Run: `cd backend && [ -f .env ] && mv .env .env.bak || echo "no .env"`
Expected: `.env` 已移为 `.env.bak`（或本就无 .env）。

- [x] **Step 2: 运行后端全量测试**

Run: `cd backend && python3 -m pytest -q`
Expected: 全部 PASS（含新 `test_db_migration.py` 与 `test_appkey.py`）。若 `test_kek_missing_fails_fast` 仍失败，确认 .env 已移走（环境问题，非回归）。

- [x] **Step 3: 还原 .env**

Run: `cd backend && [ -f .env.bak ] && mv .env.bak .env || echo "no backup"`
Expected: `.env` 已还原。

- [x] **Step 4: 提交（如有测试相关修复）**

```bash
cd backend && git add -A && git commit -m "test: 全量回归通过" || echo "无改动，跳过提交"
```

archived-with: 2026-06-29-baseline-wip-intake
---

### Task 10: 验收场景对照（delta spec 全 Scenario）

**Files:**
- 对照: `openspec/changes/baseline-wip-intake/specs/model-configuration/spec.md`、`specs/pipeline-canvas/spec.md`

- [x] **Step 1: AppKey 验收对照（model-configuration 7 Scenario）**

逐项确认有对应实现/测试覆盖：
- 绑定项目秘钥密文落盘 → 既有 test_configs_api / test_provider 覆盖 ✓
- AppKey 直填密文落盘 → Task 3 `test_appkey_plaintext_not_persisted` ✓
- AppKey 优先于绑定秘钥 → Task 3 `test_appkey_takes_priority_over_secret` ✓
- 无 key 配置调用被拒 → Task 3 `test_no_key_config_call_rejected` ✓
- UI 与日志掩码 → Task 3 `test_masked_appkey_in_list_and_detail` ✓
- 调用时内存解密不持久化 → 既有 `test_provider_call_leaves_no_plaintext_in_db` ✓

- [x] **Step 2: 画布验收对照（pipeline-canvas「前端不再提供可视化画布编辑器」）**

确认：`/canvas` 路由移除（Task 4）、画布导航移除、CanvasPage/ProjectSwitcher 删除、后端 pipeline API 保留（`pipelines.py` 未删）、死代码清理（Task 5）。

- [x] **Step 3: 迁移验收对照（Design D2）**

确认：`init_db` 幂等加列（Task 1）、缺列补/新库/幂等跳过三测试（Task 1）。

- [x] **Step 4: 验收记录**

确认全部 Scenario 有覆盖后，标记本计划完成。如发现遗漏 Scenario，补测试后重跑。

archived-with: 2026-06-29-baseline-wip-intake
---

## Self-Review 记录

- **Spec 覆盖：** model-configuration 7 Scenario 全覆盖（Task 2 核对实现 + Task 3 补测试）；pipeline-canvas 前端移除 Scenario 由 Task 4/5 覆盖；迁移 D2 由 Task 1 覆盖；i18n D5 由 Task 6 核对。
- **占位符扫描：** 无 TBD/TODO；所有代码步骤含完整代码。
- **类型一致：** `appkey_encrypted`、`masked_appkey`、`_ensure_column` 跨任务命名一致；`init_db` 签名不变。
- **任务粒度：** 真「新写」仅 4 处（Task 1/3/5 + 测试），其余为只读核对，符合收编性质。
