"""回归任务（Phase 2）测试：任务创建/快照、Worker 执行、取消/重试、租约恢复。"""
import json
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.db.models import AutomationRegressionTask, AutomationRegressionTaskItem
from app.modules.regression.runners import internal_upload_runner, ws_query_runner
from app.modules.regression.workers import regression_worker, task_lease

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def db_session_factory():
    """返回被 conftest temp_db 替换的测试会话工厂（每个用例独立临时库）。"""
    from app.db import session as db_session

    return db_session.SessionLocal

BASE = "/api/projects"


async def _login_and_create_project(client, username, project_name):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": project_name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _env(client, project_id, name="任务环境", token="env-secret-999"):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={"name": name, "http_address": "https://example.test", "ws_address": "wss://example.test", "auth_token": token},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _data(client, project_id, env_id, agent="任务数据", **overrides):
    payload = {
        "environment_id": env_id, "name": "", "data_type": "agent",
        "verification_method": "query_input", "file_format": "", "agent": agent,
        "workflow_name": "", "username": "u@test.com", "robot_id": "",
        "robot_key": "robot-key-task", "robot_token": "robot-token-task",
        "questions": ["问题一", "问题二"], "flow_uuid": "", "tenant_name": "", "is_enabled": True,
    }
    payload.update(overrides)
    response = await client.post(f"{BASE}/{project_id}/automation/regression/data", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def _task(client, project_id, env_id, name="回归任务"):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={"environment_id": env_id, "name": name, "version": "v1.0"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_create_task_generates_items_with_secret_snapshot(client, db_session_factory):
    project_id = await _login_and_create_project(client, "task_create", "任务项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])

    task = await _task(client, project_id, env["id"])
    assert task["status"] == "pending"
    assert task["total_count"] == 1
    assert task["pending_count"] == 1
    assert task["execution_no"].startswith("RG")

    items = await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/items")
    assert items.status_code == 200
    assert items.json()["count"] == 1
    assert items.json()["results"][0]["status"] == "pending"

    # 数据快照只含 Secret ID，不含明文凭据
    async with db_session_factory() as db:
        row = (await db.execute(select(AutomationRegressionTaskItem).limit(1))).scalars().first()
        snapshot = row.data_snapshot
    assert isinstance(snapshot["robot_key_secret_id"], int)
    assert isinstance(snapshot["robot_token_secret_id"], int)
    assert "robot-key-task" not in json.dumps(snapshot)
    assert "robot-token-task" not in json.dumps(snapshot)


async def test_create_task_workflow_upload_only_produces_offline_task(client):
    """对话流+上传文件：内网已下线，建任务只产 1 条 offline_task item。"""
    project_id = await _login_and_create_project(client, "task_workflow_upload", "离线任务项目")
    env = await _env(client, project_id)
    await _data(
        client,
        project_id,
        env["id"],
        data_type="workflow",
        verification_method="upload_image",
        file_format="image",
        questions=[],
        flow_uuid="flow-offline-task",
    )

    task = await _task(client, project_id, env["id"])
    items = await client.get(
        f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/items"
    )

    assert items.status_code == 200
    assert items.json()["count"] == 1
    assert items.json()["results"][0]["api_type"] == "offline_task"


async def test_worker_processes_task_and_aggregates(client, monkeypatch):
    project_id = await _login_and_create_project(client, "task_run", "执行项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return (
            True,
            "",
            {
                "request": {"question": "问题一", "cybertron_robot_key": "plain-key", "segment_code": "plain-seg"},
                "final_response": {"code": "000000", "data": {"answer": "好的"}},
            },
        )

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)

    await regression_worker.process_task(task["id"])

    detail = await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}")
    body = detail.json()
    assert body["status"] == "passed"
    assert body["passed_count"] == 1
    assert body["failed_count"] == 0
    assert body["progress"] == 100
    assert body["worker_id"] == ""

    items = (await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/items")).json()
    item = items["results"][0]
    assert item["status"] == "passed"
    assert item["attempt_no"] == 1
    assert item["duration_ms"] >= 0
    assert "plain-key" not in json.dumps(item["result_data"])
    assert "plain-seg" not in json.dumps(item["result_data"])


async def test_worker_executes_stored_internal_api_item(client, db_session_factory, monkeypatch):
    """存量 internal_api 明细（历史上已冻结）在 worker 中仍会执行，不被误伤。"""
    project_id = await _login_and_create_project(client, "task_internal_run", "内网执行项目")
    env = await _env(client, project_id)

    # 内网任务已下线：无法通过创建数据行产生 internal_api item，直接向 DB 插入
    # 一条「冻结为 internal_api」的历史明细，验证存量执行路径未破坏。
    async with db_session_factory() as db:
        task = AutomationRegressionTask(
            project_id=project_id,
            environment_id=env["id"],
            name="存量内网任务",
            version="",
            status="pending",
            execution_count=1,
        )
        db.add(task)
        await db.flush()
        task.execution_no = f"RG{task.id:05d}-123456"
        db.add(
            AutomationRegressionTaskItem(
                project_id=project_id,
                task_id=task.id,
                data_type="workflow",
                verification_method="query_input",
                api_type="internal_api",
                status="pending",
                max_attempts=1,
                data_snapshot={
                    "regression_data_id": 0,
                    "project_id": project_id,
                    "environment_id": env["id"],
                    "environment_name": env["name"],
                    "data_type": "workflow",
                    "verification_method": "query_input",
                    "file_format": "",
                    "flow_uuid": "flow-internal-task",
                    "questions": [],
                    "expected_answers": [],
                    "http_address": env["http_address"],
                    "ws_address": env["ws_address"],
                },
            )
        )
        await db.commit()
        task_id = task.id

    called = False

    async def _fake_internal_verify(ws_url, http_url, data_row, **kwargs):
        nonlocal called
        called = True
        assert data_row.questions == []
        return True, "", {"final_response": {"code": "000000"}}

    monkeypatch.setattr(
        internal_upload_runner,
        "execute_internal_api_upload_verification",
        _fake_internal_verify,
    )

    await regression_worker.process_task(task_id)

    detail = (
        await client.get(
            f"{BASE}/{project_id}/automation/regression/tasks/{task_id}"
        )
    ).json()
    assert called is True
    assert detail["status"] == "passed"


async def test_worker_marks_item_failed_and_task_failed(client, monkeypatch):
    project_id = await _login_and_create_project(client, "task_fail", "失败项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return False, "验证失败: answer 为空", {"request": {"question": "q"}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)

    await regression_worker.process_task(task["id"])

    detail = (await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}")).json()
    assert detail["status"] == "failed"
    assert detail["failed_count"] == 1
    item = (await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/items")).json()["results"][0]
    assert item["status"] == "failed"
    assert "answer 为空" in item["error_message"]


async def test_cancel_pending_task_and_blocked_on_ended(client):
    project_id = await _login_and_create_project(client, "task_cancel", "取消项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    response = await client.post(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    # 已结束任务不可再取消
    response = await client.post(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/cancel")
    assert response.status_code == 409


async def test_retry_creates_new_task_with_source(client):
    project_id = await _login_and_create_project(client, "task_retry", "重试项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    response = await client.post(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/retry")
    assert response.status_code == 201, response.text
    new_task = response.json()
    assert new_task["id"] != task["id"]
    assert new_task["source_task_id"] == task["id"]
    assert new_task["status"] == "pending"


async def test_worker_lease_recovery(client, db_session_factory):
    project_id = await _login_and_create_project(client, "task_lease", "租约项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    # 认领为 running，并把租约改为过期
    async with db_session_factory() as db:
        claimed = await task_lease.claim_task(
            db, worker_id="worker-test", now=datetime.now(UTC), lease_seconds=60
        )
        assert claimed.id == task["id"]
        claimed.lease_expires_at = datetime.now(UTC) - timedelta(seconds=120)
        await db.commit()

    async with db_session_factory() as db:
        recovered = await task_lease.recover_expired_leases(
            db, now=datetime.now(UTC), lease_seconds=60
        )
        assert recovered == 1

    # 中断任务可被再次认领
    async with db_session_factory() as db:
        again = await task_lease.claim_task(
            db, worker_id="worker-test", now=datetime.now(UTC), lease_seconds=60
        )
        assert again.id == task["id"]
        assert again.status == "running"


async def test_delete_running_task_blocked(client, db_session_factory):
    project_id = await _login_and_create_project(client, "task_del", "删除项目")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    # 模拟执行中
    async with db_session_factory() as db:
        row = await db.get(AutomationRegressionTask, task["id"])
        row.status = "running"
        await db.commit()

    response = await client.delete(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}")
    assert response.status_code == 409

    # 结束后可删除
    async with db_session_factory() as db:
        row = await db.get(AutomationRegressionTask, task["id"])
        row.status = "failed"
        await db.commit()
    response = await client.delete(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}")
    assert response.status_code == 204


async def test_create_task_accepts_legacy_internal_api_rows(client, db_session_factory):
    """不配 Question 的对话流行也能建任务（走初始化验证，不是空任务）。"""
    project_id = await _login_and_create_project(client, "task_only_internal", "仅内网项目")
    env = await _env(client, project_id)

    # 直插一条不配 Question 的对话流数据行，确认建任务不被空任务守卫误拒
    async with db_session_factory() as db:
        from app.db.models import AutomationRegressionData

        db.add(
            AutomationRegressionData(
                project_id=project_id,
                environment_id=env["id"],
                name="仅内网行",
                data_type="workflow",
                verification_method="query_input",
                agent="仅初始化验证",
                flow_uuid="flow-internal-only",
                is_enabled=True,
            )
        )
        await db.commit()

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={"environment_id": env["id"], "name": "任务", "version": "v1"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"


async def test_retry_accepts_environment_with_legacy_internal_api_rows(client, db_session_factory):
    """重试：环境启用行是不配 Question 的对话流时同样可以重试。"""
    project_id = await _login_and_create_project(client, "retry_only_internal", "仅内网重试项目")
    env = await _env(client, project_id)

    # 环境只有一条不配 Question 的对话流行 → 不能被视为「没有可执行数据」
    async with db_session_factory() as db:
        from app.db.models import AutomationRegressionData

        db.add(
            AutomationRegressionData(
                project_id=project_id,
                environment_id=env["id"],
                name="仅内网行",
                data_type="workflow",
                verification_method="query_input",
                agent="仅初始化验证",
                flow_uuid="flow-internal-only",
                is_enabled=True,
            )
        )
        source = AutomationRegressionTask(
            project_id=project_id,
            environment_id=env["id"],
            name="历史任务",
            status="failed",
            execution_count=1,
        )
        db.add(source)
        await db.flush()
        source.execution_no = f"RG{source.id:05d}-123456"
        await db.commit()
        source_id = source.id

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks/{source_id}/retry"
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"
