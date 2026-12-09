import pytest
from sqlalchemy import select

from app.db import session as db_session
from app.db.models import AutomationUiElement, AutomationUiPageImport
from app.modules.automation.services.ui_imports import score_element


def test_score_element_explains_accept_review_and_reject_thresholds():
    accepted_score, accepted_details, accepted_status = score_element(
        {
            "tag": "button",
            "name": "??",
            "text": "??",
            "role": "button",
            "isUnique": True,
            "matchCount": 1,
            "visible": True,
        },
        "#login-submit",
        "css",
        {"#login-submit": 1},
    )
    pending_score, pending_details, pending_status = score_element(
        {"tag": "button", "name": "??", "isUnique": True, "matchCount": 1, "visible": True},
        "button.primary",
        "css",
        {"button.primary": 1},
    )
    rejected_score, rejected_details, rejected_status = score_element(
        {"tag": "button", "name": "??", "matchCount": 4, "visible": False},
        "/html/body/div[12]/div[4]/button[2]",
        "xpath",
        {"/html/body/div[12]/div[4]/button[2]": 4},
    )

    assert accepted_status == "accepted"
    assert accepted_score >= 80
    assert "selector_unique:+25" in accepted_details["points"]
    assert pending_status == "pending_review"
    assert 60 <= pending_score < 80
    assert rejected_status == "rejected"
    assert rejected_score < 60
    assert "fragile_xpath:-25" in rejected_details["penalties"]


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "reviewer", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "reviewer", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "UI Review Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_pending_element_is_hidden_until_reviewed(client):
    project_id = await _create_project(client)
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements",
        json={
            "name": "Manual element",
            "page_name": "Home",
            "selector": "button.primary",
            "selector_type": "css",
        },
    )
    assert created.status_code == 201, created.text
    element_id = created.json()["id"]
    assert created.json()["review_status"] == "pending_review"

    formal = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert formal.status_code == 200
    assert all(item["id"] != element_id for item in formal.json())

    review = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert review.status_code == 200, review.text
    assert review.json()[0]["review_status"] == "pending_review"

    accepted = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/{element_id}/review",
        json={"action": "accept", "page_name": "Home"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["review_status"] == "accepted"
    assert accepted.json()["reviewed_by"] is not None

    formal_after = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert any(item["id"] == element_id for item in formal_after.json())


@pytest.mark.asyncio
async def test_batch_accepts_selected_pending_elements(client):
    project_id = await _create_project(client)
    element_ids = []
    for index in range(2):
        response = await client.post(
            f"/api/projects/{project_id}/automation/ui/elements",
            json={
                "name": f"Element {index}",
                "page_name": "Home",
                "selector": f"#element-{index}",
                "selector_type": "css",
            },
        )
        assert response.status_code == 201, response.text
        element_ids.append(response.json()["id"])

    batch = await client.post(
        f"/api/projects/{project_id}/automation/ui/element-reviews/batch-accept",
        json={"element_ids": element_ids, "page_name": "Home"},
    )
    assert batch.status_code == 200, batch.text
    assert batch.json()["accepted_count"] == 2

    review = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert review.json() == []
    formal = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert {item["id"] for item in formal.json()} == set(element_ids)


@pytest.mark.asyncio
async def test_review_groups_latest_import_and_history_elements(client):
    project_id = await _create_project(client)
    async with db_session.SessionLocal() as db:
        old_task = AutomationUiPageImport(project_id=project_id, page_name="Old page", status="completed")
        latest_task = AutomationUiPageImport(project_id=project_id, page_name="Latest page", status="completed")
        db.add_all([old_task, latest_task])
        await db.flush()
        db.add_all([
            AutomationUiElement(project_id=project_id, import_id=old_task.id, name="Old element", page_name="Old page", selector="#old", selector_type="css", source_kind="imported", review_status="pending_review"),
            AutomationUiElement(project_id=project_id, import_id=latest_task.id, name="Latest element", page_name="Latest page", selector="#latest", selector_type="css", source_kind="imported", review_status="pending_review"),
            AutomationUiElement(project_id=project_id, name="Manual history", page_name="Manual", selector="#manual", selector_type="css", source_kind="manual", review_status="pending_review"),
        ])
        await db.commit()

    latest = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews?group=latest")
    history = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews?group=history")
    assert latest.status_code == 200, latest.text
    assert history.status_code == 200, history.text
    assert [item["name"] for item in latest.json()] == ["Latest element"]
    assert {item["name"] for item in history.json()} == {"Old element", "Manual history"}

@pytest.mark.asyncio
async def test_imported_password_input_persists_normalized_semantics(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_imports, ui_skills

    project_id = await _create_project(client)
    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    html_path = tmp_path / "login.html"
    html_path.write_text("<html><input type='password'></html>", encoding="utf-8")

    async with db_session.SessionLocal() as db:
        task = AutomationUiPageImport(
            project_id=project_id,
            page_name="登录页",
            page_url="https://example.test/login",
            html_file_path=str(html_path),
            status="pending",
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)
        import_id = task.id

    async def fake_extract(*args, output_dir=None, **kwargs):
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "extracted-elements.json"
        md_path = output_dir / "extracted-elements.md"
        return {
            "testableElements": [
                {
                    "name": "密码",
                    "tag": "input",
                    "type": "password",
                    "element_type": "BUTTON",
                    "action": "click",
                    "recommendedLocator": {
                        "strategy": "css",
                        "value": "input[type=password]",
                    },
                    "validation": {"matchCount": 1, "isVisible": True},
                }
            ],
            "metadata": {"locatorValidation": {}},
            "artifacts": {"json": str(json_path), "markdown": str(md_path)},
        }

    async def fake_enrich(db, project_id, page_name, elements, screenshot_path=None):
        return elements, {"used": False, "visual_findings": []}

    monkeypatch.setattr(ui_skills, "extract_web_page_from_html_tracked", fake_extract)
    monkeypatch.setattr(ui_imports, "_ai_enrich_elements", fake_enrich)

    await ui_imports.process_ui_element_import(import_id, project_id)

    async with db_session.SessionLocal() as db:
        element = (
            await db.execute(
                select(AutomationUiElement).where(
                    AutomationUiElement.import_id == import_id,
                    AutomationUiElement.name == "密码",
                )
            )
        ).scalars().one()

    assert element.review_status == "pending_review"
    assert element.confidence_details["normalized_type"] == "INPUT"
    assert element.confidence_details["normalized_action"] == "fill"
    assert "element_type:BUTTON->INPUT" in element.confidence_details["semantic_conflicts"]
    assert "semantic_conflict" in element.confidence_details["risk_codes"]



def test_score_element_uses_final_locator_validation():
    score, details, status = score_element(
        {
            "tag": "div",
            "name": "????",
            "text": "????",
            "role": "button",
            "recommendedLocator": {
                "value": "page.locator('div.menu-content').nth(2)",
                "runtime": {"matchCount": 1, "isVisible": True, "checked": True},
            },
            "validation": {"matchCount": 1, "isVisible": True, "realTimeChecked": True},
        },
        "div.menu-content",
        "css",
        {"div.menu-content": 6},
        selected_locator={"match_count": 6, "visible": True, "runtime_verified": True, "unique": False},
    )

    assert status == "rejected"
    assert details["match_count"] == 6
    assert "selector_multiple(6):-40" in details["penalties"]
