"""测试夹具：每个测试用独立临时 SQLite，覆盖 get_session 依赖。"""
import os
# Keep pytest collection isolated from any developer/host repository .env.
# Individual Settings tests use explicit fake paths when exercising dotenv.
os.environ["AITESTHUB_SETTINGS_ENV_FILE"] = os.devnull
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789abcdef")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:////tmp/ai-test-hub-pytest-bootstrap.db")
# PROJECT_SECRET_KEY（KEK）必须与 JWT_SECRET 一样在 app import 之前注入：
# app/config.py 在模块导入期实例化全局 settings，而本文件
# `from app.config import settings` 在 pytest collection 期触发——此时任何
# fixture（含 autouse temp_db）都尚未运行。缺失将立即 ValidationError 致
# 整个 collection 崩溃。此处理镜像上方 JWT_SECRET 的 setdefault。
from cryptography.fernet import Fernet
os.environ.setdefault("PROJECT_SECRET_KEY", Fernet.generate_key().decode())

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.db import session as db_session
from app.db.models import Base


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    """每个测试用临时库：同步建表 + 异步会话工厂 + 覆盖 get_session。"""
    db_file = tmp_path / "test.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")
    monkeypatch.setenv("JWT_SECRET", "test-secret-0123456789abcdef")
    # settings 在导入时已实例化，jwt_secret 已绑旧值；强制重载
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-0123456789abcdef")
    # 每用例独立 KEK + 重置 crypto 单例缓存（避免跨用例复用旧 KEK 的 Fernet）
    monkeypatch.setattr(settings, "project_secret_key", Fernet.generate_key().decode())
    from app.services import crypto as _crypto
    _crypto._fernet = None

    # 同步建表（一次性，简单可靠）
    sync_engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(sync_engine)
    sync_engine.dispose()

    # 异步引擎/会话工厂供路由使用
    engine = create_async_engine(url)
    # 让测试替换引擎与生产一致地开启 PRAGMA foreign_keys=ON
    # （路由实际使用的就是此替换引擎；不注册会导致 ondelete 不生效、级联测试失败）
    db_session.enable_sqlite_fk(engine)
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_session, "SessionLocal", SessionLocal)

    async def get_test_session():
        async with SessionLocal() as s:
            yield s

    from app.db.session import get_session
    from app.main import app
    app.dependency_overrides[get_session] = get_test_session
    yield
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client():
    from app.main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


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
