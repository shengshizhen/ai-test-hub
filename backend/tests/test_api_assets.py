import json

import pytest
from sqlalchemy import text

from app.db import session as db_session

pytestmark = pytest.mark.asyncio


async def _project(client, username="asset_owner"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "P"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_api_asset_crud_and_versioning(client):
    pid = await _project(client)
    response = await client.post(
        f"/api/projects/{pid}/api-assets",
        json={
            "module": "用户",
            "name": "登录",
            "method": "post",
            "path": "/api/login",
            "request_schema": {"body": {"username": "string"}},
        },
    )
    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset["method"] == "POST"
    assert asset["latest_version"] == 1

    patch = await client.patch(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}",
        json={
            "request_schema": {"body": {"username": "string", "password": "string"}},
            "change_summary": "新增 password 参数",
        },
    )
    assert patch.status_code == 200, patch.text
    assert patch.json()["latest_version"] == 2

    versions = (
        await client.get(f"/api/projects/{pid}/api-assets/assets/{asset['id']}/versions")
    ).json()
    assert [item["version"] for item in versions] == [2, 1]
    assert versions[0]["change_summary"] == "新增 password 参数"


async def test_api_asset_variableization_previews_applies_and_versions(client):
    pid = await _project(client, "asset_variable_owner")
    environment = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={
                "name": "QA",
                "base_url": "https://qa.example.com",
                "variables": {
                    "authToken": "secret-token",
                    "tenantId": {"value": "tenant-a"},
                },
            },
        )
    ).json()
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={
                "name": "Create order",
                "method": "POST",
                "path": "/api/orders",
                "url": "https://qa.example.com/api/orders",
                "request_schema": {
                    "headers": {"Authorization": "Bearer secret-token"},
                    "query": [{"name": "tenant", "value": "tenant-a"}],
                    "body": {"tenant": "tenant-a", "token": "secret-token"},
                },
            },
        )
    ).json()

    preview_response = await client.post(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}/variableize",
        json={"environment_id": environment["id"], "apply": False},
    )
    assert preview_response.status_code == 200, preview_response.text
    preview = preview_response.json()
    assert preview["applied"] is False
    assert preview["replacement_count"] == 5
    header = next(
        item for item in preview["replacements"]
        if item["field_path"] == "request_schema.headers.Authorization.value"
    )
    assert header["to_value"] == "Bearer {{authToken}}"
    assert header["from_value"] != "Bearer secret-token"
    assert "***" in header["from_value"]
    assert header["sensitive"] is True

    apply_response = await client.post(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}/variableize",
        json={"environment_id": environment["id"], "apply": True},
    )
    assert apply_response.status_code == 200, apply_response.text
    assert apply_response.json()["applied"] is True

    updated = (
        await client.get(f"/api/projects/{pid}/api-assets/assets/{asset['id']}")
    ).json()
    assert updated["path"] == "/api/orders"
    assert updated["url"] == "{{base_url}}/api/orders"
    assert updated["request_schema"]["headers"][0]["value"] == "Bearer {{authToken}}"
    assert updated["request_schema"]["query"][0]["value"] == "{{tenantId}}"
    assert updated["request_schema"]["body"] == {
        "type": "json",
        "content": {
            "tenant": "{{tenantId}}",
            "token": "{{authToken}}",
        },
    }
    assert updated["latest_version"] == 2

    versions = (
        await client.get(f"/api/projects/{pid}/api-assets/assets/{asset['id']}/versions")
    ).json()
    assert versions[0]["change_type"] == "variableized"


async def test_scenario_references_block_delete_and_raise_change_task(client):
    pid = await _project(client, "scenario_owner")
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={"name": "查询订单", "method": "GET", "path": "/api/orders"},
        )
    ).json()
    scenario_response = await client.post(
        f"/api/projects/{pid}/api-assets/scenarios",
        json={"name": "订单主链路", "module": "订单", "steps": [{"asset_id": asset["id"]}]},
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario = scenario_response.json()
    assert scenario["step_count"] == 1
    assert scenario["steps"][0]["asset"]["path"] == "/api/orders"

    delete_response = await client.delete(f"/api/projects/{pid}/api-assets/assets/{asset['id']}")
    assert delete_response.status_code == 409
    delete_tasks = (await client.get(f"/api/projects/{pid}/api-assets/change-tasks")).json()
    assert len(delete_tasks) == 1
    assert delete_tasks[0]["analysis"]["change_type"] == "delete_blocked"

    update_response = await client.patch(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}",
        json={"request_schema": {"query": [{"name": "page", "required": False}]}},
    )
    assert update_response.status_code == 200, update_response.text
    tasks = (await client.get(f"/api/projects/{pid}/api-assets/change-tasks")).json()
    assert len(tasks) == 2
    assert tasks[0]["asset_id"] == asset["id"]
    assert "query.page.required" in tasks[0]["analysis"]["diff"]["request_schema"]["added"]
    assert len(tasks[0]["analysis"]["impacts"]["asset_scenarios"]) == 1


async def test_delete_asset_ignores_orphan_scenario_steps(client):
    pid = await _project(client, "orphan_owner")
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={"name": "孤儿引用接口", "method": "GET", "path": "/api/orphan"},
        )
    ).json()

    async with db_session.engine.connect() as conn:
        await conn.execute(text("PRAGMA foreign_keys=OFF"))
        await conn.execute(
            text(
                "INSERT INTO api_scenario_steps "
                "(scenario_id, asset_id, position, name_snapshot, method_snapshot, path_snapshot, overrides) "
                "VALUES (999999, :asset_id, 1, :name, 'GET', '/api/orphan', '{}')"
            ),
            {"asset_id": asset["id"], "name": asset["name"]},
        )
        await conn.commit()
        await conn.execute(text("PRAGMA foreign_keys=ON"))

    scenarios = (await client.get(f"/api/projects/{pid}/api-assets/scenarios")).json()
    assert scenarios == []

    delete_response = await client.delete(f"/api/projects/{pid}/api-assets/assets/{asset['id']}")
    assert delete_response.status_code == 204, delete_response.text

    assets = (await client.get(f"/api/projects/{pid}/api-assets")).json()
    assert assets == []


async def test_change_task_analysis_covers_automation_scenarios_plans_and_actions(client):
    pid = await _project(client, "impact_owner")
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={
                "name": "用户详情",
                "method": "GET",
                "path": "/api/users/detail",
                "response_schema": {"body": {"data": {"name": "old"}}},
            },
        )
    ).json()
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "用户详情场景", "module": "用户"},
        )
    ).json()
    interface_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={
            "name": "用户详情接口",
            "method": "GET",
            "path": "/api/users/detail",
            "assertions": [{"type": "json_path", "path": "$.data.name", "op": "eq", "value": "张三"}],
            "parameter_extractors": [{"name": "userName", "json_path": "$.data.name"}],
        },
    )
    assert interface_response.status_code == 201, interface_response.text
    plan_response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans",
        json={"name": "用户详情计划", "scenario_ids": [scenario["id"]]},
    )
    assert plan_response.status_code == 201, plan_response.text

    update_response = await client.patch(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}",
        json={
            "response_schema": {"body": {"data": {"fullName": "new"}}},
            "change_summary": "响应字段 name 改为 fullName",
        },
    )
    assert update_response.status_code == 200, update_response.text
    tasks = (await client.get(f"/api/projects/{pid}/api-assets/change-tasks")).json()
    assert len(tasks) == 1
    task = tasks[0]
    assert task["analysis"]["diff"]["response_schema"]["added"] == ["body.data.fullName"]
    assert task["analysis"]["diff"]["response_schema"]["removed"] == ["body.data.name"]
    assert len(task["analysis"]["impacts"]["automation_scenarios"]) == 1
    assert task["analysis"]["impacts"]["test_plans"][0]["name"] == "用户详情计划"
    assert task["analysis"]["impacts"]["risky_rules"][0]["type"] == "response_rules"

    repair = (
        await client.post(f"/api/projects/{pid}/api-assets/change-tasks/{task['id']}/ai-repair")
    ).json()
    suggestions = repair["analysis"]["repair_suggestions"]
    assert repair["analysis"]["history"][-1]["action"] == "ai_repair_generated"
    assert suggestions
    assert suggestions[0]["patch"]["assertions"][0]["path"] == "$.data.fullName"
    assert suggestions[0]["patch"]["parameter_extractors"][0]["json_path"] == "$.data.fullName"

    apply_response = await client.post(
        f"/api/projects/{pid}/api-assets/change-tasks/{task['id']}/ai-repair/apply",
        json={"suggestion_ids": [suggestions[0]["id"]]},
    )
    assert apply_response.status_code == 200, apply_response.text
    applied_task = apply_response.json()
    assert applied_task["status"] == "pending"
    assert applied_task["analysis"]["history"][-1]["action"] == "ai_repair_applied"
    interfaces = (
        await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces")
    ).json()
    assert interfaces[0]["assertions"][0]["path"] == "$.data.fullName"
    assert interfaces[0]["parameter_extractors"][0]["json_path"] == "$.data.fullName"

    resolved = (
        await client.patch(
            f"/api/projects/{pid}/api-assets/change-tasks/{task['id']}",
            json={"status": "resolved"},
        )
    ).json()
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"]

    reanalyzed = (
        await client.post(f"/api/projects/{pid}/api-assets/change-tasks/{task['id']}/reanalyze")
    ).json()
    assert reanalyzed["status"] == "open"
    assert reanalyzed["resolved_at"] is None
    assert reanalyzed["analysis"]["change_type"] == "reanalyze"


async def test_har_import_creates_assets_and_ordered_scenario(client):
    pid = await _project(client, "har_owner")
    har = {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "GET",
                        "url": "https://example.com/api/users?page=1",
                        "headers": [{"name": "Authorization", "value": "Bearer token"}],
                    },
                    "response": {
                        "status": 200,
                        "headers": [{"name": "content-type", "value": "application/json"}],
                        "content": {"text": "{\"ok\": true}"},
                    },
                },
                {
                    "request": {
                        "method": "POST",
                        "url": "https://example.com/api/orders",
                        "postData": {"mimeType": "application/json", "text": "{\"id\": 1}"},
                    },
                    "response": {"status": 201, "content": {"text": "{\"id\": 1}"}},
                },
            ]
        }
    }
    response = await client.post(
        f"/api/projects/{pid}/api-assets/import-har?scenario_name=录制链路",
        files={"file": ("flow.har", json.dumps(har).encode("utf-8"), "application/json")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 2
    assets = (await client.get(f"/api/projects/{pid}/api-assets")).json()
    assert len(assets) == 2
    get_asset = next(item for item in assets if item["method"] == "GET")
    post_asset = next(item for item in assets if item["method"] == "POST")
    assert get_asset["path"] == "/api/users"
    assert get_asset["url"] == "https://example.com/api/users"
    assert [(item["name"], item["value"]) for item in get_asset["request_schema"]["query"]] == [("page", "1")]
    assert get_asset["request_schema"]["headers"][0]["name"] == "Authorization"
    assert post_asset["request_schema"]["body"] == {"type": "json", "content": {"id": 1}}
    scenarios = (await client.get(f"/api/projects/{pid}/api-assets/scenarios")).json()
    assert len(scenarios) == 1
    assert scenarios[0]["name"] == "录制链路"
    assert scenarios[0]["module"] == "录制链路"
    assert scenarios[0]["source"] == "automation"
    assert scenarios[0]["step_count"] == 2
    assert set(scenarios[0]["asset_ids"]) == {asset["id"] for asset in assets}


async def test_change_task_phase_two_paging_status_history_and_batch(client):
    pid = await _project(client, "maintenance_phase_two")
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={"name": "Order maintenance API", "method": "GET", "path": "/api/maintenance/orders"},
        )
    ).json()
    scenario_response = await client.post(
        f"/api/projects/{pid}/api-assets/scenarios",
        json={"name": "Maintenance scenario", "module": "Orders", "steps": [{"asset_id": asset["id"]}]},
    )
    assert scenario_response.status_code == 201, scenario_response.text

    for index in range(2):
        response = await client.patch(
            f"/api/projects/{pid}/api-assets/assets/{asset['id']}",
            json={
                "request_schema": {"query": {"page": index + 1}},
                "change_summary": f"maintenance change {index + 1}",
            },
        )
        assert response.status_code == 200, response.text

    page_response = await client.get(
        f"/api/projects/{pid}/api-assets/change-tasks",
        params={"paged": "true", "q": "Order maintenance", "status": "open", "page": 1, "page_size": 1},
    )
    assert page_response.status_code == 200, page_response.text
    page = page_response.json()
    assert page["total"] == 2
    assert page["page"] == 1
    assert page["page_size"] == 1
    assert page["pages"] == 2
    assert len(page["items"]) == 1
    assert page["items"][0]["analysis"]["history"][0]["action"] == "created"

    legacy_tasks = (await client.get(f"/api/projects/{pid}/api-assets/change-tasks")).json()
    assert isinstance(legacy_tasks, list)
    task_ids = [task["id"] for task in legacy_tasks]

    processing_response = await client.patch(
        f"/api/projects/{pid}/api-assets/change-tasks/{task_ids[0]}",
        json={"status": "processing"},
    )
    assert processing_response.status_code == 200, processing_response.text
    processing = processing_response.json()
    assert processing["status"] == "processing"
    assert processing["analysis"]["history"][-1]["action"] == "status_changed"
    assert processing["analysis"]["history"][-1]["to_status"] == "processing"

    pending_response = await client.patch(
        f"/api/projects/{pid}/api-assets/change-tasks/{task_ids[0]}",
        json={"status": "pending"},
    )
    assert pending_response.status_code == 200, pending_response.text
    assert pending_response.json()["status"] == "pending"

    batch_resolved_response = await client.post(
        f"/api/projects/{pid}/api-assets/change-tasks/batch",
        json={"task_ids": task_ids, "action": "resolved"},
    )
    assert batch_resolved_response.status_code == 200, batch_resolved_response.text
    batch_resolved = batch_resolved_response.json()
    assert batch_resolved["updated"] == 2
    assert {task["status"] for task in batch_resolved["tasks"]} == {"resolved"}

    batch_reanalyze_response = await client.post(
        f"/api/projects/{pid}/api-assets/change-tasks/batch",
        json={"task_ids": [task_ids[0]], "action": "reanalyze"},
    )
    assert batch_reanalyze_response.status_code == 200, batch_reanalyze_response.text
    batch_reanalyzed = batch_reanalyze_response.json()["tasks"][0]
    assert batch_reanalyzed["status"] == "open"
    assert batch_reanalyzed["analysis"]["history"][-1]["action"] == "reanalyzed"

    stats = (await client.get(f"/api/projects/{pid}/api-assets/stats")).json()
    assert stats["open_tasks"] == 1

async def test_api_asset_normalizes_address_and_request_parameter_sections(client):
    pid = await _project(client, "asset_request_schema_owner")
    response = await client.post(
        f"/api/projects/{pid}/api-assets",
        json={
            "name": "User detail",
            "method": "get",
            "path": "/users/{user_id}?tag=api&tag=smoke",
            "url": "https://example.com/users/{user_id}?page=1",
            "request_schema": {
                "headers": {"Authorization": "Bearer token"},
                "query": [{"name": "size", "value": "20"}],
                "body": {},
            },
        },
    )

    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset["method"] == "GET"
    assert asset["path"] == "/users/{user_id}"
    assert asset["url"] == "https://example.com/users/{user_id}"
    assert [item["name"] for item in asset["request_schema"]["path"]] == ["user_id"]
    assert [(item["name"], item["value"]) for item in asset["request_schema"]["query"]] == [
        ("tag", "api"),
        ("tag", "smoke"),
        ("page", "1"),
        ("size", "20"),
    ]
    assert asset["request_schema"]["headers"][0]["name"] == "Authorization"
    assert asset["request_schema"]["body"] == {"type": "none"}

    patch = await client.patch(
        f"/api/projects/{pid}/api-assets/assets/{asset['id']}",
        json={
            "path": "/users/{user_id}?active=true",
            "request_schema": {
                **asset["request_schema"],
                "body": {"type": "json", "content": {"enabled": True}},
            },
        },
    )
    assert patch.status_code == 200, patch.text
    updated = patch.json()
    assert updated["path"] == "/users/{user_id}"
    assert [(item["name"], item["value"]) for item in updated["request_schema"]["query"]] == [
        ("active", "true"),
        ("tag", "api"),
        ("tag", "smoke"),
        ("page", "1"),
        ("size", "20"),
    ]
    assert updated["request_schema"]["body"] == {
        "type": "json",
        "content": {"enabled": True},
    }