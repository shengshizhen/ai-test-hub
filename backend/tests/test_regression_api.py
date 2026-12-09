"""回归测试模块（Phase 1）API 测试：项目隔离、Secret 不回显、删除保护、
条件校验、Excel 导入、调试分发与脱敏、概览统计。"""
import io

import pytest
from openpyxl import Workbook

from app.modules.regression.runners import ws_workflow_query_runner

pytestmark = pytest.mark.asyncio

BASE = "/api/projects"


async def _login_and_create_project(client, username, project_name):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": project_name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _create_env(client, project_id, name="测试环境", token="secret-token-1234"):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={
            "name": name,
            "http_address": "https://example.test",
            "ws_address": "wss://example.test",
            "auth_token": token,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _create_data(client, project_id, env_id, agent="示例智能体", **overrides):
    payload = {
        "environment_id": env_id,
        "name": "",
        "data_type": "agent",
        "verification_method": "query_input",
        "file_format": "",
        "agent": agent,
        "workflow_name": "",
        "username": "shizhen.sheng@brgroup.com",
        "robot_id": "",
        "robot_key": "robot-key-abc",
        "robot_token": "robot-token-xyz",
        "questions": ["广州有什么好玩的？"],
        "flow_uuid": "",
        "tenant_name": "",
        "is_enabled": True,
    }
    payload.update(overrides)
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data", json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_project_isolation(client):
    # 同一用户同时是 A、B 两个项目的成员，验证项目级数据隔离
    await client.post("/api/auth/register", json={"username": "reg_iso", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "reg_iso", "password": "secret123"})
    project_a = (await client.post("/api/projects", json={"name": "项目A"})).json()["id"]
    project_b = (await client.post("/api/projects", json={"name": "项目B"})).json()["id"]

    env = await _create_env(client, project_a, "共享名")
    await _create_data(client, project_a, env["id"])

    # B 项目看不到 A 的数据
    response = await client.get(f"{BASE}/{project_b}/automation/regression/environments")
    assert response.status_code == 200
    assert response.json()["count"] == 0

    # 跨项目访问 A 的环境 → 403
    response = await client.get(
        f"{BASE}/{project_b}/automation/regression/environments/{env['id']}"
    )
    assert response.status_code == 403


async def test_environment_unique_name_per_project(client):
    project_id = await _login_and_create_project(client, "reg_unique", "唯一项目")
    await _create_env(client, project_id, "测试环境")

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={"name": "测试环境", "http_address": "https://x.test"},
    )
    assert response.status_code == 409


async def test_secrets_not_echoed_and_mask_shown(client):
    project_id = await _login_and_create_project(client, "reg_secret", "Secret项目")
    env = await _create_env(client, project_id, "带Token", token="super-secret-abc123")
    assert env["has_secret"] is True
    assert "super-secret-abc123" not in str(env["auth_token_masked"])
    assert env["auth_token_masked"].endswith("c123")

    detail = await client.get(
        f"{BASE}/{project_id}/automation/regression/environments/{env['id']}"
    )
    body = detail.json()
    assert "super-secret-abc123" not in str(body)

    data = await _create_data(client, project_id, env["id"])
    assert data["has_robot_key"] is True
    assert data["has_robot_token"] is True
    assert "robot-key-abc" not in str(data["robot_key_masked"])
    assert "robot-token-xyz" not in str(data["robot_token_masked"])

    # PATCH 传空 token 不应清空原凭据
    response = await client.patch(
        f"{BASE}/{project_id}/automation/regression/environments/{env['id']}",
        json={"description": "更新", "auth_token": ""},
    )
    assert response.status_code == 200
    assert response.json()["has_secret"] is True


async def test_environment_delete_protection(client):
    project_id = await _login_and_create_project(client, "reg_del", "删除项目")
    env = await _create_env(client, project_id, "被引用")
    await _create_data(client, project_id, env["id"], agent="引用数据")

    response = await client.delete(
        f"{BASE}/{project_id}/automation/regression/environments/{env['id']}"
    )
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["error_code"] == "environment_has_dependencies"
    assert detail["data_count"] == 1

    # 删除数据后可删除环境
    data = (await client.get(f"{BASE}/{project_id}/automation/regression/data")).json()["results"][0]
    await client.delete(f"{BASE}/{project_id}/automation/regression/data/{data['id']}")
    response = await client.delete(
        f"{BASE}/{project_id}/automation/regression/environments/{env['id']}"
    )
    assert response.status_code == 204


async def test_data_conditional_validation(client):
    project_id = await _login_and_create_project(client, "reg_val", "校验项目")
    env = await _create_env(client, project_id)

    # workflow 缺 flow_uuid
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json={
            "environment_id": env["id"], "data_type": "workflow",
            "verification_method": "query_input", "agent": "工作流A",
            "questions": ["q1"],
        },
    )
    assert response.status_code == 400

    # upload_image 缺 file_format
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json={
            "environment_id": env["id"], "data_type": "workflow",
            "verification_method": "upload_image", "agent": "上传A",
            "flow_uuid": "flow-1",
        },
    )
    assert response.status_code == 400

    # query_input 缺问题
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json={
            "environment_id": env["id"], "data_type": "agent",
            "verification_method": "query_input", "agent": "无问题",
        },
    )
    assert response.status_code == 400

    # business_type 已从模型/Schema 移除：老客户端仍传它时静默忽略（不 422），
    # 由 validate_data_payload 按 data_type/verification_method 正常校验
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json={
            "environment_id": env["id"], "data_type": "workflow",
            "verification_method": "query_input", "agent": "老客户端A",
            "business_type": "internal_api", "questions": ["存量问题"],
            "flow_uuid": "flow-1",
        },
    )
    assert response.status_code == 201, response.text


async def _build_excel_bytes(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "回归数据"
    headers = [
        "环境", "类型", "验证方式", "文件格式", "智能体", "对话流", "用户名",
        "Robot ID", "Robot Key", "Robot Token", "Flow UUID", "Question", "租户名称",
    ]
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


async def test_excel_import_per_row(client):
    project_id = await _login_and_create_project(client, "reg_import", "导入项目")
    await _create_env(client, project_id, "导入环境")
    await _create_data(client, project_id, (await client.get(
        f"{BASE}/{project_id}/automation/regression/environments")).json()["results"][0]["id"],
        agent="已存在数据")

    # 行1 成功；行2 环境不存在；行3 与行1 重复
    content = await _build_excel_bytes([
        ["导入环境", "智能体", "query输入", "", "新数据A", "", "u@test.com", "", "k1", "t1", "", "你好", ""],
        ["不存在环境", "智能体", "query输入", "", "坏数据B", "", "u@test.com", "", "k2", "t2", "", "你好", ""],
        ["导入环境", "智能体", "query输入", "", "新数据A", "", "u@test.com", "", "k3", "t3", "", "你好", ""],
    ])
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data/import",
        files={"file": ("data.xlsx", content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["total_count"] == 3
    assert body["success_count"] == 1
    assert body["failed_count"] == 1
    assert body["skipped_count"] == 1
    by_status = {item["status"] for item in body["details"]}
    assert by_status == {"success", "failed", "skipped"}

    # 导入历史可查
    imports = await client.get(f"{BASE}/{project_id}/automation/regression/data/imports")
    assert imports.status_code == 200
    assert imports.json()["count"] == 1
    import_detail = await client.get(
        f"{BASE}/{project_id}/automation/regression/data/imports/{body['id']}"
    )
    assert import_detail.status_code == 200
    assert len(import_detail.json()["details"]) == 3

    # 模板可下载
    template = await client.get(
        f"{BASE}/{project_id}/automation/regression/data/import-template"
    )
    assert template.status_code == 200
    assert template.content[:2] == b"PK"


async def test_debug_dispatch_keeps_raw_result(client, monkeypatch):
    project_id = await _login_and_create_project(client, "reg_debug", "调试项目")
    env = await _create_env(client, project_id, "调试环境")

    async def _fake_workflow_verify(ws_url, data_row, **kwargs):
        return (
            True,
            "",
            {
                "request": {
                    "question": "你好",
                    "cybertron_robot_key": "plain-key",
                    "cybertron_robot_token": "plain-token",
                    "segment_code": "plain-segment",
                },
                "final_response": {"code": "000000", "data": {"answer": "好的"}},
            },
        )

    monkeypatch.setattr(
        ws_workflow_query_runner,
        "execute_workflow_query_input_verification",
        _fake_workflow_verify,
    )

    data = await _create_data(
        client, project_id, env["id"], agent="工作流调试",
        data_type="workflow", flow_uuid="flow-debug-1",
    )

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data/{data['id']}/debug"
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "passed"
    assert body["regression_data_id"] == data["id"]
    items = body["items"]
    assert len(items) == 1
    assert items[0]["api_type"] == "openapi"

    result_data = items[0]["result_data"]
    result_text = str(result_data)
    # 调试结果保留原始请求/响应（不做脱敏），便于排查
    assert "plain-key" in result_text
    assert "plain-segment" in result_text
    assert result_data["questions"][0]["result"]["request"]["cybertron_robot_key"] == "plain-key"

    # 调试结果已持久化（原始）
    stored = await client.get(
        f"{BASE}/{project_id}/automation/regression/data/{data['id']}/debug"
    )
    assert stored.json()["debug_status"] == "passed"
    assert "plain-key" in str(stored.json()["debug_result"])


async def test_overview_statistics(client):
    project_id = await _login_and_create_project(client, "reg_overview", "概览项目")
    env = await _create_env(client, project_id, "概览环境")
    await _create_data(client, project_id, env["id"], agent="数据1")
    await _create_data(client, project_id, env["id"], agent="数据2")

    response = await client.get(
        f"{BASE}/{project_id}/automation/regression/overview"
    )
    assert response.status_code == 200
    stats = response.json()["statistics"]
    assert stats["total_environments"] == 1
    assert stats["total_data"] == 2
    assert stats["enabled_data"] == 2


async def test_data_batch_and_clone(client):
    project_id = await _login_and_create_project(client, "reg_batch", "批量项目")
    env = await _create_env(client, project_id, "批量环境")
    d1 = await _create_data(client, project_id, env["id"], agent="批量数据1")
    d2 = await _create_data(client, project_id, env["id"], agent="批量数据2")

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data/batch",
        json={"ids": [d1["id"], d2["id"]], "action": "disable"},
    )
    assert response.status_code == 200
    assert set(response.json()["succeeded_ids"]) == {d1["id"], d2["id"]}

    detail = await client.get(f"{BASE}/{project_id}/automation/regression/data/{d1['id']}")
    assert detail.json()["is_enabled"] is False

    clone = await client.post(
        f"{BASE}/{project_id}/automation/regression/data/{d1['id']}/clone"
    )
    assert clone.status_code == 200
    assert clone.json()["id"] != d1["id"]
    assert clone.json()["has_robot_key"] is True


async def test_task_item_debug_executes_snapshot_without_mutating_task_item(client, monkeypatch):
    project_id = await _login_and_create_project(client, "reg_task_item_debug", "任务明细调试")
    environment = await _create_env(client, project_id)
    data = await _create_data(client, project_id, environment["id"])

    task_response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks",
        json={
            "environment_id": environment["id"],
            "name": "明细调试任务",
            "version": "v1",
            "data_ids": [data["id"]],
        },
    )
    assert task_response.status_code == 201, task_response.text
    task_id = task_response.json()["id"]
    items_response = await client.get(
        f"{BASE}/{project_id}/automation/regression/tasks/{task_id}/items"
    )
    item = items_response.json()["results"][0]
    assert item["debug_status"] == ""
    assert item["debug_status_display"] == "--"
    assert item["has_debug_result"] is False

    async def fake_execute_task_item(
        db,
        task_item,
        workflow_upload_rows,
        *,
        cancel_check=None,
        max_attempts_override=None,
    ):
        assert task_item.id == item["id"]
        assert workflow_upload_rows == []
        assert max_attempts_override == 1
        return True, "", "", {"debug": "single-item"}

    from app.modules.regression import api_router

    monkeypatch.setattr(api_router.execution, "execute_task_item", fake_execute_task_item)

    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/tasks/{task_id}/items/{item['id']}/debug"
    )

    assert response.status_code == 200, response.text
    debug_result = response.json()
    assert debug_result["task_id"] == task_id
    assert debug_result["task_item_id"] == item["id"]
    assert debug_result["api_type"] == "openapi"
    assert debug_result["status"] == "passed"
    assert debug_result["result_data"] == {"debug": "single-item"}
    assert debug_result["debug_status"] == "passed"
    assert debug_result["debug_status_display"] == "调试通过"
    assert debug_result["debug_result_data"] == {"debug": "single-item"}
    assert debug_result["debugged_at"] is not None

    unchanged = await client.get(
        f"{BASE}/{project_id}/automation/regression/tasks/{task_id}/items"
    )
    unchanged_item = unchanged.json()["results"][0]
    assert unchanged_item["status"] == "pending"
    assert unchanged_item["error_message"] == ""
    assert unchanged_item["result_data"] == {}
    assert unchanged_item["debug_status"] == "passed"
    assert unchanged_item["debug_status_display"] == "调试通过"
    assert unchanged_item["debug_result_data"] == {"debug": "single-item"}
    assert unchanged_item["has_debug_result"] is True