import json

import pytest
from sqlalchemy import text

from app.db import session as db_session
from app.db.session import _normalize_api_request_data

from app.modules.automation.services.api_request_schema import normalize_api_request


def test_normalize_api_request_splits_query_and_preserves_duplicates():
    result = normalize_api_request(
        method="get",
        path="/users/{user_id}?tag=api&tag=smoke",
        url="https://example.com/users/{user_id}?page=1",
        request_schema={
            "headers": {"Authorization": "Bearer token"},
            "query": [{"name": "page", "value": "1"}, {"name": "size", "value": "20"}],
            "body": {},
        },
    )

    assert result.method == "GET"
    assert result.path == "/users/{user_id}"
    assert result.url == "https://example.com/users/{user_id}"
    assert [(item["name"], item["value"]) for item in result.request_schema["query"]] == [
        ("tag", "api"),
        ("tag", "smoke"),
        ("page", "1"),
        ("size", "20"),
    ]
    assert result.request_schema["headers"] == [{
        "name": "Authorization",
        "value": "Bearer token",
        "data_type": "string",
        "required": False,
        "enabled": True,
        "description": "",
    }]
    assert result.request_schema["path"] == [{
        "name": "user_id",
        "value": "",
        "data_type": "string",
        "required": True,
        "enabled": True,
        "description": "",
    }]
    assert result.request_schema["body"] == {"type": "none"}
    assert result.request_schema["schema_version"] == 2


def test_normalize_api_request_converts_legacy_json_body_and_is_idempotent():
    first = normalize_api_request(
        method="POST",
        path="orders",
        url="",
        request_schema={"body": {"tenant": "{{tenantId}}"}},
    )
    second = normalize_api_request(
        method=first.method,
        path=first.path,
        url=first.url,
        request_schema=first.request_schema,
    )

    assert first.path == "/orders"
    assert first.request_schema["body"] == {
        "type": "json",
        "content": {"tenant": "{{tenantId}}"},
    }
    assert second == first


def test_normalize_api_request_keeps_form_data_file_fields():
    result = normalize_api_request(
        method="POST",
        path="/upload",
        url="",
        request_schema={
            "body": {
                "type": "form-data",
                "fields": [
                    {"name": "file", "value_type": "file", "value": "{{uploadFile}}", "required": True}
                ],
            }
        },
    )

    assert result.request_schema["body"]["type"] == "form-data"
    assert result.request_schema["body"]["fields"][0] == {
        "name": "file",
        "value": "{{uploadFile}}",
        "data_type": "string",
        "required": True,
        "enabled": True,
        "description": "",
        "value_type": "file",
    }


def test_normalize_api_request_rejects_unknown_body_type():
    with pytest.raises(ValueError, match="Unsupported body type"):
        normalize_api_request(
            method="POST",
            path="/upload",
            url="",
            request_schema={"body": {"type": "graphql", "content": "query"}},
        )

def test_normalize_api_request_preserves_binary_migration_review_flag():
    result = normalize_api_request(
        method="POST",
        path="/upload",
        url="",
        request_schema={
            "body": {
                "type": "binary",
                "file": "",
                "content_type": "application/octet-stream",
                "migration_review_required": True,
            }
        },
    )

    assert result.request_schema["body"]["migration_review_required"] is True

@pytest.mark.asyncio
async def test_api_request_data_migration_is_idempotent(client):
    await client.post("/api/auth/register", json={"username": "schema_migration", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "schema_migration", "password": "secret123"})
    project = (await client.post("/api/projects", json={"name": "Schema migration"})).json()
    asset = (
        await client.post(
            f"/api/projects/{project['id']}/api-assets",
            json={"name": "Legacy", "method": "GET", "path": "/legacy"},
        )
    ).json()
    legacy_schema = json.dumps({
        "headers": {"Authorization": "Bearer old"},
        "query": {"size": "20"},
        "body": {"enabled": True},
    })
    async with db_session.engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE api_assets SET path=:path, url=:url, request_schema=:schema WHERE id=:id"
            ),
            {
                "id": asset["id"],
                "path": "/legacy?tag=api&tag=smoke",
                "url": "https://example.com/legacy?page=1",
                "schema": legacy_schema,
            },
        )
        await conn.execute(
            text("UPDATE api_asset_versions SET request_schema=:schema WHERE asset_id=:id"),
            {"id": asset["id"], "schema": legacy_schema},
        )
        await _normalize_api_request_data(conn)
        await _normalize_api_request_data(conn)

    updated = (await client.get(f"/api/projects/{project['id']}/api-assets/assets/{asset['id']}")).json()
    assert updated["path"] == "/legacy"
    assert updated["url"] == "https://example.com/legacy"
    assert [(item["name"], item["value"]) for item in updated["request_schema"]["query"]] == [
        ("tag", "api"),
        ("tag", "smoke"),
        ("page", "1"),
        ("size", "20"),
    ]
    assert updated["request_schema"]["body"] == {
        "type": "json",
        "content": {"enabled": True},
    }
    versions = (
        await client.get(f"/api/projects/{project['id']}/api-assets/assets/{asset['id']}/versions")
    ).json()
    assert versions[0]["request_schema"]["schema_version"] == 2

def test_normalize_api_request_preserves_internal_mock_protocol():
    normalized = normalize_api_request("GET", "mock://login?source=plan", "", {})

    assert normalized.path == "mock://login"
    assert normalized.url == ""
    assert normalized.request_schema["query"] == [
        {
            "name": "source",
            "value": "plan",
            "data_type": "string",
            "required": False,
            "enabled": True,
            "description": "",
        }
    ]
