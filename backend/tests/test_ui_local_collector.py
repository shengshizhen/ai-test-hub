from pathlib import Path

import pytest


async def _create_project(client, username="colowner"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "Collector Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_local_collector_registration_heartbeat_rotation_and_project_isolation(client):
    project_id = await _create_project(client)
    other_project = await client.post("/api/projects", json={"name": "Other Collector Project"})
    assert other_project.status_code == 201
    other_project_id = other_project.json()["id"]

    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "开发机 Edge"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()
    assert collector["name"] == "开发机 Edge"
    assert collector["status"] == "offline"
    assert collector["token"]

    listed = await client.get(f"/api/projects/{project_id}/automation/ui/local-collectors")
    assert listed.status_code == 200, listed.text
    assert listed.json()[0]["id"] == collector["id"]
    assert "token" not in listed.json()[0]

    heartbeat = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/heartbeat",
        headers={"X-Collector-Token": collector["token"]},
        json={
            "platform": "Windows",
            "browser": "Edge 150",
            "version": "0.1.0",
            "capabilities": {"dom": True, "visible_screenshot": True},
        },
    )
    assert heartbeat.status_code == 200, heartbeat.text
    assert heartbeat.json()["status"] == "online"
    assert heartbeat.json()["browser"] == "Edge 150"

    invalid = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/heartbeat",
        headers={"X-Collector-Token": "invalid"},
        json={},
    )
    assert invalid.status_code == 403

    cross_project = await client.post(
        f"/api/projects/{other_project_id}/automation/ui/local-collectors/{collector['id']}/heartbeat",
        headers={"X-Collector-Token": collector["token"]},
        json={},
    )
    assert cross_project.status_code == 403

    rotated = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/rotate-token"
    )
    assert rotated.status_code == 200, rotated.text
    new_token = rotated.json()["token"]
    assert new_token and new_token != collector["token"]

    old_token = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/heartbeat",
        headers={"X-Collector-Token": collector["token"]},
        json={},
    )
    assert old_token.status_code == 403

    new_token_response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/heartbeat",
        headers={"X-Collector-Token": new_token},
        json={},
    )
    assert new_token_response.status_code == 200


@pytest.mark.asyncio
async def test_local_collector_capture_reuses_element_import_pipeline(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)

    def fake_extract(html_path, page_name="", page_url="", output_dir=None, output_format="both"):
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "extracted-elements.json"
        md_path = output_dir / "extracted-elements.md"
        payload = {
            "testableElements": [
                {
                    "name": "保存按钮",
                    "tag": "button",
                    "selector": "#save",
                    "selectorType": "css",
                    "description": "保存当前表单",
                }
            ],
            "summary": {"testableElementCount": 1},
            "metadata": {},
            "artifacts": {"json": str(json_path), "markdown": str(md_path)},
        }
        json_path.write_text("{}", encoding="utf-8")
        md_path.write_text("# elements", encoding="utf-8")
        return payload

    monkeypatch.setattr(ui_skills, "extract_web_page_from_html", fake_extract)
    project_id = await _create_project(client, "colcapture")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 扩展"},
    )
    collector = created.json()

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/captures",
        headers={"X-Collector-Token": collector["token"]},
        data={"page_name": "工作台", "page_url": "http://intranet.local/workbench", "page_title": "工作台"},
        files={
            "html_file": ("page.html", b'<html><body><button id="save">Save</button></body></html>', "text/html"),
            "screenshot_file": ("page.png", b"\x89PNG\r\n\x1a\ncollector", "image/png"),
        },
    )
    assert response.status_code == 202, response.text
    task = response.json()
    assert task["capture_mode"] == "local_collector"
    assert task["collector_id"] == collector["id"]
    assert task["page_url"] == "http://intranet.local/workbench"
    assert Path(task["html_file_path"]).is_file()
    assert Path(task["screenshot_path"]).is_file()

    history = await client.get(f"/api/projects/{project_id}/automation/ui/elements/imports")
    assert history.status_code == 200, history.text
    captured_task = next(item for item in history.json() if item["id"] == task["id"])
    assert captured_task["status"] == "completed"

    detail = await client.get(
        f"/api/projects/{project_id}/automation/ui/elements/imports/{task['id']}"
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "completed"
    assert detail.json()["summary"]["capture_mode"] == "local_collector"
    assert detail.json()["summary"]["collector_id"] == collector["id"]
    assert detail.json()["summary"]["capture"]["source"] == "local_collector"

    elements = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert elements.status_code == 200
    assert all(item["import_id"] != task["id"] for item in elements.json())
    reviews = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert reviews.status_code == 200
    assert any(item["name"] == "保存按钮" and item["import_id"] == task["id"] for item in reviews.json())

    collectors = await client.get(f"/api/projects/{project_id}/automation/ui/local-collectors")
    assert collectors.json()[0]["last_capture_at"] is not None


@pytest.mark.asyncio
async def test_local_collector_picked_element_enters_pending_review_and_accepts(client):
    project_id = await _create_project(client, "colpicker")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 点选器"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()

    payload = {
        "page_name": "登录页",
        "page_url": "https://example.test/login",
        "page_title": "登录页",
        "name": "登录按钮",
        "selector": "[data-testid='login-submit']",
        "selector_type": "css",
        "description": "button BUTTON 登录按钮",
        "locator_candidates": [
            {"strategy": "css", "value": "[data-testid='login-submit']", "score": 100, "source": "data-testid"},
            {"strategy": "xpath", "value": "//*[@data-testid='login-submit']", "score": 88, "source": "xpath"},
        ],
        "semantic_evidence": {
            "tag": "button",
            "role": "button",
            "visible_text": "登录",
            "accessible_name": "登录",
            "normalized_type": "BUTTON",
            "normalized_action": "click",
            "rect": {"x": 12, "y": 24, "width": 88, "height": 32},
        },
        "raw_attributes": {"data-testid": "login-submit", "class": "primary"},
    }

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert response.status_code == 201, response.text
    element = response.json()
    assert element["name"] == "登录按钮"
    assert element["page_name"] == "登录页"
    assert element["page_url"] == "https://example.test/login"
    assert element["selector"] == "page.getByRole('button', { name: '登录', exact: true })"
    assert element["selector_type"] == "playwright"
    assert element["source_kind"] == "local_picker"
    assert element["review_status"] == "pending_review"
    assert element["confidence_score"] == 100
    assert element["confidence_details"]["raw_selector"] == "[data-testid='login-submit']"
    assert element["confidence_details"]["raw_selector_type"] == "css"
    assert element["confidence_details"]["page_title"] == "登录页"
    assert element["confidence_details"]["locator_candidates"][0]["strategy"] == "role"
    assert element["confidence_details"]["locator_candidates"][0]["source"] == "local_picker"
    assert element["confidence_details"]["locator_candidates"][1]["strategy"] == "testid"
    assert element["confidence_details"]["semantic_evidence"]["normalized_action"] == "click"

    official = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert official.status_code == 200
    assert all(item["id"] != element["id"] for item in official.json())

    reviews = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert reviews.status_code == 200
    assert any(item["id"] == element["id"] for item in reviews.json())

    accepted = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/{element['id']}/review",
        json={"action": "accept", "page_name": "???", "page_url": "https://example.test/login"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["review_status"] == "accepted"

    official_after_accept = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert any(item["id"] == element["id"] for item in official_after_accept.json())


@pytest.mark.asyncio
async def test_local_collector_picked_element_rejects_invalid_token_and_cross_project(client):
    project_id = await _create_project(client, "colpickerinvalid")
    other_project = await client.post("/api/projects", json={"name": "Other Picker Project"})
    assert other_project.status_code == 201, other_project.text
    other_project_id = other_project.json()["id"]
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 点选器"},
    )
    collector = created.json()
    payload = {
        "name": "搜索框",
        "page_name": "首页",
        "page_url": "https://example.test",
        "selector": "#search",
        "selector_type": "css",
    }

    invalid = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": "invalid"},
        json=payload,
    )
    assert invalid.status_code == 403

    cross_project = await client.post(
        f"/api/projects/{other_project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert cross_project.status_code == 403


@pytest.mark.asyncio
async def test_local_collector_rejects_non_html_capture(client):
    project_id = await _create_project(client, "colinvalid")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Invalid Upload"},
    )
    collector = created.json()

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/captures",
        headers={"X-Collector-Token": collector["token"]},
        data={"page_name": "页面", "page_url": "https://example.test"},
        files={"html_file": ("payload.txt", b"not html", "text/plain")},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_local_collector_allows_browser_extension_cors(client):
    origin = "chrome-extension://abcdefghijklmnop"
    response = await client.options(
        "/api/projects/1/automation/ui/local-collectors/1/heartbeat",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-collector-token",
        },
    )
    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == origin


@pytest.mark.asyncio
async def test_import_history_recovers_legacy_pending_local_capture(client, monkeypatch, tmp_path):
    from app.db import session as dbs
    from app.db.models import AutomationUiPageImport
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)

    def fake_extract(html_path, page_name="", page_url="", output_dir=None, output_format="both"):
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "extracted-elements.json"
        md_path = output_dir / "extracted-elements.md"
        payload = {
            "testableElements": [{"name": "查询按钮", "selector": "#search", "selectorType": "css"}],
            "summary": {"testableElementCount": 1},
            "metadata": {},
            "artifacts": {"json": str(json_path), "markdown": str(md_path)},
        }
        json_path.write_text("{}", encoding="utf-8")
        md_path.write_text("# elements", encoding="utf-8")
        return payload

    monkeypatch.setattr(ui_skills, "extract_web_page_from_html", fake_extract)
    project_id = await _create_project(client, "collegacy")
    async with dbs.SessionLocal() as db:
        task = AutomationUiPageImport(
            project_id=project_id,
            page_name="历史页面",
            page_url="http://intranet.local/legacy",
            capture_mode="local_collector",
            status="pending",
        )
        db.add(task)
        await db.flush()
        html_path = tmp_path / "legacy.html"
        html_path.write_text('<button id="search">Search</button>', encoding="utf-8")
        task.html_file_path = str(html_path)
        await db.commit()
        task_id = task.id

    first = await client.get(f"/api/projects/{project_id}/automation/ui/elements/imports")
    assert first.status_code == 200
    second = await client.get(f"/api/projects/{project_id}/automation/ui/elements/imports")
    recovered = next(item for item in second.json() if item["id"] == task_id)
    assert recovered["status"] == "completed"


@pytest.mark.asyncio
async def test_local_collector_picked_element_with_empty_name_derives_fallback(client):
    project_id = await _create_project(client, "colpickername")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 点选器"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()

    # 扩展未推导出名称时 name 为空串，后端应兜底生成名称并保存为待审核
    payload = {
        "page_name": "登录页",
        "page_url": "https://example.test/login",
        "page_title": "登录页",
        "name": "",
        "selector": "[data-testid='login-submit']",
        "selector_type": "css",
        "description": "button BUTTON",
        "locator_candidates": [
            {"strategy": "css", "value": "[data-testid='login-submit']", "score": 100, "source": "data-testid"},
        ],
        "semantic_evidence": {
            "tag": "button",
            "role": "button",
            "accessible_name": "登录",
            "normalized_type": "BUTTON",
        },
        "raw_attributes": {"data-testid": "login-submit", "class": "primary"},
    }

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert response.status_code == 201, response.text
    element = response.json()
    assert element["name"]  # 兜底后名称非空
    assert element["name"] == "登录"  # 从 accessible_name 推导
    assert element["review_status"] == "pending_review"

    # 待审核列表应能看到该元素
    reviews = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert reviews.status_code == 200, reviews.text
    assert any(item["id"] == element["id"] for item in reviews.json())


@pytest.mark.asyncio
async def test_local_collector_picked_element_empty_name_falls_back_to_selector(client):
    project_id = await _create_project(client, "colpickerselector")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 点选器"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()

    payload = {
        "page_name": "首页",
        "page_url": "https://example.test/",
        "page_title": "首页",
        "name": "",
        "selector": "[data-testid='header-nav']",
        "selector_type": "css",
        "description": "nav",
        "locator_candidates": [],
        "semantic_evidence": {},
        "raw_attributes": {},
    }
    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert response.status_code == 201, response.text
    element = response.json()
    # 无语义/属性时，从 selector 推导（去掉 [data-testid='...'] 外壳，取 data-testid）
    assert element["name"]
    assert element["review_status"] == "pending_review"


@pytest.mark.asyncio
async def test_local_collector_prefers_role_over_generic_playwright_locator(client):
    project_id = await _create_project(client, "colpickerrole")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome role picker"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()
    payload = {
        "page_name": "Login",
        "page_url": "https://example.test/login",
        "page_title": "Login",
        "name": "Login button",
        "selector": "div#app > button:nth-of-type(1)",
        "selector_type": "css",
        "description": "button Login",
        "locator_candidates": [
            {"strategy": "playwright", "value": "page.locator('div#app > button:nth-of-type(1)')", "score": 100, "source": "css-path"},
            {"strategy": "css", "value": "div#app > button:nth-of-type(1)", "score": 80, "source": "css-path"},
        ],
        "semantic_evidence": {
            "tag": "button",
            "role": "button",
            "visible_text": "Login",
            "accessible_name": "Login",
            "normalized_type": "BUTTON",
            "normalized_action": "click",
        },
        "raw_attributes": {"class": "primary"},
    }
    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert response.status_code == 201, response.text
    assert response.json()["selector"] == "page.getByRole('button', { name: 'Login', exact: true })"
