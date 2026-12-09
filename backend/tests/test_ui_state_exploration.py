import pytest


async def _create_project(client, username="uistateowner"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "UI State Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_state_exploration_persists_multiple_page_states(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_state_explorer

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    project_id = await _create_project(client)
    profile = (await client.post(
        f"/api/projects/{project_id}/automation/ui/auth-profiles",
        json={"name": "测试登录", "login_url": "https://example.test/login", "target_url": "https://example.test/home"},
    )).json()

    async def fake_explore(profile_data, state_path, page_url, output_dir, max_states=30, **kwargs):
        assert profile_data["project_id"] == project_id
        assert profile_data["id"] == profile["id"]
        assert page_url == "https://example.test/home"
        assert kwargs["project_id"] == project_id
        output_dir.mkdir(parents=True, exist_ok=True)
        return {
            "states": [
                {
                    "state_key": "default",
                    "state_name": "默认状态",
                    "state_type": "default",
                    "page_url": page_url,
                    "trigger_action": "navigate",
                    "html_path": str(output_dir / "default.html"),
                    "screenshot_path": str(output_dir / "default.png"),
                    "elements_json_path": str(output_dir / "default-elements.json"),
                    "metadata": {"element_count": 8},
                },
                {
                    "state_key": "default--user-menu",
                    "state_name": "用户菜单展开",
                    "state_type": "dropdown",
                    "page_url": page_url,
                    "trigger_selector": "[data-testid='user-menu']",
                    "trigger_action": "click",
                    "parent_state_key": "default",
                    "html_path": str(output_dir / "user-menu.html"),
                    "screenshot_path": str(output_dir / "user-menu.png"),
                    "elements_json_path": str(output_dir / "user-menu-elements.json"),
                    "metadata": {"element_count": 11},
                },
                {
                    "state_key": "default--settings",
                    "state_name": "设置页面",
                    "state_type": "page",
                    "page_url": "https://example.test/settings",
                    "trigger_selector": "a[href='/settings']",
                    "trigger_action": "click",
                    "parent_state_key": "default",
                    "html_path": str(output_dir / "settings.html"),
                    "screenshot_path": str(output_dir / "settings.png"),
                    "elements_json_path": str(output_dir / "settings-elements.json"),
                    "metadata": {"element_count": 4},
                },
            ],
            "summary": {"state_count": 3, "state_types": {"default": 1, "dropdown": 1, "page": 1}},
        }

    monkeypatch.setattr(ui_state_explorer, "explore_authenticated_page", fake_explore)

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/state-explorations",
        json={"page_name": "工作台", "page_url": "https://example.test/home", "auth_profile_id": profile["id"], "max_states": 12},
    )

    assert response.status_code == 202, response.text
    exploration = response.json()
    assert exploration["status"] == "completed"
    assert exploration["state_count"] == 3

    states = await client.get(
        f"/api/projects/{project_id}/automation/ui/elements/state-explorations/{exploration['id']}/states"
    )
    assert states.status_code == 200, states.text
    payload = states.json()
    assert [item["state_type"] for item in payload] == ["default", "dropdown", "page"]
    assert payload[1]["parent_state_id"] == payload[0]["id"]
    assert payload[1]["trigger_selector"] == "[data-testid='user-menu']"


@pytest.mark.asyncio
async def test_state_exploration_rejects_cross_project_profile(client):
    project_id = await _create_project(client, "uistateowner2")
    other_project = await client.post("/api/projects", json={"name": "Other UI State Project"})
    assert other_project.status_code == 201
    other_id = other_project.json()["id"]
    profile = (await client.post(
        f"/api/projects/{other_id}/automation/ui/auth-profiles",
        json={"name": "Other Login", "login_url": "https://other.test/login"},
    )).json()

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/state-explorations",
        json={"page_name": "工作台", "page_url": "https://example.test/home", "auth_profile_id": profile["id"]},
    )

    assert response.status_code == 403

class _Closable:
    async def close(self):
        return None

    async def stop(self):
        return None


class _StateLocator:
    def __init__(self, page):
        self.page = page

    @property
    def first(self):
        return self

    async def click(self, timeout=0):
        self.page.clicked = True

    async def hover(self, timeout=0):
        self.page.clicked = True


class _StatePage:
    def __init__(self, url):
        self.url = url
        self.clicked = False
        self.goto_count = 0
        self.fixed_waits = []

    async def content(self):
        return "<html><body><button>展开</button><div>changed</div></body></html>" if self.clicked else "<html><body><button>展开</button></body></html>"

    async def goto(self, url, wait_until="domcontentloaded", timeout=60_000):
        self.url = url
        self.clicked = False
        self.goto_count += 1

    async def wait_for_timeout(self, milliseconds):
        self.fixed_waits.append(milliseconds)

    def locator(self, _selector):
        return _StateLocator(self)


@pytest.mark.asyncio
async def test_state_exploration_waits_for_render_after_each_reload(monkeypatch, tmp_path):
    from app.modules.automation.services import ui_auth, ui_state_explorer

    page_url = "https://example.test/slow-spa"
    page = _StatePage(page_url)
    readiness_calls = []

    async def fake_open(_profile, _state_path, _page_url):
        return _Closable(), _Closable(), _Closable(), page, object()

    async def fake_assert(_profile, _page, _response):
        return None

    async def fake_ready(target_page, timeout_ms=20_000, poll_interval_ms=250):
        readiness_calls.append(target_page.url)
        return {"hasAppRoot": True, "appRootChildCount": 1}

    async def fake_candidates(_page, max_candidates=30):
        return [{
            "index": 0,
            "selector": "button",
            "tag": "button",
            "role": "button",
            "text": "展开",
            "ariaHasPopup": "",
            "ariaControls": "",
            "href": "",
            "type": "button",
        }]

    async def fake_capture(_page, state_dir, state_key, state_name, state_type, captured_url, candidate, parent_state_key, *, project_id=None):
        return {
            "state_key": state_key,
            "state_name": state_name,
            "state_type": state_type,
            "page_url": captured_url,
            "trigger_selector": str((candidate or {}).get("selector") or ""),
            "trigger_action": str((candidate or {}).get("_action") or "navigate"),
            "parent_state_key": parent_state_key,
            "html_path": str(state_dir / "page.html"),
            "screenshot_path": str(state_dir / "page.png"),
            "elements_json_path": str(state_dir / "elements.json"),
            "metadata": {"element_count": 1},
        }

    async def fake_markers(_page):
        return {"modal": True, "drawer": False, "menu": False, "tabPanel": False}

    monkeypatch.setattr(ui_auth, "_open_authenticated_page", fake_open)
    monkeypatch.setattr(ui_auth, "_assert_authenticated", fake_assert)
    monkeypatch.setattr(ui_auth, "wait_for_page_ready", fake_ready)
    monkeypatch.setattr(ui_state_explorer, "_candidate_descriptors", fake_candidates)
    monkeypatch.setattr(ui_state_explorer, "_capture_state", fake_capture)
    monkeypatch.setattr(ui_state_explorer, "_visible_state_markers", fake_markers)

    result = await ui_state_explorer.explore_authenticated_page({}, tmp_path / "state.enc", page_url, tmp_path / "states", max_states=3)

    assert page.goto_count == 1
    assert readiness_calls == [page_url]
    assert [state["state_type"] for state in result["states"]] == ["default", "modal"]