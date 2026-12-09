from datetime import UTC, datetime, timedelta

import pytest

from app.db import session as db_session
from app.db.models import (
    AutomationUiCase,
    AutomationUiElement,
    AutomationUiRun,
    AutomationUiScriptHealing,
)


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "uiowner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "uiowner", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "UI Stability Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_ui_stability_aggregates_runs_health_and_alerts(client):
    project_id = await _create_project(client)
    now = datetime.now(UTC).replace(tzinfo=None)

    async with db_session.SessionLocal() as db:
        healthy_case = AutomationUiCase(project_id=project_id, name="Healthy login", target_url="https://example.test/login", status="debug_passed")
        risky_case = AutomationUiCase(project_id=project_id, name="Risky checkout", target_url="https://example.test/checkout", status="debug_failed", script_review_status="pending_review")
        db.add_all([healthy_case, risky_case])
        await db.flush()
        db.add_all([
            AutomationUiRun(project_id=project_id, case_id=healthy_case.id, status="passed", started_at=now - timedelta(days=2), finished_at=now - timedelta(days=2) + timedelta(seconds=4)),
            AutomationUiRun(project_id=project_id, case_id=risky_case.id, status="failed", started_at=now - timedelta(days=1), finished_at=now - timedelta(days=1) + timedelta(seconds=8), failure_analysis={"root_cause": "locator not found for submit button"}, logs=[{"failure_analysis": {"root_cause": "locator not found"}}]),
            AutomationUiRun(project_id=project_id, case_id=risky_case.id, status="failed", started_at=now - timedelta(hours=2), finished_at=now - timedelta(hours=2) + timedelta(seconds=6), failure_analysis={"root_cause": "Timeout 30000ms exceeded"}),
        ])
        db.add_all([
            AutomationUiElement(project_id=project_id, name="Login button", page_name="Login", page_url="https://example.test/login", selector="button:has-text('Login')", selector_type="css", confidence_score=96, review_status="accepted"),
            AutomationUiElement(project_id=project_id, name="Submit order", page_name="Checkout", page_url="https://example.test/checkout", selector="#submit-order", selector_type="css", confidence_score=35, review_status="pending_review", confidence_details={"locator_changes": 3}),
        ])
        db.add(AutomationUiScriptHealing(project_id=project_id, case_id=risky_case.id, status="failed", failure_reason="locator repair verification failed", confidence_score=0.2, created_at=now - timedelta(hours=1)))
        await db.commit()

    response = await client.get(f"/api/projects/{project_id}/automation/ui/stability?days=30")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["summary"]["run_total"] == 3
    assert payload["summary"]["passed"] == 1
    assert payload["summary"]["failed"] == 2
    assert payload["summary"]["pass_rate"] == pytest.approx(33.33, abs=0.01)
    assert payload["summary"]["pending_review"] == 2
    assert {row["category"] for row in payload["failure_categories"]} >= {"locator_failure", "timeout_failure"}
    assert payload["trends"][-1]["run_total"] >= 1
    risky_case_health = next(row for row in payload["case_health"] if row["name"] == "Risky checkout")
    checkout_health = next(row for row in payload["page_health"] if row["page_name"] == "Checkout")
    submit_health = next(row for row in payload["element_health"] if row["name"] == "Submit order")
    assert risky_case_health["score"] < 60
    assert checkout_health["score"] < 60
    assert submit_health["score"] < 60
    assert any(alert["dimension"] == "case" for alert in payload["alerts"])
    assert any(alert["dimension"] == "element" for alert in payload["alerts"])
    assert payload["summary"]["alert_count"] == len(payload["alerts"])


@pytest.mark.asyncio
async def test_ui_stability_rejects_invalid_day_window(client):
    project_id = await _create_project(client)
    response = await client.get(f"/api/projects/{project_id}/automation/ui/stability?days=0")
    assert response.status_code == 422
