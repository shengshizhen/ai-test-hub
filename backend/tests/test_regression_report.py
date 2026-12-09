"""回归报告（Phase 3）测试：报告生成、失败分析、下载与删除。"""
import pytest

from app.modules.regression.runners import ws_query_runner
from app.modules.regression.services import report_service
from app.modules.regression.workers import regression_worker

pytestmark = pytest.mark.asyncio

BASE = "/api/projects"


async def _project(client, username="report_user"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "报告项目"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _env(client, project_id):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={"name": "报告环境", "http_address": "https://example.test", "ws_address": "wss://example.test", "auth_token": "token"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _data(client, project_id, env_id, agent="报告数据"):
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


async def _task(client, project_id, env_id):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={"environment_id": env_id, "name": "报告任务", "version": "v1.0"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_worker_auto_generates_report_on_success(client, monkeypatch):
    project_id = await _project(client)
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return True, "", {"request": {"question": "你好"}, "final_response": {"code": "000000", "data": {"answer": "好的"}}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    await regression_worker.process_task(task["id"])

    reports = await client.get(f"{BASE}/{project_id}/automation/regression/reports")
    assert reports.status_code == 200
    body = reports.json()
    assert body["count"] >= 1
    report = body["results"][0]
    assert report["task_id"] == task["id"]
    assert report["status"] == "done"
    assert report["summary"]["passed"] == 1
    assert report["summary"]["total"] == 1

    detail = await client.get(f"{BASE}/{project_id}/automation/regression/reports/{report['id']}")
    content = detail.json()["content"]
    assert "# 回归测试报告" in content
    assert "## 执行概览" in content
    assert "报告数据" in content

    download = await client.get(f"{BASE}/{project_id}/automation/regression/reports/{report['id']}/download?format=md")
    assert download.status_code == 200
    assert "回归测试报告" in download.text


async def test_report_includes_failure_analysis(client, monkeypatch):
    project_id = await _project(client, "report_fail")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return False, "验证失败: 回答不符合预期", {"request": {"question": "你好"}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    await regression_worker.process_task(task["id"])

    reports = await client.get(f"{BASE}/{project_id}/automation/regression/reports")
    report = reports.json()["results"][0]
    assert report["summary"]["failed"] == 1
    assert report["summary"]["failure_types"]["business"] == 1

    detail = await client.get(f"{BASE}/{project_id}/automation/regression/reports/{report['id']}")
    content = detail.json()["content"]
    assert "## 失败分析" in content
    assert "是否建议重试" in content


async def test_failure_analysis_error_keeps_task_result_and_generates_report(
    client, monkeypatch
):
    project_id = await _project(client, "report_analysis_fallback")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return False, "验证失败: 回答为空", {"request": {}}

    async def _fail_analysis(*args, **kwargs):
        raise RuntimeError("analysis skill unavailable")

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    monkeypatch.setattr(report_service, "_analyze_failures", _fail_analysis)

    await regression_worker.process_task(task["id"])

    task_detail = await client.get(
        f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}"
    )
    assert task_detail.json()["status"] == "failed"

    reports = await client.get(f"{BASE}/{project_id}/automation/regression/reports")
    assert reports.json()["count"] == 1
    report = reports.json()["results"][0]
    assert report["summary"]["failed"] == 1
    assert "analysis_error" in report["summary"]


async def test_generate_report_requires_finished_task(client):
    project_id = await _project(client, "report_running")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    # 未结束任务（pending）不可生成报告
    response = await client.post(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/generate-report")
    assert response.status_code == 400


async def test_manual_generate_and_delete_report(client, monkeypatch):
    project_id = await _project(client, "report_manual")
    env = await _env(client, project_id)
    await _data(client, project_id, env["id"])
    task = await _task(client, project_id, env["id"])

    async def _fake_verify(ws_url, data_row, **kwargs):
        return True, "", {"request": {}, "final_response": {"code": "000000", "data": {"answer": "ok"}}}

    monkeypatch.setattr(ws_query_runner, "execute_query_input_verification", _fake_verify)
    await regression_worker.process_task(task["id"])

    # 手动重新生成
    response = await client.post(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/generate-report")
    assert response.status_code == 201, response.text
    report = response.json()
    assert report["status"] == "done"

    # 删除报告
    response = await client.delete(f"{BASE}/{project_id}/automation/regression/reports/{report['id']}")
    assert response.status_code == 204
    response = await client.get(f"{BASE}/{project_id}/automation/regression/reports/{report['id']}")
    assert response.status_code == 403
