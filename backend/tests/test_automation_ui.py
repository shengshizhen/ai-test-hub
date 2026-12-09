import asyncio
import importlib.util
import json
import subprocess
import sys
import pytest
from pathlib import Path


def test_ui_automation_skills_are_packaged_with_automation_module():
    from app.services.skill_engine import discover_skills

    skill_root = Path(__file__).resolve().parents[1] / "app" / "modules" / "automation" / "skills" / "ui"
    skills = {skill.name: skill for skill in discover_skills(skill_root)}
    expected = {
        "web-page-extractor",
        "page-object-builder",
        "ui-test-case-planner",
        "ui-test-script-runner",
        "ui-test-report-generator",
        "ui-self-healing",
    }
    expected_assets = {
        "web-page-extractor": [
            "agents/openai.yaml",
            "references/locators.md",
            "scripts/extract_elements.mjs",
            "scripts/extract_page_cli.mjs",
        ],
        "page-object-builder": [
            "agents/openai.yaml",
            "references/output-schema.md",
            "scripts/build_page_object.py",
        ],
        "ui-test-case-planner": [
            "agents/openai.yaml",
            "references/plan-schema.md",
            "scripts/plan_test_case.py",
        ],
        "ui-test-script-runner": [
            "agents/openai.yaml",
            "references/result-schema.md",
            "scripts/run_ui_script.py",
        ],
        "ui-test-report-generator": [
            "agents/openai.yaml",
            "scripts/generate_ui_test_report.py",
        ],
        "ui-self-healing": [
            "agents/openai.yaml",
            "references/healing-schema.md",
            "scripts/heal_ui_script.py",
        ],
    }

    assert expected.issubset(skills)
    for name in expected:
        skill_dir = skill_root / name
        assert (skill_dir / "SKILL.md").is_file()
        assert (skill_dir / "scripts").is_dir()
        for asset in expected_assets[name]:
            assert (skill_dir / asset).is_file()
        assert skills[name].valid is True


def test_ui_page_object_compiler_uses_current_project_imports(tmp_path):
    from app.modules.automation.framework.compiler import PageObjectPlanCompiler

    plan = {
        "engine": "playwright",
        "framework": "pytest",
        "compiler_target": "playwright_pytest_page_object",
        "case": {"case_name": "Login smoke", "case_key": "login_smoke"},
        "page_objects": [],
        "steps": [{"type": "runtime", "step": 1, "action": "navigate", "target": "https://example.test"}],
        "variables": {},
        "post_assertion": {},
        "unresolved_requirements": [],
    }

    script_path = PageObjectPlanCompiler(strict=True).write_pytest(plan, tmp_path)
    script = script_path.read_text(encoding="utf-8")

    assert "from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment" in script
    assert "from apps.ui_automation.framework" not in script


def test_ui_skill_services_build_plan_and_compile(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_artifacts, ui_execution, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    extractor_payload = {
        "schemaVersion": "1.0.0",
        "source": {"url": "https://example.test/login"},
        "pageInfo": {"pageType": "login", "pageKey": "login"},
        "analysis": {"url": "https://example.test/login", "title": "Login"},
        "testableElements": [
            {
                "name": "login_button",
                "text": "登录",
                "tag": "button",
                "action": "click",
                "recommendedLocator": {"strategy": "css", "value": "#login"},
                "backupLocators": [{"strategy": "text", "value": "登录"}],
            }
        ],
    }

    manifest = ui_skills.build_page_object_from_json(extractor_payload)
    assert manifest["pages"][0]["page_key"] == "login"
    assert (tmp_path / "page_objects" / "manifest.json").is_file()

    plan = ui_skills.plan_ui_case("登录成功", "点击 登录", "页面显示首页")
    assert plan["compiler_target"] == "playwright_pytest_page_object"
    assert (tmp_path / "test_plans" / plan["case"]["case_key"] / "test_plan.json").is_file()

    script_path = ui_execution.compile_case_plan(
        tmp_path / "test_plans" / plan["case"]["case_key"] / "test_plan.json"
    )
    assert script_path.is_file()
    assert "app.modules.automation.framework" in script_path.read_text(encoding="utf-8")


def test_ui_test_case_planner_falls_back_without_page_objects(tmp_path):
    from app.modules.automation.services import ui_execution, ui_skills

    output_root = tmp_path / "plans"
    empty_page_objects_root = tmp_path / "page_objects"

    plan = ui_skills.plan_ui_case(
        "登录成功",
        "点击登录按钮并进入首页",
        "页面显示首页",
        output_root=output_root,
        page_objects_root=empty_page_objects_root,
    )

    assert plan["steps"], plan
    assert plan["steps"][0]["type"] == "runtime"
    assert plan["metadata"]["fallback_used"] is True
    assert plan["unresolved_requirements"]
    plan_path = output_root / plan["case"]["case_key"] / "test_plan.json"
    assert plan_path.is_file()

    from app.modules.automation.services.ui_plan_quality import PlanQualityError

    with pytest.raises(PlanQualityError) as exc_info:
        ui_execution.compile_case_plan(plan_path, output_dir=tmp_path / "scripts")
    assert exc_info.value.quality_gate["status"] == "blocked"


@pytest.mark.asyncio
async def test_ui_case_plan_regenerates_blocked_cached_plan(monkeypatch, tmp_path):
    from app.db.models import AutomationUiCase
    from app.modules.automation import ui_router

    stale_plan_path = tmp_path / "stale_plan.json"
    stale_plan_path.write_text(
        json.dumps(
            {
                "requirements": [{"id": "r1", "text": "????", "critical": True, "mapped_steps": []}],
                "steps": [],
                "unresolved_requirements": [{"text": "????", "reason": "element missing"}],
                "metadata": {},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    refreshed_plan_path = tmp_path / "refreshed_plan.json"
    refreshed_plan = {
        "requirements": [{"id": "r1", "text": "????", "critical": True, "mapped_steps": [1]}],
        "steps": [{"step": 1, "type": "element", "action": "click", "element_type": "BUTTON"}],
        "unresolved_requirements": [],
        "source": {"output_file": str(refreshed_plan_path)},
        "metadata": {},
    }
    refreshed_plan_path.write_text(json.dumps(refreshed_plan, ensure_ascii=False), encoding="utf-8")
    case = AutomationUiCase(
        project_id=18,
        name="??",
        natural_language="????",
        status="plan_incomplete",
        plan_path=str(stale_plan_path),
        script_path=str(tmp_path / "stale_script.py"),
    )
    calls = []

    async def fake_page_objects(db, project_id, target_case):
        calls.append(("page_objects", project_id, target_case.id))
        return {}

    async def fake_plan(context, case_name, case_text, assertion_text, output_root, page_objects_root):
        calls.append(("plan", case_name, case_text))
        return refreshed_plan

    class FakeDb:
        async def flush(self):
            return None

    monkeypatch.setattr(ui_router, "_ensure_case_page_objects", fake_page_objects)
    monkeypatch.setattr(ui_router.ui_skills, "plan_ui_case_tracked", fake_plan)

    plan = await ui_router._ensure_case_plan(case, FakeDb())

    assert plan["metadata"]["quality_gate"]["status"] == "passed"
    assert case.plan_path == str(refreshed_plan_path)
    assert case.script_path == ""
    assert case.status == "planned"
    assert [item[0] for item in calls] == ["page_objects", "plan"]

@pytest.mark.asyncio
async def test_ui_case_plan_regenerates_malformed_cached_plan(monkeypatch, tmp_path):
    from app.db.models import AutomationUiCase
    from app.modules.automation import ui_router

    malformed_plan_path = tmp_path / "malformed_plan.json"
    malformed_plan_path.write_text('{"case": {"natural_language": "broken"', encoding="utf-8")
    refreshed_plan_path = tmp_path / "refreshed_plan.json"
    refreshed_plan = {
        "requirements": [{"id": "r1", "text": "click", "critical": True, "mapped_steps": [1]}],
        "steps": [{"step": 1, "type": "runtime", "action": "wait"}],
        "unresolved_requirements": [],
        "source": {"output_file": str(refreshed_plan_path)},
        "metadata": {},
    }
    refreshed_plan_path.write_text(json.dumps(refreshed_plan, ensure_ascii=False), encoding="utf-8")
    case = AutomationUiCase(
        project_id=18,
        name="broken cached plan",
        natural_language="click",
        status="plan_incomplete",
        plan_path=str(malformed_plan_path),
        script_path=str(tmp_path / "stale_script.py"),
    )
    calls = []

    async def fake_page_objects(db, project_id, target_case):
        calls.append("page_objects")
        return {}

    async def fake_plan(context, case_name, case_text, assertion_text, output_root, page_objects_root):
        calls.append("plan")
        return refreshed_plan

    class FakeDb:
        async def flush(self):
            return None

    monkeypatch.setattr(ui_router, "_ensure_case_page_objects", fake_page_objects)
    monkeypatch.setattr(ui_router.ui_skills, "plan_ui_case_tracked", fake_plan)

    plan = await ui_router._ensure_case_plan(case, FakeDb())

    assert plan["metadata"]["quality_gate"]["status"] == "passed"
    assert case.script_path == ""
    assert calls == ["page_objects", "plan"]

@pytest.mark.asyncio
async def test_ui_case_plan_keeps_latest_failed_execution_status(tmp_path):
    from app.db.models import AutomationUiCase
    from app.modules.automation import ui_router

    plan_path = tmp_path / "test_plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "requirements": [{"text": "?????", "critical": True, "mapped_steps": [1]}],
                "steps": [{"step": 1, "type": "runtime", "action": "navigate"}],
                "unresolved_requirements": [],
                "metadata": {},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    case = AutomationUiCase(
        project_id=18,
        name="????",
        status="failed",
        latest_result={"status": "failed"},
        plan_path=str(plan_path),
    )

    class FakeDb:
        async def flush(self):
            return None

    await ui_router._ensure_case_plan(case, FakeDb())

    assert case.status == "failed"


def test_web_page_extractor_cli_validates_iframes_duplicates_and_artifacts(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    (ui_skills._repo_root() / "frontend").mkdir(parents=True, exist_ok=True)
    html_path = tmp_path / "page.html"
    html_path.write_text(
        """
        <html><head><title>Import page</title></head><body>
          <button>Save</button>
          <button>Save</button>
          <div role="dialog" aria-label="Confirm delete"><button>OK</button></div>
          <iframe id="account-frame" srcdoc="<button data-testid='inside-save'>Save</button><input aria-label='Email'>"></iframe>
        </body></html>
        """,
        encoding="utf-8",
    )

    result = ui_skills.extract_web_page_from_html(
        html_path,
        page_name="Import page",
        page_url="https://example.test/import",
        output_dir=tmp_path / "extract",
    )

    assert result["metadata"]["skill"] == "web-page-extractor"
    assert result["metadata"]["locatorValidation"]["enabled"] is True
    assert Path(result["artifacts"]["pageSourceSnapshot"]).is_file()
    assert Path(result["artifacts"]["accessibilitySnapshot"]).is_file()
    assert Path(result["artifacts"]["markdown"]).is_file()

    elements = result["testableElements"]
    assert any(item.get("framePath") for item in elements)
    save_buttons = [item for item in elements if item.get("text") == "Save"]
    assert len(save_buttons) >= 3
    for item in save_buttons:
        validation = item["validation"]
        assert validation["isVisible"] is True
        assert validation["isActionCompatible"] is True
        assert validation["isUnique"] is True
        assert item["recommendedLocator"]["strategy"] in {"playwright", "css", "testid"}
        assert item["locatorCandidates"][0]["score"] >= item["locatorCandidates"][-1]["score"]


def test_web_page_extractor_recognizes_vue_menu_tabs_and_select_wrappers(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    (ui_skills._repo_root() / "frontend").mkdir(parents=True, exist_ok=True)
    html_path = tmp_path / "home.html"
    html_path.write_text(
        """
        <html><head><title>探索广场</title></head><body>
          <div class="active-route menu-item"><div class="icon-wrap"><svg></svg></div><span>探索广场</span></div>
          <div class="menu-content"><span class="menu-name">工作台</span></div>
          <div class="agent-shop-tab-selector">
            <span class="cursor-pointer">全部</span>
            <span class="cursor-pointer">已订阅</span>
            <span class="cursor-pointer">最近使用</span>
          </div>
          <div class="uui-select language-select" tabindex="0"><span aria-hidden="true">&nbsp;</span><input role="combobox" placeholder="选择语言"><span>选择语言</span></div>
          <div class="uui-select type-select" tabindex="0"><span>全部</span><div style="display: none;">选择类型</div></div>
          <div class="uui-select sort-select" tabindex="0"><span>按发布时间排序</span><div style="display: none;">选择排序</div></div>
          <div class="agent-shop-category-select">
            <span class="cursor-pointer">官方</span>
            <span class="cursor-pointer">客服场景</span>
          </div>
          <div class="view-toggle-btn"><svg><use xlink:href="#svg-icon-list"></use></svg></div>
          <div class="view-toggle-btn active"><svg><use xlink:href="#svg-icon-bullet-card"></use></svg></div>
          <div class="import-button"><svg><use xlink:href="#svg-icon-import"></use></svg><span>导入</span></div>
        </body></html>
        """,
        encoding="utf-8",
    )

    result = ui_skills.extract_web_page_from_html(
        html_path,
        page_name="探索广场",
        page_url="https://cybotstar.cn/agentStore",
        output_dir=tmp_path / "extract",
    )

    elements = result["testableElements"]
    by_text = {item["text"]: item for item in elements}
    for text in ["探索广场", "工作台", "已订阅", "最近使用", "官方", "客服场景"]:
        assert text in by_text
        assert by_text[text]["action"] == "click"
        assert by_text[text]["role"] == "button"

    assert ".menu-item" in by_text["探索广场"]["recommendedLocator"]["value"]
    select_elements = [item for item in elements if "uui-select" in item["className"].split()]
    assert all(".uui-select" in item["recommendedLocator"]["value"] for item in select_elements)
    assert [(item["text"], item["role"], item["action"]) for item in select_elements] == [
        ("选择语言", "combobox", "selectOption"),
        ("全部", "combobox", "selectOption"),
        ("按发布时间排序", "combobox", "selectOption"),
    ]

    for text in ["导入", "列表视图", "宫格视图"]:
        assert text in by_text
        assert by_text[text]["role"] == "button"
        assert by_text[text]["action"] == "click"


def test_web_page_extractor_runs_node_from_frontend_dir(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    (ui_skills._repo_root() / "frontend").mkdir(parents=True, exist_ok=True)
    html_path = tmp_path / "page.html"
    html_path.write_text("<button>Save</button>", encoding="utf-8")
    observed = {}

    class Completed:
        returncode = 0
        stderr = ""
        stdout = '{"metadata":{"skill":"web-page-extractor"},"testableElements":[]}'

    def fake_run(command, **kwargs):
        observed["command"] = command
        observed["cwd"] = kwargs.get("cwd")
        return Completed()

    monkeypatch.setattr(ui_skills.subprocess, "run", fake_run)

    ui_skills.extract_web_page_from_html(html_path, page_name="Page", output_dir=tmp_path / "extract")

    assert observed["command"][0] == "node"
    assert observed["cwd"] == ui_skills._repo_root() / "frontend"


def test_web_page_extractor_playwright_runtime_validates_locators(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    frontend_dir = repo_root / "frontend"
    probe = subprocess.run(
        ["node", "-e", "import('playwright').then(()=>console.log('ok')).catch(()=>process.exit(1))"],
        cwd=frontend_dir,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    if probe.returncode != 0:
        pytest.skip("frontend Node Playwright is not installed")

    html_path = tmp_path / "runtime.html"
    html_path.write_text(
        """
        <html><head><style>.runtime-hidden { display: none; }</style></head><body>
          <button>Save</button>
          <button class="runtime-hidden">Hidden action</button>
          <button>Save</button>
          <input aria-label="Email" />
          <iframe id="account-frame" srcdoc="<button data-testid='inside-save'>Save</button>"></iframe>
        </body></html>
        """,
        encoding="utf-8",
    )
    script = repo_root / "backend" / "app" / "modules" / "automation" / "skills" / "ui" / "web-page-extractor" / "scripts" / "extract_page_cli.mjs"
    completed = subprocess.run(
        [
            "node",
            str(script),
            "--html",
            str(html_path),
            "--page-name",
            "Runtime page",
            "--output-dir",
            str(tmp_path / "extract"),
            "--format",
            "both",
        ],
        cwd=frontend_dir,
        text=True,
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)

    assert result["metadata"]["locatorValidation"]["mode"] == "playwright"
    assert all(item.get("text") != "Hidden action" for item in result["testableElements"])
    assert "runtime" in result["metadata"]["locatorValidation"]["checks"]
    for item in result["testableElements"]:
        validation = item["validation"]
        assert validation["realTimeChecked"] is True
        assert validation["isEnabled"] is True
        assert validation["actionTrial"] == "passed"
        assert item["recommendedLocator"]["runtime"]["checked"] is True
        assert item["recommendedLocator"]["runtime"]["actionTrial"] == "passed"
        assert all("runtime" in candidate for candidate in item["locatorCandidates"])


def test_page_object_builder_accepts_extractor_markdown(tmp_path):
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "automation"
        / "skills"
        / "ui"
        / "page-object-builder"
        / "scripts"
        / "build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("build_page_object", script_path)
    assert spec and spec.loader
    build_page_object = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_page_object)

    markdown = tmp_path / "extracted.md"
    markdown.write_text(
        """
        # Extracted

        ```json
        {
          "schemaVersion": "1.0.0",
          "source": {"url": "https://example.test"},
          "pageInfo": {"pageType": "login"},
          "testableElements": [
            {
              "name": "Login",
              "tag": "button",
              "text": "Login",
              "action": "click",
              "recommendedLocator": {"strategy": "playwright", "value": "page.getByRole('button', { name: 'Login' })"},
              "locatorCandidates": []
            }
          ]
        }
        ```
        """,
        encoding="utf-8",
    )

    data = build_page_object.load_input_from_path(markdown, input_format="md")
    manifest = build_page_object.build(data, tmp_path / "po", "")

    element = manifest["pages"][0]["elements"][0]
    assert element["locator_strategy"] == "playwright"
    assert "getByRole" in element["locator_value"]


def test_page_object_builder_keeps_click_element_with_locator_without_tag(tmp_path):
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "automation"
        / "skills"
        / "ui"
        / "page-object-builder"
        / "scripts"
        / "build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("build_page_object", script_path)
    assert spec and spec.loader
    build_page_object = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build_page_object)

    manifest = build_page_object.build(
        {
            "schemaVersion": "1.0.0",
            "source": {"url": "file:///tmp/login.html", "title": "Login page"},
            "pageInfo": {"pageType": "login_page"},
            "testableElements": [
                {
                    "name": "Login button",
                    "tag": "",
                    "text": "submit login",
                    "action": "click",
                    "recommendedLocator": {"strategy": "css", "value": "#login"},
                    "locatorCandidates": [],
                }
            ],
        },
        tmp_path / "po",
        "",
    )

    page = manifest["pages"][0]
    assert page["element_count"] == 1
    element = page["elements"][0]
    assert "login" in element["name"]
    assert element["action_type"] == "click"


def test_ui_test_case_planner_falls_back_to_matching_click_element(tmp_path):
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "automation"
        / "skills"
        / "ui"
        / "ui-test-case-planner"
        / "scripts"
        / "plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case", script_path)
    assert spec and spec.loader
    plan_test_case = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plan_test_case
    spec.loader.exec_module(plan_test_case)

    page_root = tmp_path / "page_objects"
    login_page = page_root / "login_page"
    login_page.mkdir(parents=True)
    elements = [
        {
            "name": "login_button",
            "display_name": "Login button",
            "description": "submit login",
            "element_type": "BUTTON",
            "action_type": "click",
            "locator_strategy": "css",
            "locator_value": "#login",
        }
    ]
    db_payload = {
        "page_object": {
            "page_key": "login_page",
            "page_name": "Login page",
            "class_name": "LoginPagePage",
            "url_pattern": "login",
        },
        "elements": elements,
        "public_methods": [],
    }
    (login_page / "db_payload.json").write_text(json.dumps(db_payload), encoding="utf-8")
    (login_page / "elements.json").write_text(json.dumps(elements), encoding="utf-8")
    (login_page / "login_page_page.py").write_text("class LoginPagePage:\n    pass\n", encoding="utf-8")

    plan = plan_test_case.build_plan(
        case_name="Login smoke",
        natural_language="Open Login page and click Login button",
        assertion="Home page is visible",
        page_object_root=page_root,
        output_root=None,
    )

    element_steps = [step for step in plan["steps"] if step.get("type") == "element"]
    assert element_steps
    assert element_steps[0]["action"] == "click"
    assert element_steps[0]["element"] == "login_button"
    assert element_steps[0]["fallback"] is True
    assert plan["metadata"]["can_compile_without_review"] is True


async def _create_project(client):
    await client.post("/api/auth/register", json={"username": "uiowner", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "uiowner", "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "Automation UI Project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.asyncio
async def test_ui_element_case_plan_and_report_flow(client, tmp_path):
    pid = await _create_project(client)
    page_path = tmp_path / "login.html"
    page_path.write_text(
        "<html><head><title>Login</title></head><body>"
        "<input id='username' />"
        "<button id='login'>Login</button>"
        "</body></html>",
        encoding="utf-8",
    )
    page_url = page_path.as_uri()

    element_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements",
        json={
            "name": "Login button",
            "page_url": page_url,
            "selector": "#login",
            "selector_type": "css",
            "description": "primary login action",
        },
    )
    assert element_response.status_code == 201, element_response.text
    element = element_response.json()
    assert element["selector_type"] == "css"

    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Successful login",
            "target_url": page_url,
            "description": "user can log in",
            "steps": [
                {"action": "fill", "selector": "#username", "value": "demo"},
                {"action": "click", "selector": "#login"},
            ],
        },
    )
    assert case_response.status_code == 201, case_response.text
    case = case_response.json()
    assert len(case["steps"]) == 2

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "Login regression", "case_ids": [case["id"]], "environment": "chrome"},
    )
    assert plan_response.status_code == 201, plan_response.text
    plan = plan_response.json()
    assert plan["case_count"] == 1

    run_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans/{plan['id']}/run"
    )
    assert run_response.status_code == 201, run_response.text
    run = run_response.json()
    assert run["status"] == "passed"
    assert run["summary"]["total"] == 1
    assert run["summary"]["passed"] == 1
    assert run["summary"]["failed"] == 0
    assert "Login regression" in run["report"]["content"]

    reports = (await client.get(f"/api/projects/{pid}/automation/ui/reports")).json()
    assert len(reports) == 1
    assert reports[0]["plan_id"] == plan["id"]


@pytest.mark.asyncio
async def test_ui_case_fields_crud_and_project_name(client):
    pid = await _create_project(client)

    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Checkout smoke",
            "priority": "P1",
            "natural_language": "用户打开购物车并提交订单",
            "assertion_text": "订单提交成功",
        },
    )
    assert create_response.status_code == 201, create_response.text
    created = create_response.json()
    assert created["priority"] == "P1"
    assert created["natural_language"] == "用户打开购物车并提交订单"
    assert created["description"] == "用户打开购物车并提交订单"
    assert created["project_name"] == "Automation UI Project"

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{created['id']}")
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["name"] == "Checkout smoke"

    update_response = await client.patch(
        f"/api/projects/{pid}/automation/ui/cases/{created['id']}",
        json={
            "name": "Checkout regression",
            "priority": "P2",
            "natural_language": "用户重新提交订单",
            "assertion_text": "出现订单号",
        },
    )
    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["name"] == "Checkout regression"
    assert updated["priority"] == "P2"
    assert updated["natural_language"] == "用户重新提交订单"
    assert updated["assertion_text"] == "出现订单号"

    delete_response = await client.delete(f"/api/projects/{pid}/automation/ui/cases/{created['id']}")
    assert delete_response.status_code == 204, delete_response.text
    missing_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{created['id']}")
    assert missing_response.status_code == 403


@pytest.mark.asyncio
async def test_ui_test_plan_detail_update_and_delete(client):
    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Login case", "natural_language": "登录成功", "assertion_text": "进入首页"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]

    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "UI smoke", "case_ids": [case_id], "environment": "chrome"},
    )
    assert create_response.status_code == 201, create_response.text
    plan = create_response.json()
    assert plan["project_name"] == "Automation UI Project"

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/test-plans/{plan['id']}")
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["case_ids"] == [case_id]

    update_response = await client.patch(
        f"/api/projects/{pid}/automation/ui/test-plans/{plan['id']}",
        json={"name": "UI regression", "case_ids": [], "environment": "edge"},
    )
    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["name"] == "UI regression"
    assert updated["case_ids"] == []
    assert updated["environment"] == "edge"

    delete_response = await client.delete(f"/api/projects/{pid}/automation/ui/test-plans/{plan['id']}")
    assert delete_response.status_code == 204, delete_response.text
    missing_response = await client.get(f"/api/projects/{pid}/automation/ui/test-plans/{plan['id']}")
    assert missing_response.status_code == 403


@pytest.mark.asyncio
async def test_ui_element_crud_and_import_persist_artifacts(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)

    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements",
        json={
            "name": "登录按钮",
            "page_name": "登录页",
            "page_url": "登录页",
            "selector": "#login",
            "selector_type": "css",
            "description": "点击后提交登录表单",
        },
    )
    assert create_response.status_code == 201, create_response.text
    element = create_response.json()
    assert element["page_name"] == "登录页"

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/{element['id']}")
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["name"] == "登录按钮"

    update_response = await client.patch(
        f"/api/projects/{pid}/automation/ui/elements/{element['id']}",
        json={"description": "主登录按钮", "selector": "#login-submit"},
    )
    assert update_response.status_code == 200, update_response.text
    assert update_response.json()["selector"] == "#login-submit"
    assert (tmp_path / "elements" / f"project_{pid}" / "elements.json").is_file()

    html = b'<html><head><title>Login</title></head><body><button id="submit">Login</button><input name="username"></body></html>'
    import_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/imports",
        data={"page_name": "登录页"},
        files={"html_file": ("login.html", html, "text/html")},
    )
    assert import_response.status_code == 202, import_response.text
    task = import_response.json()
    assert task["status"] in {"pending", "completed"}
    assert task["html_file_path"], task

    task_payload = {}
    for _ in range(10):
        task_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/imports/{task['id']}")
        assert task_response.status_code == 200, task_response.text
        task_payload = task_response.json()
        if task_payload["status"] == "completed":
            break
        await asyncio.sleep(0.1)
    assert task_payload["status"] == "completed", task_payload
    assert task_payload["page_name"] == "登录页"
    assert task_payload["html_file_path"].endswith("login.html")
    html_file_path = Path(task_payload["html_file_path"])
    assert html_file_path.is_file()
    assert "page-sources" in html_file_path.parts
    assert f"project_{pid}" in html_file_path.parts
    assert f"import_{task['id']}" in html_file_path.parts
    source_manifest = html_file_path.parent / "source-manifest.json"
    assert source_manifest.is_file()
    source_metadata = json.loads(source_manifest.read_text(encoding="utf-8"))
    assert source_metadata["project_id"] == pid
    assert source_metadata["import_id"] == task["id"]
    assert source_metadata["page_name"] == task_payload["page_name"]
    assert source_metadata["html_file_path"] == str(html_file_path)
    assert Path(task_payload["extracted_json_path"]).is_file()
    assert Path(task_payload["extracted_md_path"]).is_file()

    elements_response = await client.get(f"/api/projects/{pid}/automation/ui/elements")
    assert elements_response.status_code == 200, elements_response.text
    assert all(item.get("import_id") != task["id"] for item in elements_response.json())
    review_response = await client.get(f"/api/projects/{pid}/automation/ui/element-reviews")
    assert review_response.status_code == 200, review_response.text
    imported = [item for item in review_response.json() if item.get("import_id") == task["id"]]
    assert imported
    assert all(item["review_status"] == "pending_review" for item in imported)

    delete_response = await client.delete(f"/api/projects/{pid}/automation/ui/elements/{element['id']}")
    assert delete_response.status_code == 204, delete_response.text
    after_delete = await client.get(f"/api/projects/{pid}/automation/ui/elements/{element['id']}")
    assert after_delete.status_code == 403


@pytest.mark.asyncio
async def test_accept_review_requires_and_updates_page_ownership(client):
    pid = await _create_project(client)
    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements",
        json={
            "name": "登录按钮",
            "page_name": "采集页面",
            "page_url": "https://example.test/collected",
            "selector": "#login",
            "selector_type": "css",
        },
    )
    assert create_response.status_code == 201, create_response.text
    element = create_response.json()

    missing_page_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/{element['id']}/review",
        json={"action": "accept"},
    )
    assert missing_page_response.status_code == 422, missing_page_response.text

    accept_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/{element['id']}/review",
        json={
            "action": "accept",
            "page_name": "登录页",
            "page_url": "https://example.test/login",
        },
    )
    assert accept_response.status_code == 200, accept_response.text
    payload = accept_response.json()
    assert payload["review_status"] == "accepted"
    assert payload["page_name"] == "登录页"
    assert payload["page_url"] == "https://example.test/login"


@pytest.mark.asyncio
async def test_ignore_review_does_not_require_page_ownership(client):
    pid = await _create_project(client)
    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements",
        json={
            "name": "忽略元素",
            "page_name": "",
            "selector": "#ignored",
            "selector_type": "css",
        },
    )
    assert create_response.status_code == 201, create_response.text
    element = create_response.json()

    response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/{element['id']}/review",
        json={"action": "ignore"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["review_status"] == "ignored"


@pytest.mark.asyncio
async def test_batch_accept_review_updates_one_page_atomically(client):
    pid = await _create_project(client)

    async def create_element(name: str):
        response = await client.post(
            f"/api/projects/{pid}/automation/ui/elements",
            json={
                "name": name,
                "page_name": "原页面",
                "selector": f"#{name}",
                "selector_type": "css",
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    first = await create_element("用户名")
    second = await create_element("密码")

    missing_page_response = await client.post(
        f"/api/projects/{pid}/automation/ui/element-reviews/batch-accept",
        json={"element_ids": [first["id"], second["id"]]},
    )
    assert missing_page_response.status_code == 422, missing_page_response.text

    invalid_response = await client.post(
        f"/api/projects/{pid}/automation/ui/element-reviews/batch-accept",
        json={
            "element_ids": [first["id"], 999999],
            "page_name": "登录页",
            "page_url": "https://example.test/login",
        },
    )
    assert invalid_response.status_code == 422, invalid_response.text

    pending_response = await client.get(f"/api/projects/{pid}/automation/ui/element-reviews")
    assert pending_response.status_code == 200, pending_response.text
    assert {item["id"] for item in pending_response.json()} == {first["id"], second["id"]}

    response = await client.post(
        f"/api/projects/{pid}/automation/ui/element-reviews/batch-accept",
        json={
            "element_ids": [first["id"], second["id"]],
            "page_name": "登录页",
            "page_url": "https://example.test/login",
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["accepted_count"] == 2
    assert set(payload["element_ids"]) == {first["id"], second["id"]}
    assert payload["page_name"] == "登录页"
    assert payload["page_url"] == "https://example.test/login"

    elements_response = await client.get(f"/api/projects/{pid}/automation/ui/elements")
    assert elements_response.status_code == 200, elements_response.text
    accepted = {item["id"]: item for item in elements_response.json()}
    assert accepted[first["id"]]["page_name"] == "登录页"
    assert accepted[second["id"]]["page_url"] == "https://example.test/login"


@pytest.mark.asyncio
async def test_batch_delete_review_elements_is_project_and_status_scoped(client):
    pid = await _create_project(client)
    other_pid = await _create_project(client)

    async def create_element(project_id: int, name: str):
        response = await client.post(
            f"/api/projects/{project_id}/automation/ui/elements",
            json={
                "name": name,
                "page_name": "登录页",
                "selector": f"#{name}",
                "selector_type": "css",
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    pending = await create_element(pid, "pending")
    rejected = await create_element(pid, "rejected")
    accepted = await create_element(pid, "accepted")
    other_project = await create_element(other_pid, "other")

    from app.db import session as dbs
    from app.db.models import AutomationUiElement

    async with dbs.SessionLocal() as db:
        rejected_element = await db.get(AutomationUiElement, rejected["id"])
        rejected_element.review_status = "rejected"
        await db.commit()
    accept_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/{accepted['id']}/review",
        json={"action": "accept", "page_name": "登录页"},
    )
    assert accept_response.status_code == 200, accept_response.text

    response = await client.post(
        f"/api/projects/{pid}/automation/ui/element-reviews/batch-delete",
        json={"element_ids": [pending["id"], rejected["id"], accepted["id"], other_project["id"]]},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["deleted_count"] == 2
    assert set(payload["element_ids"]) == {pending["id"], rejected["id"]}

    reviews = await client.get(f"/api/projects/{pid}/automation/ui/element-reviews")
    assert reviews.status_code == 200, reviews.text
    assert reviews.json() == []
    accepted_elements = await client.get(f"/api/projects/{pid}/automation/ui/elements")
    assert accepted_elements.status_code == 200, accepted_elements.text
    assert [item["id"] for item in accepted_elements.json()] == [accepted["id"]]
    other_reviews = await client.get(f"/api/projects/{other_pid}/automation/ui/element-reviews")
    assert other_reviews.status_code == 200, other_reviews.text
    assert [item["id"] for item in other_reviews.json()] == [other_project["id"]]

@pytest.mark.asyncio
async def test_ui_element_import_history_exposes_artifacts_and_marks_empty_import_failed(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts, ui_skills

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)

    def fake_extract_web_page_from_html(html_path, page_name="", page_url="", output_dir=None, output_format="both"):
        return {
            "schemaVersion": "1.1.0",
            "source": {"url": page_url, "title": page_name, "htmlFile": str(html_path)},
            "testableElements": [],
            "summary": {"elementCount": 0, "testableElementCount": 0, "actions": {}},
            "metadata": {"skill": "web-page-extractor"},
        }

    monkeypatch.setattr(ui_skills, "extract_web_page_from_html", fake_extract_web_page_from_html)
    pid = await _create_project(client)
    html = b"<html><head><title>Workspace</title></head><body></body></html>"

    import_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements/imports",
        data={"page_name": "工作台"},
        files={"html_file": ("workspace.html", html, "text/html")},
    )
    assert import_response.status_code == 202, import_response.text
    task = import_response.json()

    task_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/imports/{task['id']}")
    assert task_response.status_code == 200, task_response.text
    task_payload = task_response.json()
    assert task_payload["status"] == "failed"
    assert task_payload["file_name"] == "workspace.html"
    assert task_payload["summary"]["element_count"] == 0
    assert "未解析到可操作元素" in task_payload["error"]

    history_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/imports")
    assert history_response.status_code == 200, history_response.text
    history = history_response.json()
    assert [item["id"] for item in history] == [task["id"]]
    assert history[0]["file_name"] == "workspace.html"

    source_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/imports/{task['id']}/source")
    assert source_response.status_code == 200, source_response.text
    assert source_response.json() == {"file_name": "workspace.html", "content": html.decode()}

    result_response = await client.get(f"/api/projects/{pid}/automation/ui/elements/imports/{task['id']}/result")
    assert result_response.status_code == 200, result_response.text
    result = result_response.json()
    assert "工作台" in result["markdown"]
    assert result["json"]["summary"]["testableElementCount"] == 0

@pytest.mark.asyncio
async def test_ui_case_planning_uses_existing_model_config_when_available(client, monkeypatch):
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid = await _create_project(client)
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="stub", is_default=True))
        await db.commit()

    async def fake_generate_ui_steps(db, project_id, description):
        assert project_id == pid
        return [{"action": "click", "selector": "#ai-generated", "value": ""}]

    monkeypatch.setattr(
        "app.modules.automation.services.ui_planning.generate_ui_steps",
        fake_generate_ui_steps,
    )

    response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases/plan",
        json={"description": "click generated button"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["steps"] == [{"action": "click", "selector": "#ai-generated", "value": ""}]


@pytest.mark.asyncio
async def test_ui_post_assertion_uses_project_default_model_config(client, monkeypatch):
    from app.db import session as dbs
    from app.db.models import ModelConfig
    from app.modules.automation.services import ui_ai
    from app.services.crypto import encrypt_secret

    pid = await _create_project(client)
    async with dbs.SessionLocal() as db:
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai-compatible",
                base_url="https://model.example.test/v1",
                model="ui-assertion-model",
                appkey_encrypted=encrypt_secret("sk-test"),
                is_default=True,
            )
        )
        await db.commit()

    captured = {}

    class FakeClient:
        def __init__(self, config):
            captured["model"] = config.model
            captured["provider"] = config.provider

        async def complete(self, messages, max_tokens=1024):
            captured["messages"] = messages
            captured["max_tokens"] = max_tokens
            return '{"passed": true, "reason": "Home page text is present", "evidence": ["Home page"]}'

    monkeypatch.setattr(ui_ai, "get_client", lambda config: FakeClient(config))

    async with dbs.SessionLocal() as db:
        result = await ui_ai.apply_ui_post_assertion(
            db,
            pid,
            {
                "case": {"case_name": "Local login smoke"},
                "post_assertion": {
                    "enabled": True,
                    "assertion_description": "Home page is visible",
                },
            },
            {
                "status": "passed",
                "pytest": {"returncode": 0, "duration_ms": 10},
                "reports": [
                    {
                        "case_name": "Local login smoke",
                        "status": "passed",
                        "summary": {"passed_steps": 1},
                        "steps": [{"action": "click", "status": "passed"}],
                        "final_url": "file:///login.html",
                        "final_title": "Login page",
                        "final_page_text": "Login\nHome page",
                    }
                ],
                "artifacts": {"screenshots": ["001_click.png"], "videos": [], "traces": []},
                "post_assertion": {
                    "enabled": True,
                    "status": "skipped",
                    "assertion": "Home page is visible",
                    "reason": "no AI model config found",
                    "evidence": [],
                },
            },
        )

    assert captured["model"] == "ui-assertion-model"
    assert captured["provider"] == "openai-compatible"
    assert captured["max_tokens"] == 1200
    assert result["post_assertion"]["status"] == "passed"
    assert result["post_assertion"]["model"] == "ui-assertion-model"
    assert result["status"] == "passed"


@pytest.mark.asyncio
async def test_ui_case_compile_script_debug_and_report_endpoints(client, monkeypatch, tmp_path):
    pid = await _create_project(client)
    plan_path = tmp_path / "test_plan.json"
    script_path = tmp_path / "test_login_success.py"

    def fake_plan_ui_case(case_name, case_text, assertion_text="", literal_values=False):
        plan_path.write_text(
            '{"engine":"playwright","framework":"pytest","compiler_target":"playwright_pytest_page_object","case":{"case_name":"'
            + case_name
            + '","case_key":"login_success"},"page_objects":[],"steps":[],"variables":{},"post_assertion":{},"unresolved_requirements":[],"source":{"output_file":"'
            + str(plan_path).replace("\\", "\\\\")
            + '"}}',
            encoding="utf-8",
        )
        return {
            "engine": "playwright",
            "framework": "pytest",
            "compiler_target": "playwright_pytest_page_object",
            "case": {"case_name": case_name, "case_key": "login_success"},
            "page_objects": [],
            "steps": [],
            "variables": {},
            "post_assertion": {},
            "unresolved_requirements": [],
            "source": {"output_file": str(plan_path)},
        }

    def fake_compile_case_plan(input_plan_path, strict=False):
        assert str(input_plan_path) == str(plan_path)
        script_path.write_text("from app.modules.automation.framework import AutomationRuntime\n", encoding="utf-8")
        return script_path

    def fake_run_script(script, plan_path=None, environment=None, variables=None, mock_data=None, timeout_seconds=300):
        return {
            "status": "passed",
            "summary": {"total_steps": 1, "passed_steps": 1, "failed_steps": 0},
            "logs": [{"name": "Successful login", "passed": True, "step_count": 1}],
            "executions": [{"script": str(script), "status": "passed"}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "output_file": str(tmp_path / "run_result.json"),
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.plan_ui_case", fake_plan_ui_case)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.compile_case_plan", fake_compile_case_plan)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script", fake_run_script)

    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Successful login",
            "target_url": "https://example.test/login",
            "description": "点击登录按钮",
            "assertion_text": "页面显示首页",
            "steps": [],
        },
    )
    assert case_response.status_code == 201, case_response.text
    assert case_response.json()["status"] == "pending_debug"
    case_id = case_response.json()["id"]

    compile_response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/compile")
    assert compile_response.status_code == 200, compile_response.text
    assert compile_response.json()["script_path"] == str(script_path)

    plan_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}/plan")
    assert plan_response.status_code == 200, plan_response.text
    assert plan_response.json()["case"]["case_key"] == "login_success"

    script_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}/script")
    assert script_response.status_code == 200, script_response.text
    assert "app.modules.automation.framework" in script_response.json()["content"]

    debug_response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/debug")
    assert debug_response.status_code == 201, debug_response.text
    debug_payload = debug_response.json()
    assert debug_payload["status"] == "passed"
    assert debug_payload["report"]["summary"]["passed"] == 1

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}")
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["status"] == "passed"

    reports_response = await client.get(f"/api/projects/{pid}/automation/ui/reports")
    assert reports_response.status_code == 200, reports_response.text
    assert reports_response.json() == []


@pytest.mark.asyncio
async def test_ui_artifact_file_endpoint_serves_workspace_media(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)
    screenshot = tmp_path / "projects" / f"project_{pid}" / "runs" / "run_1" / "shot.png"
    screenshot.parent.mkdir(parents=True, exist_ok=True)
    screenshot.write_bytes(b"\x89PNG\r\n\x1a\n")

    response = await client.get(
        f"/api/projects/{pid}/automation/ui/artifacts/file",
        params={"path": str(screenshot)},
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("image/png")


@pytest.mark.asyncio
async def test_ui_case_debug_marks_case_running_before_execution(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)

    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Running debug case",
            "target_url": "https://example.test/login",
            "natural_language": "click login button",
            "assertion_text": "home page is visible",
        },
    )
    assert case_response.status_code == 201, case_response.text
    assert case_response.json()["status"] == "pending_debug"
    case_id = case_response.json()["id"]

    observed = {}

    async def fake_execute_case_for_run(db, project, case, run, plan_id=None):  # noqa: ANN001
        observed["case_status_before_run"] = case.status
        observed["run_status_before_run"] = run.status
        db.expire(run, ["started_at"])
        case.status = "passed"
        case.latest_result = {"status": "passed"}
        run.status = "passed"
        run.summary = {"total": 1, "passed": 1, "failed": 0}
        run.logs = [{"name": case.name, "passed": True, "step_count": 1}]
        run.artifacts = {}
        run.ai_assertion = {}
        run.failure_analysis = {}
        return {
            "case_id": case.id,
            "case_name": case.name,
            "task_description": case.name,
            "assertion_description": case.assertion_text or "",
            "execution": {"id": run.id, "case_name": case.name, "task_description": case.name, "status": "passed", "logs": "[]"},
            "runner_result": {"status": "passed", "summary": {"total_steps": 1, "passed_steps": 1, "failed_steps": 0}},
            "runner_result_file": "",
            "script_file": "script.py",
            "script_snapshot": "",
            "screenshots": [],
            "videos": [],
            "traces": [],
            "artifacts": {},
            "ai_assertion": {},
            "failure_analysis": {},
        }

    def fake_generate_ui_report(payload, output_dir, prefix):
        report_json = Path(output_dir) / f"{prefix}_report.json"
        report_md = Path(output_dir) / f"{prefix}_report.md"
        report_json.parent.mkdir(parents=True, exist_ok=True)
        report_json.write_text(json.dumps(payload), encoding="utf-8")
        report_md.write_text("# UI Automation Report\n\nRunning case", encoding="utf-8")
        return {
            "summary": {"status": "PASSED", "case_total": 1, "case_passed": 1, "case_failed": 0},
            "results": {"cases": payload["cases"], "artifact_json": str(report_json), "artifact_md": str(report_md)},
            "logs": "Running case",
            "json_path": str(report_json),
            "md_path": str(report_md),
        }

    monkeypatch.setattr("app.modules.automation.ui_router._execute_case_for_run", fake_execute_case_for_run)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", fake_generate_ui_report, raising=False)

    debug_response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/debug")
    assert debug_response.status_code == 201, debug_response.text
    assert observed["case_status_before_run"] == "debug_running"
    assert observed["run_status_before_run"] == "running"
    report_path = Path(debug_response.json()["report"]["artifact_json"])
    report_payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert report_payload["report"]["started_at"]

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}")
    assert detail_response.status_code == 200, detail_response.text
    assert detail_response.json()["status"] == "passed"


@pytest.mark.asyncio
async def test_ui_case_debug_persists_execution_artifacts_and_ai_evidence(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)

    element_response = await client.post(
        f"/api/projects/{pid}/automation/ui/elements",
        json={
            "name": "Login button",
            "page_name": "Login page",
            "page_url": "https://example.test/login",
            "selector": "#login",
            "selector_type": "css",
            "description": "submit login",
        },
    )
    assert element_response.status_code == 201, element_response.text

    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Successful login with evidence",
            "target_url": "https://example.test/login",
            "natural_language": "open login page and click Login button",
            "assertion_text": "home page is visible",
        },
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]

    captured_page_object_payload = {}

    def fake_build_page_object_from_json(payload, page="", output_root=None):
        captured_page_object_payload.update(payload)
        page_object_root = tmp_path / "projects" / f"project_{pid}" / "page_objects" / "login_page"
        page_object_root.mkdir(parents=True, exist_ok=True)
        manifest = tmp_path / "projects" / f"project_{pid}" / "page_objects" / "manifest.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"pages": []}), encoding="utf-8")
        return {"pages": [{"page_key": "login_page", "page_name": page or "Login page"}]}

    def fake_plan_ui_case(case_name, case_text, assertion_text="", literal_values=False, output_root=None, page_objects_root=None):
        assert output_root is not None
        assert page_objects_root is not None
        plan_path = Path(output_root) / "successful_login_with_evidence" / "test_plan.json"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan = {
            "engine": "playwright",
            "framework": "pytest",
            "compiler_target": "playwright_pytest_page_object",
            "case": {"case_name": case_name, "case_key": "successful_login_with_evidence"},
            "page_objects": [],
            "steps": [{"step": 1, "type": "element", "action": "click", "selector": "#login"}],
            "variables": {},
            "post_assertion": {
                "enabled": True,
                "type": "ai_assertion",
                "assertion_description": assertion_text,
            },
            "unresolved_requirements": [],
            "source": {"output_file": str(plan_path), "matched_page": "Login page"},
        }
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        return plan

    def fake_compile_case_plan(input_plan_path, strict=False, output_dir=None, environment=None):
        assert f"project_{pid}" in str(input_plan_path)
        assert f"case_{case_id}" in str(input_plan_path)
        script_path = Path(output_dir) / "test_successful_login_with_evidence.py"
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text("from app.modules.automation.framework import AutomationRuntime\n", encoding="utf-8")
        return script_path

    def fake_run_script(script, plan_path=None, environment=None, variables=None, mock_data=None, timeout_seconds=300):
        assert f"project_{pid}" in str(script)
        assert f"case_{case_id}" in str(script)
        assert f"project_{pid}" in environment["artifact_root"]
        assert f"case_{case_id}" in environment["artifact_root"]
        screenshot = Path(environment["artifact_root"]) / "screenshots" / "001_click.png"
        video = Path(environment["artifact_root"]) / "videos" / "run.webm"
        trace = Path(environment["artifact_root"]) / "traces" / "trace.zip"
        for path in (screenshot, video, trace):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("artifact", encoding="utf-8")
        return {
            "status": "failed",
            "summary": {"total_steps": 1, "passed_steps": 0, "failed_steps": 1},
            "logs": [{"name": "Successful login with evidence", "passed": False, "step_count": 1, "error": "home missing"}],
            "executions": [{"script": str(script), "status": "failed"}],
            "reports": [{"case_name": "Successful login with evidence", "status": "failed", "steps": [{"index": 1, "status": "failed", "action": "click", "message": "home missing"}]}],
            "artifacts": {"screenshots": [str(screenshot)], "videos": [str(video)], "traces": [str(trace)]},
            "post_assertion": {"enabled": True, "status": "failed", "reason": "home page is not visible", "evidence": ["final title Login"]},
            "failure_analysis": {"root_cause": "login button did not navigate", "recommendation": "check target page"},
            "output_file": str(Path(environment["artifact_root"]).parent / "run_result.json"),
        }

    def fake_generate_ui_report(payload, output_dir, prefix):
        report_json = Path(output_dir) / f"{prefix}_report.json"
        report_md = Path(output_dir) / f"{prefix}_report.md"
        report_json.parent.mkdir(parents=True, exist_ok=True)
        report_json.write_text(json.dumps(payload), encoding="utf-8")
        report_md.write_text("# UI Automation Report\n\nAI assertion failed", encoding="utf-8")
        return {
            "summary": {"status": "FAILED", "case_total": 1, "case_passed": 0, "case_failed": 1, "screenshot_total": 1, "video_total": 1, "trace_total": 1},
            "results": {"cases": payload["cases"], "artifact_json": str(report_json), "artifact_md": str(report_md)},
            "logs": "AI assertion failed",
            "json_path": str(report_json),
            "md_path": str(report_md),
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.build_page_object_from_json", fake_build_page_object_from_json)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.plan_ui_case", fake_plan_ui_case)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.compile_case_plan", fake_compile_case_plan)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script", fake_run_script)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", fake_generate_ui_report, raising=False)

    debug_response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/debug")
    assert debug_response.status_code == 201, debug_response.text
    payload = debug_response.json()

    assert captured_page_object_payload["testableElements"][0]["recommendedLocator"]["value"] == "#login"
    assert payload["case_id"] == case_id
    assert payload["status"] == "failed"
    assert payload["artifacts"]["screenshots"]
    assert payload["artifacts"]["videos"]
    assert payload["artifacts"]["traces"]
    assert payload["ai_assertion"]["status"] == "failed"
    assert payload["failure_analysis"]["root_cause"] == "login button did not navigate"
    assert payload["report"]["summary"]["case_failed"] == 1
    assert payload["report"]["artifact_md"].endswith("_report.md")
    assert f"project_{pid}" in payload["script_path"]
    assert f"case_{case_id}" in payload["script_path"]

    run_response = await client.get(f"/api/projects/{pid}/automation/ui/runs/{payload['id']}")
    assert run_response.status_code == 200, run_response.text
    stored = run_response.json()
    assert stored["artifacts"]["screenshots"] == payload["artifacts"]["screenshots"]
    assert stored["ai_assertion"]["reason"] == "home page is not visible"


@pytest.mark.asyncio
async def test_ui_case_debug_self_heals_failed_script_and_marks_pending_review(client, monkeypatch, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiScriptHealing
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)
    plan_path = tmp_path / "test_plan.json"
    script_path = tmp_path / "test_healing_case.py"

    def fake_plan_ui_case(case_name, case_text, assertion_text="", literal_values=False, output_root=None, page_objects_root=None):
        plan_path.write_text(
            json.dumps(
                {
                    "engine": "playwright",
                    "framework": "pytest",
                    "compiler_target": "playwright_pytest_page_object",
                    "case": {"case_name": case_name, "case_key": "healing_case"},
                    "page_objects": [],
                    "steps": [{"step": 1, "type": "runtime", "action": "click", "target": "old login"}],
                    "variables": {},
                    "post_assertion": {"enabled": False},
                    "unresolved_requirements": [],
                    "source": {"output_file": str(plan_path)},
                }
            ),
            encoding="utf-8",
        )
        return json.loads(plan_path.read_text(encoding="utf-8"))

    def fake_compile_case_plan(input_plan_path, strict=False, output_dir=None, environment=None):
        script_path.write_text("print('original script')\n", encoding="utf-8")
        return script_path

    def fake_run_script(script, plan_path=None, environment=None, variables=None, mock_data=None, timeout_seconds=300):
        return {
            "status": "failed",
            "summary": {"total_steps": 1, "passed_steps": 0, "failed_steps": 1},
            "logs": [{"name": "Healing case", "passed": False, "step_count": 1, "error": "Element not found: old login"}],
            "reports": [
                {
                    "case_name": "Healing case",
                    "status": "failed",
                    "steps": [{"index": 1, "action": "click", "status": "failed", "message": "Element not found"}],
                    "final_page_text": "Login",
                    "final_page_html": "<button>Login</button>",
                }
            ],
            "executions": [{"script": str(script), "status": "failed", "error": "Element not found"}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "post_assertion": {"enabled": False},
            "failure_analysis": {"root_cause": "Element not found: old login"},
            "output_file": str(tmp_path / "run_result.json"),
        }

    async def fake_generate_healing_result(db, project_id, context):  # noqa: ANN001
        assert project_id == pid
        assert "original script" in context["script"]["content"]
        return {
            "status": "healed",
            "manual_review_required": True,
            "confidence_score": 0.91,
            "failure_reason": "Element not found: old login",
            "review_message": "脚本已自愈，待人工审核",
            "healed_script_content": "print('healed script')\n",
            "locator_patches": [
                {
                    "element_name": "old login",
                    "old_selector": "#old",
                    "new_selector": "page.getByRole('button', { name: 'Login' })",
                }
            ],
        }

    def fake_generate_ui_report(payload, output_dir, prefix):
        report_json = Path(output_dir) / f"{prefix}_report.json"
        report_md = Path(output_dir) / f"{prefix}_report.md"
        report_json.parent.mkdir(parents=True, exist_ok=True)
        report_json.write_text(json.dumps(payload), encoding="utf-8")
        report_md.write_text("# Healing report", encoding="utf-8")
        return {
            "summary": {"status": "FAILED", "case_total": 1, "case_passed": 0, "case_failed": 1},
            "results": {"cases": payload["cases"], "artifact_json": str(report_json), "artifact_md": str(report_md)},
            "logs": "Healing case",
            "json_path": str(report_json),
            "md_path": str(report_md),
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.plan_ui_case", fake_plan_ui_case)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.compile_case_plan", fake_compile_case_plan)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script", fake_run_script)
    monkeypatch.setattr("app.modules.automation.services.ui_self_healing.generate_healing_result", fake_generate_healing_result)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", fake_generate_ui_report, raising=False)

    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={
            "name": "Healing case",
            "target_url": "https://example.test/login",
            "natural_language": "click login",
            "assertion_text": "home page visible",
        },
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]

    debug_response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/debug")
    assert debug_response.status_code == 201, debug_response.text
    assert debug_response.json()["status"] == "failed"

    detail_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}")
    assert detail_response.status_code == 200, detail_response.text
    detail = detail_response.json()
    assert detail["script_review_status"] == "pending_review"
    assert detail["script_version"] == 1
    assert detail["last_healing_id"]
    assert detail["latest_result"]["healing"]["manual_review_required"] is True
    assert script_path.read_text(encoding="utf-8") == "print('healed script')\n"

    script_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}/script")
    assert script_response.status_code == 200, script_response.text
    assert script_response.json()["script_review_status"] == "pending_review"
    assert script_response.json()["review_message"] == "脚本已自愈，待人工审核"

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiScriptHealing).where(AutomationUiScriptHealing.case_id == case_id))
        record = result.scalars().one()
    assert record.status == "pending_review"
    assert Path(record.backup_script_path).is_file()
    assert Path(record.result_json_path).is_file()


@pytest.mark.asyncio
async def test_ui_case_script_review_confirm_keeps_healed_script(client, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiCase, AutomationUiScriptHealing
    from app.modules.automation.services import ui_self_healing

    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Confirm healed script", "natural_language": "click login"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]
    script_path = tmp_path / "test_confirm_healed.py"
    backup_path = tmp_path / "test_confirm_healed.backup.py"
    result_path = tmp_path / "test_confirm_healed.json"
    script_path.write_text("print('healed script')\n", encoding="utf-8")
    backup_path.write_text("print('original script')\n", encoding="utf-8")
    result_path.write_text("{}", encoding="utf-8")

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))
        case = result.scalars().one()
        case.script_path = str(script_path)
        case.script_review_status = ui_self_healing.REVIEW_PENDING
        case.script_version = 1
        record = AutomationUiScriptHealing(
            project_id=pid,
            case_id=case_id,
            run_id=None,
            status=ui_self_healing.REVIEW_PENDING,
            failure_reason="locator changed",
            original_script_path=str(script_path),
            healed_script_path=str(script_path),
            backup_script_path=str(backup_path),
            result_json_path=str(result_path),
            confidence_score=0.93,
            healing_result={"status": "healed", "manual_review_required": True},
        )
        db.add(record)
        await db.flush()
        case.last_healing_id = record.id
        healing_id = record.id
        await db.commit()

    response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/script-review/confirm")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["script_review_status"] == ui_self_healing.REVIEW_CONFIRMED
    assert payload["last_healing_id"] == healing_id
    assert script_path.read_text(encoding="utf-8") == "print('healed script')\n"

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiScriptHealing).where(AutomationUiScriptHealing.id == healing_id))
        record = result.scalars().one()
    assert record.status == ui_self_healing.REVIEW_CONFIRMED
    assert record.reviewed_at is not None
    assert record.healing_result["manual_review_required"] is False
    assert record.healing_result["review_status"] == ui_self_healing.REVIEW_CONFIRMED


@pytest.mark.asyncio
async def test_ui_case_script_review_reject_restores_backup_script(client, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiCase, AutomationUiScriptHealing
    from app.modules.automation.services import ui_self_healing

    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Reject healed script", "natural_language": "click login"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]
    script_path = tmp_path / "test_reject_healed.py"
    backup_path = tmp_path / "test_reject_healed.backup.py"
    result_path = tmp_path / "test_reject_healed.json"
    script_path.write_text("print('healed script')\n", encoding="utf-8")
    backup_path.write_text("print('original script')\n", encoding="utf-8")
    result_path.write_text("{}", encoding="utf-8")

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))
        case = result.scalars().one()
        case.script_path = str(script_path)
        case.script_review_status = ui_self_healing.REVIEW_PENDING
        case.script_version = 1
        record = AutomationUiScriptHealing(
            project_id=pid,
            case_id=case_id,
            run_id=None,
            status=ui_self_healing.REVIEW_PENDING,
            failure_reason="locator changed",
            original_script_path=str(script_path),
            healed_script_path=str(script_path),
            backup_script_path=str(backup_path),
            result_json_path=str(result_path),
            confidence_score=0.93,
            healing_result={"status": "healed", "manual_review_required": True},
        )
        db.add(record)
        await db.flush()
        case.last_healing_id = record.id
        healing_id = record.id
        await db.commit()

    response = await client.post(f"/api/projects/{pid}/automation/ui/cases/{case_id}/script-review/reject")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["script_review_status"] == ui_self_healing.REVIEW_CONFIRMED
    assert payload["last_healing_id"] == healing_id
    assert script_path.read_text(encoding="utf-8") == "print('original script')\n"

    script_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}/script")
    assert script_response.status_code == 200, script_response.text
    assert script_response.json()["script_review_status"] == ui_self_healing.REVIEW_CONFIRMED
    assert script_response.json()["review_message"] == ""

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiScriptHealing).where(AutomationUiScriptHealing.id == healing_id))
        record = result.scalars().one()
    assert record.status == ui_self_healing.REVIEW_REJECTED
    assert record.reviewed_at is not None
    assert record.healing_result["manual_review_required"] is False
    assert record.healing_result["review_status"] == ui_self_healing.REVIEW_REJECTED


@pytest.mark.asyncio
async def test_ui_test_plan_runs_cases_sequentially_and_generates_skill_report(client, monkeypatch, tmp_path):
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)
    created_case_ids = []
    for name in ["Login first", "Checkout second"]:
        response = await client.post(
            f"/api/projects/{pid}/automation/ui/cases",
            json={"name": name, "natural_language": name, "assertion_text": "passed"},
        )
        assert response.status_code == 201, response.text
        created_case_ids.append(response.json()["id"])

    from app.db import session as db_session
    from app.db.models import AutomationUiCase
    async with db_session.SessionLocal() as db:
        for case_id in created_case_ids:
            case = await db.get(AutomationUiCase, case_id)
            script_path = tmp_path / f"test_{case.name.lower().replace(' ', '_')}.py"
            script_path.write_text("def test_placeholder():\n    assert True\n", encoding="utf-8")
            case.status = "passed"
            case.latest_result = {"status": "passed", "run_id": 9000 + case_id, "marker": "debug-result"}
            case.script_review_status = "confirmed"
            case.script_path = str(script_path)
        await db.commit()

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "Sequential UI plan", "case_ids": created_case_ids, "environment": "chromium"},
    )
    assert plan_response.status_code == 201, plan_response.text
    plan_id = plan_response.json()["id"]
    cases_before_run = (await client.get(f"/api/projects/{pid}/automation/ui/cases")).json()

    execution_order = []

    def fake_plan_ui_case(case_name, case_text, assertion_text="", literal_values=False, output_root=None, page_objects_root=None):
        case_key = case_name.lower().replace(" ", "_")
        plan_path = Path(output_root) / case_key / "test_plan.json"
        plan_path.parent.mkdir(parents=True, exist_ok=True)
        plan = {
            "engine": "playwright",
            "framework": "pytest",
            "compiler_target": "playwright_pytest_page_object",
            "case": {"case_name": case_name, "case_key": case_key},
            "page_objects": [],
            "steps": [{"step": 1, "type": "runtime", "action": "screenshot"}],
            "variables": {},
            "post_assertion": {"enabled": True, "assertion_description": assertion_text},
            "unresolved_requirements": [],
            "source": {"output_file": str(plan_path)},
        }
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        return plan

    def fake_compile_case_plan(input_plan_path, strict=False, output_dir=None, environment=None):
        script_path = Path(output_dir) / f"test_{Path(input_plan_path).parent.name}.py"
        script_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text("def test_placeholder():\n    assert True\n", encoding="utf-8")
        return script_path

    def fake_run_script(script, plan_path=None, environment=None, variables=None, mock_data=None, timeout_seconds=300):
        execution_order.append(Path(script).stem.replace("test_", "").replace("_", " ").title())
        return {
            "status": "passed",
            "summary": {"total_steps": 1, "passed_steps": 1, "failed_steps": 0},
            "logs": [{"name": Path(script).stem, "passed": True, "step_count": 1}],
            "executions": [{"script": str(script), "status": "passed"}],
            "reports": [{"case_name": Path(script).stem, "status": "passed", "steps": [{"index": 1, "status": "passed"}]}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "post_assertion": {"enabled": True, "status": "skipped", "reason": "no AI model config found"},
            "output_file": str(Path(environment["artifact_root"]).parent / "run_result.json"),
        }

    def fake_generate_ui_report(payload, output_dir, prefix):
        assert payload["selected_case_ids"] == created_case_ids
        assert [case["case_id"] for case in payload["cases"]] == created_case_ids
        report_md = Path(output_dir) / f"{prefix}_report.md"
        report_json = Path(output_dir) / f"{prefix}_report.json"
        report_md.parent.mkdir(parents=True, exist_ok=True)
        report_md.write_text("# Sequential UI Report", encoding="utf-8")
        report_json.write_text(json.dumps(payload), encoding="utf-8")
        return {
            "summary": {"status": "PASSED", "case_total": 2, "case_passed": 2, "case_failed": 0},
            "results": {"cases": payload["cases"], "artifact_json": str(report_json), "artifact_md": str(report_md)},
            "logs": "Login first\nCheckout second",
            "json_path": str(report_json),
            "md_path": str(report_md),
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.plan_ui_case", fake_plan_ui_case)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.compile_case_plan", fake_compile_case_plan)
    async def fake_run_script_tracked(context, script, plan_path=None, environment=None, variables=None, mock_data=None, timeout_seconds=300):
        return fake_run_script(script, plan_path, environment, variables, mock_data, timeout_seconds)

    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script", fake_run_script)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script_tracked", fake_run_script_tracked)
    async def fake_generate_ui_report_tracked(context, payload, output_dir, prefix="ui_test_report"):
        return fake_generate_ui_report(payload, output_dir, prefix)

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", fake_generate_ui_report, raising=False)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report_tracked", fake_generate_ui_report_tracked)

    run_response = await client.post(f"/api/projects/{pid}/automation/ui/test-plans/{plan_id}/run")
    assert run_response.status_code == 201, run_response.text
    payload = run_response.json()

    assert execution_order == ["Login First", "Checkout Second"]
    assert payload["status"] == "passed"
    assert payload["summary"]["case_total"] == 2
    assert payload["report"]["summary"]["case_passed"] == 2
    assert payload["report"]["artifact_md"].endswith("_report.md")
    assert [item["case_id"] for item in payload["logs"]] == created_case_ids

    cases_after_run = (await client.get(f"/api/projects/{pid}/automation/ui/cases")).json()
    assert [(item["id"], item["status"], item.get("latest_result")) for item in cases_after_run] == [
        (item["id"], item["status"], item.get("latest_result")) for item in cases_before_run
    ]

    repeat_response = await client.post(f"/api/projects/{pid}/automation/ui/test-plans/{plan_id}/run")
    assert repeat_response.status_code == 201, repeat_response.text
    assert repeat_response.json()["status"] == "passed"


@pytest.mark.asyncio
async def test_delete_ui_report_preserves_run_cleans_files_and_is_project_scoped(client):
    from app.db import session as db_session
    from app.db.models import AutomationUiReport, AutomationUiRun, AutomationUiTestPlan
    from app.modules.automation.services import ui_artifacts

    pid = await _create_project(client)
    other_response = await client.post("/api/projects", json={"name": "Other UI Project"})
    assert other_response.status_code == 201, other_response.text
    other_pid = other_response.json()["id"]

    async with db_session.SessionLocal() as db:
        plan = AutomationUiTestPlan(project_id=pid, name="UI delete plan", case_ids=[], case_bindings=[])
        db.add(plan)
        await db.flush()
        run = AutomationUiRun(project_id=pid, plan_id=plan.id, status="passed", summary={"total": 1}, logs=[])
        db.add(run)
        await db.flush()
        report_dir = ui_artifacts.run_report_root(pid, run.id)
        report_dir.mkdir(parents=True, exist_ok=True)
        json_path = report_dir / "report.json"
        md_path = report_dir / "report.md"
        json_path.write_text('{"report": {"status": "passed"}}', encoding="utf-8")
        md_path.write_text("# UI Report", encoding="utf-8")
        report = AutomationUiReport(
            project_id=pid,
            plan_id=plan.id,
            run_id=run.id,
            title="UI 删除测试报告",
            content="# UI Report",
            summary={"total": 1},
            artifact_json_path=str(json_path),
            artifact_md_path=str(md_path),
        )
        db.add(report)
        await db.commit()
        run_id = run.id
        report_id = report.id

    cross_project_detail = await client.get(
        f"/api/projects/{other_pid}/automation/ui/reports/{report_id}"
    )
    assert cross_project_detail.status_code == 404, cross_project_detail.text

    owner_detail = await client.get(
        f"/api/projects/{pid}/automation/ui/reports/{report_id}"
    )
    assert owner_detail.status_code == 200, owner_detail.text
    assert owner_detail.json()["content"] == "# UI Report"

    cross_project = await client.delete(
        f"/api/projects/{other_pid}/automation/ui/reports/{report_id}"
    )
    assert cross_project.status_code == 404, cross_project.text

    delete_response = await client.delete(
        f"/api/projects/{pid}/automation/ui/reports/{report_id}"
    )
    assert delete_response.status_code == 204, delete_response.text
    assert (await client.get(f"/api/projects/{pid}/automation/ui/reports")).json() == []
    assert not json_path.exists()
    assert not md_path.exists()

    run_response = await client.get(f"/api/projects/{pid}/automation/ui/runs/{run_id}")
    assert run_response.status_code == 200, run_response.text
    assert run_response.json()["id"] == run_id
    assert run_response.json()["report"] is None


def test_ui_runtime_step_succeeds_when_evidence_screenshot_times_out(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class FakePage:
        url = "https://example.test/login"

        def __init__(self):
            self.goto_calls = []

        def goto(self, target, wait_until=None, timeout=None):
            self.goto_calls.append((target, wait_until, timeout))

        def screenshot(self, **kwargs):
            raise RuntimeError("font screenshot timeout")

    environment = RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "screenshot_on_step": True,
        "screenshot_on_failure": True,
    })
    runtime = AutomationRuntime(environment, case_name="login")
    runtime.page = FakePage()

    runtime.run_step(1, "navigate", "open login", value="https://example.test/login")

    assert runtime.page.goto_calls == [("https://example.test/login", "domcontentloaded", 30000)]
    assert runtime.artifacts.steps[-1].status == "passed"
    assert runtime.artifacts.steps[-1].screenshot == ""


def test_ui_runtime_waits_for_expected_url_instead_of_fixed_sleep(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def __init__(self):
            self.wait_for_url_calls = []

        def wait_for_url(self, target, timeout=None, wait_until=None):
            self.wait_for_url_calls.append((target, timeout, wait_until))
            self.url = "https://www.cybotstar.cn/agentStore"

    environment = RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "timeout_ms": 10000,
    })
    runtime = AutomationRuntime(environment, case_name="login")
    runtime.page = FakePage()

    runtime.run_step(7, "waitForURL", "wait for login redirect", value="**/agentStore**")

    assert runtime.page.wait_for_url_calls == [("**/agentStore**", 30000, "domcontentloaded")]
    assert runtime.artifacts.steps[-1].status == "passed"


def test_ui_runtime_preserves_action_error_when_failure_screenshot_times_out(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement

    class FakePage:
        url = "https://example.test/login"

        def screenshot(self, **kwargs):
            raise RuntimeError("font screenshot timeout")

    class FakeLocator:
        def click(self, force=False):
            raise ValueError("business action failed")

    environment = RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "screenshot_on_failure": True,
    })
    runtime = AutomationRuntime(environment, case_name="login")
    runtime.page = FakePage()
    runtime.locator_for = lambda _element: FakeLocator()

    with pytest.raises(ValueError, match="business action failed"):
        runtime.run_step(1, "click", "click login", element=UIElement(name="login_button"))

    assert runtime.artifacts.steps[-1].status == "failed"
    assert runtime.artifacts.steps[-1].message == "business action failed"
    assert runtime.artifacts.steps[-1].screenshot == ""


def test_ui_runtime_check_falls_back_to_click_for_clickable_protocol_element(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement

    class FakeLocator:
        def __init__(self):
            self.clicked = False

        def check(self, force=False):
            raise RuntimeError("not a checkbox")

        def click(self, force=False):
            self.clicked = True

    environment = RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
    })
    runtime = AutomationRuntime(environment, case_name="login")
    runtime.page = type("Page", (), {"url": "https://example.test/login"})()
    locator = FakeLocator()
    runtime.locator_for = lambda _element: locator

    runtime.run_step(5, "check", "accept agreement", element=UIElement(name="agreement"))

    assert locator.clicked is True
    assert runtime.artifacts.steps[-1].status == "passed"


def test_ui_runtime_exit_does_not_mask_original_error_when_screenshot_times_out(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class FakePage:
        url = "https://example.test/login"

        def screenshot(self, **kwargs):
            raise RuntimeError("font screenshot timeout")

    environment = RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "screenshot_on_failure": True,
    })
    runtime = AutomationRuntime(environment, case_name="login")
    runtime.page = FakePage()
    runtime.started_at = 1.0

    result = runtime.__exit__(ValueError, ValueError("business action failed"), None)

    assert result is False
    assert list((tmp_path / "reports").glob("*.json"))




def test_page_object_builder_uses_locator_candidates_as_backups():
    import importlib.util

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("page_object_builder_locator_candidates", script_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)

    elements = builder.normalize_elements({
        "testableElements": [{
            "name": "\u81ea\u4e3b\u89c4\u5212 Agent",
            "tag": "div",
            "action": "click",
            "recommendedLocator": {
                "strategy": "playwright",
                "value": "page.getByText('\\u81ea\\u4e3b\\u89c4\\u5212 Agent', { exact: true })",
            },
            "locatorCandidates": [
                {"strategy": "playwright", "value": "page.getByText('\\u81ea\\u4e3b\\u89c4\\u5212 Agent', { exact: true })"},
                {"strategy": "playwright", "value": "page.locator('ul > li:nth-of-type(1) .agent-title')"},
            ],
        }]
    }, "workbench")

    assert elements[0]["backup_locators"] == [{
        "strategy": "playwright",
        "value": "page.locator('ul > li:nth-of-type(1) .agent-title')",
    }]

def test_page_object_builder_targets_editable_descendant_for_rich_text_container():
    import importlib.util

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("page_object_builder_rich_text", script_path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)

    elements = builder.normalize_elements({
        "testableElements": [{
            "tag": "div",
            "className": "mentions-editor-wrap",
            "text": "Agent description",
            "action": "fill",
            "recommendedLocator": "div.mentions-editor-wrap",
            "isEditorContainer": True,
            "editableDescendantCount": 1,
            "editableDescendant": {
                "tag": "div",
                "className": "ProseMirror",
                "role": "textbox",
                "contentEditable": "true",
                "isContentEditable": True,
                "ariaLabel": "Agent description",
            },
        }]
    }, "agent_editor")

    assert len(elements) == 1
    assert elements[0]["element_type"] == "INPUT"
    assert elements[0]["action_type"] == "fill"
    assert elements[0]["locator_strategy"] == "css"
    assert elements[0]["locator_value"] == '[aria-label="Agent description"]'
    assert elements[0]["source"]["isContentEditable"] is True


def test_ui_runtime_rejects_element_from_wrong_page_state(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment, UIElement

    class FakePage:
        url = "https://example.test/workbench"

        def title(self):
            return "Workbench"

        def locator(self, value):
            raise AssertionError(f"locator should not be built on the wrong page: {value}")

    runtime = AutomationRuntime(RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
    }), case_name="page state")
    runtime.page = FakePage()
    runtime.register_page_state(
        "agent_editor",
        page_name="Agent editor",
        url_pattern="**/agent/*/edit",
    )

    with pytest.raises(AssertionError, match="Agent editor") as exc_info:
        runtime.locator_for(UIElement.from_mapping({
            "name": "description",
            "page": "agent_editor",
            "locators": [{"strategy": "css", "value": "[contenteditable='true']"}],
        }))

    assert "https://example.test/workbench" in str(exc_info.value)
    assert "**/agent/*/edit" in str(exc_info.value)


def test_ui_runtime_waits_for_registered_page_ready_locator(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment, UIElement

    calls = []

    class FakeLocator:
        def count(self):
            return 1

        def is_visible(self):
            return True

        def wait_for(self, state=None, timeout=None):
            calls.append((state, timeout))

    class FakePage:
        url = "https://example.test/agent/42/edit"

        def title(self):
            return "Agent editor"

        def locator(self, value):
            calls.append(("locator", value))
            return FakeLocator()

    runtime = AutomationRuntime(RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "timeout_ms": 8000,
    }), case_name="page ready")
    runtime.page = FakePage()
    runtime.register_page_state(
        "agent_editor",
        page_name="Agent editor",
        url_pattern="**/agent/*/edit",
        ready_locators=[{"strategy": "css", "value": "[data-testid='agent-editor']"}],
        ready_timeout_ms=12000,
    )

    locator = runtime.locator_for(UIElement.from_mapping({
        "name": "description",
        "page": "agent_editor",
        "locators": [{"strategy": "css", "value": "[contenteditable='true']"}],
    }))

    assert isinstance(locator, FakeLocator)
    assert ("locator", "[data-testid='agent-editor']") in calls
    assert ("visible", 12000) in calls


def test_ui_runtime_preserves_exact_playwright_locator_option(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    calls = []

    class FakePage:
        def get_by_role(self, role, **kwargs):
            calls.append(("role", role, kwargs))
            return object()

        def get_by_text(self, text, **kwargs):
            calls.append(("text", text, kwargs))
            return object()

    runtime = AutomationRuntime(RuntimeEnvironment.from_mapping({
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
    }), case_name="exact locator")
    runtime.page = FakePage()

    runtime._build_playwright_locator("page.getByRole('button', { name: '\u521b\u5efa', exact: true })")
    runtime._build_playwright_locator("page.getByText('\u5b8c\u6210', { exact: true })")

    assert calls == [
        ("role", "button", {"name": "\u521b\u5efa", "exact": True}),
        ("text", "\u5b8c\u6210", {"exact": True}),
    ]

def test_ui_runtime_environment_maps_controlled_captcha_settings():
    from app.modules.automation.framework import RuntimeEnvironment

    environment = RuntimeEnvironment.from_mapping({
        "name": "pre",
        "captcha": {"mode": "ddddocr", "max_attempts": 9},
    })

    assert environment.captcha_mode == "ddddocr"
    assert environment.captcha_max_attempts == 4


def test_ui_runtime_solves_captcha_and_fills_input(monkeypatch, tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement
    from app.modules.automation.services import ui_captcha

    class FakePolicy:
        max_attempts = 2

        def assert_allowed(self, environment_name, page_url, requested_mode):
            assert environment_name == "pre"
            assert page_url == "https://saibotan-pre.100credit.cn/login"
            assert requested_mode == "ddddocr"

    class FakeImageLocator:
        def screenshot(self, type="png"):
            assert type == "png"
            return b"captcha-image"

    class FakeInputLocator:
        def __init__(self):
            self.value = ""

        def fill(self, value):
            self.value = value

    environment = RuntimeEnvironment.from_mapping({
        "name": "pre",
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "captcha": {"mode": "ddddocr", "max_attempts": 2},
    })
    runtime = AutomationRuntime(environment, case_name="验证码登录")
    runtime.page = type("Page", (), {"url": "https://saibotan-pre.100credit.cn/login"})()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    runtime.locator_for = lambda element: image_locator if element is image_element else input_locator

    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(ui_captcha, "recognize_captcha", lambda image_bytes, max_attempts=2: "A12B")

    result = runtime.solve_captcha(
        3,
        "识别并填写图形验证码",
        image_element=image_element,
        input_element=input_element,
    )

    assert result == "A12B"
    assert input_locator.value == "A12B"
    assert runtime.artifacts.steps[-1].action == "captcha"
    assert runtime.artifacts.steps[-1].status == "passed"


def test_ui_runtime_refreshes_captcha_and_retries_login(monkeypatch, tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement
    from app.modules.automation.services import ui_captcha

    class FakePolicy:
        max_attempts = 2

        def assert_allowed(self, environment_name, page_url, requested_mode):
            return None

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def __init__(self):
            self.wait_calls = 0
            self.sleep_calls = []

        def wait_for_url(self, target, timeout=None, wait_until=None):
            self.wait_calls += 1
            if self.wait_calls == 1:
                raise RuntimeError("captcha rejected")
            self.url = "https://www.cybotstar.cn/agentStore"

        def wait_for_timeout(self, timeout):
            self.sleep_calls.append(timeout)

    class FakeImageLocator:
        def __init__(self):
            self.screenshots = [b"first-image", b"second-image"]
            self.clicks = 0

        def screenshot(self, type="png"):
            return self.screenshots.pop(0)

        def click(self, force=False):
            self.clicks += 1

    class FakeInputLocator:
        def __init__(self):
            self.values = []

        def fill(self, value):
            self.values.append(value)

    class FakeLoginLocator:
        def __init__(self):
            self.clicks = 0

        def click(self, force=False):
            self.clicks += 1

    environment = RuntimeEnvironment.from_mapping({
        "name": "local",
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "captcha": {"mode": "ddddocr", "max_attempts": 2},
    })
    runtime = AutomationRuntime(environment, case_name="captcha login")
    runtime.page = FakePage()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    login_element = UIElement(name="login_button")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    login_locator = FakeLoginLocator()

    def locator_for(element):
        if element is image_element:
            return image_locator
        if element is input_element:
            return input_locator
        return login_locator

    runtime.locator_for = locator_for
    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(
        ui_captcha,
        "recognize_captcha",
        lambda image_bytes, max_attempts=1: "BAD1" if image_bytes == b"first-image" else "GOOD2",
    )

    runtime.solve_captcha(
        4,
        "solve captcha",
        image_element=image_element,
        input_element=input_element,
    )
    runtime.run_step(
        6,
        "captchaLogin",
        "submit login and retry captcha",
        element=login_element,
        value="**/agentStore**",
    )

    assert input_locator.values == ["BAD1", "GOOD2"]
    assert image_locator.clicks == 1
    assert login_locator.clicks == 2
    assert runtime.page.wait_calls == 2
    assert runtime.page.url.endswith("/agentStore")
    assert runtime.artifacts.steps[-1].status == "passed"



def test_ui_runtime_retries_captcha_when_wildcard_login_does_not_navigate(monkeypatch, tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement
    from app.modules.automation.services import ui_captcha

    class FakePolicy:
        max_attempts = 2

        def assert_allowed(self, environment_name, page_url, requested_mode):
            return None

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def __init__(self):
            self.wait_calls = 0
            self.sleep_calls = []

        def wait_for_timeout(self, timeout):
            self.sleep_calls.append(timeout)

    class FakeImageLocator:
        def __init__(self):
            self.clicks = 0
            self.images = [b"first", b"second"]

        def screenshot(self, type="png"):
            return self.images.pop(0)

        def click(self, force=False):
            self.clicks += 1

    class FakeInputLocator:
        def __init__(self):
            self.values = []

        def fill(self, value):
            self.values.append(value)

    class FakeLoginLocator:
        def __init__(self, page):
            self.page = page
            self.clicks = 0

        def click(self, force=False):
            self.clicks += 1
            if self.clicks == 2:
                self.page.url = "https://www.cybotstar.cn/workbench"

    environment = RuntimeEnvironment.from_mapping({
        "name": "local",
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "captcha": {"mode": "ddddocr", "max_attempts": 2},
    })
    runtime = AutomationRuntime(environment, case_name="captcha wildcard")
    runtime.page = FakePage()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    login_element = UIElement(name="login_button")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    login_locator = FakeLoginLocator(runtime.page)

    def locator_for(element):
        if element is image_element:
            return image_locator
        if element is input_element:
            return input_locator
        return login_locator

    runtime.locator_for = locator_for
    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(ui_captcha, "recognize_captcha", lambda image_bytes, max_attempts=1: "A1" if image_bytes == b"first" else "B2")

    runtime.solve_captcha(1, "solve captcha", image_element=image_element, input_element=input_element)
    runtime.run_step(2, "captchaLogin", "submit captcha login", element=login_element, value="**")

    assert input_locator.values == ["A1", "B2"]
    assert image_locator.clicks == 1




def test_ui_runtime_waits_for_delayed_wildcard_login_navigation(monkeypatch, tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement
    from app.modules.automation.services import ui_captcha

    class FakePolicy:
        max_attempts = 2

        def assert_allowed(self, environment_name, page_url, requested_mode):
            return None

    class FakePage:
        url = "https://www.cybotstar.cn/login"

        def __init__(self):
            self.sleep_calls = 0

        def wait_for_timeout(self, timeout):
            self.sleep_calls += 1
            if self.sleep_calls == 3:
                self.url = "https://www.cybotstar.cn/workbench"

    class FakeImageLocator:
        def __init__(self):
            self.clicks = 0

        def screenshot(self, type="png"):
            return b"captcha"

        def click(self, force=False):
            self.clicks += 1

    class FakeInputLocator:
        def fill(self, value):
            return None

    class FakeLoginLocator:
        def __init__(self):
            self.clicks = 0

        def click(self, force=False):
            self.clicks += 1

    environment = RuntimeEnvironment.from_mapping({
        "name": "local",
        "timeout_ms": 3000,
        "artifact_root": str(tmp_path / "artifacts"),
        "report_root": str(tmp_path / "reports"),
        "captcha": {"mode": "ddddocr", "max_attempts": 2},
    })
    runtime = AutomationRuntime(environment, case_name="delayed login")
    runtime.page = FakePage()
    image_element = UIElement(name="captcha_image")
    input_element = UIElement(name="captcha_input")
    login_element = UIElement(name="login_button")
    image_locator = FakeImageLocator()
    input_locator = FakeInputLocator()
    login_locator = FakeLoginLocator()

    runtime.locator_for = lambda element: image_locator if element is image_element else input_locator if element is input_element else login_locator
    monkeypatch.setattr(ui_captcha.CaptchaPolicy, "from_environment", classmethod(lambda cls: FakePolicy()))
    monkeypatch.setattr(ui_captcha, "recognize_captcha", lambda image_bytes, max_attempts=1: "A1")

    runtime.solve_captcha(1, "captcha", image_element=image_element, input_element=input_element)
    runtime.run_step(2, "captchaLogin", "login", element=login_element, value="**")

    assert login_locator.clicks == 1
    assert image_locator.clicks == 0
    assert runtime.page.url.endswith("/workbench")

def test_ui_planner_matches_confirm_and_determine_as_same_button(tmp_path):
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_confirm_alias", script_path)
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    assert planner.normalize_semantic_text("\u786e\u5b9a") == planner.normalize_semantic_text("\u786e\u8ba4")

def test_ui_planner_does_not_build_url_from_non_url_page_name(tmp_path):
    import importlib.util
    import json
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_url_guard", script_path)
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page_root = tmp_path / "page_objects"
    page_root.mkdir()
    (page_root / "manifest.json").write_text(json.dumps({"pages": [
        {"page_key": "login", "page_name": "???", "class_name": "LoginPage", "url_pattern": "???", "files": {}}
    ]}, ensure_ascii=False), encoding="utf-8")

    assert planner._is_url_like("???") is False

def test_ui_page_object_compiler_renders_simple_captcha_runtime_call(tmp_path):
    from app.modules.automation.framework.compiler import PageObjectPlanCompiler

    page_file = tmp_path / "login_page.py"
    page_file.write_text("class LoginPage:\n    pass\n", encoding="utf-8")
    plan = {
        "engine": "playwright",
        "framework": "pytest",
        "compiler_target": "playwright_pytest_page_object",
        "case": {"case_name": "验证码登录", "case_key": "captcha_login"},
        "runtime": {"name": "pre", "captcha": {"mode": "ddddocr", "max_attempts": 2}},
        "page_objects": [{
            "page_key": "login",
            "class_name": "LoginPage",
            "import_path": "login_page",
            "file": str(page_file),
        }],
        "steps": [{
            "step": 1,
            "type": "captcha",
            "page": "LoginPage",
            "page_key": "login",
            "image_element": "captcha_image",
            "input_element": "captcha_input",
            "description": "识别并填写图形验证码",
        }],
        "variables": {},
        "post_assertion": {},
        "unresolved_requirements": [],
    }

    script = PageObjectPlanCompiler(strict=True).render_pytest(plan)

    assert "runtime.solve_captcha(" in script
    assert "image_element=login_page.captcha_image" in script
    assert "input_element=login_page.captcha_input" in script
    assert "selector=" not in script
    assert "ddddocr.DdddOcr" not in script



def test_ui_page_object_compiler_skips_login_prefix_when_reusing_auth_state(tmp_path):
    from app.modules.automation.framework.compiler import PageObjectPlanCompiler

    page_file = tmp_path / "login_page.py"
    page_file.write_text("class LoginPage:\n    pass\n", encoding="utf-8")
    plan = {
        "engine": "playwright",
        "framework": "pytest",
        "compiler_target": "playwright_pytest_page_object",
        "case": {"case_name": "Authenticated business flow", "case_key": "authenticated_business"},
        "runtime": {},
        "page_objects": [{
            "page_key": "login",
            "class_name": "LoginPage",
            "import_path": "login_page",
            "file": str(page_file),
        }],
        "steps": [
            {"step": 1, "type": "runtime", "action": "navigate", "target": "https://example.test/login"},
            {"step": 2, "type": "element", "page_key": "login", "action": "fill", "element": "username_input"},
            {"step": 3, "type": "element", "page_key": "login", "action": "captchaLogin", "element": "login_button", "value": "**"},
            {"step": 4, "type": "runtime", "action": "wait", "value": 1000},
            {"step": 5, "type": "element", "page_key": "login", "action": "click", "element": "business_button"},
        ],
        "variables": {},
        "post_assertion": {},
        "unresolved_requirements": [],
    }

    script = PageObjectPlanCompiler(strict=True).render_pytest(plan)

    assert 'if environment.auth_mode == "reuse_if_available" and environment.storage_state:' in script
    assert "value=environment.auth_target_url" in script
    assert "            runtime.run_step(1, 'navigate'" in script
    assert "        runtime.run_step(5, 'click'" in script


def test_ui_planner_generates_captcha_login_with_success_url():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_captcha_login", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="login",
        page_name="Login",
        class_name="LoginPage",
        elements=[
            {"name": "username_input", "element_type": "INPUT"},
            {"name": "password_input", "element_type": "INPUT"},
            {"name": "captcha_image", "element_type": "IMAGE"},
            {"name": "captcha_input", "element_type": "INPUT"},
            {"name": "login_button", "element_type": "BUTTON"},
        ],
    )
    steps = []
    unresolved = []

    added = planner.add_captcha_login_steps(
        steps,
        unresolved,
        page,
        {"username": {"value": "user"}, "password": {"value": "secret"}},
        False,
        success_url_pattern="**/agentStore**",
    )

    assert added is True
    assert unresolved == []
    assert steps[-1]["action"] == "captchaLogin"
    assert steps[-1]["value"] == "**/agentStore**"


def test_ui_planner_extracts_password_from_input_box_sentence():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_password_sentence", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    assert planner.extract_password('在"密码"输入框中输入 "Example@123"') == "Example@123"

def test_ui_planner_generates_ordered_captcha_login_steps(tmp_path):
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "automation"
        / "skills"
        / "ui"
        / "ui-test-case-planner"
        / "scripts"
        / "plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_captcha", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page_root = tmp_path / "page_objects"
    login_page = page_root / "login"
    login_page.mkdir(parents=True)
    elements = [
        {"name": "username_input", "display_name": "账号输入框", "description": "输入账号", "element_type": "INPUT", "action_type": "fill", "locator_strategy": "css", "locator_value": "#username"},
        {"name": "password_input", "display_name": "密码输入框", "description": "输入密码", "element_type": "INPUT", "action_type": "fill", "locator_strategy": "css", "locator_value": "#password"},
        {"name": "captcha_image", "display_name": "图形验证码图片", "description": "验证码图片", "element_type": "IMAGE", "action_type": "screenshot", "locator_strategy": "css", "locator_value": "#captcha-image"},
        {"name": "captcha_input", "display_name": "图形验证码输入框", "description": "输入验证码", "element_type": "INPUT", "action_type": "fill", "locator_strategy": "css", "locator_value": "#captcha"},
        {"name": "login_button", "display_name": "登录按钮", "description": "提交登录", "element_type": "BUTTON", "action_type": "click", "locator_strategy": "css", "locator_value": "#login"},
    ]
    db_payload = {
        "page_object": {"page_key": "login", "page_name": "登录页", "class_name": "LoginPage", "url_pattern": "login"},
        "elements": elements,
        "public_methods": [],
    }
    (login_page / "db_payload.json").write_text(json.dumps(db_payload, ensure_ascii=False), encoding="utf-8")
    (login_page / "elements.json").write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
    (login_page / "login_page.py").write_text("class LoginPage:\n    pass\n", encoding="utf-8")

    plan = planner.build_plan(
        case_name="验证码登录",
        natural_language="使用账号 demo 密码 secret，需要识别图形验证码后点击登录按钮",
        assertion="登录成功进入首页",
        page_object_root=page_root,
        output_root=None,
        prefer_variables=False,
    )

    relevant_steps = [step for step in plan["steps"] if step.get("type") in {"element", "captcha"}]
    assert [step.get("action") or step.get("type") for step in relevant_steps] == ["fill", "fill", "captcha", "captchaLogin"]
    assert relevant_steps[0]["element"] == "username_input"
    assert relevant_steps[1]["element"] == "password_input"
    assert relevant_steps[2]["image_element"] == "captcha_image"
    assert relevant_steps[2]["input_element"] == "captcha_input"
    assert relevant_steps[3]["element"] == "login_button"
    assert plan["runtime"]["captcha"]["mode"] == "ddddocr"
    assert plan["runtime"]["captcha"]["max_attempts"] == 4
    assert plan["runtime"]["headless"] is True


def test_ui_planner_recognizes_collector_captcha_element_name(tmp_path):
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_collector_captcha", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page_root = tmp_path / "page_objects"
    login_page = page_root / "login"
    login_page.mkdir(parents=True)
    elements = [
        {"name": "username_input", "display_name": "账号输入框", "element_type": "INPUT", "locator_value": "#username"},
        {"name": "password_input", "display_name": "密码输入框", "element_type": "INPUT", "locator_value": "#password"},
        {"name": "captcha_element", "display_name": "验证码", "description": "验证码", "element_type": "IMAGE", "locator_value": "#captcha-image"},
        {"name": "captcha_input", "display_name": "请输入图形验证码", "element_type": "INPUT", "locator_value": "#captcha"},
        {"name": "login_button", "display_name": "登录按钮", "element_type": "BUTTON", "locator_value": "#login"},
    ]
    payload = {
        "page_object": {"page_key": "login", "page_name": "登录页", "class_name": "LoginPage", "url_pattern": "login"},
        "elements": elements,
        "public_methods": [],
    }
    (login_page / "db_payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    (login_page / "elements.json").write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
    (login_page / "login_page.py").write_text("class LoginPage:\n    pass\n", encoding="utf-8")

    plan = planner.build_plan(
        case_name="验证码登录",
        natural_language="输入账号 demo 和密码 secret，识别验证码图片并输入验证码，然后点击登录按钮",
        assertion="登录成功",
        page_object_root=page_root,
        output_root=None,
        prefer_variables=False,
    )

    captcha_step = next(step for step in plan["steps"] if step.get("type") == "captcha")
    assert captcha_step["image_element"] == "captcha_element"
    assert captcha_step["input_element"] == "captcha_input"
    assert plan["unresolved_requirements"] == []


def test_ui_planner_places_agreement_before_login_submit(tmp_path):
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_agreement", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page_root = tmp_path / "page_objects"
    login_page = page_root / "login"
    login_page.mkdir(parents=True)
    elements = [
        {"name": "username_input", "display_name": "账号输入框", "description": "输入账号", "element_type": "INPUT", "action_type": "fill", "locator_value": "#username"},
        {"name": "password_input", "display_name": "密码输入框", "description": "输入密码", "element_type": "INPUT", "action_type": "fill", "locator_value": "#password"},
        {"name": "captcha_image", "display_name": "验证码图片", "description": "验证码图片", "element_type": "IMAGE", "action_type": "screenshot", "locator_value": "#captcha-image"},
        {"name": "captcha_input", "display_name": "验证码输入框", "description": "输入验证码", "element_type": "INPUT", "action_type": "fill", "locator_value": "#captcha"},
        {"name": "agreement_checkbox", "display_name": "同意用户协议", "description": "勾选用户协议", "element_type": "CHECKBOX", "action_type": "check", "locator_value": "#agreement"},
        {"name": "login_button", "display_name": "登录按钮", "description": "提交登录", "element_type": "BUTTON", "action_type": "click", "locator_value": "#login"},
    ]
    payload = {
        "page_object": {"page_key": "login", "page_name": "登录页", "class_name": "LoginPage", "url_pattern": "login"},
        "elements": elements,
        "public_methods": [],
    }
    (login_page / "db_payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    (login_page / "elements.json").write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
    (login_page / "login_page.py").write_text("class LoginPage:\n    pass\n", encoding="utf-8")

    plan = planner.build_plan(
        case_name="登录",
        natural_language="输入账号和密码并识别验证码\n点击我已阅读并同意前面的勾选框\n点击登录",
        assertion="",
        page_object_root=page_root,
        output_root=None,
        prefer_variables=False,
    )

    relevant = [step for step in plan["steps"] if step.get("type") in {"element", "captcha"}]
    assert [step.get("action") or step.get("type") for step in relevant] == ["fill", "fill", "captcha", "check", "captchaLogin"]


def test_ui_planner_handles_agreement_modal_before_captcha_login():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_agreement_modal", script_path)
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="login",
        page_name="Login",
        class_name="LoginPage",
        elements=[
            {"name": "username_input", "element_type": "INPUT"},
            {"name": "password_input", "element_type": "INPUT"},
            {"name": "captcha_image", "element_type": "IMAGE"},
            {"name": "captcha_input", "element_type": "INPUT"},
            {"name": "login_button", "display_name": "\u767b\u5f55", "element_type": "BUTTON"},
            {"name": "continue_button", "display_name": "\u540c\u610f\u5e76\u7ee7\u7eed", "element_type": "BUTTON"},
        ],
    )
    steps = []
    unresolved = []

    added = planner.add_captcha_login_steps(
        steps,
        unresolved,
        page,
        {"username": {"value": "user"}, "password": {"value": "secret"}},
        False,
        include_agreement=True,
        agreement_after_submit=True,
    )

    relevant = [step for step in steps if step.get("type") in {"element", "captcha"}]
    assert added is True
    assert unresolved == []
    assert [step.get("action") or step.get("type") for step in relevant] == [
        "fill", "fill", "captcha", "click", "click", "captchaLogin"
    ]
    assert relevant[3]["element"] == "login_button"
    assert relevant[4]["element"] == "continue_button"

def test_ui_self_healing_prompt_preserves_controlled_captcha_runtime():
    from app.modules.automation.services import ui_self_healing

    prompt = ui_self_healing._healing_system_prompt()

    assert "runtime.solve_captcha" in prompt
    assert "Do not initialize ddddocr" in prompt
    assert "environment and host allowlist" in prompt
    assert "captcha image, captcha input, or login button locators" in prompt
    assert "Do not repeatedly submit" in prompt


def test_ui_runtime_environment_reads_deployment_environment_name(monkeypatch):
    from app.modules.automation.framework import RuntimeEnvironment

    monkeypatch.setenv("UI_AUTOMATION_ENVIRONMENT", "pre")

    environment = RuntimeEnvironment.from_mapping({})

    assert environment.name == "pre"


def _load_page_object_builder_for_quality_tests():
    script_path = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "automation"
        / "skills"
        / "ui"
        / "page-object-builder"
        / "scripts"
        / "build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("build_page_object_quality", script_path)
    assert spec and spec.loader
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def _builder_element(name, tag, action, locator, **extra):
    return {
        "name": name,
        "text": name,
        "tag": tag,
        "action": action,
        "recommendedLocator": {"strategy": "css", "value": locator},
        **extra,
    }


def test_page_object_builder_blocks_incomplete_login_capability(tmp_path):
    builder = _load_page_object_builder_for_quality_tests()
    manifest = builder.build(
        {
            "pageInfo": {"pageType": "login", "purpose": "登录页"},
            "testableElements": [
                _builder_element("密码", "input", "fill", "#password", type="password"),
                _builder_element("登录", "button", "click", "#login"),
            ],
        },
        tmp_path / "page_objects",
        "login",
    )
    payload = json.loads(
        Path(manifest["pages"][0]["files"]["db_payload"]).read_text(encoding="utf-8")
    )

    assert payload["capabilities"]["login"]["status"] == "blocked"
    assert "username_input" in payload["capabilities"]["login"]["missing_elements"]
    assert not any(method["name"] == "login" for method in payload["public_methods"])


def test_page_object_builder_emits_ready_login_capability(tmp_path):
    builder = _load_page_object_builder_for_quality_tests()
    manifest = builder.build(
        {
            "pageInfo": {"pageType": "login", "purpose": "登录页"},
            "testableElements": [
                _builder_element("账号", "input", "fill", "#username", placeholder="请输入账号"),
                _builder_element("密码", "input", "fill", "#password", type="password"),
                _builder_element("验证码图片", "img", "screenshot", "#captcha-image"),
                _builder_element("验证码", "input", "fill", "#captcha", placeholder="请输入验证码"),
                _builder_element("同意协议", "input", "check", "#agreement", type="checkbox", role="checkbox"),
                _builder_element("登录", "button", "click", "#login"),
            ],
        },
        tmp_path / "page_objects",
        "login",
    )
    payload = json.loads(
        Path(manifest["pages"][0]["files"]["db_payload"]).read_text(encoding="utf-8")
    )
    login_method = next(method for method in payload["public_methods"] if method["name"] == "login")

    assert payload["capabilities"]["login"]["status"] == "ready"
    assert payload["capabilities"]["login"]["missing_elements"] == []
    assert login_method["parameters"] == ["username", "password"]
    assert [step["action"] for step in login_method["steps"]] == ["fill", "fill", "click"]

def test_page_object_payload_infers_legacy_input_and_captcha_semantics():
    from types import SimpleNamespace
    from app.modules.automation import ui_router
    context = {"page_name": "登录页", "page_url": "https://example.test/login", "elements": [
        SimpleNamespace(name="账号输入框", description="输入账号", selector_type="playwright", selector="page.getByPlaceholder('请输入邮箱/手机号')", confidence_details={}),
        SimpleNamespace(name="密码输入框", description="输入密码", selector_type="playwright", selector="page.getByPlaceholder('请输入密码')", confidence_details={}),
        SimpleNamespace(name="验证码图片", description="图形验证码图片", selector_type="css", selector="img.captcha", confidence_details={}),
    ]}
    payload = ui_router._page_object_payload(18, context)
    items = {item["name"]: item for item in payload["testableElements"]}
    assert (items["账号输入框"]["element_type"], items["账号输入框"]["action"]) == ("INPUT", "fill")
    assert items["密码输入框"]["type"] == "password"
    assert (items["验证码图片"]["element_type"], items["验证码图片"]["action"]) == ("IMAGE", "screenshot")


def test_page_object_payload_preserves_business_element_name():
    from types import SimpleNamespace
    from app.modules.automation import ui_router

    payload = ui_router._page_object_payload(
        18,
        {
            "page_name": "探索广场",
            "page_url": "https://example.test/agentStore",
            "elements": [
                SimpleNamespace(
                    name="创建智能体",
                    description="点击元素",
                    selector_type="playwright",
                    selector="page.getByRole('button', { name: '创建智能体' })",
                    confidence_details={},
                )
            ],
        },
    )

    assert payload["testableElements"][0]["text"] == "创建智能体"

def test_prefer_collector_elements_keeps_same_name_with_distinct_locator_evidence():
    from types import SimpleNamespace
    from app.modules.automation.services.ui_locator_ranking import prefer_collector_elements

    common = "page.getByRole('button', { name: '创建', exact: true })"
    elements = [
        SimpleNamespace(id=1, source_kind="local_picker", page_url="工作台", page_name="工作台", name="创建", selector=common, confidence_details={"locator_candidates": [{"value": common}, {"value": "#top-create"}]}),
        SimpleNamespace(id=2, source_kind="local_picker", page_url="工作台", page_name="工作台", name="创建", selector=common, confidence_details={"locator_candidates": [{"value": common}, {"value": "#top-create"}]}),
        SimpleNamespace(id=3, source_kind="local_picker", page_url="工作台", page_name="工作台", name="创建", selector=common, confidence_details={"locator_candidates": [{"value": common}, {"value": "#dialog-create"}]}),
    ]

    preferred = prefer_collector_elements(elements)

    assert [element.id for element in preferred] == [1, 3]


def test_page_object_builder_keeps_same_display_name_with_distinct_locator():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py"
    )
    spec = importlib.util.spec_from_file_location("page_object_builder_distinct_locator", script_path)
    assert spec and spec.loader
    build_page_object = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = build_page_object
    spec.loader.exec_module(build_page_object)

    data = {
        "pageInfo": {"pageKey": "workbench"},
        "testableElements": [
            {"text": "创建", "tag": "button", "action": "click", "recommendedLocator": "#top-create"},
            {"text": "创建", "tag": "button", "action": "click", "recommendedLocator": "#dialog-create"},
            {"text": "创建", "tag": "button", "action": "click", "recommendedLocator": "#dialog-create"},
        ],
    }

    normalized = build_page_object.normalize_elements(data, "workbench")

    assert [item["locator_value"] for item in normalized] == ["#top-create", "#dialog-create"]


def test_page_object_payload_preserves_distinct_locator_for_duplicate_named_elements():
    from types import SimpleNamespace
    from app.modules.automation import ui_router

    common = "page.getByRole('button', { name: '创建', exact: true })"
    payload = ui_router._page_object_payload(
        18,
        {
            "page_name": "工作台",
            "page_url": "工作台",
            "elements": [
                SimpleNamespace(
                    name="创建",
                    description="顶部创建",
                    selector_type="playwright",
                    selector=common,
                    confidence_details={
                        "locator_candidates": [
                            {"strategy": "playwright", "value": common, "score": 100},
                            {"strategy": "playwright", "value": "page.locator('#top-create')", "score": 72},
                        ]
                    },
                ),
                SimpleNamespace(
                    name="创建",
                    description="弹框创建",
                    selector_type="playwright",
                    selector=common,
                    confidence_details={
                        "locator_candidates": [
                            {"strategy": "playwright", "value": common, "score": 100},
                            {"strategy": "playwright", "value": "page.locator('#dialog-create')", "score": 72},
                        ]
                    },
                ),
            ],
        },
    )

    assert [item["recommendedLocator"]["value"] for item in payload["testableElements"]] == [
        common,
        "page.locator('#dialog-create')",
    ]


def test_page_object_payload_uses_distinct_keys_for_chinese_pages():
    from app.modules.automation import ui_router

    workbench = ui_router._page_object_payload(18, {"page_name": "工作台", "page_url": "工作台", "elements": []})
    store = ui_router._page_object_payload(18, {"page_name": "探索广场", "page_url": "https://example.test/agentStore", "elements": []})

    assert workbench["pageInfo"]["pageKey"] != store["pageInfo"]["pageKey"]


def test_page_object_payload_uses_distinct_keys_for_mixed_chinese_pages():
    from app.modules.automation import ui_router

    editor = ui_router._page_object_payload(
        18, {"page_name": "自主规划agent", "page_url": "自主规划agent", "elements": []}
    )
    publish = ui_router._page_object_payload(
        18,
        {
            "page_name": "自主规划agent发布页面",
            "page_url": "自主规划agent发布页面",
            "elements": [],
        },
    )

    assert editor["pageInfo"]["pageKey"] != publish["pageInfo"]["pageKey"]


def test_self_healing_rejects_selector_keyword_in_runtime_steps():
    from app.modules.automation.services import ui_self_healing
    valid, reason = ui_self_healing.validate_healed_script("runtime.run_step(2, 'fill', '输入账号', selector='#username', value='user')")
    assert valid is False
    assert "selector" in reason


@pytest.mark.asyncio
async def test_ensure_case_page_objects_builds_every_matching_accepted_page(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from app.modules.automation import ui_router

    contexts = [
        {
            "page_name": "登录页",
            "page_url": "https://example.test/login",
            "elements": [SimpleNamespace()],
            "matched_by": "case_relevance",
        },
        {
            "page_name": "探索广场",
            "page_url": "https://example.test/agentStore",
            "elements": [SimpleNamespace()],
            "matched_by": "case_relevance",
        },
    ]
    built_pages = []

    async def fake_contexts(db, project_id, case):
        return contexts

    def fake_payload(project_id, context):
        return {"pageInfo": {"pageKey": "login" if context["page_name"] == "登录页" else "agent_store"}}

    def fake_build(payload, page, output_root):
        built_pages.append(page)
        return {"pages": [{"page_name": page}]}

    monkeypatch.setattr(ui_router, "_page_contexts_for_case", fake_contexts)
    monkeypatch.setattr(ui_router, "_page_object_payload", fake_payload)
    monkeypatch.setattr(ui_router.ui_skills, "build_page_object_from_json", fake_build)
    monkeypatch.setattr(ui_router.ui_artifacts, "project_page_objects_root", lambda project_id: tmp_path)

    result = await ui_router._ensure_case_page_objects(
        object(),
        18,
        SimpleNamespace(name="发布自主规划agent", natural_language="先登录，再创建智能体", target_url=""),
    )

    assert built_pages == ["login", "agent_store"]
    assert len(result["page_object_manifests"]) == 2
    combined_manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert [page["page_name"] for page in combined_manifest["pages"]] == ["login", "agent_store"]


def test_ui_planner_ignores_stale_page_object_directories_when_manifest_exists(tmp_path):
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_manifest_only", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    active_dir = tmp_path / "active"
    active_dir.mkdir()
    active_payload = {
        "page_object": {"page_key": "active", "page_name": "Active", "class_name": "ActivePage"},
        "elements": [],
        "public_methods": [],
    }
    (active_dir / "db_payload.json").write_text(json.dumps(active_payload), encoding="utf-8")
    (active_dir / "elements.json").write_text("[]", encoding="utf-8")
    (active_dir / "active_page.py").write_text("class ActivePage: pass\n", encoding="utf-8")

    stale_dir = tmp_path / "stale"
    stale_dir.mkdir()
    stale_payload = {
        "page_object": {"page_key": "stale", "page_name": "Stale", "class_name": "StalePage"},
        "elements": [],
        "public_methods": [],
    }
    (stale_dir / "db_payload.json").write_text(json.dumps(stale_payload), encoding="utf-8")

    manifest = {
        "pages": [
            {
                "page_key": "active",
                "page_name": "Active",
                "class_name": "ActivePage",
                "files": {
                    "db_payload": str(active_dir / "db_payload.json"),
                    "elements": str(active_dir / "elements.json"),
                    "page_object": str(active_dir / "active_page.py"),
                },
            }
        ]
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    pages = planner.load_page_objects(tmp_path)

    assert [page.page_key for page in pages] == ["active"]


def test_ui_planner_does_not_mark_different_click_targets_as_covered(tmp_path):
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_click_coverage", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    steps = [
        {
            "step": 1,
            "type": "element",
            "action": "click",
            "page_key": "agent_store",
            "element": "create_agent_button",
            "description": "点击创建智能体按钮",
        }
    ]
    requirements = planner.build_requirements(
        "点击创建智能体按钮\n点击自主规划 Agent 按钮\n点击发布按钮",
        steps,
    )

    assert requirements[0]["status"] == "covered"
    assert requirements[1]["status"] == "uncovered"
    assert requirements[2]["status"] == "uncovered"

def test_cross_page_fallback_does_not_use_unrelated_compatible_input():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_unrelated_input", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="agent_store",
        page_name="探索广场",
        class_name="AgentStorePage",
        elements=[
            {
                "name": "search_input",
                "display_name": "搜索",
                "description": "输入搜索内容",
                "element_type": "INPUT",
                "action_type": "fill",
                "locator_value": "#search",
            }
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(steps, [page], "在账号输入框中输入 demo@example.com")

    assert steps == []


def test_cross_page_fallback_prefers_explicit_click_target_over_context_words():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_click_target", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="login",
        page_name="\u767b\u5f55\u9875",
        class_name="LoginPage",
        elements=[
            {
                "name": "captcha_element",
                "display_name": "\u9a8c\u8bc1\u7801",
                "description": "\u9a8c\u8bc1\u7801",
                "element_type": "IMAGE",
                "action_type": "click",
                "locator_value": "#captcha-image",
            },
            {
                "name": "login_button",
                "display_name": "\u767b\u5f55",
                "description": "\u767b\u5f55",
                "element_type": "BUTTON",
                "action_type": "click",
                "locator_value": "#login",
            },
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(
        steps,
        [page],
        '\u518d\u6b21\u70b9\u51fb"\u767b\u5f55"\u6309\u94ae\uff0c\u5982\u679c\u63d0\u793a\u9a8c\u8bc1\u7801\u9519\u8bef\u5219\u91cd\u65b0\u8bc6\u522b\u9a8c\u8bc1\u7801\uff0c\u76f4\u5230\u767b\u5f55\u6210\u529f\u3002',
    )

    assert [step["element"] for step in steps] == ["login_button"]


def test_cross_page_fallback_generates_each_named_fill_with_its_value():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_multiple_fills", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="agent_store",
        page_name="\u5de5\u4f5c\u53f0",
        class_name="AgentStorePage",
        elements=[
            {
                "name": "agent_name_input",
                "display_name": "\u8bf7\u8f93\u5165\u667a\u80fd\u4f53\u540d\u79f0",
                "description": "\u8bf7\u8f93\u5165\u667a\u80fd\u4f53\u540d\u79f0",
                "element_type": "INPUT",
                "action_type": "click",
                "locator_value": "#agent-name",
            },
            {
                "name": "agent_description_input",
                "display_name": "\u8bf7\u8f93\u5165\u5bf9\u8be5\u667a\u80fd\u4f53\u7684\u63cf\u8ff0",
                "description": "\u8bf7\u8f93\u5165\u5bf9\u8be5\u667a\u80fd\u4f53\u7684\u63cf\u8ff0",
                "element_type": "INPUT",
                "action_type": "click",
                "locator_value": "#agent-description",
            },
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(
        steps,
        [page],
        '\u5f39\u6846\u4e2d"\u5934\u50cf & \u540d\u79f0"\u8f93\u5165\u6846\u8f93\u5165"\u81ea\u52a8\u5316\u521b\u5efa001", "\u667a\u80fd\u4f53\u529f\u80fd\u4ecb\u7ecd"\u6587\u672c\u6846\u8f93\u5165"test"',
    )

    assert [(step["element"], step["value"]) for step in steps] == [
        ("agent_name_input", "\u81ea\u52a8\u5316\u521b\u5efa001"),
        ("agent_description_input", "test"),
    ]


def test_cross_page_fallback_maps_role_setting_to_prompt_input():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_role_prompt", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="agent_editor",
        page_name="自主规划agent",
        class_name="AgentEditorPage",
        elements=[
            {"name": "prompt_input", "display_name": "prompt输入框", "description": "prompt输入框", "element_type": "INPUT", "action_type": "fill", "locator_value": "#prompt"}
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(steps, [page], '在角色设定的文本框中输入"我是旅游小助手"')

    assert [(step["element"], step["value"]) for step in steps] == [("prompt_input", "我是旅游小助手")]


def test_cross_page_fallback_matches_common_alias_and_records_wait():
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_alias_wait", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="agent_store",
        page_name="\u5de5\u4f5c\u53f0",
        class_name="AgentStorePage",
        elements=[
            {
                "name": "agent_button",
                "display_name": "\u81ea\u4e3b\u89c4\u5212 Agent",
                "description": "\u81ea\u4e3b\u89c4\u5212 Agent",
                "element_type": "BUTTON",
                "action_type": "click",
                "locator_value": "#agent",
            }
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(
        steps,
        [page],
        '\u70b9\u51fb"\u81ea\u52a9\u89c4\u5212Agent"\uff0c\u7b49\u5f85\u5f39\u6846\u52a0\u8f7d\u5b8c\u6210',
    )

    assert [(step["type"], step.get("action"), step.get("element")) for step in steps] == [
        ("element", "click", "agent_button"),
        ("runtime", "wait", None),
    ]


def test_cross_page_fallback_prefers_specific_element_over_container():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_specific_target", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="agent_store",
        page_name="\u5de5\u4f5c\u53f0",
        class_name="AgentStorePage",
        elements=[
            {"name": "agent_container", "display_name": "\u521b\u5efa\u667a\u80fd\u4f53 \u81ea\u4e3b\u89c4\u5212 Agent Multi-Agent", "description": "\u521b\u5efa\u667a\u80fd\u4f53 \u81ea\u4e3b\u89c4\u5212 Agent Multi-Agent", "element_type": "BUTTON", "action_type": "click", "locator_value": "#container"},
            {"name": "agent_button", "display_name": "\u81ea\u4e3b\u89c4\u5212 Agent", "description": "\u81ea\u4e3b\u89c4\u5212 Agent", "element_type": "BUTTON", "action_type": "click", "locator_value": "#agent"},
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(steps, [page], '\u70b9\u51fb"\u81ea\u52a9\u89c4\u5212Agent"')

    assert [step["element"] for step in steps] == ["agent_button"]


def test_cross_page_fallback_uses_equal_score_duplicate_after_first_is_used():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_equal_duplicate", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="workbench",
        page_name="工作台",
        class_name="WorkbenchPage",
        elements=[
            {"name": "create_button", "display_name": "创建", "description": "创建", "element_type": "BUTTON", "action_type": "click", "locator_value": "#top-create"},
            {"name": "create_button_2", "display_name": "创建", "description": "创建", "element_type": "BUTTON", "action_type": "click", "locator_value": "#dialog-create"},
        ],
    )
    steps = [{"step": 1, "type": "element", "page_key": "workbench", "action": "click", "element": "create_button"}]

    planner.add_cross_page_fallback_steps(steps, [page], "点击弹框中的创建按钮")

    assert [step["element"] for step in steps] == ["create_button", "create_button_2"]


def test_cross_page_fallback_does_not_substitute_less_specific_used_target():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_no_substitute", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    exact_page = planner.PageObjectInfo(
        page_key="dialog",
        page_name="\u521b\u5efa\u5f39\u6846",
        class_name="DialogPage",
        elements=[{"name": "create_button", "display_name": "\u521b\u5efa", "description": "\u521b\u5efa", "element_type": "BUTTON", "action_type": "click", "locator_value": "#create"}],
    )
    other_page = planner.PageObjectInfo(
        page_key="home",
        page_name="\u9996\u9875",
        class_name="HomePage",
        elements=[{"name": "create_agent_button", "display_name": "\u521b\u5efa\u667a\u80fd\u4f53", "description": "\u521b\u5efa\u667a\u80fd\u4f53", "element_type": "BUTTON", "action_type": "click", "locator_value": "#create-agent"}],
    )
    steps = [{"step": 1, "type": "element", "page_key": "dialog", "action": "click", "element": "create_button"}]

    planner.add_cross_page_fallback_steps(steps, [exact_page, other_page], "\u70b9\u51fb\u5f39\u6846\u4e2d\u7684\u521b\u5efa\u6309\u94ae")

    assert len(steps) == 1


def test_cross_page_fallback_generates_multiple_click_targets_in_one_clause():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_multiple_clicks", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="login",
        page_name="\u767b\u5f55\u9875",
        class_name="LoginPage",
        elements=[
            {"name": "login_button", "display_name": "\u767b\u5f55", "description": "\u767b\u5f55", "element_type": "BUTTON", "action_type": "click", "locator_value": "#login"},
            {"name": "consent_button", "display_name": "\u540c\u610f\u5e76\u7ee7\u7eed", "description": "\u540c\u610f\u5e76\u7ee7\u7eed", "element_type": "BUTTON", "action_type": "click", "locator_value": "#consent"},
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(steps, [page], '\u70b9\u51fb"\u767b\u5f55"\u6309\u94ae\uff0c\u5728\u5f39\u51fa\u7684\u5f39\u7a97\u70b9\u51fb\u201c\u540c\u610f\u5e76\u7ee7\u7eed\u201d\u6309\u94ae\u3002')

    assert [step["element"] for step in steps] == ["login_button", "consent_button"]


def test_cross_page_fallback_parses_unquoted_fill_targets():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_unquoted_fills", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    page = planner.PageObjectInfo(
        page_key="publish",
        page_name="\u53d1\u5e03",
        class_name="PublishPage",
        elements=[
            {"name": "version_input", "display_name": "\u652f\u6301\u81ea\u5b9a\u4e49\u7248\u672c\u53f7\u8f93\u5165\u6846", "description": "\u652f\u6301\u81ea\u5b9a\u4e49\u7248\u672c\u53f7\u8f93\u5165\u6846", "element_type": "INPUT", "action_type": "fill", "locator_value": "#version"},
            {"name": "log_input", "display_name": "\u53d1\u5e03\u65e5\u5fd7\u8f93\u5165\u6846", "description": "\u53d1\u5e03\u65e5\u5fd7\u8f93\u5165\u6846", "element_type": "INPUT", "action_type": "fill", "locator_value": "#log"},
        ],
    )
    steps = []

    planner.add_cross_page_fallback_steps(steps, [page], '\u5728\u7248\u672c\u53f7\u8f93\u5165\u6846\u8f93\u5165"11"\uff0c\u53d1\u5e03\u65e5\u5fd7\u8f93\u5165\u6846\u8f93\u5165"\u6d4b\u8bd5"')

    assert [(step["element"], step["value"]) for step in steps] == [
        ("version_input", "11"),
        ("log_input", "\u6d4b\u8bd5"),
    ]


def test_ui_planner_action_requests_avoid_keyword_double_counting():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_action_request_counts", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    captcha_requests = planner.clause_action_requests(
        "\u8bf7\u8bc6\u522b\u8be5\u9a8c\u8bc1\u7801\u56fe\u7247\u4e2d\u7684\u6587\u5b57\uff0c\u5e76\u5c06\u8bc6\u522b\u7ed3\u679c\u586b\u5165\u9a8c\u8bc1\u7801\u8f93\u5165\u6846\u3002"
    )
    consent_requests = planner.clause_action_requests(
        '\u70b9\u51fb"\u767b\u5f55"\u6309\u94ae\uff0c\u5728\u5f39\u51fa\u7684\u5f39\u7a97\u70b9\u51fb\u201c\u540c\u610f\u5e76\u7ee7\u7eed\u201d\u6309\u94ae\u3002'
    )

    assert [request["action"] for request in captcha_requests] == ["fill"]
    assert [request["action"] for request in consent_requests] == ["click", "click"]


def test_ui_planner_compound_requirement_needs_each_requested_action():
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_compound_coverage", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    requirements = planner.build_requirements(
        '\u7b49\u5f85\u9875\u9762\u52a0\u8f7d\u5b8c\u6210\uff0c\u70b9\u51fb\u53f3\u4e0a\u89d2\u7684"\u5b8c\u6210"\u6309\u94ae',
        [{"step": 1, "type": "runtime", "action": "wait", "description": "\u7b49\u5f85\u9875\u9762\u52a0\u8f7d\u5b8c\u6210"}],
    )

    assert requirements[0]["status"] == "uncovered"


def test_ui_planner_keeps_cross_page_business_steps_readable(tmp_path):
    import importlib.util
    import sys

    script_path = (
        Path(__file__).resolve().parents[1]
        / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    )
    spec = importlib.util.spec_from_file_location("plan_test_case_cross_page", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    root = tmp_path / "page_objects"
    pages = [
        (
            "login",
            "登录页",
            "LoginPage",
            "login",
            [
                {"name": "username_input", "display_name": "账号输入框", "description": "输入账号", "element_type": "INPUT", "action_type": "fill", "locator_value": "#username"},
                {"name": "password_input", "display_name": "密码输入框", "description": "输入密码", "element_type": "INPUT", "action_type": "fill", "locator_value": "#password"},
                {"name": "captcha_image", "display_name": "验证码图片", "description": "验证码图片", "element_type": "IMAGE", "action_type": "screenshot", "locator_value": "#captcha-image"},
                {"name": "captcha_input", "display_name": "验证码输入框", "description": "输入验证码", "element_type": "INPUT", "action_type": "fill", "locator_value": "#captcha"},
                {"name": "login_button", "display_name": "登录按钮", "description": "点击登录", "element_type": "BUTTON", "action_type": "click", "locator_value": "#login"},
            ],
        ),
        (
            "agent_store",
            "探索广场",
            "AgentStorePage",
            "agentStore",
            [
                {"name": "create_agent_button", "display_name": "创建智能体", "description": "创建智能体", "element_type": "BUTTON", "action_type": "click", "locator_value": "#create-agent"},
                {"name": "search_input", "display_name": "搜索", "description": "输入搜索内容", "element_type": "INPUT", "action_type": "fill", "locator_value": "#search"},
            ],
        ),
    ]
    for page_key, page_name, class_name, url_pattern, elements in pages:
        page_dir = root / page_key
        page_dir.mkdir(parents=True)
        payload = {
            "page_object": {"page_key": page_key, "page_name": page_name, "class_name": class_name, "url_pattern": url_pattern},
            "elements": elements,
            "public_methods": [],
        }
        (page_dir / "db_payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        (page_dir / "elements.json").write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
        (page_dir / f"{page_key}_page.py").write_text(f"class {class_name}:\n    pass\n", encoding="utf-8")

    plan = planner.build_plan(
        case_name="发布自主规划agent",
        natural_language=(
            "1. 访问 https://example.test/login\n"
            "2. 输入账号和密码并识别验证码后点击登录\n"
            "3. 点击创建智能体按钮"
        ),
        assertion="",
        page_object_root=root,
        output_root=None,
    )

    assert [page["page_key"] for page in plan["page_objects"]] == ["login", "agent_store"]
    create_step = next(step for step in plan["steps"] if step.get("element") == "create_agent_button")
    assert create_step["page_key"] == "agent_store"
    assert create_step["description"] == "点击创建智能体按钮"
    assert not any(step.get("element") == "search_input" for step in plan["steps"])


@pytest.mark.asyncio
async def test_ui_report_list_is_lightweight_and_detail_loads_artifact(client, monkeypatch):
    from app.db import session as db_session
    from app.db.models import AutomationUiReport, AutomationUiRun
    from app.modules.automation import ui_router

    pid = await _create_project(client)
    async with db_session.SessionLocal() as db:
        run = AutomationUiRun(project_id=pid, status="passed", summary={"total": 1}, logs=[])
        db.add(run)
        await db.flush()
        report = AutomationUiReport(
            project_id=pid,
            run_id=run.id,
            title="UI 轻量报告",
            content="# UI full report",
            summary={"case_total": 1, "case_passed": 1},
            artifact_json_path="reports/full.json",
        )
        db.add(report)
        await db.commit()
        report_id = report.id

    artifact_calls = []

    def fake_load_artifact(report):
        artifact_calls.append(report.id)
        return {
            "test_plan": {"name": "Smoke plan"},
            "cases": [{"case_id": 7, "status": "passed"}],
            "logs": [{"name": "login", "passed": True}],
            "artifacts": {"screenshots": ["shot.png"]},
            "ai_analysis": {"post_assertion": "passed"},
        }

    monkeypatch.setattr(ui_router, "_load_report_artifact", fake_load_artifact)

    list_response = await client.get(f"/api/projects/{pid}/automation/ui/reports")
    assert list_response.status_code == 200, list_response.text
    summary = list_response.json()[0]
    assert summary["id"] == report_id
    assert summary["title"] == "UI 轻量报告"
    assert summary["summary"]["case_passed"] == 1
    for field in ("content", "test_plan", "report", "selected_case_ids", "cases", "logs", "artifacts", "ai_analysis"):
        assert field not in summary
    assert artifact_calls == []

    detail_response = await client.get(
        f"/api/projects/{pid}/automation/ui/reports/{report_id}"
    )
    assert detail_response.status_code == 200, detail_response.text
    detail = detail_response.json()
    assert detail["content"] == "# UI full report"
    assert detail["cases"][0]["case_id"] == 7
    assert detail["artifacts"]["screenshots"] == ["shot.png"]
    assert artifact_calls == [report_id]


@pytest.mark.asyncio
async def test_ui_report_summary_statement_excludes_content():
    from app.modules.automation import ui_router

    statement = ui_router._ui_report_summary_statement(18)
    sql = str(statement).lower()

    assert "automation_ui_reports.project_id" in sql
    assert "automation_ui_reports.content" not in sql

@pytest.mark.asyncio
async def test_ui_eligible_cases_plan_bindings_and_run_history(client, monkeypatch, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiCase, AutomationUiReport, AutomationUiRun

    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Bound login", "natural_language": "login"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]
    script_path = tmp_path / "test_bound_login.py"
    script_path.write_text("print('bound script')\n", encoding="utf-8")

    async with dbs.SessionLocal() as db:
        case = (await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))).scalar_one()
        case.status = "passed"
        case.script_path = str(script_path)
        case.script_review_status = "confirmed"
        case.script_version = 3
        case.latest_result = {"status": "passed", "run_id": 41}
        run = AutomationUiRun(
            project_id=pid,
            case_id=case_id,
            status="passed",
            summary={"total": 1, "passed": 1, "failed": 0},
            logs=[{"name": "Bound login", "passed": True}],
            artifacts={"screenshots": ["shot.png"]},
        )
        db.add(run)
        await db.flush()
        db.add(AutomationUiReport(
            project_id=pid,
            run_id=run.id,
            title="Bound login debug report",
            content="# Passed",
            summary=run.summary,
        ))
        await db.commit()
        run_id = run.id

    eligible_response = await client.get(f"/api/projects/{pid}/automation/ui/test-plans/eligible-cases")
    assert eligible_response.status_code == 200, eligible_response.text
    eligible = eligible_response.json()
    assert [item["id"] for item in eligible] == [case_id]
    assert eligible[0]["script_version"] == 3
    assert eligible[0]["latest_debug_run_id"] == 41

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "Bound plan", "case_ids": [case_id], "environment": "pre"},
    )
    assert plan_response.status_code == 201, plan_response.text
    plan = plan_response.json()
    assert plan["status"] == "pending"
    assert plan["case_bindings"][0]["case_id"] == case_id
    assert plan["case_bindings"][0]["script_version"] == 3
    assert plan["case_bindings"][0]["script_path"] == str(script_path)
    assert plan["case_bindings"][0]["script_hash"]

    history_response = await client.get(f"/api/projects/{pid}/automation/ui/cases/{case_id}/runs")
    assert history_response.status_code == 200, history_response.text
    history = history_response.json()
    assert history["total"] == 1
    assert history["items"][0]["id"] == run_id
    assert history["items"][0]["report"]["content"] == "# Passed"


@pytest.mark.asyncio
async def test_ui_plan_executes_bound_script_without_regeneration(client, monkeypatch, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiCase

    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Reuse script", "natural_language": "login"},
    )
    case_id = case_response.json()["id"]
    script_path = tmp_path / "test_reuse_script.py"
    script_path.write_text("print('reuse')\n", encoding="utf-8")
    plan_path = tmp_path / "reuse_plan.json"
    plan_path.write_text(json.dumps({
        "engine": "playwright",
        "framework": "pytest",
        "compiler_target": "playwright_pytest_page_object",
        "case": {"case_name": "Reuse script", "case_key": "reuse_script"},
        "steps": [{"step": 1, "type": "runtime", "action": "navigate", "target": "https://example.test"}],
        "requirements": [],
        "unresolved_requirements": [],
    }), encoding="utf-8")

    async with dbs.SessionLocal() as db:
        case = (await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))).scalar_one()
        case.status = "passed"
        case.plan_path = str(plan_path)
        case.script_path = str(script_path)
        case.script_review_status = "confirmed"
        case.script_version = 2
        case.latest_result = {"status": "passed", "run_id": 7}
        await db.commit()

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "Reuse plan", "case_ids": [case_id], "environment": "pre"},
    )
    plan_id = plan_response.json()["id"]

    async def forbidden(*args, **kwargs):
        raise AssertionError("AI planning or compilation must not run")

    observed = {}

    async def fake_run_script_tracked(context, script, plan_path=None, environment=None, **kwargs):
        observed["script"] = str(script)
        return {
            "status": "passed",
            "summary": {"total_steps": 1, "passed_steps": 1, "failed_steps": 0},
            "logs": [{"name": "Reuse script", "passed": True}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "post_assertion": {"enabled": False, "status": "skipped"},
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.plan_ui_case_tracked", forbidden)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.compile_case_plan", forbidden)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script_tracked", fake_run_script_tracked)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_ai.apply_ui_post_assertion", lambda db, pid, plan, result: _async_value(result))
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", lambda payload, output_dir, prefix: {
        "summary": {"status": "PASSED", "case_total": 1, "case_passed": 1, "case_failed": 0},
        "results": {"cases": payload["cases"]},
        "logs": "passed",
        "json_path": "",
        "md_path": "",
    }, raising=False)

    run_response = await client.post(f"/api/projects/{pid}/automation/ui/test-plans/{plan_id}/run")
    assert run_response.status_code == 201, run_response.text
    assert observed["script"] == str(script_path)
    assert run_response.json()["status"] == "passed"


@pytest.mark.asyncio
async def test_ui_plan_reuses_auth_profile_storage_state(client, monkeypatch, tmp_path):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiAuthProfile, AutomationUiCase
    from app.modules.automation.services import ui_auth

    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Authenticated case", "natural_language": "open dashboard"},
    )
    case_id = case_response.json()["id"]
    script_path = tmp_path / "test_authenticated_case.py"
    script_path.write_text("def test_placeholder():\n    assert True\n", encoding="utf-8")
    state_path = tmp_path / "profile_state.enc"
    expected_state = {"cookies": [{"name": "session", "value": "token", "domain": "example.test", "path": "/"}], "origins": []}
    ui_auth.write_encrypted_storage_state(state_path, expected_state)

    async with dbs.SessionLocal() as db:
        case = (await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))).scalar_one()
        case.status = "passed"
        case.script_path = str(script_path)
        case.script_review_status = "confirmed"
        case.latest_result = {"status": "passed", "run_id": 9}
        profile = AutomationUiAuthProfile(
            project_id=pid,
            name="Saved login",
            environment="pre",
            login_url="https://example.test/login",
            target_url="https://example.test/dashboard",
            storage_state_path=str(state_path),
            status="valid",
        )
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
        profile_id = profile.id

    plan_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={
            "name": "Authenticated plan",
            "case_ids": [case_id],
            "environment": "pre",
            "auth_profile_id": profile_id,
            "auth_mode": "reuse_if_available",
        },
    )
    assert plan_response.status_code == 201, plan_response.text
    assert plan_response.json()["auth_profile_id"] == profile_id
    assert plan_response.json()["auth_mode"] == "reuse_if_available"

    observed = {}

    async def fake_verify(profile, path):
        assert profile["id"] == profile_id
        assert path == state_path
        return {"valid": True, "reason": "", "final_url": profile["target_url"]}

    async def fake_run_script_tracked(context, script, plan_path=None, environment=None, **kwargs):
        observed["storage_state"] = environment.get("storage_state")
        observed["auth_mode"] = environment.get("auth_mode")
        return {
            "status": "passed",
            "summary": {"total_steps": 1, "passed_steps": 1, "failed_steps": 0},
            "logs": [{"name": "Authenticated case", "passed": True}],
            "artifacts": {"screenshots": [], "videos": [], "traces": []},
            "post_assertion": {"enabled": False, "status": "skipped"},
        }

    monkeypatch.setattr("app.modules.automation.ui_router.ui_auth.verify_auth_profile", fake_verify)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_execution.run_script_tracked", fake_run_script_tracked)
    monkeypatch.setattr("app.modules.automation.ui_router.ui_ai.apply_ui_post_assertion", lambda db, pid, plan, result: _async_value(result))
    monkeypatch.setattr("app.modules.automation.ui_router.ui_skills.generate_ui_report", lambda payload, output_dir, prefix: {
        "summary": {"status": "PASSED", "case_total": 1, "case_passed": 1, "case_failed": 0},
        "results": {"cases": payload["cases"]},
        "logs": "passed",
        "json_path": "",
        "md_path": "",
    }, raising=False)

    run_response = await client.post(f"/api/projects/{pid}/automation/ui/test-plans/{plan_response.json()['id']}/run")
    assert run_response.status_code == 201, run_response.text
    assert observed["storage_state"] == expected_state
    assert observed["auth_mode"] == "reuse_if_available"


async def _async_value(value):
    return value


async def test_ui_skill_usage_records_internal_invocation(client, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import SkillInvocation
    from app.modules.automation.services import ui_artifacts, ui_skills
    from app.services.skill_usage_service import SkillInvocationContext

    pid = await _create_project(client)
    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    monkeypatch.setattr(
        ui_skills.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stdout='{"ok": true}'),
    )

    result = await ui_skills.build_page_object_from_json_tracked(
        SkillInvocationContext(
            project_id=pid,
            skill_name="page-object-builder",
            skill_source="automation",
            caller_type="system",
            invocation_kind="internal",
            source_module="ui_automation",
        ),
        {"pageInfo": {"pageKey": "login"}, "testableElements": []},
        output_root=tmp_path,
    )
    assert result == {"ok": True}

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.skill_name == "page-object-builder"
    assert invocation.skill_source == "automation"
    assert invocation.caller_type == "system"
    assert invocation.invocation_kind == "internal"
    assert invocation.source_module == "ui_automation"
    assert invocation.status == "succeeded"


async def test_ui_skill_usage_records_failed_internal_invocation(client, monkeypatch, tmp_path):
    from types import SimpleNamespace

    import pytest as _pytest

    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import SkillInvocation
    from app.modules.automation.services import ui_artifacts, ui_skills
    from app.modules.automation.services.ui_skills import UiSkillError
    from app.services.skill_usage_service import SkillInvocationContext

    pid = await _create_project(client)
    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    monkeypatch.setattr(
        ui_skills.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stdout="boom", stderr="oops"),
    )

    with _pytest.raises(UiSkillError):
        await ui_skills.build_page_object_from_json_tracked(
            SkillInvocationContext(
                project_id=pid,
                skill_name="page-object-builder",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
            ),
            {"pageInfo": {"pageKey": "login"}, "testableElements": []},
            output_root=tmp_path,
        )

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.status == "failed"
    assert invocation.error_type == "UiSkillError"


@pytest.mark.asyncio
async def test_ui_case_content_edit_invalidates_plan_and_script(client, tmp_path, monkeypatch):
    from app.db import session as dbs
    from app.db.models import AutomationUiCase
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)
    created = (await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Login smoke", "natural_language": "先登录", "assertion_text": "进入首页"},
    )).json()

    # 模拟用例已经生成过计划/脚本
    async with dbs.SessionLocal() as db:
        case = await db.get(AutomationUiCase, created["id"])
        case.plan_path = str(tmp_path / "plans" / "test_plan.json")
        case.script_path = str(tmp_path / "scripts" / "test_script.py")
        case.status = "passed"
        await db.commit()

    # 修改内容字段 → 计划/脚本应被作废，状态回到 pending_debug
    update_response = await client.patch(
        f"/api/projects/{pid}/automation/ui/cases/{created['id']}",
        json={"natural_language": "先登录，再创建智能体"},
    )
    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["plan_path"] == ""
    assert updated["script_path"] == ""
    assert updated["status"] == "pending_debug"

    # 仅改优先级（不影响内容）→ 计划/脚本应保留
    async with dbs.SessionLocal() as db:
        case = await db.get(AutomationUiCase, created["id"])
        case.plan_path = str(tmp_path / "plans" / "test_plan.json")
        case.script_path = str(tmp_path / "scripts" / "test_script.py")
        case.status = "passed"
        await db.commit()

    update_response = await client.patch(
        f"/api/projects/{pid}/automation/ui/cases/{created['id']}",
        json={"priority": "P1"},
    )
    assert update_response.status_code == 200, update_response.text
    updated = update_response.json()
    assert updated["plan_path"] != ""
    assert updated["script_path"] != ""
    assert updated["status"] == "passed"



def test_ui_runtime_click_text_uses_exact_first_visible_match(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class FakeLocator:
        def __init__(self):
            self.wait_calls = []
            self.clicked = False
            self.first = self

        def wait_for(self, state=None, timeout=None):
            self.wait_calls.append((state, timeout))

        def click(self):
            self.clicked = True

    class FakePage:
        url = "https://www.cybotstar.cn/workbench"

        def __init__(self):
            self.calls = []
            self.locator = FakeLocator()

        def get_by_text(self, value, exact=False):
            self.calls.append((value, exact))
            return self.locator

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping({
            "artifact_root": str(tmp_path / "artifacts"),
            "report_root": str(tmp_path / "reports"),
            "timeout_ms": 10000,
        }),
        case_name="create agent",
    )
    runtime.page = FakePage()
    runtime.run_step(17, "clickText", "open created agent", value="?????001")

    assert runtime.page.calls == [("?????001", True)]
    assert runtime.page.locator.wait_calls == [("visible", 10000)]
    assert runtime.page.locator.clicked is True



def test_planner_opens_created_agent_before_using_editor_page():
    import importlib.util

    script_path = Path(__file__).resolve().parents[1] / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    spec = importlib.util.spec_from_file_location("plan_test_case_created_agent_transition", script_path)
    planner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    workbench = planner.PageObjectInfo(
        page_key="workbench", page_name="\u5de5\u4f5c\u53f0", class_name="WorkbenchPage", url_pattern="/workbench",
        page_object_file="workbench_page.py", elements_file="workbench_elements.json", db_payload_file="workbench_payload.json",
        public_methods=[], elements=[
            {"name": "workbench_button", "display_name": "\u5de5\u4f5c\u53f0", "description": "\u5de5\u4f5c\u53f0", "element_type": "BUTTON", "action_type": "click", "locator_value": "page.getByText('\u5de5\u4f5c\u53f0', { exact: true })"},
            {"name": "agent_name_input", "display_name": "\u667a\u80fd\u4f53\u540d\u79f0", "description": "\u5934\u50cf & \u540d\u79f0", "element_type": "INPUT", "action_type": "fill", "locator_value": "#agent-name"},
            {"name": "agent_description_input", "display_name": "\u667a\u80fd\u4f53\u529f\u80fd\u4ecb\u7ecd", "description": "\u667a\u80fd\u4f53\u529f\u80fd\u4ecb\u7ecd", "element_type": "TEXTAREA", "action_type": "fill", "locator_value": "#agent-description"},
        ],
    )
    editor = planner.PageObjectInfo(
        page_key="agent_editor", page_name="\u81ea\u4e3b\u89c4\u5212agent", class_name="AgentEditorPage", url_pattern="/agent/",
        page_object_file="agent_editor_page.py", elements_file="agent_editor_elements.json", db_payload_file="agent_editor_payload.json",
        public_methods=[], elements=[
            {"name": "prompt_input", "display_name": "prompt\u8f93\u5165\u6846", "description": "\u89d2\u8272\u8bbe\u5b9a", "element_type": "INPUT", "action_type": "fill", "locator_value": "#prompt"},
        ],
    )
    steps = [
        {"step": 1, "type": "element", "page_key": "workbench", "action": "fill", "element": "agent_name_input", "value": "\u81ea\u52a8\u5316\u521b\u5efa001", "description": "\u8f93\u5165\u667a\u80fd\u4f53\u540d\u79f0"},
        {"step": 2, "type": "element", "page_key": "workbench", "action": "fill", "element": "agent_description_input", "value": "test", "description": "\u8f93\u5165\u667a\u80fd\u4f53\u529f\u80fd\u4ecb\u7ecd"},
        {"step": 3, "type": "element", "page_key": "workbench", "action": "click", "element": "create_button", "description": "\u70b9\u51fb\u5f39\u6846\u4e2d\u7684\u521b\u5efa\u6309\u94ae"},
        {"step": 4, "type": "runtime", "action": "wait", "value": 1000, "description": "\u7b49\u5f85\u9875\u9762\u52a0\u8f7d\u5b8c\u6210"},
        {"step": 5, "type": "element", "page_key": "agent_editor", "action": "fill", "element": "prompt_input", "value": "\u6211\u662f\u65c5\u6e38\u5c0f\u52a9\u624b", "description": "\u5728\u89d2\u8272\u8bbe\u5b9a\u7684\u6587\u672c\u6846\u4e2d\u8f93\u5165"},
    ]

    planner.add_created_entity_transition_steps(steps, [workbench, editor])

    assert [(step["action"], step.get("element"), step.get("value")) for step in steps] == [
        ("fill", "agent_name_input", "\u81ea\u52a8\u5316\u521b\u5efa001_${run.unique}"), ("fill", "agent_description_input", "test"),
        ("click", "create_button", None), ("wait", None, 1000),
        ("click", "workbench_button", None), ("reload", None, None),
        ("wait", None, 2000), ("openCard", None, "\u81ea\u52a8\u5316\u521b\u5efa001_${run.unique}"),
        ("wait", None, 1000), ("fill", "prompt_input", "\u6211\u662f\u65c5\u6e38\u5c0f\u52a9\u624b"),
    ]
    assert [step["step"] for step in steps] == list(range(1, 11))



def test_ui_runtime_locator_prefers_last_visible_duplicate(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement, ElementLocator

    class Candidate:
        def __init__(self, visible):
            self.visible = visible

        def is_visible(self):
            return self.visible

        def wait_for(self, state=None, timeout=None):
            return None

    class DuplicateLocator:
        def __init__(self):
            self.items = [Candidate(True), Candidate(True)]

        def count(self):
            return len(self.items)

        def nth(self, index):
            return self.items[index]

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping({
            "artifact_root": str(tmp_path / "artifacts"),
            "report_root": str(tmp_path / "reports"),
        }),
        case_name="duplicate text",
    )
    runtime.page = type("Page", (), {"url": "https://example.test"})()
    duplicate = DuplicateLocator()
    runtime._build_locator = lambda _strategy, _value: duplicate
    element = UIElement(name="agent", locators=[ElementLocator(strategy="playwright", value="page.getByText('Agent')")])

    assert runtime.locator_for(element) is duplicate.items[-1]



def test_mock_data_provider_reuses_run_unique_token():
    from app.modules.automation.framework.mocking import MockDataProvider

    provider = MockDataProvider()
    first = provider.resolve("agent_${run.unique}")
    second = provider.resolve("agent_${run.unique}")

    assert first == second
    assert first.startswith("agent_")
    assert "${run.unique}" not in first



def test_ui_runtime_reload_waits_for_dom_content(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class FakePage:
        url = "https://www.cybotstar.cn/workbench"

        def __init__(self):
            self.calls = []

        def reload(self, wait_until=None, timeout=None):
            self.calls.append((wait_until, timeout))

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping({
            "artifact_root": str(tmp_path / "artifacts"),
            "report_root": str(tmp_path / "reports"),
            "timeout_ms": 10000,
        }),
        case_name="reload workbench",
    )
    runtime.page = FakePage()
    runtime.run_step(18, "reload", "refresh workbench")

    assert runtime.page.calls == [("domcontentloaded", 30000)]



def test_ui_runtime_fill_falls_back_to_editable_descendant(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment
    from app.modules.automation.framework.elements import UIElement

    class Editable:
        def __init__(self):
            self.value = None
            self.first = self

        def wait_for(self, state=None, timeout=None):
            return None

        def fill(self, value):
            self.value = value

    class Container:
        def __init__(self):
            self.editable = Editable()

        def fill(self, value):
            raise RuntimeError("Element is not an input")

        def locator(self, _selector):
            return self.editable

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping({
            "artifact_root": str(tmp_path / "artifacts"),
            "report_root": str(tmp_path / "reports"),
        }),
        case_name="rich prompt",
    )
    runtime.page = type("Page", (), {"url": "https://example.test"})()
    container = Container()
    runtime.locator_for = lambda _element: container

    runtime.run_step(1, "fill", "fill prompt", element=UIElement(name="prompt"), value="???????")

    assert container.editable.value == "???????"



def test_ui_runtime_open_card_clicks_its_edit_action(tmp_path):
    from app.modules.automation.framework import AutomationRuntime, RuntimeEnvironment

    class EditButton:
        def __init__(self):
            self.clicked = False
            self.first = self

        def wait_for(self, state=None, timeout=None):
            return None

        def click(self):
            self.clicked = True

    class Card:
        def __init__(self, edit):
            self.edit = edit
            self.calls = []

        def get_by_text(self, value, exact=False):
            self.calls.append((value, exact))
            return self.edit

    class Title:
        def __init__(self, card):
            self.card = card
            self.first = self

        def wait_for(self, state=None, timeout=None):
            return None

        def locator(self, selector):
            assert "ancestor" in selector
            return self.card

    class Page:
        url = "https://www.cybotstar.cn/workspace"

        def __init__(self):
            self.edit = EditButton()
            self.card = Card(self.edit)
            self.calls = []

        def get_by_text(self, value, exact=False):
            self.calls.append((value, exact))
            return Title(self.card)

    runtime = AutomationRuntime(
        RuntimeEnvironment.from_mapping({
            "artifact_root": str(tmp_path / "artifacts"),
            "report_root": str(tmp_path / "reports"),
            "timeout_ms": 10000,
        }),
        case_name="open created card",
    )
    runtime.page = Page()
    runtime.run_step(20, "openCard", "open created agent", value="agent_123")

    assert runtime.page.calls == [("agent_123", True)]
    assert runtime.page.card.calls == [("\u7f16\u8f91", True)]
    assert runtime.page.edit.clicked is True


@pytest.mark.asyncio
async def test_ui_case_self_healing_stops_after_second_attempt():
    from app.modules.automation.services import ui_self_healing

    calls = []

    async def attempt(attempt_number):
        calls.append(attempt_number)
        return {
            "status": "passed" if attempt_number == 2 else "failed",
            "failure_reason": "locator changed" if attempt_number == 1 else "",
        }

    result = await ui_self_healing.run_validation_attempts(attempt, max_attempts=3)

    assert calls == [1, 2]
    assert result["status"] == "passed"
    assert result["attempt_count"] == 2
    assert len(result["attempts"]) == 2


@pytest.mark.asyncio
async def test_ui_case_self_healing_stops_after_three_failures():
    from app.modules.automation.services import ui_self_healing

    calls = []

    async def attempt(attempt_number):
        calls.append(attempt_number)
        return {"status": "failed", "failure_reason": f"attempt {attempt_number} failed"}

    result = await ui_self_healing.run_validation_attempts(attempt, max_attempts=3)

    assert calls == [1, 2, 3]
    assert result["status"] == "failed"
    assert result["attempt_count"] == 3
    assert result["message"] == "AI 自愈已尝试 3 次，脚本仍未验证通过，原脚本未修改"


def test_ui_case_self_healing_detects_locator_changes():
    from app.modules.automation.services import ui_self_healing

    changes = ui_self_healing.compare_case_element_locators(
        {"登录": "#login", "用户名": "#username"},
        {"登录": "[data-testid='login']", "用户名": "#username", "验证码": "#captcha"},
    )

    assert changes == [
        {
            "name": "登录",
            "old_locator": "#login",
            "new_locator": "[data-testid='login']",
            "reason": "locator_changed",
        },
        {
            "name": "验证码",
            "old_locator": "",
            "new_locator": "#captcha",
            "reason": "element_added",
        },
    ]


@pytest.mark.asyncio
async def test_ui_self_healing_records_skill_invocation_for_skipped_failures(monkeypatch):
    from types import SimpleNamespace

    from app.modules.automation.services import ui_self_healing

    recorded = {}

    async def fake_start(context):
        recorded["context"] = context
        return "healing-invocation"

    async def fake_finish(invocation_id, metadata=None):
        recorded["finished"] = (invocation_id, metadata)

    monkeypatch.setattr(ui_self_healing, "start_invocation", fake_start)
    monkeypatch.setattr(ui_self_healing, "finish_success", fake_finish)
    monkeypatch.setattr(ui_self_healing, "finish_failure", pytest.fail)

    result = await ui_self_healing.heal_case_script(
        None,
        SimpleNamespace(id=18),
        SimpleNamespace(id=9),
        SimpleNamespace(id=27),
        {
            "status": "failed",
            "runner_result": {
                "startup_diagnostics": {
                    "error_type": "browser_startup_error",
                    "message": "STATUS_ACCESS_VIOLATION",
                }
            },
        },
        None,
    )

    assert result["status"] == "skipped"
    assert recorded["context"].skill_name == "ui-self-healing"
    assert recorded["context"].source_module == "ui_automation"
    assert recorded["context"].metadata == {"case_id": 9, "run_id": 27}
    assert recorded["finished"] == ("healing-invocation", {"healing_status": "skipped"})


def test_ui_case_self_healing_skips_browser_startup_failures(tmp_path, monkeypatch):
    from app.modules.automation.services import ui_self_healing

    monkeypatch.setattr(ui_self_healing, "generate_healing_result", pytest.fail)
    script_path = tmp_path / "failing_case.py"
    script_path.write_text("print('original')\n", encoding="utf-8")
    case_result = {
        "status": "failed",
        "script_file": str(script_path),
        "runner_result": {
            "status": "failed",
            "startup_diagnostics": {
                "error_type": "browser_startup_error",
                "message": "STATUS_ACCESS_VIOLATION",
            },
            "failure_analysis": {"root_cause": "STATUS_ACCESS_VIOLATION"},
        },
        "failure_analysis": {"root_cause": "STATUS_ACCESS_VIOLATION"},
    }

    result = asyncio.run(ui_self_healing.heal_case_script(None, None, None, None, case_result, None))

    assert result["status"] == "skipped"
    assert result["failure_category"] == "browser_startup_error"
    assert "基础设施" in result["failure_reason"]


@pytest.mark.asyncio
async def test_ui_case_self_healing_endpoint_queues_task(client, monkeypatch):
    project_id = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{project_id}/automation/ui/cases",
        json={"name": "Self healing case", "natural_language": "点击登录", "assertion_text": "进入首页"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]
    calls = []

    async def fake_task(project_id, case_id, healing_id):
        calls.append((project_id, case_id, healing_id))

    monkeypatch.setattr(
        "app.modules.automation.ui_router._run_case_self_heal_task",
        fake_task,
    )
    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/cases/{case_id}/self-heal"
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["status"] == "queued"
    assert payload["max_attempts"] == 3
    assert calls and calls[0][1] == case_id


@pytest.mark.asyncio
async def test_ui_case_self_healing_rejects_browser_startup_failures(client):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import AutomationUiCase

    project_id = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{project_id}/automation/ui/cases",
        json={"name": "Self healing blocked case", "natural_language": "点击登录", "assertion_text": "进入首页"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]

    async with dbs.SessionLocal() as db:
        result = await db.execute(select(AutomationUiCase).where(AutomationUiCase.id == case_id))
        case = result.scalars().one()
        case.latest_result = {
            "status": "failed",
            "startup_diagnostics": {
                "error_type": "browser_startup_error",
                "message": "STATUS_ACCESS_VIOLATION",
            },
            "failure_analysis": {"root_cause": "STATUS_ACCESS_VIOLATION"},
        }
        await db.commit()

    response = await client.post(f"/api/projects/{project_id}/automation/ui/cases/{case_id}/self-heal")

    assert response.status_code == 409, response.text
    assert "基础设施" in response.json()["detail"]["message"]


@pytest.mark.asyncio
async def test_ensure_case_page_objects_merges_with_existing_manifest(monkeypatch, tmp_path):
    """重建 manifest 时应保留项目里其他用例已有的页面对象，不能覆盖丢失。"""
    from types import SimpleNamespace
    from app.modules.automation import ui_router

    # 预置 manifest：已有一个「智能体编辑页」
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps({
        "schemaVersion": "1.0.0",
        "pages": [{"page_key": "agent_ca5ffb34", "page_name": "智能体编辑页", "class_name": "AgentPage"}],
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    async def fake_contexts(db, project_id, case):
        return [{
            "page_name": "登录页",
            "page_url": "https://example.test/login",
            "elements": [SimpleNamespace()],
            "matched_by": "case_relevance",
        }]

    def fake_payload(project_id, context):
        return {"pageInfo": {"pageKey": "login"}}

    def fake_build(payload, page, output_root):
        return {"pages": [{"page_key": "ui_page_dac44fc4", "page_name": page}]}

    monkeypatch.setattr(ui_router, "_page_contexts_for_case", fake_contexts)
    monkeypatch.setattr(ui_router, "_page_object_payload", fake_payload)
    monkeypatch.setattr(ui_router.ui_skills, "build_page_object_from_json", fake_build)
    monkeypatch.setattr(ui_router.ui_artifacts, "project_page_objects_root", lambda project_id: tmp_path)

    await ui_router._ensure_case_page_objects(
        object(),
        18,
        SimpleNamespace(name="登录用例", natural_language="先登录", target_url=""),
    )

    merged = json.loads(manifest_path.read_text(encoding="utf-8"))
    keys = {page.get("page_key") or page.get("page_name") for page in merged["pages"]}
    # 预置的编辑页必须保留
    assert "agent_ca5ffb34" in keys
    # 当前用例新建的页面也写入
    assert "ui_page_dac44fc4" in keys


@pytest.mark.asyncio
async def test_ui_test_plan_sync_refreshes_changed_script_binding(client, monkeypatch, tmp_path):
    from app.db import session as db_session
    from app.db.models import AutomationUiCase
    from app.modules.automation.services import ui_artifacts

    monkeypatch.setattr(ui_artifacts, "automation_workspace", lambda: tmp_path)
    pid = await _create_project(client)
    case_response = await client.post(
        f"/api/projects/{pid}/automation/ui/cases",
        json={"name": "Sync case", "natural_language": "sync", "assertion_text": "passed"},
    )
    assert case_response.status_code == 201, case_response.text
    case_id = case_response.json()["id"]
    script_path = tmp_path / "sync_case.py"
    script_path.write_text("def test_sync():\n    assert True\n", encoding="utf-8")

    async with db_session.SessionLocal() as db:
        case = await db.get(AutomationUiCase, case_id)
        case.status = "passed"
        case.latest_result = {"status": "passed", "run_id": 1001}
        case.script_review_status = "confirmed"
        case.script_path = str(script_path)
        case.script_version = 1
        await db.commit()

    create_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans",
        json={"name": "Sync plan", "case_ids": [case_id], "environment": "chrome"},
    )
    assert create_response.status_code == 201, create_response.text
    original_binding = create_response.json()["case_bindings"][0]

    script_path.write_text("def test_sync():\n    assert 1 == 1\n", encoding="utf-8")
    async with db_session.SessionLocal() as db:
        case = await db.get(AutomationUiCase, case_id)
        case.script_version = 2
        await db.commit()

    sync_response = await client.post(
        f"/api/projects/{pid}/automation/ui/test-plans/{create_response.json()['id']}/sync"
    )
    assert sync_response.status_code == 200, sync_response.text
    synced_binding = sync_response.json()["case_bindings"][0]
    assert original_binding["script_version"] == 1
    assert synced_binding["script_version"] == 2
    assert synced_binding["script_hash"] != original_binding["script_hash"]
