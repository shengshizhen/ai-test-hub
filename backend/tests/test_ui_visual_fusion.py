import base64
from pathlib import Path
from types import SimpleNamespace

import pytest


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "uivisionowner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "uivisionowner", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "UI Vision Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_html_import_accepts_optional_page_screenshot(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    project_id = await _create_project(client)
    html = b'<html><body><button id="create">Create</button></body></html>'
    screenshot = b"\x89PNG\r\n\x1a\npage-image"

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/imports",
        data={"page_name": "工作台"},
        files={
            "html_file": ("workbench.html", html, "text/html"),
            "screenshot_file": ("workbench.png", screenshot, "image/png"),
        },
    )

    assert response.status_code == 202, response.text
    task = response.json()
    assert task["screenshot_path"].endswith("page-screenshot.png")
    assert Path(task["screenshot_path"]).read_bytes() == screenshot


@pytest.mark.asyncio
async def test_ai_element_enrichment_fuses_screenshot_by_dom_index(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_imports

    screenshot_path = tmp_path / "page.png"
    screenshot_path.write_bytes(b"\x89PNG\r\n\x1a\nvisual")
    config = SimpleNamespace(provider="openai", model="vision-model")

    class FakeScalars:
        def first(self):
            return config

    class FakeResult:
        def scalars(self):
            return FakeScalars()

    class FakeDb:
        async def execute(self, _query):
            return FakeResult()

    class FakeClient:
        async def complete(self, messages, max_tokens=1024):
            content = messages[0]["content"]
            assert isinstance(content, list)
            assert content[0]["type"] == "text"
            image_url = content[1]["image_url"]["url"]
            assert image_url.startswith("data:image/png;base64,")
            assert base64.b64decode(image_url.split(",", 1)[1]) == screenshot_path.read_bytes()
            return """```json
            {
              "elements": [{"index": 1, "name": "左侧菜单-项目管理", "description": "进入项目列表", "section": "左侧导航", "visible": true, "confidence": 0.98}],
              "visual_findings": [{"name": "全部", "section": "内容筛选", "reason": "截图可见但未匹配到 DOM 候选"}]
            }
            ```"""

    monkeypatch.setattr(ui_imports, "get_client", lambda _config: FakeClient())
    original = [{"index": 1, "name": "menu-item", "recommendedLocator": "#project-menu", "description": ""}]

    enriched, info = await ui_imports._ai_enrich_elements(
        FakeDb(),
        18,
        "工作台",
        original,
        screenshot_path=screenshot_path,
    )

    assert enriched[0]["name"] == "左侧菜单-项目管理"
    assert enriched[0]["recommendedLocator"] == "#project-menu"
    assert enriched[0]["section"] == "左侧导航"
    assert info["vision_used"] is True
    assert info["matched_count"] == 1
    assert info["visual_findings"][0]["name"] == "全部"

@pytest.mark.asyncio
async def test_ai_element_enrichment_falls_back_when_model_rejects_images(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_imports
    from app.services.provider import ProviderError

    screenshot_path = tmp_path / "page.png"
    screenshot_path.write_bytes(b"image")
    config = SimpleNamespace(provider="openai", model="text-only-model")

    class FakeResult:
        def scalars(self):
            return self

        def first(self):
            return config

    class FakeDb:
        async def execute(self, _query):
            return FakeResult()

    class FakeClient:
        def __init__(self):
            self.calls = 0

        async def complete(self, messages, max_tokens=1024):
            self.calls += 1
            if isinstance(messages[0]["content"], list):
                raise ProviderError("image input is not supported")
            return '[{"index": 1, "name": "项目管理", "description": "打开项目列表"}]'

    client = FakeClient()
    monkeypatch.setattr(ui_imports, "get_client", lambda _config: client)

    enriched, info = await ui_imports._ai_enrich_elements(
        FakeDb(),
        18,
        "工作台",
        [{"index": 1, "name": "menu", "recommendedLocator": "#project-menu"}],
        screenshot_path=screenshot_path,
    )

    assert client.calls == 2
    assert enriched[0]["name"] == "项目管理"
    assert info["used"] is True
    assert info["vision_used"] is False
    assert info["fallback"] == "text_only"
