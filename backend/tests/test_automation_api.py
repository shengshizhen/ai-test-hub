import asyncio
from pathlib import Path

import pytest

from types import SimpleNamespace

from app.modules.automation import api_router as automation_api_router
from app.modules.automation.services import api_execution
from app.modules.automation.services.api_execution import (
    build_ai_error_analysis,
    build_http_request_kwargs,
    execute_interface,
    execute_interface_with_retry,
)

pytestmark = pytest.mark.asyncio


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "apiowner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "apiowner", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "Automation API Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_preview_interface_execution_reports_resolution_and_redacts_sensitive_values():
    from app.modules.automation.services.api_execution import preview_interface_execution

    environment = SimpleNamespace(
        base_url="https://pre.example.test",
        variables={"token": {"value": "secret-token", "description": "auth"}},
    )
    interface = SimpleNamespace(
        id=11,
        name="Create order",
        method="POST",
        path="/orders/{order_id}",
        url="",
        scheme="",
        host="",
        path_with_query="",
        headers={"Authorization": "Bearer {{token}}"},
        request_params={"trace_id": "{{trace_id}}"},
        body={"type": "json", "content": {"order_id": "{{order_id}}"}},
        assertions=[{"type": "status_code", "op": "eq", "value": 201}],
        wait_assertion={},
        parameter_extractors=[],
        path_params=[{"name": "order_id", "value": "{{order_id}}"}],
    )

    preview = preview_interface_execution(interface, environment, {"order_id": "A-100"})

    assert preview["unresolved_variables"] == ["trace_id"]
    assert preview["request"]["url"] == "https://pre.example.test/orders/A-100"
    assert preview["request"]["body"]["order_id"] == "A-100"
    assert preview["request"]["headers"]["Authorization"] == "Bearer ***"
    assert preview["variables"]["token"] == "***"
    assert preview["variable_sources"]["token"] == "environment"
    assert preview["blocking"] is True
    assert any(item["code"] == "unresolved_variables" for item in preview["issues"])


async def test_preflight_interfaces_allows_previous_extractors_and_blocks_missing_inputs():
    from app.modules.automation.services.api_execution import preflight_interfaces

    environment = SimpleNamespace(base_url="https://pre.example.test", variables={})
    first = SimpleNamespace(
        id=1,
        name="Login",
        method="POST",
        path="/login",
        url="",
        scheme="",
        host="",
        path_with_query="",
        headers={},
        request_params={},
        body={"type": "json", "content": {"username": "demo"}},
        assertions=[],
        wait_assertion={},
        parameter_extractors=[{"name": "token", "json_path": "$.token"}],
        path_params=[],
    )
    second = SimpleNamespace(
        id=2,
        name="Profile",
        method="GET",
        path="/profile",
        url="",
        scheme="",
        host="",
        path_with_query="",
        headers={"Authorization": "Bearer {{token}}"},
        request_params={"user_id": "{{user_id}}"},
        body=None,
        assertions=[],
        wait_assertion={},
        parameter_extractors=[],
        path_params=[],
    )

    result = preflight_interfaces([first, second], environment, {})

    assert result["status"] == "blocked"
    assert result["items"][1]["unresolved_variables"] == ["user_id"]
    assert result["items"][1]["variable_sources"]["token"] == "previous_extractor"
    assert result["blocking_issues"][0]["interface_id"] == 2

async def test_api_report_skill_wrapper_records_invocation(monkeypatch, tmp_path):
    from app.modules.automation.services import api_reports
    from app.services.skill_usage_service import SkillInvocationContext

    recorded = {}

    async def fake_tracked(context, operation):
        recorded["context"] = context
        return operation()

    monkeypatch.setattr(api_reports, "run_tracked_internal_skill", fake_tracked)
    payload = {"test_plan": {"name": "API plan"}, "report": {"duration_ms": 0}, "scenarios": []}
    result = await api_reports.generate_api_test_plan_report_tracked(
        SkillInvocationContext(
            project_id=18,
            skill_name="api-test-report-generator",
            skill_source="automation",
            caller_type="system",
            invocation_kind="internal",
            source_module="api_automation",
        ),
        payload,
        tmp_path,
        "api_report",
    )

    assert result["summary"]["status"] == "PASSED"
    assert recorded["context"].skill_name == "api-test-report-generator"
    assert recorded["context"].source_module == "api_automation"


async def test_api_maintenance_tracks_all_prompt_skills(monkeypatch):
    from app.modules.automation.services import api_maintenance

    class FakeClient:
        async def complete(self, messages, max_tokens):
            return "{\"suggestions\": []}"

    recorded = []

    async def fake_start(context):
        recorded.append(context)
        return "invocation-" + str(len(recorded))

    async def fake_finish(invocation_id, metadata=None):
        return None

    monkeypatch.setattr(api_maintenance, "start_invocation", fake_start)
    monkeypatch.setattr(api_maintenance, "finish_success", fake_finish)
    monkeypatch.setattr(api_maintenance, "finish_failure", pytest.fail)
    monkeypatch.setattr(api_maintenance, "_default_model_config", lambda db, project_id: asyncio.sleep(0, result=SimpleNamespace(model="test")))
    monkeypatch.setattr(api_maintenance, "get_client", lambda config: FakeClient())

    asset = SimpleNamespace(id=1, name="订单", method="GET", path="/orders", request_schema={}, response_schema={})
    await api_maintenance.generate_repair_suggestions(None, 18, asset, {"change_type": "response_schema_changed"}, [])

    assert [context.skill_name for context in recorded] == [
        "api-asset-diff-analyzer",
        "api-scenario-impact-analyzer",
        "api-scenario-repair-assistant",
    ]
    assert all(context.source_module == "api_automation" for context in recorded)


async def test_build_ai_error_analysis_returns_failure_reason_markdown():
    content = build_ai_error_analysis({
        "name": "GET /api/api-robot/robot/permission/get_robot_user_permission",
        "method": "GET",
        "url": "{{base_url}}/api/api-robot/robot/permission/get_robot_user_permission?robot_id=9652",
        "status_code": 0,
        "elapsed_ms": 0,
        "request": {"headers": {}, "params": {}, "body": None},
        "assertions": [
            {"type": "status_code", "expected": 200, "actual": 0, "passed": False},
        ],
        "response_preview": "Invalid URL '{{base_url}}/api/api-robot'",
        "passed": False,
    })

    assert content.startswith("# AI \u9519\u8bef\u5206\u6790")
    assert "### \u63a5\u53e3 1\uff1a" in content
    assert "\u53ef\u80fd\u539f\u56e0" in content
    assert "\u534f\u8bae\u5934" in content
    assert "# API Automation Report" not in content


async def test_execute_interface_renders_spaced_variables_base_url_and_assertions():
    interface = SimpleNamespace(
        id=1,
        name="Use variables",
        method="POST",
        path="{{ base_url }}/orders/{{ orderId }}",
        url="",
        scheme="",
        host="",
        path_with_query="",
        headers={"Authorization": "Bearer {{ token }}"},
        request_params={"trace": "{{ traceId }}"},
        body={"enabled": "{{ enabled }}"},
        assertions=[
            {"type": "json_path", "path": "$.body.enabled", "operator": "equals", "value": "{{ enabled }}"},
        ],
        wait_assertion={"enabled": True, "json_path": "$.ok", "operator": "equals", "expected": "{{ enabled }}"},
        parameter_extractors=[],
        ai_assertion_params={},
    )
    environment = SimpleNamespace(
        base_url="mock://service",
        variables={
            "token": {"value": "abc-token"},
            "traceId": "trace-001",
            "enabled": True,
        },
    )

    result = await execute_interface(interface, environment, {"orderId": "A100"})

    assert result["url"] == "mock://service/orders/A100"
    assert result["request"]["headers"]["Authorization"] == "Bearer abc-token"
    assert result["request"]["params"] == {"trace": "trace-001"}
    assert result["request"]["body"] == {"enabled": True}
    assert result["assertions"][0]["expected"] is True
    assert result["assertions"][0]["passed"] is True
    assert result["assertions"][1]["expected"] is True
    assert result["unresolved_variables"] == []
    assert result["error_type"] is None
    assert result["retryable"] is False
    assert result["request_snapshot"]["headers"]["Authorization"] == "Bearer ***"

async def test_execute_interface_renders_path_and_duplicate_query_parameters():
    interface = SimpleNamespace(
        id=2,
        name="Canonical request",
        method="GET",
        path="/users/{user_id}",
        url="",
        scheme="",
        host="",
        path_with_query="",
        path_params=[{"name": "user_id", "value": "{{userId}}", "enabled": True}],
        headers=[{"name": "Authorization", "value": "Bearer {{token}}", "enabled": True}],
        request_params=[
            {"name": "tag", "value": "api", "enabled": True},
            {"name": "tag", "value": "smoke", "enabled": True},
        ],
        body={"type": "none"},
        assertions=[],
        wait_assertion={},
        parameter_extractors=[],
        ai_assertion_params={},
    )
    environment = SimpleNamespace(
        base_url="mock://service",
        variables={"userId": "A 100", "token": "abc-token"},
    )

    result = await execute_interface(interface, environment)

    assert result["url"] == "mock://service/users/A%20100"
    assert result["request"]["headers"] == {"Authorization": "Bearer abc-token"}
    assert result["request"]["params"] == [["tag", "api"], ["tag", "smoke"]]
    assert result["request"]["body"] is None
    assert result["unresolved_variables"] == []


async def test_execute_interface_reuses_provided_http_client():
    class FakeElapsed:
        def total_seconds(self):
            return 0.01

    class FakeResponse:
        status_code = 200
        text = '{"ok": true}'
        elapsed = FakeElapsed()

        def json(self):
            return {"ok": True}

    class FakeClient:
        def __init__(self):
            self.calls = []

        async def request(self, method, url, **kwargs):
            self.calls.append((method, url, kwargs))
            return FakeResponse()

    interface = SimpleNamespace(
        id=3,
        name="Shared client",
        method="GET",
        path="/health",
        url="",
        scheme="",
        host="",
        path_with_query="",
        path_params=[],
        headers={},
        request_params={},
        body={"type": "none"},
        assertions=[{"type": "status_code", "op": "eq", "value": 200}],
        wait_assertion={},
        parameter_extractors=[],
        ai_assertion_params={},
    )
    environment = SimpleNamespace(base_url="https://example.test", variables={})
    client = FakeClient()

    result = await execute_interface(interface, environment, client=client)

    assert result["passed"] is True
    assert len(client.calls) == 1
    assert client.calls[0][1] == "https://example.test/health"


async def test_execute_interface_classifies_timeout_as_retryable():
    import httpx

    class TimeoutClient:
        async def request(self, *_args, **_kwargs):
            raise httpx.ReadTimeout("upstream timeout")

    interface = SimpleNamespace(
        id=4,
        name="Timeout API",
        method="GET",
        path="/timeout",
        url="",
        scheme="",
        host="",
        path_with_query="",
        path_params=[],
        headers={},
        request_params={},
        body=None,
        assertions=[],
        wait_assertion={},
        parameter_extractors=[],
        ai_assertion_params={},
    )
    environment = SimpleNamespace(base_url="https://example.test", variables={})

    result = await execute_interface(interface, environment, client=TimeoutClient())

    assert result["passed"] is False
    assert result["error_type"] == "timeout"
    assert result["retryable"] is True

async def test_execute_interface_with_retry_retries_only_retryable_failures():
    import httpx

    class FlakyClient:
        def __init__(self):
            self.calls = 0

        async def request(self, *_args, **_kwargs):
            self.calls += 1
            if self.calls == 1:
                raise httpx.ReadTimeout("temporary timeout")
            return SimpleNamespace(
                status_code=200,
                text='{"ok": true}',
                elapsed=SimpleNamespace(total_seconds=lambda: 0.001),
                json=lambda: {"ok": True},
            )

    interface = SimpleNamespace(
        id=5,
        name="Retry API",
        method="GET",
        path="/retry",
        url="",
        scheme="",
        host="",
        path_with_query="",
        path_params=[],
        headers={},
        request_params={},
        body=None,
        assertions=[{"type": "status_code", "op": "eq", "value": 200}],
        wait_assertion={},
        parameter_extractors=[],
        ai_assertion_params={},
    )
    environment = SimpleNamespace(base_url="https://example.test", variables={})
    client = FlakyClient()

    result = await execute_interface_with_retry(interface, environment, client=client, max_retries=2)

    assert result["passed"] is True
    assert result["attempt_count"] == 2
    assert result["retry_count"] == 1
    assert len(result["attempts"]) == 2
    assert client.calls == 2
async def test_build_http_request_kwargs_maps_canonical_body_types():
    assert build_http_request_kwargs({"type": "none"}) == ({}, None)
    assert build_http_request_kwargs({"type": "json", "content": {"id": 1}}) == (
        {"json": {"id": 1}},
        {"id": 1},
    )
    assert build_http_request_kwargs({
        "type": "x-www-form-urlencoded",
        "fields": [{"name": "page", "value": "1", "enabled": True}],
    }) == ({"data": [("page", "1")]}, [["page", "1"]])
    assert build_http_request_kwargs({
        "type": "raw",
        "content_type": "application/xml",
        "content": "<id>1</id>",
    }) == ({"content": "<id>1</id>"}, "<id>1</id>")


async def test_sanitize_outbound_headers_drops_har_transport_headers():
    headers = api_execution.sanitize_outbound_headers({
        "Content-Length": "20",
        "Host": "captured.example.test",
        "Connection": "keep-alive",
        "Accept-Encoding": "gzip, br",
        ":authority": "captured.example.test",
        ":method": "POST",
        "Authorization": "Bearer token",
        "Content-Type": "application/json",
    })

    assert headers == {
        "Authorization": "Bearer token",
        "Content-Type": "application/json",
    }


async def _wait_for_scenario_status(client, pid, expected_status, attempts=20):
    for _ in range(attempts):
        scenario = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()[0]
        if scenario["status"] == expected_status:
            return scenario
        await asyncio.sleep(0.05)
    return scenario


async def test_api_scenario_environment_and_debug_flow(client):
    pid = await _create_project(client)

    scenario_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Login smoke", "description": "basic login checks"},
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario = scenario_response.json()
    assert scenario["name"] == "Login smoke"
    assert scenario["interface_count"] == 0

    env_response = await client.post(
        f"/api/projects/{pid}/automation/api/environments",
        json={
            "name": "Mock",
            "base_url": "mock://service",
            "description": "mock env",
            "variables": {"token": "abc"},
            "is_default": True,
        },
    )
    assert env_response.status_code == 201, env_response.text
    environment = env_response.json()
    assert environment["description"] == "mock env"
    assert environment["variables"]["base_url"] == "mock://service"
    assert environment["variables"]["token"] == "abc"

    patch_response = await client.patch(
        f"/api/projects/{pid}/automation/api/environments/{environment['id']}",
        json={
            "name": "Mock updated",
            "base_url": "mock://service-updated",
            "description": "updated desc",
            "variables": {
                "token": "xyz",
                "tenant": {"value": "baigong", "description": "租户"},
            },
        },
    )
    assert patch_response.status_code == 200, patch_response.text
    environment = patch_response.json()
    assert environment["name"] == "Mock updated"
    assert environment["base_url"] == "mock://service-updated"
    assert environment["description"] == "updated desc"
    assert environment["variables"]["base_url"] == "mock://service-updated"
    assert environment["variables"]["token"] == "xyz"
    assert environment["variables"]["tenant"]["value"] == "baigong"

    interface_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={
            "name": "Health check",
            "method": "GET",
            "path": "/health",
            "headers": {"Authorization": "Bearer {{token}}"},
            "body": None,
            "assertions": [
                {"type": "status_code", "op": "eq", "value": 200},
                {"type": "body_contains", "value": "ok"},
            ],
        },
    )
    assert interface_response.status_code == 201, interface_response.text
    assert interface_response.json()["position"] == 0

    scenarios = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()
    assert scenarios[0]["interface_count"] == 1

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"environment_id": environment["id"]},
    )
    assert debug_response.status_code == 201, debug_response.text
    run = debug_response.json()
    assert run["status"] == "passed"
    assert {key: run["summary"][key] for key in ("total", "passed", "failed")} == {
        "total": 1, "passed": 1, "failed": 0,
    }
    assert {"prepare_ms", "request_ms", "persist_ms", "total_ms"} <= run["summary"].keys()
    assert run["summary"]["environment_id"] == environment["id"]
    assert run["summary"]["preflight"]["status"] == "ready"
    assert run["summary"]["variable_snapshot"]["token"] == "***"
    assert run["report"]["logs"][0]["request_snapshot"]["headers"]["Authorization"] == "Bearer ***"
    assert "# API Automation Report" in run["report"]["content"]

    reports = (await client.get(f"/api/projects/{pid}/automation/api/reports")).json()
    assert len(reports) == 1
    assert reports[0]["run_id"] == run["id"]

    delete_env_response = await client.delete(
        f"/api/projects/{pid}/automation/api/environments/{environment['id']}"
    )
    assert delete_env_response.status_code == 204, delete_env_response.text
    environments = (await client.get(f"/api/projects/{pid}/automation/api/environments")).json()
    assert environments == []


async def test_async_debug_reports_progress_and_can_rerun_failed_interfaces(client):
    pid = await _create_project(client)
    scenario = (await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Async debug"},
    )).json()
    env = (await client.post(
        f"/api/projects/{pid}/automation/api/environments",
        json={"name": "Mock", "base_url": "mock://service", "is_default": True},
    )).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={"name": "Health", "method": "GET", "path": "/health", "assertions": [{"type": "status_code", "op": "eq", "value": 200}]},
    )
    failed = (await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={"name": "Broken", "method": "GET", "path": "/broken", "assertions": [{"type": "json_path", "path": "$.missing", "value": "expected"}]},
    )).json()

    first = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"environment_id": env["id"]},
    )
    assert first.status_code == 201, first.text
    first_run = first.json()
    assert first_run["status"] == "failed"

    reused_environment_preflight = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/preflight",
        json={"environment_id": None},
    )
    assert reused_environment_preflight.status_code == 200, reused_environment_preflight.text
    assert reused_environment_preflight.json()["status"] == "ready"

    rerun = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={
            "environment_id": env["id"],
            "async_execute": True,
            "retry_count": 2,
            "rerun_run_id": first_run["id"],
            "failed_only": True,
        },
    )
    assert rerun.status_code == 202, rerun.text
    queued = rerun.json()
    assert queued["summary"]["stage"] in {"queued", "executing", "completed"}
    assert queued["summary"]["rerun_of"] == first_run["id"]

    detail = await client.get(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/runs/{queued['id']}?include_logs=true"
    )
    assert detail.status_code == 200, detail.text
    result = detail.json()
    assert result["summary"]["total"] == 1
    assert [item["interface_id"] for item in result["logs"]] == [failed["id"]]
    assert result["summary"]["retry_count"] == 2

async def test_api_run_cancel_is_project_scoped_and_blocks_duplicate_scenario_runs(client):
    pid = await _create_project(client)
    scenario = (await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Concurrency guard"},
    )).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={"name": "Health", "method": "GET", "path": "mock://health"},
    )

    from app.db import session as db_session
    from app.db.models import AutomationApiRun

    async with db_session.SessionLocal() as db:
        active = AutomationApiRun(
            project_id=pid,
            scenario_id=scenario["id"],
            status="running",
            summary={"stage": "executing", "progress": 20},
            logs=[],
        )
        db.add(active)
        await db.commit()
        await db.refresh(active)
        run_id = active.id

    duplicate = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"async_execute": True},
    )
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "api_run_conflict"

    cancelled = await client.post(
        f"/api/projects/{pid}/automation/api/runs/{run_id}/cancel"
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["summary"]["stage"] == "cancelled"

    cancelled_again = await client.post(
        f"/api/projects/{pid}/automation/api/runs/{run_id}/cancel"
    )
    assert cancelled_again.status_code == 409, cancelled_again.text

async def test_api_run_project_capacity_rejects_excess_active_runs(client):
    pid = await _create_project(client)
    scenario = (await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Capacity scenario"},
    )).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={"name": "Health", "method": "GET", "path": "mock://health"},
    )

    from app.db import session as db_session
    from app.db.models import AutomationApiRun

    async with db_session.SessionLocal() as db:
        db.add_all([
            AutomationApiRun(project_id=pid, status="running", summary={"stage": "executing"}, logs=[])
            for _ in range(5)
        ])
        await db.commit()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"async_execute": True},
    )
    assert response.status_code == 429, response.text
    assert response.json()["detail"]["code"] == "api_run_capacity_exceeded"
    assert response.json()["detail"]["limit"] == 5

async def test_api_automation_is_project_scoped(client):
    pid = await _create_project(client)
    scenario_id = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "Private scenario"},
        )
    ).json()["id"]

    await client.post("/api/auth/register", json={"username": "apiout", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "apiout", "password": "secret123"})

    response = await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/interfaces")
    assert response.status_code == 403


def _sample_har():
    return {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "GET",
                        "url": "https://example.test/api/token?source=har",
                        "headers": [{"name": "Accept", "value": "application/json"}],
                        "queryString": [{"name": "source", "value": "har"}],
                    },
                    "response": {"status": 200, "content": {"mimeType": "application/json"}},
                },
                {
                    "request": {
                        "method": "POST",
                        "url": "https://example.test/api/orders",
                        "headers": [{"name": "Content-Type", "value": "application/json"}],
                        "postData": {"mimeType": "application/json", "text": "{\"id\": 1}"},
                    },
                    "response": {"status": 201, "content": {"mimeType": "application/json"}},
                },
            ]
        }
    }


async def test_har_upload_creates_parsed_files_and_ordered_interfaces(client):
    import json

    pid = await _create_project(client)
    files = {"har_file": ("sample.har", json.dumps(_sample_har()).encode("utf-8"), "application/json")}
    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        data={"name": "HAR \u573a\u666f", "module": "\u767b\u5f55"},
        files=files,
    )

    assert response.status_code == 201, response.text
    created = response.json()
    assert created["module"] == "\u767b\u5f55"
    assert created["status"] in {"parsing", "pending_debug"}
    assert created["har_file_path"].endswith("sample.har")

    scenario = await _wait_for_scenario_status(client, pid, "pending_debug")
    assert scenario["status"] == "pending_debug"
    assert scenario["parsed_json_path"].endswith("interfaces.json")
    assert scenario["parsed_md_path"].endswith("interfaces.md")

    interfaces = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{created['id']}/interfaces")).json()
    assert [item["position"] for item in interfaces] == [0, 1]
    assert interfaces[0]["method"] == "GET"
    assert interfaces[0]["url"] == "https://example.test/api/token?source=har"
    assert interfaces[0]["scheme"] == "https"
    assert interfaces[0]["host"] == "example.test"
    assert interfaces[0]["path"] == "/api/token"
    assert interfaces[0]["path_with_query"] == "/api/token?source=har"
    assert interfaces[0]["request_params"] == {"source": "har"}
    assert interfaces[1]["method"] == "POST"
    assert interfaces[1]["url"] == "https://example.test/api/orders"
    assert interfaces[1]["body"] == {"id": 1}

    md_response = await client.get(f"/api/projects/{pid}/automation/api/scenarios/{created['id']}/artifacts/md")
    assert md_response.status_code == 200
    assert "# HAR Interface Parse Report" in md_response.text
    assert "Authorization present" in md_response.text


async def test_har_upload_filters_sentry_traffic_and_http2_pseudo_headers(client):
    import json

    pid = await _create_project(client)
    har = {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "GET",
                        "url": "https://example.test/api/articles",
                        "headers": [
                            {"name": ":authority", "value": "example.test"},
                            {"name": ":method", "value": "GET"},
                            {"name": "Accept", "value": "application/json"},
                        ],
                    },
                    "response": {"status": 200, "content": {"mimeType": "application/json"}},
                },
                {
                    "request": {
                        "method": "POST",
                        "url": "https://monitor.example.test/api/13/envelope/?sentry_key=demo",
                        "headers": [
                            {"name": ":authority", "value": "monitor.example.test"},
                            {"name": "Content-Type", "value": "application/x-sentry-envelope"},
                        ],
                    },
                    "response": {"status": 200, "content": {"mimeType": "application/json"}},
                },
            ]
        }
    }
    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        data={"name": "Filtered HAR", "module": "Articles"},
        files={"har_file": ("filtered.har", json.dumps(har).encode("utf-8"), "application/json")},
    )

    assert response.status_code == 201, response.text
    scenario = await _wait_for_scenario_status(client, pid, "pending_debug")
    interfaces = (
        await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces")
    ).json()

    assert len(interfaces) == 1
    assert interfaces[0]["path"] == "/api/articles"
    assert interfaces[0]["headers"] == {"Accept": "application/json"}


async def test_har_debug_without_environment_uses_original_full_url(client, monkeypatch):
    import json

    class FakeElapsed:
        def total_seconds(self):
            return 0.012

    class FakeResponse:
        status_code = 200
        text = '{"ok": true}'
        elapsed = FakeElapsed()

        def json(self):
            return {"ok": True}

    class FakeAsyncClient:
        calls = []

        def __init__(self, timeout=30):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def request(self, method, url, **kwargs):
            self.calls.append({"method": method, "url": url, **kwargs})
            return FakeResponse()

    FakeAsyncClient.calls = []
    monkeypatch.setattr(
        "app.modules.automation.services.api_execution.httpx.AsyncClient",
        FakeAsyncClient,
    )

    pid = await _create_project(client)
    files = {"har_file": ("sample.har", json.dumps(_sample_har()).encode("utf-8"), "application/json")}
    created = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            data={"name": "Original URL debug"},
            files=files,
        )
    ).json()
    await _wait_for_scenario_status(client, pid, "pending_debug")

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{created['id']}/debug",
        json={"environment_id": None},
    )

    assert debug_response.status_code == 201, debug_response.text
    assert FakeAsyncClient.calls[0]["url"] == "https://example.test/api/token"
    assert FakeAsyncClient.calls[0]["params"] == [("source", "har")]
    assert FakeAsyncClient.calls[1]["url"] == "https://example.test/api/orders"
    assert debug_response.json()["logs"][0]["url"] == "https://example.test/api/token"
    assert debug_response.json()["logs"][0]["request"]["params"] == [["source", "har"]]


async def test_api_skills_are_split_by_module_and_complete():
    skill_root = Path("backend/app/modules/automation/skills")
    api_skill = skill_root / "api" / "har-interface-parser"
    assert (api_skill / "SKILL.md").exists()
    assert (api_skill / "scripts" / "parse_har_interfaces.py").exists()
    assert (api_skill / "agents" / "openai.yaml").exists()
    report_skill = skill_root / "api" / "api-test-report-generator"
    assert (report_skill / "SKILL.md").exists()
    assert (report_skill / "scripts" / "generate_api_test_report.py").exists()
    assert (report_skill / "agents" / "openai.yaml").exists()
    assert (skill_root / "ui").is_dir()


async def test_api_test_plan_executes_scenarios_and_persists_plan_report(client):
    pid = await _create_project(client)
    scenario_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Login", "module": "Auth"},
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario = scenario_response.json()

    interface_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={
            "name": "Mock login",
            "method": "GET",
            "path": "mock://login",
            "assertions": [{"type": "status_code", "op": "eq", "value": 200}],
        },
    )
    assert interface_response.status_code == 201, interface_response.text

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans",
        json={"name": "Login plan", "scenario_ids": [scenario["id"]]},
    )
    assert plan_response.status_code == 201, plan_response.text
    plan = plan_response.json()
    assert plan["name"] == "Login plan"
    assert plan["scenario_count"] == 1
    assert plan["status"] == "pending"
    assert plan["scenarios"][0]["id"] == scenario["id"]
    assert plan["last_report"] is None

    run_response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/{plan['id']}/run",
        json={"environment_id": None},
    )
    assert run_response.status_code == 201, run_response.text
    run = run_response.json()
    assert run["status"] == "passed"
    assert run["summary"]["scenario_total"] == 1
    assert run["summary"]["interface_passed"] == 1
    assert run["report"]["plan_id"] == plan["id"]
    assert "Login plan" in run["report"]["content"]

    plans = (await client.get(f"/api/projects/{pid}/automation/api/test-plans")).json()
    assert plans[0]["last_report"]["id"] == run["report"]["id"]
    assert plans[0]["status"] == "passed"

    reports = (await client.get(f"/api/projects/{pid}/automation/api/reports")).json()
    assert [report["id"] for report in reports] == [run["report"]["id"]]
    assert reports[0]["title"] == run["report"]["title"]
    assert reports[0]["summary"]["scenario_total"] == 1
    assert "content" not in reports[0]
    assert "logs" not in reports[0]

    report_detail_response = await client.get(
        f"/api/projects/{pid}/automation/api/reports/{run['report']['id']}"
    )
    assert report_detail_response.status_code == 200, report_detail_response.text
    report_detail = report_detail_response.json()
    assert "Login plan" in report_detail["content"]
    assert report_detail["logs"][0]["scenario_name"] == "Login"
    assert report_detail["logs"][0]["interfaces"][0]["name"] == "Mock login"

    detail = (await client.get(f"/api/projects/{pid}/automation/api/test-plans/{plan['id']}")).json()
    assert detail["scenarios"][0]["interface_count"] == 1

    delete_response = await client.delete(f"/api/projects/{pid}/automation/api/test-plans/{plan['id']}")
    assert delete_response.status_code == 204, delete_response.text
    assert (await client.get(f"/api/projects/{pid}/automation/api/reports")).json() == []


async def test_api_test_plan_can_run_in_background_and_report_progress(client):
    pid = await _create_project(client)
    scenario_ids = []
    for index in range(2):
        scenario = (await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": f"Background scenario {index + 1}"},
        )).json()
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
            json={"name": f"Health {index + 1}", "method": "GET", "path": f"mock://health/{index + 1}"},
        )
        scenario_ids.append(scenario["id"])
    plan = (await client.post(
        f"/api/projects/{pid}/automation/api/test-plans",
        json={"name": "Background plan", "scenario_ids": scenario_ids},
    )).json()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/{plan['id']}/run",
        json={"environment_id": None, "async_execute": True},
    )
    assert response.status_code == 202, response.text
    queued = response.json()
    assert queued["summary"]["stage"] in {"queued", "executing", "completed"}

    detail = await client.get(f"/api/projects/{pid}/automation/api/runs/{queued['id']}?include_logs=true")
    assert detail.status_code == 200, detail.text
    result = detail.json()
    assert result["summary"].get("error") is None, result["summary"]
    assert result["status"] == "passed", result
    assert result["summary"]["stage"] == "completed"
    assert result["summary"]["scenario_total"] == 2
    assert result["summary"]["scenario_completed"] == 2
    assert result["summary"]["progress"] == 100
    assert len(result["logs"]) == 2

async def test_delete_scenario_removes_interfaces_runs_reports_and_artifacts(client):
    import json

    pid = await _create_project(client)
    files = {"har_file": ("sample.har", json.dumps(_sample_har()).encode("utf-8"), "application/json")}
    created = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            data={"name": "Delete me", "module": "cleanup"},
            files=files,
        )
    ).json()
    scenario = await _wait_for_scenario_status(client, pid, "pending_debug")
    artifact_path = Path(scenario["parsed_json_path"])

    delete_response = await client.delete(f"/api/projects/{pid}/automation/api/scenarios/{created['id']}")

    assert delete_response.status_code == 204, delete_response.text
    assert (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json() == []
    assert (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{created['id']}/interfaces")).status_code == 403
    assert not artifact_path.exists()


async def test_interface_assignment_and_debug_updates_status_variables_and_analysis(client):
    pid = await _create_project(client)
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "Debug chain", "module": "\u8ba2\u5355"},
        )
    ).json()
    env = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={"name": "Mock", "base_url": "mock://service", "variables": {"seed": "abc"}, "is_default": True},
        )
    ).json()
    first = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
            json={
                "name": "Get token",
                "method": "GET",
                "path": "/token",
                "assertions": [{"type": "status_code", "op": "eq", "value": 200}],
            },
        )
    ).json()
    second = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
            json={
                "name": "Use token",
                "method": "POST",
                "path": "/orders",
                "headers": {"Authorization": "Bearer {{authToken}}"},
                "body": {"seed": "{{seed}}"},
                "assertions": [{"type": "json_path", "path": "$.missing", "value": "expected"}],
            },
        )
    ).json()

    patch_response = await client.patch(
        f"/api/projects/{pid}/automation/api/interfaces/{first['id']}",
        json={
            "parameter_extractors": [{"name": "authToken", "json_path": "$.token", "enabled": True}],
            "wait_assertion": {"enabled": True, "json_path": "$.ok", "operator": "equals", "expected": True},
            "ai_assertion_params": {"enabled": True, "prompt": "\u68c0\u67e5\u4e1a\u52a1\u9519\u8bef\u7801"},
        },
    )
    assert patch_response.status_code == 200, patch_response.text
    assert patch_response.json()["parameter_extractors"][0]["name"] == "authToken"
    assert patch_response.json()["ai_assertion_params"]["enabled"] is True

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"environment_id": env["id"]},
    )
    assert debug_response.status_code == 201, debug_response.text
    run = debug_response.json()
    assert run["status"] == "failed"
    assert {key: run["summary"][key] for key in ("total", "passed", "failed")} == {
        "total": 2, "passed": 1, "failed": 1,
    }
    assert {"prepare_ms", "request_ms", "persist_ms", "total_ms"} <= run["summary"].keys()
    assert run["summary"]["environment_id"] == env["id"]
    assert run["summary"]["preflight"]["status"] == "ready"
    assert run["summary"]["variable_snapshot"]["seed"] == "abc"
    assert run["report"]["logs"][1]["request_snapshot"]["headers"]["Authorization"] == "Bearer ***"
    assert run["logs"][0]["extracted_variables"] == {"authToken": "mock-token"}
    assert "Bearer mock-token" in str(run["logs"][1]["request"]["headers"])

    scenario_after = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()[0]
    assert scenario_after["status"] == "debug_failed"
    assert scenario_after["variables"]["authToken"] == "mock-token"

    interfaces = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces")).json()
    assert interfaces[0]["debug_status"] == "passed"
    assert interfaces[1]["debug_status"] == "failed"
    assert "AI \u9519\u8bef\u5206\u6790" in interfaces[1]["ai_error_analysis"]

    detail = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}")).json()
    assert detail["latest_run_summary"]["id"] == run["id"]
    assert detail["latest_run_summary"]["summary"] == run["summary"]
    assert "logs" not in detail["latest_run_summary"]
    assert "content" not in (detail["latest_run_summary"].get("report") or {})
    runs = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/runs")).json()
    assert runs[0]["logs"][1]["ai_error_analysis"]


async def test_api_variableization_previews_and_applies_environment_variables(client):
    pid = await _create_project(client)
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "Variableize chain", "module": "orders"},
        )
    ).json()
    env = (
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
    interface = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
            json={
                "name": "Create order",
                "method": "POST",
                "path": "https://qa.example.com/api/orders",
                "headers": {"Authorization": "Bearer secret-token"},
                "request_params": {"tenant": "tenant-a"},
                "body": {"tenant": "tenant-a", "token": "secret-token"},
                "assertions": [{"type": "body_contains", "value": "tenant-a"}],
            },
        )
    ).json()

    preview_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/variableize",
        json={"environment_id": env["id"], "apply": False},
    )
    assert preview_response.status_code == 200, preview_response.text
    preview = preview_response.json()
    assert preview["applied"] is False
    assert preview["replacement_count"] >= 5
    header_replacement = next(item for item in preview["replacements"] if item["field_path"] == "headers.Authorization")
    assert header_replacement["variable"] == "authToken"
    assert header_replacement["to_value"] == "Bearer {{authToken}}"
    assert next(item for item in preview["replacements"] if item["variable"] == "authToken")["sensitive"] is True

    apply_response = await client.post(
        f"/api/projects/{pid}/automation/api/interfaces/{interface['id']}/variableize",
        json={"environment_id": env["id"], "apply": True},
    )
    assert apply_response.status_code == 200, apply_response.text
    applied = apply_response.json()
    assert applied["applied"] is True
    assert applied["replacement_count"] >= 5

    rows = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces")).json()
    updated = rows[0]
    assert updated["path"] == "{{base_url}}/api/orders"
    assert updated["headers"]["Authorization"] == "Bearer {{authToken}}"
    assert updated["request_params"]["tenant"] == "{{tenantId}}"
    assert updated["body"] == {"tenant": "{{tenantId}}", "token": "{{authToken}}"}
    assert updated["assertions"][0]["value"] == "{{tenantId}}"


async def test_api_scenario_batch_enable_disable_delete_partial_failure(client):
    pid = await _create_project(client)
    first = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "checkout", "module": "pay"},
        )
    ).json()
    second = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "refund", "module": "pay"},
        )
    ).json()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [first["id"], second["id"], 999999], "action": "disable"},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["succeeded_ids"] == [first["id"], second["id"]]
    assert payload["failed"] == [{"id": 999999, "code": "not_found", "message": "Resource no longer exists."}]

    rows = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()
    assert {row["id"]: row["status"] for row in rows}[first["id"]] == "offline"
    assert {row["id"]: row["status"] for row in rows}[second["id"]] == "offline"

    delete_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [first["id"]], "action": "delete"},
    )
    assert delete_response.status_code == 200, delete_response.text
    assert delete_response.json()["succeeded_ids"] == [first["id"]]
    remaining = (await client.get(f"/api/projects/{pid}/automation/api/scenarios")).json()
    assert first["id"] not in {row["id"] for row in remaining}


async def test_api_test_plan_batch_enable_disable_delete(client):
    pid = await _create_project(client)
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "checkout", "module": "pay"},
        )
    ).json()
    first = (
        await client.post(
            f"/api/projects/{pid}/automation/api/test-plans",
            json={"name": "smoke", "scenario_ids": [scenario["id"]]},
        )
    ).json()
    second = (
        await client.post(
            f"/api/projects/{pid}/automation/api/test-plans",
            json={"name": "regression", "scenario_ids": [scenario["id"]]},
        )
    ).json()

    response = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/batch",
        json={"ids": [first["id"], second["id"], 999999], "action": "disable"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["succeeded_ids"] == [first["id"], second["id"]]
    assert response.json()["failed"][0]["code"] == "not_found"
    rows = (await client.get(f"/api/projects/{pid}/automation/api/test-plans")).json()
    assert {row["id"]: row["status"] for row in rows}[first["id"]] == "offline"
    assert {row["id"]: row["status"] for row in rows}[second["id"]] == "offline"


async def test_api_scenario_batch_variableize_add_to_plan_and_validate_environment(client):
    pid = await _create_project(client)
    source = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "checkout", "module": "pay"},
        )
    ).json()
    target = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "refund", "module": "pay"},
        )
    ).json()
    environment = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={
                "name": "QA",
                "base_url": "https://qa.example.com",
                "variables": {"tenant": "tenant-a"},
            },
        )
    ).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{source['id']}/interfaces",
        json={
            "name": "Checkout",
            "method": "GET",
            "path": "https://qa.example.com/orders",
            "request_params": {"tenant": "tenant-a"},
        },
    )
    plan = (
        await client.post(
            f"/api/projects/{pid}/automation/api/test-plans",
            json={"name": "smoke", "scenario_ids": [target["id"]]},
        )
    ).json()

    variableize = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={
            "ids": [source["id"], 999999],
            "action": "variableize",
            "environment_id": environment["id"],
        },
    )
    assert variableize.status_code == 200, variableize.text
    assert variableize.json()["succeeded_ids"] == [source["id"]]
    assert variableize.json()["failed"] == [
        {"id": 999999, "code": "not_found", "message": "Resource no longer exists."}
    ]
    updated_interface = (
        await client.get(
            f"/api/projects/{pid}/automation/api/scenarios/{source['id']}/interfaces"
        )
    ).json()[0]
    assert updated_interface["request_params"]["tenant"] == "{{tenant}}"

    add_to_plan = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [source["id"]], "action": "add_to_plan", "target_plan_id": plan["id"]},
    )
    assert add_to_plan.status_code == 200, add_to_plan.text
    assert add_to_plan.json() == {"succeeded_ids": [source["id"]], "failed": []}
    plan_detail = (
        await client.get(f"/api/projects/{pid}/automation/api/test-plans/{plan['id']}")
    ).json()
    assert plan_detail["scenario_ids"] == [target["id"], source["id"]]

    missing_environment = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/batch",
        json={"ids": [source["id"]], "action": "variableize"},
    )
    assert missing_environment.status_code == 422


async def test_api_test_plan_batch_variableize_and_merge_into_target_plan(client):
    pid = await _create_project(client)
    first_scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "checkout", "module": "pay"},
        )
    ).json()
    second_scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "refund", "module": "pay"},
        )
    ).json()
    environment = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={
                "name": "QA",
                "base_url": "https://qa.example.com",
                "variables": {"tenant": "tenant-a"},
            },
        )
    ).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{first_scenario['id']}/interfaces",
        json={
            "name": "Checkout",
            "method": "GET",
            "path": "https://qa.example.com/orders",
            "request_params": {"tenant": "tenant-a"},
        },
    )
    source_plan = (
        await client.post(
            f"/api/projects/{pid}/automation/api/test-plans",
            json={"name": "source", "scenario_ids": [first_scenario["id"]]},
        )
    ).json()
    target_plan = (
        await client.post(
            f"/api/projects/{pid}/automation/api/test-plans",
            json={"name": "target", "scenario_ids": [second_scenario["id"]]},
        )
    ).json()

    variableize = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/batch",
        json={
            "ids": [source_plan["id"]],
            "action": "variableize",
            "environment_id": environment["id"],
        },
    )
    assert variableize.status_code == 200, variableize.text
    assert variableize.json() == {"succeeded_ids": [source_plan["id"]], "failed": []}

    merge = await client.post(
        f"/api/projects/{pid}/automation/api/test-plans/batch",
        json={
            "ids": [source_plan["id"]],
            "action": "add_to_plan",
            "target_plan_id": target_plan["id"],
        },
    )
    assert merge.status_code == 200, merge.text
    assert merge.json() == {"succeeded_ids": [source_plan["id"]], "failed": []}
    target_detail = (
        await client.get(f"/api/projects/{pid}/automation/api/test-plans/{target_plan['id']}")
    ).json()
    assert target_detail["scenario_ids"] == [second_scenario["id"], first_scenario["id"]]


async def test_api_asset_batch_actions_return_partial_results(client):
    pid = await _create_project(client)
    environment = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={
                "name": "QA",
                "base_url": "https://qa.example.com",
                "variables": {"tenant": "tenant-a"},
            },
        )
    ).json()
    asset = (
        await client.post(
            f"/api/projects/{pid}/api-assets",
            json={
                "name": "List orders",
                "method": "GET",
                "path": "/orders",
                "url": "https://qa.example.com/orders",
                "request_schema": {"query": [{"name": "tenant", "value": "tenant-a"}]},
            },
        )
    ).json()

    disable = await client.post(
        f"/api/projects/{pid}/api-assets/assets/batch",
        json={"ids": [asset["id"], 999999], "action": "disable"},
    )
    assert disable.status_code == 200, disable.text
    assert disable.json()["succeeded_ids"] == [asset["id"]]
    assert disable.json()["failed"][0]["code"] == "not_found"

    variableize = await client.post(
        f"/api/projects/{pid}/api-assets/assets/batch",
        json={
            "ids": [asset["id"]],
            "action": "variableize",
            "environment_id": environment["id"],
        },
    )
    assert variableize.status_code == 200, variableize.text
    assert variableize.json() == {"succeeded_ids": [asset["id"]], "failed": []}

    updated = (
        await client.get(f"/api/projects/{pid}/api-assets/assets/{asset['id']}")
    ).json()
    assert updated["status"] == "inactive"
    assert updated["request_schema"]["query"][0]["value"] == "{{tenant}}"


async def test_automation_interface_binds_asset_and_executes_latest_asset_definition(client):
    pid = await _create_project(client)
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "Asset linked scenario", "module": "asset-module"},
        )
    ).json()
    env = (
        await client.post(
            f"/api/projects/{pid}/automation/api/environments",
            json={"name": "Mock", "base_url": "mock://service", "is_default": True},
        )
    ).json()
    created = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={
            "name": "Linked API",
            "method": "GET",
            "path": "/old-api",
            "request_params": {"step": "override"},
            "assertions": [{"type": "status_code", "op": "eq", "value": 200}],
        },
    )
    assert created.status_code == 201, created.text
    interface = created.json()
    assert interface["asset_id"]
    assert interface["asset_version"] == 1

    asset_patch = await client.patch(
        f"/api/projects/{pid}/api-assets/assets/{interface['asset_id']}",
        json={
            "path": "/new-api",
            "request_schema": {"query": [{"name": "asset_added", "value": "yes"}]},
            "change_summary": "add query and move path",
        },
    )
    assert asset_patch.status_code == 200, asset_patch.text
    assert asset_patch.json()["latest_version"] == 2

    rows = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces")).json()
    assert rows[0]["asset_latest_version"] == 2
    assert rows[0]["asset_outdated"] is True

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"environment_id": env["id"]},
    )
    assert debug_response.status_code == 201, debug_response.text
    log = debug_response.json()["logs"][0]
    assert log["url"] == "mock://service/new-api"
    assert log["request"]["params"] == [["asset_added", "yes"], ["step", "override"]]
    assert log["asset_latest_version"] == 2

    assets = (await client.get(f"/api/projects/{pid}/api-assets")).json()
    linked = next(asset for asset in assets if asset["id"] == interface["asset_id"])
    assert linked["scenario_count"] == 1
    delete_response = await client.delete(f"/api/projects/{pid}/api-assets/assets/{interface['asset_id']}")
    assert delete_response.status_code == 409


async def test_delete_api_report_preserves_run_and_is_project_scoped(client):
    from app.db import session as db_session
    from app.db.models import AutomationApiReport, AutomationApiRun

    pid = await _create_project(client)
    other_response = await client.post("/api/projects", json={"name": "Other API Project"})
    assert other_response.status_code == 201, other_response.text
    other_pid = other_response.json()["id"]

    async with db_session.SessionLocal() as db:
        run = AutomationApiRun(project_id=pid, status="passed", summary={"total": 1}, logs=[])
        db.add(run)
        await db.flush()
        report = AutomationApiReport(
            project_id=pid,
            run_id=run.id,
            title="API 删除测试报告",
            content="# API Report",
            summary={"total": 1},
        )
        db.add(report)
        await db.commit()
        run_id = run.id
        report_id = report.id

    cross_project_detail = await client.get(
        f"/api/projects/{other_pid}/automation/api/reports/{report_id}"
    )
    assert cross_project_detail.status_code == 404, cross_project_detail.text

    owner_detail = await client.get(
        f"/api/projects/{pid}/automation/api/reports/{report_id}"
    )
    assert owner_detail.status_code == 200, owner_detail.text
    assert owner_detail.json()["content"] == "# API Report"

    cross_project = await client.delete(
        f"/api/projects/{other_pid}/automation/api/reports/{report_id}"
    )
    assert cross_project.status_code == 404, cross_project.text

    delete_response = await client.delete(
        f"/api/projects/{pid}/automation/api/reports/{report_id}"
    )
    assert delete_response.status_code == 204, delete_response.text
    assert (await client.get(f"/api/projects/{pid}/automation/api/reports")).json() == []

    async with db_session.SessionLocal() as db:
        assert await db.get(AutomationApiRun, run_id) is not None
        assert await db.get(AutomationApiReport, report_id) is None



async def test_prepare_execution_assets_skips_rebinding_bound_interfaces(monkeypatch):
    asset = SimpleNamespace(id=91, project_id=18)
    interfaces = [
        SimpleNamespace(id=1, asset_id=91, asset_version=1),
        SimpleNamespace(id=2, asset_id=91, asset_version=1),
    ]
    calls = {"map": 0, "ensure": 0}

    async def fake_asset_map(_db, rows):
        calls["map"] += 1
        assert rows == interfaces
        return {91: asset}

    async def fake_ensure(*_args, **_kwargs):
        calls["ensure"] += 1
        raise AssertionError("bound interfaces must not be rebound")

    monkeypatch.setattr(automation_api_router, "_asset_map_for_interfaces", fake_asset_map)
    monkeypatch.setattr(automation_api_router, "_ensure_interface_asset_bound", fake_ensure)

    assets = await automation_api_router._prepare_execution_assets(
        object(), 18, "orders", interfaces
    )

    assert assets == {91: asset}
    assert calls == {"map": 1, "ensure": 0}


async def test_api_scenario_lightweight_detail_endpoints(client):
    pid = await _create_project(client)
    scenario = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios",
            json={"name": "Lightweight detail", "module": "orders"},
        )
    ).json()
    interface = (
        await client.post(
            f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
            json={
                "name": "Create order",
                "method": "POST",
                "path": "mock://orders",
                "headers": {"Authorization": "Bearer token"},
                "body": {"type": "json", "content": {"id": 1}},
                "assertions": [{"type": "status_code", "op": "eq", "value": 200}],
            },
        )
    ).json()

    summary_response = await client.get(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces?summary=true"
    )
    assert summary_response.status_code == 200, summary_response.text
    summary = summary_response.json()[0]
    assert summary["id"] == interface["id"]
    assert summary["path"] == "mock://orders"
    assert "body" not in summary
    assert "headers" not in summary
    assert "debug_result" not in summary
    assert "ai_error_analysis" not in summary
    assert summary["last_executed_at"] is None
    assert summary["last_result"] is None

    detail_response = await client.get(
        f"/api/projects/{pid}/automation/api/interfaces/{interface['id']}"
    )
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["body"] == {"type": "json", "content": {"id": 1}}

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/debug",
        json={"environment_id": None},
    )
    assert debug_response.status_code == 201, debug_response.text
    timing = debug_response.json()["summary"]
    assert timing["prepare_ms"] >= 0
    assert timing["request_ms"] >= 0
    assert timing["persist_ms"] >= 0
    assert timing["total_ms"] >= timing["request_ms"]

    latest_summary_response = await client.get(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces?summary=true"
    )
    assert latest_summary_response.status_code == 200, latest_summary_response.text
    latest_summary = latest_summary_response.json()[0]
    assert latest_summary["last_run_id"] == debug_response.json()["id"]
    assert latest_summary["last_run_status"] == "passed"
    assert latest_summary["last_executed_at"]
    assert latest_summary["last_result"] == "passed"

    runs_response = await client.get(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/runs?include_logs=false"
    )
    assert runs_response.status_code == 200, runs_response.text
    run_summary = runs_response.json()[0]
    assert run_summary["id"] == debug_response.json()["id"]
    assert "logs" not in run_summary
    assert run_summary["report"]["id"]


async def test_interface_summary_statement_excludes_heavy_columns():
    statement = automation_api_router._interface_summary_statement(18, 6)
    sql = str(statement).lower()

    assert "automation_api_scenarios.project_id" in sql
    assert "automation_api_interfaces.headers" not in sql
    assert "automation_api_interfaces.request_params" not in sql
    assert "automation_api_interfaces.body" not in sql
    assert "automation_api_interfaces.assertions" not in sql
    assert "automation_api_interfaces.debug_result" not in sql
    assert "automation_api_interfaces.ai_error_analysis" not in sql

async def test_api_report_summary_statement_excludes_content_and_run_logs():
    statement = automation_api_router._api_report_summary_statement(18)
    sql = str(statement).lower()

    assert "automation_api_reports.project_id" in sql
    assert "automation_api_reports.content" not in sql
    assert "automation_api_runs.logs" not in sql

async def test_har_skill_usage_records_internal_invocation(client):
    import json

    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import SkillInvocation

    pid = await _create_project(client)
    files = {
        "har_file": (
            "sample.har",
            json.dumps(_sample_har()).encode("utf-8"),
            "application/json",
        )
    }
    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        data={"name": "HAR 场景", "module": "登录"},
        files=files,
    )
    assert response.status_code == 201, response.text
    scenario = await _wait_for_scenario_status(client, pid, "pending_debug")
    assert scenario["status"] == "pending_debug"

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.skill_name == "har-interface-parser"
    assert invocation.skill_source == "automation"
    assert invocation.caller_type == "system"
    assert invocation.invocation_kind == "internal"
    assert invocation.source_module == "har"
    assert invocation.status == "succeeded"
    assert invocation.business_key == f"har:scenario:{scenario['id']}"

async def test_list_test_plans_bulk_loads_latest_reports(client, monkeypatch):
    from app.db import session as db_session
    from app.db.models import AutomationApiReport, AutomationApiRun, AutomationApiTestPlan

    pid = await _create_project(client)
    async with db_session.SessionLocal() as db:
        plans = [
            AutomationApiTestPlan(project_id=pid, name="Plan A", scenario_ids=[], status="passed"),
            AutomationApiTestPlan(project_id=pid, name="Plan B", scenario_ids=[], status="failed"),
        ]
        db.add_all(plans)
        await db.flush()
        runs = [
            AutomationApiRun(project_id=pid, plan_id=plans[0].id, status="passed", summary={"total": 1}, logs=[]),
            AutomationApiRun(project_id=pid, plan_id=plans[1].id, status="failed", summary={"total": 1}, logs=[]),
        ]
        db.add_all(runs)
        await db.flush()
        plans[0].last_run_id = runs[0].id
        plans[1].last_run_id = runs[1].id
        db.add_all([
            AutomationApiReport(project_id=pid, run_id=runs[0].id, plan_id=plans[0].id, title="Plan A report", content="# A", summary={"status": "PASSED"}),
            AutomationApiReport(project_id=pid, run_id=runs[1].id, plan_id=plans[1].id, title="Plan B report", content="# B", summary={"status": "FAILED"}),
        ])
        await db.commit()

    calls = []
    original_loader = automation_api_router._latest_reports_for_plans

    async def tracked_loader(db, project_id, plans):
        calls.append([plan.id for plan in plans])
        return await original_loader(db, project_id, plans)

    monkeypatch.setattr(automation_api_router, "_latest_reports_for_plans", tracked_loader)
    response = await client.get(f"/api/projects/{pid}/automation/api/test-plans")

    assert response.status_code == 200, response.text
    payload = {item["name"]: item for item in response.json()}
    assert payload["Plan A"]["last_report"]["title"] == "Plan A report"
    assert payload["Plan B"]["last_report"]["title"] == "Plan B report"
    assert len(calls) == 1
    assert len(calls[0]) == 2


async def test_get_test_plan_bulk_loads_interface_counts(client, monkeypatch):
    from app.db import session as db_session
    from app.db.models import AutomationApiInterface, AutomationApiScenario, AutomationApiTestPlan

    pid = await _create_project(client)
    async with db_session.SessionLocal() as db:
        scenarios = [
            AutomationApiScenario(project_id=pid, name="Scenario A", module="Auth"),
            AutomationApiScenario(project_id=pid, name="Scenario B", module="Orders"),
        ]
        db.add_all(scenarios)
        await db.flush()
        db.add_all([
            AutomationApiInterface(scenario_id=scenarios[0].id, name="A1", method="GET", path="/a", url="mock://a"),
            AutomationApiInterface(scenario_id=scenarios[0].id, name="A2", method="GET", path="/a2", url="mock://a2"),
            AutomationApiInterface(scenario_id=scenarios[1].id, name="B1", method="GET", path="/b", url="mock://b"),
        ])
        plan = AutomationApiTestPlan(project_id=pid, name="Bulk detail plan", scenario_ids=[scenarios[0].id, scenarios[1].id], status="pending")
        db.add(plan)
        await db.commit()
        plan_id = plan.id

    calls = []
    original_counter = automation_api_router._scenario_counts

    async def tracked_counter(db, scenario_ids):
        calls.append(list(scenario_ids))
        return await original_counter(db, scenario_ids)

    monkeypatch.setattr(automation_api_router, "_scenario_counts", tracked_counter)
    response = await client.get(f"/api/projects/{pid}/automation/api/test-plans/{plan_id}")

    assert response.status_code == 200, response.text
    counts = {item["name"]: item["interface_count"] for item in response.json()["scenarios"]}
    assert counts == {"Scenario A": 2, "Scenario B": 1}
    assert calls == [[scenarios[0].id, scenarios[1].id]]
async def test_scenario_preflight_resolves_host_matching_environment_without_default(client):
    pid = await _create_project(client)
    scenario = (await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Host matched preflight"},
    )).json()
    environment = (await client.post(
        f"/api/projects/{pid}/automation/api/environments",
        json={"name": "PRE", "base_url": "mock://service", "is_default": False},
    )).json()
    await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/interfaces",
        json={"name": "Health", "method": "GET", "path": "/health"},
    )

    response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario['id']}/preflight",
        json={"environment_id": None},
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "ready"
    assert result["environment_id"] == environment["id"]

async def test_scenario_preflight_endpoint_returns_blocking_issues_without_running(client):
    pid = await _create_project(client)
    scenario_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios",
        json={"name": "Preflight scenario", "module": "Orders"},
    )
    assert scenario_response.status_code == 201, scenario_response.text
    scenario_id = scenario_response.json()["id"]
    interface_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/interfaces",
        json={
            "name": "Create order",
            "method": "POST",
            "path": "/orders/{{order_id}}",
            "body": {"type": "json", "content": {"name": "demo"}},
        },
    )
    assert interface_response.status_code == 201, interface_response.text

    preflight_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/preflight",
        json={"environment_id": None},
    )

    assert preflight_response.status_code == 200, preflight_response.text
    preflight = preflight_response.json()
    assert preflight["status"] == "blocked"
    assert preflight["blocking_issues"][0]["code"] == "unresolved_variables"

    debug_response = await client.post(
        f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}/debug",
        json={"environment_id": None},
    )
    assert debug_response.status_code == 422, debug_response.text
    assert debug_response.json()["detail"]["code"] == "api_preflight_blocked"
    scenario_detail = (await client.get(f"/api/projects/{pid}/automation/api/scenarios/{scenario_id}")).json()
    assert scenario_detail["status"] != "debug_running"
