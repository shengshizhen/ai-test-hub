import pytest

from app.modules.contract.client import ContractPlatformError
from app.modules.contract import router as contract_router

pytestmark = pytest.mark.asyncio


class FakePlatform:
    """元平台只读客户端替身：记录 execute 调用，不发真实网络请求。"""

    def __init__(self, operations=None, environments=None, projects=None):
        self.base_url = "http://fake-platform"
        self._operations = operations if operations is not None else []
        self._environments = environments if environments is not None else [
            {"id": 7, "name": "pre", "base_url": "https://pre.example", "is_default": True}
        ]
        self._projects = projects if projects is not None else [
            {"id": 1, "name": "agent-server-g", "slug": "agent-server-g",
             "counts": {"operations": len(self._operations)}}
        ]
        self.execute_calls = []
        self.list_projects_error = None

    async def list_projects(self):
        if self.list_projects_error:
            raise ContractPlatformError(self.list_projects_error)
        return self._projects

    async def list_operations(self, project_id, **filters):
        page = int(filters.get("page") or 1)
        size = int(filters.get("page_size") or 20)
        start = (page - 1) * size
        return {"list": self._operations[start:start + size], "total": len(self._operations),
                "page": page, "page_size": size}

    async def list_environments(self, project_id):
        return self._environments

    async def execute_operation(self, project_id, operation_id, payload):
        self.execute_calls.append((project_id, operation_id, payload))
        return {
            "seq": 1, "kind": "http", "name": "probe", "status": "passed",
            "fail_class": "none", "http_status": 200, "message": "",
            "request_id": "rid-1", "duration_ms": 12,
            "request_method": "GET", "request_url": "https://pre.example/api/item/",
            "response_code": "000000", "response_body": {"code": "000000"},
            "assertions": [],
        }


def _sample_operations():
    return [
        {
            "id": 847, "project_id": 1, "method": "GET",
            "raw_path": "/api/item/", "normalized_path": "/api/item",
            "domain": "item", "summary": "Get item", "description": "desc",
            "auth": "bearer", "auth_headers": ["Authorization"],
            "params": [{"name": "id", "in": "query", "required": False}],
            "errors": [], "response_shape": {"code": "string", "data": {}},
            "sources": ["swagger"], "pagination_style": "none",
            "contract_digest": "sha256:aaa", "body_declared": False,
            "covered": False, "stale": False,
        },
        {
            "id": 846, "project_id": 1, "method": "PUT",
            "raw_path": "/api/item/{id}/", "normalized_path": "/api/item/{}",
            "domain": "item", "summary": "Update item", "description": "",
            "auth": "bearer", "auth_headers": ["Authorization"],
            "params": [{"name": "id", "in": "path", "required": True}],
            "errors": [], "response_shape": None, "sources": ["swagger"],
            "pagination_style": "none", "contract_digest": "sha256:bbb",
            "body_declared": False, "covered": True, "stale": False,
        },
    ]


async def _project_with_member(client):
    await client.post("/api/auth/register", json={"username": "contractor", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "contractor", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "Contract Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _use_platform(monkeypatch, platform):
    monkeypatch.setattr(contract_router, "build_client", lambda: platform)


async def test_sync_list_edit_and_resync_protects_manual(client, monkeypatch):
    pid = await _project_with_member(client)
    platform = FakePlatform(operations=_sample_operations())
    _use_platform(monkeypatch, platform)

    sync = await client.post(f"/api/projects/{pid}/automation/api/contracts/sync", json={})
    assert sync.status_code == 200, sync.text
    body = sync.json()
    assert body["created"] == 2 and body["source_project_id"] == 1

    listing = (await client.get(f"/api/projects/{pid}/automation/api/contracts/operations")).json()
    assert listing["total"] == 2
    assert [row["method"] for row in listing["list"]] == ["GET", "PUT"]

    domains = (await client.get(f"/api/projects/{pid}/automation/api/contracts/domains")).json()
    assert domains == [{"domain": "item", "total": 2}]

    target = listing["list"][1]
    edited = await client.put(
        f"/api/projects/{pid}/automation/api/contracts/operations/{target['id']}",
        json={"summary": "Updated summary", "params": [], "response_shape": {"code": "string"}},
    )
    assert edited.status_code == 200, edited.text
    payload = edited.json()
    assert payload["operation"]["summary"] == "Updated summary"
    assert "manual" in payload["operation"]["sources"]
    assert payload["rekeyed"] is False

    resync = (await client.post(f"/api/projects/{pid}/automation/api/contracts/sync", json={})).json()
    assert resync["skipped"] == 1
    again = (await client.get(
        f"/api/projects/{pid}/automation/api/contracts/operations/{target['id']}"
    )).json()
    assert again["summary"] == "Updated summary"


async def test_execute_proxies_read_only_and_records_history(client, monkeypatch):
    pid = await _project_with_member(client)
    platform = FakePlatform(operations=_sample_operations())
    _use_platform(monkeypatch, platform)
    await client.post(f"/api/projects/{pid}/automation/api/contracts/sync", json={})

    rows = (await client.get(f"/api/projects/{pid}/automation/api/contracts/operations")).json()["list"]
    op_id = rows[0]["id"]
    envs = (await client.get(f"/api/projects/{pid}/automation/api/contracts/environments")).json()
    assert envs["list"][0]["id"] == 7

    result = await client.post(
        f"/api/projects/{pid}/automation/api/contracts/operations/{op_id}/execute",
        json={"args": {"id": 1}, "trigger": "ui"},
    )
    assert result.status_code == 200, result.text
    assert result.json()["response_code"] == "000000"
    assert result.json()["run_id"]

    assert platform.execute_calls[0][2]["record"] is False

    runs = (await client.get(f"/api/projects/{pid}/automation/api/contracts/runs")).json()
    assert runs["total"] == 1
    run_id = runs["list"][0]["id"]
    assert runs["list"][0]["environment_name"] == "pre"
    detail = await client.get(f"/api/projects/{pid}/automation/api/contracts/runs/{run_id}")
    assert detail.status_code == 200
    assert detail.json()["response_code"] == "000000"
    deleted = await client.delete(f"/api/projects/{pid}/automation/api/contracts/runs/{run_id}")
    assert deleted.status_code == 204
    assert (await client.get(f"/api/projects/{pid}/automation/api/contracts/runs")).json()["total"] == 0


async def test_rekey_conflict_is_rejected(client, monkeypatch):
    pid = await _project_with_member(client)
    platform = FakePlatform(operations=_sample_operations())
    _use_platform(monkeypatch, platform)
    await client.post(f"/api/projects/{pid}/automation/api/contracts/sync", json={})
    rows = (await client.get(f"/api/projects/{pid}/automation/api/contracts/operations")).json()["list"]
    get_id = next(row["id"] for row in rows if row["method"] == "GET")
    conflict = await client.put(
        f"/api/projects/{pid}/automation/api/contracts/operations/{get_id}",
        json={"method": "PUT", "raw_path": "/api/item/{id}/"},
    )
    assert conflict.status_code == 409, conflict.text


async def test_meta_reports_source_platform_error(client, monkeypatch):
    pid = await _project_with_member(client)
    platform = FakePlatform()
    platform.list_projects_error = "connection refused"
    _use_platform(monkeypatch, platform)
    meta = (await client.get(f"/api/projects/{pid}/automation/api/contracts/meta")).json()
    assert meta["total"] == 0
    assert meta["source_platform_error"] == "connection refused"

