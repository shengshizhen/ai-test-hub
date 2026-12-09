import pytest


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "uiauthowner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "uiauthowner", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "UI Auth Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_ui_auth_storage_state_is_encrypted_and_project_isolated(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_artifacts, ui_auth

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    state_path = ui_auth.auth_state_path(18, 7)
    state = {"cookies": [{"name": "session", "value": "secret-token"}], "origins": []}

    ui_auth.write_encrypted_storage_state(state_path, state)

    assert state_path == tmp_path / "projects" / "project_18" / "auth" / "profile_7_storage_state.enc"
    assert "secret-token" not in state_path.read_text(encoding="utf-8")
    assert ui_auth.read_encrypted_storage_state(state_path) == state

@pytest.mark.asyncio
async def test_ui_auth_profile_crud_is_project_scoped(client):
    project_id = await _create_project(client)
    create = await client.post(
        f"/api/projects/{project_id}/automation/ui/auth-profiles",
        json={
            "name": "测试账号",
            "environment": "test",
            "login_url": "https://example.test/login",
            "target_url": "https://example.test/workbench",
            "success_selector": "[data-testid='current-user']",
        },
    )
    assert create.status_code == 201, create.text
    profile = create.json()
    assert profile["status"] == "pending"
    assert "encrypted_state" not in profile

    listed = await client.get(f"/api/projects/{project_id}/automation/ui/auth-profiles")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [profile["id"]]

    updated = await client.patch(
        f"/api/projects/{project_id}/automation/ui/auth-profiles/{profile['id']}",
        json={"name": "测试管理员", "environment": "uat"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "测试管理员"
    assert updated.json()["environment"] == "uat"

    deleted = await client.delete(f"/api/projects/{project_id}/automation/ui/auth-profiles/{profile['id']}")
    assert deleted.status_code == 204
    assert (await client.get(f"/api/projects/{project_id}/automation/ui/auth-profiles")).json() == []


@pytest.mark.asyncio
async def test_ui_auth_login_lifecycle_uses_service(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_auth

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    project_id = await _create_project(client)
    profile = (await client.post(
        f"/api/projects/{project_id}/automation/ui/auth-profiles",
        json={"name": "SSO", "login_url": "https://example.test/login", "target_url": "https://example.test/app"},
    )).json()

    async def fake_start(profile_data):
        assert profile_data["project_id"] == project_id
        return {"session_id": "login-session-1", "opened_url": profile_data["login_url"]}

    async def fake_save(session_id, state_path):
        assert session_id == "login-session-1"
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text("encrypted-state", encoding="utf-8")
        return state_path

    async def fake_verify(profile_data, state_path):
        assert state_path.is_file()
        return {"valid": True, "final_url": profile_data["target_url"]}

    monkeypatch.setattr(ui_auth, "start_login_session", fake_start)
    monkeypatch.setattr(ui_auth, "save_login_session", fake_save)
    monkeypatch.setattr(ui_auth, "verify_auth_profile", fake_verify)

    started = await client.post(f"/api/projects/{project_id}/automation/ui/auth-profiles/{profile['id']}/login/start")
    assert started.status_code == 200, started.text
    assert started.json()["session_id"] == "login-session-1"

    saved = await client.post(
        f"/api/projects/{project_id}/automation/ui/auth-profiles/{profile['id']}/login/save",
        json={"session_id": "login-session-1"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["status"] == "valid"

    verified = await client.post(f"/api/projects/{project_id}/automation/ui/auth-profiles/{profile['id']}/verify")
    assert verified.status_code == 200, verified.text
    assert verified.json()["valid"] is True


@pytest.mark.asyncio
async def test_url_import_captures_page_then_reuses_import_pipeline(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_auth, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    project_id = await _create_project(client)
    profile = (await client.post(
        f"/api/projects/{project_id}/automation/ui/auth-profiles",
        json={"name": "登录身份", "login_url": "https://example.test/login", "target_url": "https://example.test/workbench"},
    )).json()

    async def fake_capture(profile_data, state_path, page_url):
        assert profile_data["id"] == profile["id"]
        return {
            "html": "<html><body><button id='create'>创建</button></body></html>",
            "screenshot": b"PNG",
            "final_url": page_url,
            "title": "工作台",
        }

    def fake_extract(html_path, page_name="", page_url="", output_dir=None, output_format="both"):
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "extracted-elements.json"
        md_path = output_dir / "extracted-elements.md"
        payload = {
            "testableElements": [{
                "name": "创建",
                "text": "创建",
                "tag": "button",
                "actionDescription": "点击元素",
                "recommendedLocator": {"strategy": "css", "value": "button#create"},
            }],
            "metadata": {"skill": "web-page-extractor", "locatorValidation": {}},
            "artifacts": {"json": str(json_path), "markdown": str(md_path)},
            "summary": {"elementCount": 1},
        }
        json_path.write_text("{}", encoding="utf-8")
        md_path.write_text("# 工作台", encoding="utf-8")
        return payload

    monkeypatch.setattr(ui_auth, "capture_authenticated_page", fake_capture)
    monkeypatch.setattr(ui_skills, "extract_web_page_from_html", fake_extract)

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/imports/url",
        json={"page_name": "工作台", "page_url": "https://example.test/workbench", "auth_profile_id": profile["id"]},
    )
    assert response.status_code == 202, response.text
    task = response.json()
    assert task["capture_mode"] == "url"
    assert task["auth_profile_id"] == profile["id"]
    assert task["screenshot_path"]

    detail = await client.get(f"/api/projects/{project_id}/automation/ui/elements/imports/{task['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "completed"
    elements = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert any(item["name"] == "创建" for item in elements.json())


def test_ui_auth_reports_windows_reload_loop_conflict():
    import asyncio

    from app.modules.automation.services import ui_auth

    loop = asyncio.SelectorEventLoop()
    try:
        with pytest.raises(ui_auth.UiAuthError, match="--reload"):
            ui_auth.ensure_playwright_event_loop(loop, platform="win32")
    finally:
        loop.close()

class _ReadinessPage:
    def __init__(self, snapshots):
        self.snapshots = list(snapshots)
        self.waits = []
        self.probe_count = 0

    async def evaluate(self, _script):
        index = min(self.probe_count, len(self.snapshots) - 1)
        self.probe_count += 1
        return self.snapshots[index]

    async def wait_for_timeout(self, milliseconds):
        self.waits.append(milliseconds)


@pytest.mark.asyncio
async def test_wait_for_page_ready_waits_until_spa_root_renders():
    from app.modules.automation.services import ui_auth

    blank = {
        "readyState": "complete",
        "hasAppRoot": True,
        "appRootChildCount": 0,
        "appRootTextLength": 0,
        "interactiveCount": 0,
        "bodyChildCount": 11,
    }
    shell = {
        "readyState": "complete",
        "hasAppRoot": True,
        "appRootChildCount": 1,
        "appRootTextLength": 0,
        "interactiveCount": 5,
        "visibleInteractiveCount": 0,
        "visibleContentCount": 1,
        "visibleMediaCount": 0,
        "bodyChildCount": 12,
    }
    rendered = {
        "readyState": "complete",
        "hasAppRoot": True,
        "appRootChildCount": 1,
        "appRootTextLength": 12,
        "interactiveCount": 3,
        "visibleInteractiveCount": 3,
        "visibleContentCount": 0,
        "visibleMediaCount": 0,
        "bodyChildCount": 12,
    }
    page = _ReadinessPage([blank, shell, rendered])

    result = await ui_auth.wait_for_page_ready(page, timeout_ms=1_000, poll_interval_ms=250)

    assert result == rendered
    assert page.waits == [250, 250]


@pytest.mark.asyncio
async def test_wait_for_page_ready_rejects_permanently_blank_spa_root():
    from app.modules.automation.services import ui_auth

    blank = {
        "readyState": "complete",
        "hasAppRoot": True,
        "appRootChildCount": 0,
        "appRootTextLength": 0,
        "interactiveCount": 0,
        "bodyChildCount": 11,
    }
    page = _ReadinessPage([blank])

    with pytest.raises(ui_auth.UiAuthError, match="页面未完成渲染"):
        await ui_auth.wait_for_page_ready(page, timeout_ms=500, poll_interval_ms=250)


@pytest.mark.asyncio
async def test_authenticated_navigation_accepts_timeout_after_target_url_is_reached(monkeypatch):
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError

    from app.modules.automation.services import ui_auth

    class SlowTargetPage:
        url = "https://example.test/workbench"

        async def goto(self, *_args, **_kwargs):
            raise PlaywrightTimeoutError("domcontentloaded timed out")

    observed = {}

    async def fake_wait_for_page_ready(page, **_kwargs):
        observed["page"] = page
        return {"readyState": "interactive"}

    monkeypatch.setattr(ui_auth, "wait_for_page_ready", fake_wait_for_page_ready)

    response = await ui_auth.navigate_authenticated_target(SlowTargetPage(), "https://example.test/workbench")

    assert response is None
    assert observed["page"].url == "https://example.test/workbench"


@pytest.mark.asyncio
async def test_authenticated_navigation_reraises_timeout_before_target_url(monkeypatch):
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError

    from app.modules.automation.services import ui_auth

    class LoginPage:
        url = "https://example.test/login"

        async def goto(self, *_args, **_kwargs):
            raise PlaywrightTimeoutError("domcontentloaded timed out")

    async def fake_wait_for_page_ready(*_args, **_kwargs):
        raise AssertionError("readiness should not run before reaching the target")

    monkeypatch.setattr(ui_auth, "wait_for_page_ready", fake_wait_for_page_ready)

    with pytest.raises(PlaywrightTimeoutError):
        await ui_auth.navigate_authenticated_target(LoginPage(), "https://example.test/workbench")
