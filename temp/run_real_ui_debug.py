import asyncio
import json
import os
import sys
import time
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

os.environ["AITESTHUB_SETTINGS_ENV_FILE"] = os.devnull
os.environ["JWT_SECRET"] = "test-secret-0123456789abcdef"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:////tmp/ai-test-hub-ui-real-debug-bootstrap.db"
os.environ["PROJECT_SECRET_KEY"] = Fernet.generate_key().decode()

from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.db import session as db_session
from app.db.models import Base
from app.db.session import get_session
from app.main import app


async def main():
    stamp = int(time.time())
    run_dir = ROOT / "temp" / f"ui-real-debug-{stamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    workspace = run_dir / "workspace"
    db_file = run_dir / "test.db"
    page_path = run_dir / "login.html"
    page_path.write_text(
        """
        <html>
          <head><title>Login page</title></head>
          <body>
            <button id="login">Login</button>
            <div id="home">Home page</div>
          </body>
        </html>
        """,
        encoding="utf-8",
    )
    page_url = page_path.as_uri()

    settings.database_url = f"sqlite+aiosqlite:///{db_file}"
    settings.workspace_dir = workspace
    settings.jwt_secret = "test-secret-0123456789abcdef"
    settings.project_secret_key = Fernet.generate_key().decode()

    sync_engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(sync_engine)
    sync_engine.dispose()

    engine = create_async_engine(settings.database_url)
    db_session.enable_sqlite_fk(engine)
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    db_session.engine = engine
    db_session.SessionLocal = SessionLocal

    async def get_test_session():
        async with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            username = f"ui_debug_{stamp}"
            register = await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
            login = await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
            project_response = await client.post("/api/projects", json={"name": "Real UI Debug Project"})
            project_id = project_response.json()["id"]

            element_response = await client.post(
                f"/api/projects/{project_id}/automation/ui/elements",
                json={
                    "name": "Login button",
                    "page_name": "Login page",
                    "page_url": page_url,
                    "selector": "#login",
                    "selector_type": "css",
                    "description": "submit login",
                },
            )
            case_response = await client.post(
                f"/api/projects/{project_id}/automation/ui/cases",
                json={
                    "name": "Local login smoke",
                    "target_url": page_url,
                    "natural_language": "Open Login page and click Login button",
                    "assertion_text": "Home page is visible",
                },
            )
            case_id = case_response.json()["id"]
            debug_response = await client.post(f"/api/projects/{project_id}/automation/ui/cases/{case_id}/debug")
            debug_payload = debug_response.json()
            artifacts = debug_payload.get("artifacts") or {}

            result = {
                "run_dir": str(run_dir),
                "register_status": register.status_code,
                "login_status": login.status_code,
                "project_status": project_response.status_code,
                "element_status": element_response.status_code,
                "case_status": case_response.status_code,
                "debug_status": debug_response.status_code,
                "run_status": debug_payload.get("status"),
                "summary": debug_payload.get("summary"),
                "plan_path": debug_payload.get("plan_path"),
                "script_path": debug_payload.get("script_path"),
                "screenshots": len(artifacts.get("screenshots") or []),
                "videos": len(artifacts.get("videos") or []),
                "traces": len(artifacts.get("traces") or []),
                "ai_assertion": debug_payload.get("ai_assertion"),
                "failure_analysis": debug_payload.get("failure_analysis"),
                "logs": debug_payload.get("logs"),
            }
            print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
