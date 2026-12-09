from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import mysql
from app.db import session as db_session
from app.db.models import ProjectMember, SkillInvocation


pytestmark = pytest.mark.asyncio


async def _register_login(client, username: str) -> int:
    response = await client.post(
        "/api/auth/register",
        json={"username": username, "password": "secret123"},
    )
    assert response.status_code == 201, response.text
    response = await client.post(
        "/api/auth/login",
        json={"username": username, "password": "secret123"},
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


async def _create_project(client, name: str) -> int:
    response = await client.post("/api/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _seed_invocations(client) -> dict[str, object]:
    alice_id = await _register_login(client, "alice")
    visible_project_id = await _create_project(client, "Visible Project")
    bob_id = await _register_login(client, "bob")
    foreign_project_id = await _create_project(client, "Foreign Project")
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    common = {
        "skill_version": "1.0",
        "skill_source": "project",
        "metadata_json": {},
    }
    rows = [
        SkillInvocation(
            **common,
            invocation_id="visible-success",
            project_id=visible_project_id,
            skill_name="alpha",
            caller_type="user",
            invocation_kind="explicit",
            source_module="chat",
            user_id=alice_id,
            business_key="task-alpha",
            attempt_no=1,
            status="succeeded",
            started_at=now - timedelta(hours=3),
            finished_at=now - timedelta(hours=3) + timedelta(milliseconds=100),
            duration_ms=100,
        ),
        SkillInvocation(
            **common,
            invocation_id="visible-retry-failure",
            project_id=visible_project_id,
            skill_name="alpha",
            caller_type="user",
            invocation_kind="explicit",
            source_module="chat",
            user_id=alice_id,
            business_key="task-alpha",
            attempt_no=2,
            parent_invocation_id="visible-success",
            status="failed",
            started_at=now - timedelta(hours=2),
            finished_at=now - timedelta(hours=2) + timedelta(milliseconds=200),
            duration_ms=200,
            error_type="RuntimeError",
            error_message="boom",
        ),
        SkillInvocation(
            **common,
            invocation_id="visible-started",
            project_id=visible_project_id,
            skill_name="beta",
            caller_type="system",
            invocation_kind="workflow",
            source_module="pipeline",
            business_key="task-beta",
            attempt_no=1,
            status="started",
            started_at=now - timedelta(hours=1),
        ),        SkillInvocation(
            **common,
            invocation_id="visible-old",
            project_id=visible_project_id,
            skill_name="old-skill",
            caller_type="user",
            invocation_kind="automatic",
            source_module="requirement_chat",
            user_id=alice_id,
            business_key="old-task",
            attempt_no=1,
            status="succeeded",
            started_at=now - timedelta(days=31),
            finished_at=now - timedelta(days=31),
            duration_ms=50,
        ),
        SkillInvocation(
            **common,
            invocation_id="foreign-invocation",
            project_id=foreign_project_id,
            skill_name="foreign-skill",
            caller_type="user",
            invocation_kind="explicit",
            source_module="chat",
            user_id=bob_id,
            business_key="foreign-task",
            attempt_no=1,
            status="succeeded",
            started_at=now - timedelta(minutes=30),
            finished_at=now - timedelta(minutes=30),
            duration_ms=10,
        ),
    ]
    async with db_session.SessionLocal() as db:
        db.add_all(rows)
        await db.commit()
    await client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "secret123"},
    )
    return {
        "alice_id": alice_id,
        "visible_project_id": visible_project_id,
        "foreign_project_id": foreign_project_id,
        "now": now,
    }


async def test_summary_filters_permissions_defaults_and_requested_projects(client):
    seeded = await _seed_invocations(client)
    response = await client.get("/api/skill-usage/summary")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "total_invocations": 3,
        "success_rate": 50.0,
        "failure_count": 1,
        "average_duration_ms": 150,
        "active_skill_count": 2,
        "user_invocations": 2,
        "system_invocations": 1,
        "logical_task_count": 2,
        "retry_count": 1,
    }

    response = await client.get(
        "/api/skill-usage/summary",
        params=[
            ("project_ids", seeded["visible_project_id"]),
            ("project_ids", seeded["foreign_project_id"]),
        ],
    )
    assert response.status_code == 200
    assert response.json()["total_invocations"] == 3

    response = await client.get(
        "/api/skill-usage/summary",
        params=[("project_ids", seeded["foreign_project_id"])],
    )
    assert response.status_code == 200
    assert response.json()["total_invocations"] == 0


async def test_default_window_uses_database_clock(client, monkeypatch):
    from app.services import skill_usage_query_service as query_service

    user_id = await _register_login(client, "database_clock_user")
    project_id = await _create_project(client, "Database Clock Project")
    async with db_session.SessionLocal() as db:
        db.add(
            SkillInvocation(
                invocation_id="database-clock-invocation",
                project_id=project_id,
                skill_name="ui-test-script-runner",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
                user_id=user_id,
                status="succeeded",
                attempt_no=1,
                metadata_json={},
            )
        )
        await db.commit()

    monkeypatch.setattr(query_service, "_utcnow", lambda: datetime(2000, 1, 1))

    response = await client.get("/api/skill-usage/summary")

    assert response.status_code == 200, response.text
    assert response.json()["total_invocations"] == 1


async def test_repeated_filters_and_invalid_date_range(client):
    seeded = await _seed_invocations(client)
    response = await client.get(
        "/api/skill-usage/summary",
        params=[
            ("skill_names", "alpha"),
            ("skill_names", "beta"),
            ("caller_types", "user"),
            ("caller_types", "system"),
            ("statuses", "succeeded"),
            ("statuses", "failed"),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.json()["total_invocations"] == 2

    now = seeded["now"]
    response = await client.get(
        "/api/skill-usage/summary",
        params={
            "start": (now + timedelta(days=1)).isoformat(),
            "end": now.isoformat(),
        },
    )
    assert response.status_code == 422

async def test_trend_and_rankings_are_stable(client):
    seeded = await _seed_invocations(client)
    now = seeded["now"]
    params = {
        "start": (now - timedelta(hours=4)).isoformat(),
        "end": now.isoformat(),
    }
    trend_response = await client.get("/api/skill-usage/trend", params=params)
    assert trend_response.status_code == 200, trend_response.text
    trend = trend_response.json()
    assert [point["total"] for point in trend] == [1, 1, 1]
    assert [point["bucket"] for point in trend] == sorted(
        point["bucket"] for point in trend
    )
    assert sum(point["succeeded"] for point in trend) == 1
    assert sum(point["failed"] for point in trend) == 1

    response = await client.get("/api/skill-usage/skill-ranking", params=params)
    assert response.status_code == 200, response.text
    skill_ranking = response.json()
    assert [row["skill_name"] for row in skill_ranking] == ["alpha", "beta"]
    assert skill_ranking[0]["total_invocations"] == 2
    assert skill_ranking[0]["success_rate"] == 50.0

    response = await client.get("/api/skill-usage/project-ranking", params=params)
    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "project_id": seeded["visible_project_id"],
            "project_name": "Visible Project",
            "total_invocations": 3,
            "active_skill_count": 2,
            "success_rate": 50.0,
            "average_duration_ms": 150,
        }
    ]


async def test_invocation_pagination_detail_permissions_and_page_size_limit(client):
    await _seed_invocations(client)
    response = await client.get(
        "/api/skill-usage/invocations", params={"page": 1, "page_size": 2}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["page"] == 1
    assert body["page_size"] == 2
    assert body["total"] == 3
    assert [item["invocation_id"] for item in body["items"]] == [
        "visible-started",
        "visible-retry-failure",
    ]
    assert body["items"][0]["project_name"] == "Visible Project"

    response = await client.get(
        "/api/skill-usage/invocations", params={"page_size": 101}
    )
    assert response.status_code == 422

    response = await client.get(
        "/api/skill-usage/invocations/visible-retry-failure"
    )
    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["error_message"] == "boom"
    assert [row["invocation_id"] for row in detail["retries"]] == [
        "visible-success",
        "visible-retry-failure",
    ]
    assert (
        await client.get("/api/skill-usage/invocations/foreign-invocation")
    ).status_code == 404
    assert (
        await client.get("/api/skill-usage/invocations/missing")
    ).status_code == 404

async def test_export_is_utf8_bom_csv_and_permission_filtered(client):
    seeded = await _seed_invocations(client)
    response = await client.get(
        "/api/skill-usage/export",
        params=[
            ("project_ids", seeded["visible_project_id"]),
            ("project_ids", seeded["foreign_project_id"]),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.content.startswith(b"\xef\xbb\xbf")
    assert "text/csv" in response.headers["content-type"]
    assert "content-length" not in response.headers
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert [row["invocation_id"] for row in rows] == [
        "visible-started",
        "visible-retry-failure",
        "visible-success",
    ]
    assert all(row["project_name"] == "Visible Project" for row in rows)
    assert "foreign-invocation" not in response.text


async def test_aggregates_and_export_do_not_use_full_row_loader(client, monkeypatch):
    from app.services import skill_usage_query_service as query_service

    seeded = await _seed_invocations(client)

    async def fail_full_row_load(*_args, **_kwargs):
        pytest.fail("aggregate and export queries must not load all ORM rows")

    monkeypatch.setattr(query_service, "_fetch_rows", fail_full_row_load)
    params = {
        "start": (seeded["now"] - timedelta(hours=4)).isoformat(),
        "end": seeded["now"].isoformat(),
    }

    for path in (
        "/api/skill-usage/summary",
        "/api/skill-usage/trend",
        "/api/skill-usage/skill-ranking",
        "/api/skill-usage/project-ranking",
        "/api/skill-usage/export",
    ):
        response = await client.get(path, params=params)
        assert response.status_code == 200, (path, response.text)
async def test_logical_tasks_are_distinct_per_project(client):
    seeded = await _seed_invocations(client)
    async with db_session.SessionLocal() as db:
        db.add(
            ProjectMember(
                project_id=seeded["foreign_project_id"],
                user_id=seeded["alice_id"],
                role="member",
            )
        )
        db.add(
            SkillInvocation(
                invocation_id="foreign-same-business-key",
                project_id=seeded["foreign_project_id"],
                skill_name="alpha",
                skill_version="1.0",
                skill_source="project",
                caller_type="user",
                invocation_kind="explicit",
                source_module="chat",
                user_id=seeded["alice_id"],
                business_key="task-alpha",
                attempt_no=1,
                status="succeeded",
                started_at=seeded["now"] - timedelta(minutes=15),
                finished_at=seeded["now"] - timedelta(minutes=15),
                duration_ms=25,
                metadata_json={},
            )
        )
        await db.commit()

    response = await client.get(
        "/api/skill-usage/summary",
        params=[
            ("project_ids", seeded["visible_project_id"]),
            ("project_ids", seeded["foreign_project_id"]),
            ("skill_names", "alpha"),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.json()["logical_task_count"] == 2


async def test_detail_and_retries_respect_default_thirty_day_window(client):
    seeded = await _seed_invocations(client)
    async with db_session.SessionLocal() as db:
        db.add(
            SkillInvocation(
                invocation_id="visible-old-retry",
                project_id=seeded["visible_project_id"],
                skill_name="alpha",
                skill_version="1.0",
                skill_source="project",
                caller_type="user",
                invocation_kind="explicit",
                source_module="chat",
                user_id=seeded["alice_id"],
                business_key="task-alpha",
                attempt_no=3,
                parent_invocation_id="visible-retry-failure",
                status="failed",
                started_at=seeded["now"] - timedelta(days=31),
                finished_at=seeded["now"] - timedelta(days=31),
                duration_ms=300,
                metadata_json={},
            )
        )
        await db.commit()

    assert (
        await client.get("/api/skill-usage/invocations/visible-old")
    ).status_code == 404
    response = await client.get(
        "/api/skill-usage/invocations/visible-retry-failure"
    )
    assert response.status_code == 200, response.text
    assert [row["invocation_id"] for row in response.json()["retries"]] == [
        "visible-success",
        "visible-retry-failure",
    ]


async def test_detail_and_retries_respect_requested_time_window(client):
    seeded = await _seed_invocations(client)
    params = {
        "start": (seeded["now"] - timedelta(hours=4)).isoformat(),
        "end": (seeded["now"] - timedelta(hours=2, minutes=30)).isoformat(),
    }
    response = await client.get(
        "/api/skill-usage/invocations/visible-success", params=params
    )
    assert response.status_code == 200, response.text
    assert [row["invocation_id"] for row in response.json()["retries"]] == [
        "visible-success"
    ]
    assert (
        await client.get(
            "/api/skill-usage/invocations/visible-retry-failure", params=params
        )
    ).status_code == 404


async def test_trend_bucket_boundaries_and_week_start(client):
    seeded = await _seed_invocations(client)
    now = seeded["now"]

    response = await client.get(
        "/api/skill-usage/trend",
        params={"start": (now - timedelta(hours=48)).isoformat(), "end": now.isoformat()},
    )
    hourly = [datetime.fromisoformat(row["bucket"]) for row in response.json()]
    assert response.status_code == 200
    assert hourly and all(value.minute == 0 for value in hourly)
    assert any(value.hour != 0 for value in hourly)

    response = await client.get(
        "/api/skill-usage/trend",
        params={"start": (now - timedelta(days=90)).isoformat(), "end": now.isoformat()},
    )
    daily = [datetime.fromisoformat(row["bucket"]) for row in response.json()]
    assert response.status_code == 200
    assert daily and all(value.hour == 0 for value in daily)
    assert any(value.weekday() != 0 for value in daily)

    response = await client.get(
        "/api/skill-usage/trend",
        params={
            "start": (now - timedelta(days=90, seconds=1)).isoformat(),
            "end": now.isoformat(),
        },
    )
    weekly = [datetime.fromisoformat(row["bucket"]) for row in response.json()]
    assert response.status_code == 200
    assert weekly and all(value.weekday() == 0 and value.hour == 0 for value in weekly)
async def test_invocation_page_uses_count_limit_offset_and_stable_order(client):
    seeded = await _seed_invocations(client)
    timestamp = seeded["now"] - timedelta(minutes=10)
    async with db_session.SessionLocal() as db:
        db.add_all([
            SkillInvocation(
                invocation_id=f"stable-{index}",
                project_id=seeded["visible_project_id"],
                skill_name="stable",
                skill_version="1.0",
                skill_source="project",
                caller_type="user",
                invocation_kind="explicit",
                source_module="chat",
                user_id=seeded["alice_id"],
                business_key=f"stable-task-{index}",
                attempt_no=1,
                status="succeeded",
                started_at=timestamp,
                finished_at=timestamp,
                duration_ms=index,
                metadata_json={},
            )
            for index in range(1, 4)
        ])
        await db.commit()

    statements: list[str] = []

    def capture_statement(conn, cursor, statement, parameters, context, executemany):
        if "skill_invocations" in statement.lower():
            statements.append(statement.lower())

    event.listen(db_session.engine.sync_engine, "before_cursor_execute", capture_statement)
    try:
        first = await client.get(
            "/api/skill-usage/invocations",
            params=[("skill_names", "stable"), ("page", 1), ("page_size", 2)],
        )
        second = await client.get(
            "/api/skill-usage/invocations",
            params=[("skill_names", "stable"), ("page", 2), ("page_size", 2)],
        )
    finally:
        event.remove(db_session.engine.sync_engine, "before_cursor_execute", capture_statement)

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["total"] == 3
    assert [row["invocation_id"] for row in first.json()["items"]] == [
        "stable-3", "stable-2",
    ]
    assert [row["invocation_id"] for row in second.json()["items"]] == ["stable-1"]
    assert any("count(" in statement for statement in statements)
    assert sum(" limit " in statement for statement in statements) == 2


async def test_invocation_page_statements_compile_for_mysql(client):
    from app.services import skill_usage_query_service as query_service

    assert hasattr(query_service, "_invocation_page_statements")
    filters = query_service.SkillUsageFilters(
        visible_project_ids=(1, 2),
        start=datetime(2026, 1, 1),
        end=datetime(2026, 2, 1),
        skill_names=("alpha", "beta"),
    )
    count_statement, page_statement = query_service._invocation_page_statements(
        filters, page=2, page_size=20
    )
    count_sql = str(count_statement.compile(dialect=mysql.dialect())).lower()
    page_sql = str(page_statement.compile(dialect=mysql.dialect())).lower()
    assert "count(" in count_sql and "skill_invocations" in count_sql
    assert "limit" in page_sql and "skill_invocations" in page_sql


async def test_all_skill_usage_endpoints_require_login(client):
    client.cookies.clear()
    paths = [
        "/api/skill-usage/summary",
        "/api/skill-usage/trend",
        "/api/skill-usage/skill-ranking",
        "/api/skill-usage/project-ranking",
        "/api/skill-usage/invocations",
        "/api/skill-usage/invocations/missing",
        "/api/skill-usage/export",
    ]
    for path in paths:
        response = await client.get(path)
        assert response.status_code == 401, path


async def test_all_skill_usage_routes_declare_response_contracts(client):
    from app.main import app

    paths = {
        "/api/skill-usage/summary",
        "/api/skill-usage/trend",
        "/api/skill-usage/skill-ranking",
        "/api/skill-usage/project-ranking",
        "/api/skill-usage/invocations",
        "/api/skill-usage/invocations/{invocation_id}",
        "/api/skill-usage/export",
    }
    routes = {route.path: route for route in app.routes if route.path in paths}
    assert set(routes) == paths
    assert all(route.response_model is not None for route in routes.values())
    openapi_paths = app.openapi()["paths"]
    for path in paths - {"/api/skill-usage/export"}:
        assert "application/json" in openapi_paths[path]["get"]["responses"]["200"]["content"]
    assert (
        "text/csv"
        in openapi_paths["/api/skill-usage/export"]["get"]["responses"]["200"]["content"]
    )


async def test_repeated_filter_combinations_are_stable(client):
    seeded = await _seed_invocations(client)
    response = await client.get(
        "/api/skill-usage/summary",
        params=[
            ("project_ids", seeded["visible_project_id"]),
            ("project_ids", seeded["visible_project_id"]),
            ("skill_names", "alpha"),
            ("skill_names", "alpha"),
            ("caller_types", "user"),
            ("caller_types", "user"),
            ("invocation_kinds", "explicit"),
            ("invocation_kinds", "explicit"),
            ("source_modules", "chat"),
            ("source_modules", "chat"),
            ("statuses", "succeeded"),
            ("statuses", "failed"),
            ("user_ids", seeded["alice_id"]),
            ("user_ids", seeded["alice_id"]),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.json()["total_invocations"] == 2
    assert response.json()["logical_task_count"] == 1
