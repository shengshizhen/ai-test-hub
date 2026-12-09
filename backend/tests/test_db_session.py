"""init_db 前置：SQLite 父目录自创建（防 fresh checkout 启动失败）。"""
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.db.session import ensure_db_parent_dir


def test_ensures_missing_nested_dir(tmp_path):
    target = tmp_path / "deep" / "nested" / "dir" / "app.db"
    url = f"sqlite+aiosqlite:///{target}"
    assert not target.parent.exists()
    ensure_db_parent_dir(url)
    assert target.parent.is_dir()


def test_idempotent_when_dir_exists(tmp_path):
    target = tmp_path / "data" / "app.db"
    target.parent.mkdir(parents=True)
    ensure_db_parent_dir(f"sqlite+aiosqlite:///{target}")  # 不应报错
    assert target.parent.is_dir()


def test_skips_non_sqlite():
    # 非 sqlite 不应做任何事，也不报错
    ensure_db_parent_dir("postgresql+psycopg://u:p@host/db")


def test_skips_memory_db():
    ensure_db_parent_dir("sqlite+aiosqlite://")  # 内存库：不报错


def test_dir_actually_allows_sqlite_open(tmp_path):
    # 端到端：建目录后 sqlite 真的能打开（这才是修复目的）
    import sqlite3

    target = tmp_path / "data" / "app.db"
    url = f"sqlite+aiosqlite:///{target}"
    ensure_db_parent_dir(url)
    conn = sqlite3.connect(target)  # 若父目录缺失，这里会抛 OperationalError
    conn.close()
    assert target.parent.is_dir()


# ---------------------------------------------------------------------------
# Task 1.3：SQLite PRAGMA foreign_keys=ON（使 ondelete=CASCADE/RESTRICT 运行期生效）
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_app_engine_enables_fk_pragma():
    """路由实际使用的 app.db.session.engine 应已开 PRAGMA foreign_keys。

    真实路径 gate：conftest.temp_db 替换 db_session.engine 后，通过
    enable_sqlite_fk 共享 helper 注册的 connect listener 必须生效。
    此测试真正覆盖生产 session.py 的改动（而非自建引擎的自注册 listener）。
    """
    from sqlalchemy import text

    from app.db import session as dbs
    async with dbs.engine.connect() as conn:
        assert (await conn.execute(text("PRAGMA foreign_keys"))).scalar() == 1


@pytest.mark.asyncio
async def test_delete_project_cascades_members():
    """删 project 应级联删 member（ondelete=CASCADE），走真实 SessionLocal 路径。"""
    from sqlalchemy import select

    from app.auth import hash_password
    from app.db import session as dbs
    from app.db.models import Project, ProjectMember, User

    async with dbs.SessionLocal() as db:
        u = User(username="o", password_hash=hash_password("secret123"))
        db.add(u)
        await db.flush()
        p = Project(name="p", owner_id=u.id)
        db.add(p)
        await db.flush()
        db.add(ProjectMember(project_id=p.id, user_id=u.id, role="owner"))
        await db.commit()
        await db.delete(p)
        await db.commit()
        assert (await db.execute(select(ProjectMember))).scalars().first() is None


# ---------------------------------------------------------------------------
# baseline-wip-intake Task 1：model_configs.appkey_encrypted 幂等加列迁移
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_appkey_migration_adds_column_to_legacy_db(tmp_path):
    """既有库（model_configs 缺 appkey_encrypted）经迁移补列。"""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.session import _ensure_model_configs_appkey

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    async with engine.begin() as conn:
        # 模拟旧库：表存在但无 appkey_encrypted 列
        await conn.execute(
            text("CREATE TABLE model_configs (id INTEGER PRIMARY KEY, provider TEXT)")
        )
    async with engine.begin() as conn:
        await _ensure_model_configs_appkey(conn)
    async with engine.connect() as conn:
        cols = {
            r[1]
            for r in (await conn.execute(text("PRAGMA table_info(model_configs)"))).fetchall()
        }
    assert "appkey_encrypted" in cols
    await engine.dispose()


@pytest.mark.asyncio
async def test_appkey_migration_idempotent_when_column_exists(tmp_path):
    """列已存在时迁移不报错、不重复加列。"""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.session import _ensure_model_configs_appkey

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'has_col.db'}")
    async with engine.begin() as conn:
        await conn.execute(
            text("CREATE TABLE model_configs (id INTEGER PRIMARY KEY, appkey_encrypted TEXT)")
        )
    # 连跑两次不应报错
    async with engine.begin() as conn:
        await _ensure_model_configs_appkey(conn)
    async with engine.begin() as conn:
        await _ensure_model_configs_appkey(conn)
    async with engine.connect() as conn:
        cols = [
            r[1]
            for r in (await conn.execute(text("PRAGMA table_info(model_configs)"))).fetchall()
        ]
    assert cols.count("appkey_encrypted") == 1  # 不会重复加列
    await engine.dispose()


@pytest.mark.asyncio
async def test_new_db_create_all_includes_appkey(tmp_path):
    """新库经 create_all 即含 appkey_encrypted（model 已声明）。"""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.models import Base

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'fresh.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with engine.connect() as conn:
        cols = {
            r[1]
            for r in (await conn.execute(text("PRAGMA table_info(model_configs)"))).fetchall()
        }
    assert "appkey_encrypted" in cols
    await engine.dispose()


def test_enable_sqlite_fk_skips_non_sqlite_engine(monkeypatch):
    from app.db import session as dbs

    registered = False

    def fake_listens_for(*_args, **_kwargs):
        nonlocal registered
        registered = True

        def decorator(fn):
            return fn

        return decorator

    monkeypatch.setattr(dbs.event, "listens_for", fake_listens_for)
    fake_engine = SimpleNamespace(
        dialect=SimpleNamespace(name="mysql"),
        sync_engine=object(),
    )

    dbs.enable_sqlite_fk(fake_engine)

    assert registered is False


@pytest.mark.asyncio
async def test_teamcycle_shadow_migrations_upgrade_legacy_sqlite_twice(tmp_path):
    """旧 projects/requirements 表重复升级后保留数据并拥有 shadow 列和唯一索引。"""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db import session as dbs

    assert hasattr(dbs, "_ensure_teamcycle_project_columns")
    assert hasattr(dbs, "_ensure_teamcycle_requirement_columns")

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT)"))
        await conn.execute(
            text("CREATE TABLE requirements (id INTEGER PRIMARY KEY, project_id INTEGER, title TEXT)")
        )
        await conn.execute(text("INSERT INTO projects(id, name) VALUES (1, 'legacy project')"))
        await conn.execute(
            text("INSERT INTO requirements(id, project_id, title) VALUES (1, 1, 'legacy requirement')")
        )
        await dbs._ensure_teamcycle_project_columns(conn)
        await dbs._ensure_teamcycle_requirement_columns(conn)
        await dbs._ensure_teamcycle_project_columns(conn)
        await dbs._ensure_teamcycle_requirement_columns(conn)

    async with engine.connect() as conn:
        project_columns = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(projects)"))).fetchall()
        }
        requirement_columns = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(requirements)"))).fetchall()
        }
        project_indexes = {
            row[1]
            for row in (await conn.execute(text("PRAGMA index_list(projects)"))).fetchall()
        }
        requirement_indexes = {
            row[1]
            for row in (await conn.execute(text("PRAGMA index_list(requirements)"))).fetchall()
        }
        project_row = (await conn.execute(text("SELECT name, source, external_visible FROM projects"))).one()
        requirement_row = (
            await conn.execute(text("SELECT title, source, external_visible FROM requirements"))
        ).one()

    assert {
        "source", "external_project_id", "external_project_key", "external_metadata",
        "external_visible",
    } <= project_columns
    assert {
        "source", "external_project_id", "external_requirement_id", "external_version_id",
        "external_state", "external_status_name", "external_visible",
    } <= requirement_columns
    assert "ux_projects_source_external_project" in project_indexes
    assert "ux_requirements_source_external_project_requirement" in requirement_indexes
    assert project_row == ("legacy project", "local", 1)
    assert requirement_row == ("legacy requirement", "local", 1)
    await engine.dispose()


@pytest.mark.asyncio
async def test_shadow_migrations_do_not_duplicate_equivalent_unique_indexes(
    tmp_path,
):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db import session as dbs
    from app.db.models import Base

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'fresh.db'}"
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await dbs._ensure_teamcycle_project_columns(conn)
        await dbs._ensure_teamcycle_requirement_columns(conn)
        await dbs._ensure_teamcycle_project_columns(conn)
        await dbs._ensure_teamcycle_requirement_columns(conn)

    async def unique_signatures(conn, table_name):
        indexes = (
            await conn.execute(text(f"PRAGMA index_list({table_name})"))
        ).fetchall()
        signatures = []
        for row in indexes:
            if not row[2]:
                continue
            columns = (
                await conn.execute(text(f"PRAGMA index_info('{row[1]}')"))
            ).fetchall()
            signatures.append(tuple(item[2] for item in columns))
        return signatures

    async with engine.connect() as conn:
        project_signatures = await unique_signatures(conn, "projects")
        requirement_signatures = await unique_signatures(
            conn, "requirements"
        )

    assert project_signatures.count(
        ("source", "external_project_id")
    ) == 1
    assert requirement_signatures.count(
        ("source", "external_project_id", "external_requirement_id")
    ) == 1
    await engine.dispose()


@pytest.mark.asyncio
async def test_user_git_credentials_migration_creates_legacy_sqlite_table_twice(tmp_path):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db import session as dbs

    assert hasattr(dbs, "_ensure_user_git_credentials_table")

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        await dbs._ensure_user_git_credentials_table(conn)
        await dbs._ensure_user_git_credentials_table(conn)

    async with engine.connect() as conn:
        columns = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(user_git_credentials)"))).fetchall()
        }
        foreign_keys = (
            await conn.execute(text("PRAGMA foreign_key_list(user_git_credentials)"))
        ).fetchall()

    assert columns == {"user_id", "encrypted_token", "updated_at"}
    assert len(foreign_keys) == 1
    assert foreign_keys[0][2] == "users"
    await engine.dispose()


@pytest.mark.asyncio
async def test_teamcycle_shadow_migrations_select_mysql_columns(monkeypatch):
    from app.db import session as dbs

    statements = []

    class Conn:
        dialect = SimpleNamespace(name="mysql")

        async def execute(self, statement):
            sql = str(statement)
            statements.append(sql)
            if sql == "SHOW COLUMNS FROM projects":
                return SimpleNamespace(fetchall=lambda: [
                    ("source",), ("external_project_id",),
                    ("external_project_key",), ("external_metadata",),
                    ("external_visible",),
                ])
            if sql == "SHOW COLUMNS FROM requirements":
                return SimpleNamespace(fetchall=lambda: [
                    ("source",), ("external_project_id",),
                    ("external_requirement_id",), ("external_version_id",),
                    ("external_state",), ("external_status_name",),
                    ("external_visible",),
                ])
            return SimpleNamespace(fetchall=lambda: [("table", 0, "existing_index")])

    conn = Conn()
    assert hasattr(dbs, "_ensure_teamcycle_project_columns")
    assert hasattr(dbs, "_ensure_teamcycle_requirement_columns")
    await dbs._ensure_teamcycle_project_columns(conn)
    await dbs._ensure_teamcycle_requirement_columns(conn)

    assert statements[0] == "SHOW COLUMNS FROM projects"
    assert "SHOW INDEX FROM projects" in statements
    assert "SHOW COLUMNS FROM requirements" in statements
    assert "SHOW INDEX FROM requirements" in statements


@pytest.mark.asyncio
async def test_init_db_runs_requirement_column_migration_for_mysql(monkeypatch):
    from app.db import session as dbs

    calls = []

    class FakeConn:
        async def run_sync(self, _fn):
            calls.append("create_all")

    class FakeBeginContext:
        async def __aenter__(self):
            return FakeConn()

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class FakeEngine:
        dialect = SimpleNamespace(name="mysql")

        def begin(self):
            return FakeBeginContext()

    async def _record(name):
        calls.append(name)

    monkeypatch.setattr(dbs, "engine", FakeEngine())
    monkeypatch.setattr(dbs, "ensure_db_parent_dir", lambda *_args: calls.append("ensure_dir"))
    monkeypatch.setattr(
        dbs, "_ensure_model_configs_appkey", lambda *_args: _record("appkey")
    )
    monkeypatch.setattr(
        dbs, "_ensure_projects_enhanced_columns", lambda *_args: _record("projects")
    )
    monkeypatch.setattr(
        dbs, "_ensure_requirements_table", lambda *_args: _record("requirements_table")
    )
    monkeypatch.setattr(
        dbs, "_ensure_requirements_extra_columns", lambda *_args: _record("requirements_extra")
    )
    monkeypatch.setattr(
        dbs, "_ensure_pipeline_runs_requirement_id", lambda *_args: _record("pipeline_runs_requirement")
    )
    monkeypatch.setattr(
        dbs, "_ensure_run_stages_table", lambda *_args: _record("run_stages")
    )
    monkeypatch.setattr(
        dbs, "_ensure_pipelines_type_column", lambda *_args: _record("pipelines_type")
    )
    monkeypatch.setattr(
        dbs, "_ensure_pipelines_description_column", lambda *_args: _record("pipelines_description")
    )
    monkeypatch.setattr(
        dbs, "_ensure_teamcycle_project_columns", lambda *_args: _record("teamcycle_projects"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_teamcycle_requirement_columns", lambda *_args: _record("teamcycle_requirements"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_user_git_credentials_table", lambda *_args: _record("user_git_credentials"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_project_git_columns", lambda *_args: _record("project_git"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_requirement_chat_messages_table", lambda *_args: _record("requirement_chat_messages"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_workflow_node_runs_message_column", lambda *_args: _record("workflow_node_runs_message"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_automation_api_columns", lambda *_args: _record("automation_api"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_automation_ui_import_columns", lambda *_args: _record("automation_ui_imports"), raising=False
    )
    monkeypatch.setattr(
        dbs, "_ensure_automation_ui_columns", lambda *_args: _record("automation_ui"), raising=False
    )

    await dbs.init_db()

    assert calls == [
        "create_all",
        "requirements_extra",
        "pipeline_runs_requirement",
        "workflow_node_runs_message",
        "teamcycle_projects",
        "project_git",
        "teamcycle_requirements",
        "user_git_credentials",
        "requirement_chat_messages",
        "automation_api",
        "automation_ui_imports",
        "automation_ui",
    ]


@pytest.mark.asyncio
async def test_init_db_migrates_legacy_ui_import_tables(tmp_path, monkeypatch):
    """旧库若已存在 automation_ui_* 表，也要补齐导入所需的新列。"""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db import session as dbs

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy_ui.db'}")
    dbs.enable_sqlite_fk(engine)
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(32) UNIQUE,
                password_hash VARCHAR(128),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await conn.execute(text("""
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(120) NOT NULL,
                owner_id INTEGER NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(16) DEFAULT 'active',
                color VARCHAR(7) DEFAULT '#7c3aed',
                progress INTEGER DEFAULT 0
            )
        """))
        await conn.execute(text("""
            CREATE TABLE automation_ui_page_imports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                page_name VARCHAR(160) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await conn.execute(text("""
            CREATE TABLE automation_ui_elements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name VARCHAR(160) NOT NULL,
                selector VARCHAR(512) NOT NULL,
                selector_type VARCHAR(32) DEFAULT 'css',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))

    monkeypatch.setattr(dbs, "engine", engine)
    await dbs.init_db()

    async with engine.connect() as conn:
        import_cols = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(automation_ui_page_imports)"))).fetchall()
        }
        element_cols = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(automation_ui_elements)"))).fetchall()
        }

    assert {"status", "html_file_path", "extracted_json_path", "extracted_md_path", "summary", "error", "updated_at"} <= import_cols
    assert {"import_id", "page_name", "page_url", "source_kind", "artifact_path"} <= element_cols
    await engine.dispose()


@pytest.mark.asyncio
async def test_automation_ui_case_migration_adds_case_and_plan_columns(tmp_path):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db import session as dbs

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy_ui_cases.db'}")
    async with engine.begin() as conn:
        await conn.execute(text("""
            CREATE TABLE automation_ui_elements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name VARCHAR(160) NOT NULL,
                selector VARCHAR(512) NOT NULL,
                selector_type VARCHAR(32) DEFAULT 'css',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await conn.execute(text("""
            CREATE TABLE automation_ui_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name VARCHAR(160) NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """))
        await conn.execute(text("""
            CREATE TABLE automation_ui_test_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name VARCHAR(160) NOT NULL
            )
        """))
        await conn.execute(
            text(
                "INSERT INTO automation_ui_cases "
                "(project_id, name) "
                "VALUES (1, 'legacy case')"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO automation_ui_test_plans "
                "(project_id, name) "
                "VALUES (1, 'legacy plan')"
            )
        )

    async with engine.begin() as conn:
        await dbs._ensure_automation_ui_columns(conn)

    async with engine.connect() as conn:
        case_cols = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(automation_ui_cases)"))).fetchall()
        }
        tables = {
            row[0]
            for row in (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).fetchall()
        }
        plan_cols = {
            row[1]
            for row in (await conn.execute(text("PRAGMA table_info(automation_ui_test_plans)"))).fetchall()
        }
        row = (await conn.execute(
            text("SELECT natural_language, priority FROM automation_ui_cases WHERE name='legacy case'")
        )).first()

    assert {
        "target_url",
        "natural_language",
        "priority",
        "description",
        "assertion_text",
        "steps",
        "status",
        "plan_path",
        "script_path",
        "script_review_status",
        "last_healing_id",
        "script_version",
        "latest_result",
        "updated_at",
    } <= case_cols
    assert "automation_ui_script_healings" in tables
    assert {"case_ids", "environment", "created_at", "updated_at"} <= plan_cols
    assert row == ("", "P0")
    await engine.dispose()
