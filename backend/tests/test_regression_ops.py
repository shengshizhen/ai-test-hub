"""回归运维（Phase 4）测试：Worker 状态、定时调度、失败告警、概览趋势。"""
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationRegressionSchedule
from app.modules.regression.runners import ws_query_runner
from app.modules.regression.services import ops_service
from app.modules.regression.workers import regression_worker

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def db_session_factory():
    """返回被 conftest temp_db 替换的测试会话工厂（每个用例独立临时库）。"""
    from app.db import session as db_session

    return db_session.SessionLocal

BASE = "/api/projects"


async def _project(client, username="ops_user"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "运维项目"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _env(client, project_id):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={"name": "运维环境", "http_address": "https://example.test", "ws_address": "wss://example.test", "auth_token": "t"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _data(client, project_id, env_id, agent="运维数据"):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json={
            "environment_id": env_id, "data_type": "agent",
            "verification_method": "query_input", "agent": agent,
            "robot_key": "rk", "robot_token": "rt", "questions": ["你好"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_worker_status_endpoint(client, db_session_factory):
    project_id = await _project(client)
    await _env(client, project_id)

    response = await client.get(f"{BASE}/{project_id}/automation/regression/worker/status")
    assert response.status_code == 200
    body = response.json()
    assert body["online"] is False
    assert body["status"] == "stopped"
    assert body["pending_tasks"] == 0

    # 手动写一次心跳后应判定在线
    async with db_session_factory() as db:
        await ops_service.upsert_worker_state(db, worker_id="worker-test", status="idle", current_task_id=None)
    response = await client.get(f"{BASE}/{project_id}/automation/regression/worker/status")
    assert response.json()["online"] is True
    assert response.json()["worker_id"] == "worker-test"


async def test_schedule_crud_and_validation(client):
    project_id = await _project(client, "ops_schedule")
    env = await _env(client, project_id)

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/schedules",
        json={"environment_id": env["id"], "name": "每日回归", "cron": "0 2 * * *"},
    )
    assert response.status_code == 201, response.text
    schedule = response.json()
    assert schedule["is_enabled"] is True
    assert schedule["next_run_at"] is not None

    # 无效 cron → 400
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/schedules",
        json={"environment_id": env["id"], "name": "坏", "cron": "not-a-cron"},
    )
    assert response.status_code == 400

    # 列表 + 更新 + 删除
    listing = await client.get(f"{BASE}/{project_id}/automation/regression/schedules")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    response = await client.patch(
        f"{BASE}/{project_id}/automation/regression/schedules/{schedule['id']}",
        json={"is_enabled": False, "cron": "30 4 * * *"},
    )
    assert response.status_code == 200
    assert response.json()["is_enabled"] is False

    response = await client.delete(f"{BASE}/{project_id}/automation/regression/schedules/{schedule['id']}")
    assert response.status_code == 204


async def test_run_due_schedules_creates_task(client, db_session_factory):
    project_id = await _project(client, "ops_due")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])

    schedule = await ops_service.create_schedule(
        db_session_factory(),
        project_id=project_id,
        environment_id=env["id"],
        name="到期调度",
        cron="*/5 * * * *",
        data_ids=[],
        created_by=None,
    )
    # 把 next_run_at 改为过去，触发执行
    async with db_session_factory() as db:
        row = await db.get(AutomationRegressionSchedule, schedule.id)
        row.next_run_at = datetime.now(UTC) - timedelta(minutes=1)
        await db.commit()

    async with db_session_factory() as db:
        created = await ops_service.run_due_schedules(db)
    assert created == 1

    async with db_session_factory() as db:
        row = await db.get(AutomationRegressionSchedule, schedule.id)
        naive_now = datetime.now(UTC).replace(tzinfo=None)
        assert row.last_run_at is not None
        assert row.next_run_at is not None and row.next_run_at > naive_now

    tasks = await client.get(f"{BASE}/{project_id}/automation/regression/tasks")
    assert tasks.json()["count"] == 1
    assert "定时" in tasks.json()["results"][0]["name"]


async def test_run_due_schedules_rolls_back_after_creation_failure(
    client, db_session_factory, monkeypatch
):
    project_id = await _project(client, "ops_due_rollback")
    env = await _env(client, project_id)
    schedule = await ops_service.create_schedule(
        db_session_factory(),
        project_id=project_id,
        environment_id=env["id"],
        name="rollback schedule",
        cron="*/5 * * * *",
        data_ids=[],
        created_by=None,
    )
    async with db_session_factory() as db:
        row = await db.get(AutomationRegressionSchedule, schedule.id)
        row.next_run_at = datetime.now(UTC) - timedelta(minutes=1)
        await db.commit()

    async def _fail_create_task(*args, **kwargs):
        raise RuntimeError("forced schedule task creation failure")

    rollback_calls = 0
    original_rollback = AsyncSession.rollback

    async def _tracked_rollback(self):
        nonlocal rollback_calls
        rollback_calls += 1
        return await original_rollback(self)

    monkeypatch.setattr(ops_service.task_service, "create_task", _fail_create_task)
    monkeypatch.setattr(AsyncSession, "rollback", _tracked_rollback)

    async with db_session_factory() as db:
        created = await ops_service.run_due_schedules(db)

    assert created == 0
    assert rollback_calls == 1


async def test_alert_created_on_task_failure(client, monkeypatch):
    project_id = await _project(client, "ops_alert")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])

    task_response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={"environment_id": env["id"], "name": "失败告警任务"},
    )
    task = task_response.json()

    async def _fake_verify(ws_url, data_row, **kwargs):
        return False, "验证失败: 回答不符合预期", {"request": {}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    await regression_worker.process_task(task["id"])

    alerts = await client.get(f"{BASE}/{project_id}/automation/regression/alerts")
    assert alerts.status_code == 200
    body = alerts.json()
    assert body["count"] == 1
    alert = body["results"][0]
    assert alert["task_id"] == task["id"]
    assert alert["severity"] == "error"
    assert alert["read"] is False

    # 标记已读
    response = await client.post(f"{BASE}/{project_id}/automation/regression/alerts/{alert['id']}/read")
    assert response.status_code == 200
    assert response.json()["read"] is True


async def test_overview_includes_trend_and_failure_distribution(client, monkeypatch):
    project_id = await _project(client, "ops_trend")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])

    task_response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={"environment_id": env["id"], "name": "趋势任务"},
    )
    task = task_response.json()

    async def _fake_verify(ws_url, data_row, **kwargs):
        return True, "", {"request": {}, "final_response": {"code": "000000", "data": {"answer": "ok"}}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    await regression_worker.process_task(task["id"])

    overview = await client.get(f"{BASE}/{project_id}/automation/regression/overview")
    body = overview.json()
    assert body["statistics"]["total_tasks"] == 1
    assert len(body["trend"]) == 7
    assert any(day["count"] >= 1 for day in body["trend"])
    assert "failure_distribution" in body
