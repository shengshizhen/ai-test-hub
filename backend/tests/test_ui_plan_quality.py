from app.modules.automation.services.ui_plan_quality import evaluate_plan_quality


def test_quality_gate_blocks_unresolved_and_uncovered_critical_steps():
    result = evaluate_plan_quality(
        {
            "requirements": [
                {"id": "r1", "text": "输入账号", "critical": True, "mapped_steps": [1]},
                {"id": "r2", "text": "识别验证码", "critical": True, "mapped_steps": []},
            ],
            "steps": [
                {
                    "step": 1,
                    "type": "element",
                    "action": "fill",
                    "element": "username_input",
                    "element_type": "INPUT",
                }
            ],
            "unresolved_requirements": [
                {"text": "验证码登录", "reason": "captcha image missing"}
            ],
        }
    )

    assert result["status"] == "blocked"
    assert result["critical_step_coverage"] == 0.5
    assert "unresolved_requirements" in result["blocking_codes"]
    assert "critical_steps_uncovered" in result["blocking_codes"]


def test_quality_gate_blocks_missing_method_parameters():
    result = evaluate_plan_quality(
        {
            "requirements": [
                {"id": "r1", "text": "登录", "critical": True, "mapped_steps": [1]}
            ],
            "steps": [
                {
                    "step": 1,
                    "type": "method",
                    "method": "login",
                    "parameters": ["username", "password"],
                    "params": {"username": "{{username}}"},
                }
            ],
        }
    )

    assert result["status"] == "blocked"
    assert "method_parameters_missing" in result["blocking_codes"]
    assert result["blocking_issues"][0]["step"] == 1


def test_quality_gate_blocks_incomplete_captcha_and_action_type_conflict():
    result = evaluate_plan_quality(
        {
            "requirements": [
                {"id": "r1", "text": "识别验证码", "critical": True, "mapped_steps": [1]},
                {"id": "r2", "text": "输入账号", "critical": True, "mapped_steps": [2]},
            ],
            "steps": [
                {"step": 1, "type": "captcha", "image_element": "captcha_image"},
                {
                    "step": 2,
                    "type": "element",
                    "action": "fill",
                    "element": "login_button",
                    "element_type": "BUTTON",
                },
            ],
        }
    )

    assert result["status"] == "blocked"
    assert "captcha_elements_incomplete" in result["blocking_codes"]
    assert "action_type_incompatible" in result["blocking_codes"]


def test_quality_gate_passes_complete_executable_plan():
    result = evaluate_plan_quality(
        {
            "requirements": [
                {"id": "r1", "text": "输入账号", "critical": True, "mapped_steps": [1]},
                {"id": "r2", "text": "点击登录", "critical": True, "mapped_steps": [2]},
            ],
            "steps": [
                {
                    "step": 1,
                    "type": "element",
                    "action": "fill",
                    "element": "username_input",
                    "element_type": "INPUT",
                },
                {
                    "step": 2,
                    "type": "element",
                    "action": "click",
                    "element": "login_button",
                    "element_type": "BUTTON",
                },
            ],
        }
    )

    assert result["status"] == "passed"
    assert result["coverage_rate"] == 1.0
    assert result["critical_step_coverage"] == 1.0
    assert result["blocking_codes"] == []

def test_planner_attaches_requirement_mapping_and_quality_gate(tmp_path):
    import importlib.util
    import sys
    from pathlib import Path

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
    spec = importlib.util.spec_from_file_location("plan_test_case_quality_gate", script_path)
    assert spec and spec.loader
    planner = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = planner
    spec.loader.exec_module(planner)

    plan = planner.build_plan(
        "登录并创建智能体",
        "1. 打开登录页\n2. 输入账号和密码\n3. 创建智能体",
        tmp_path / "empty_page_objects",
        None,
    )

    assert [item["id"] for item in plan["requirements"]] == [
        "requirement_1",
        "requirement_2",
        "requirement_3",
    ]
    assert plan["metadata"]["quality_gate"]["status"] == "blocked"
    assert plan["metadata"]["can_compile_without_review"] is False


def test_router_quality_assertion_raises_structured_409():
    from fastapi import HTTPException
    from app.modules.automation import ui_router

    blocked_plan = {
        "requirements": [
            {"id": "r1", "text": "创建智能体", "critical": True, "mapped_steps": []}
        ],
        "steps": [{"step": 1, "type": "runtime", "action": "navigate"}],
    }

    try:
        ui_router._assert_plan_quality(blocked_plan)
    except HTTPException as exc:
        assert exc.status_code == 409
        assert exc.detail["code"] == "ui_plan_quality_blocked"
        assert exc.detail["quality_gate"]["status"] == "blocked"
    else:
        raise AssertionError("blocked plan should raise HTTPException")


def test_login_fixture_passes_simple_login_and_blocks_cross_page_case(tmp_path):
    import importlib.util
    import json
    import sys
    from pathlib import Path

    backend_root = Path(__file__).resolve().parents[1]
    builder_path = backend_root / "app/modules/automation/skills/ui/page-object-builder/scripts/build_page_object.py"
    planner_path = backend_root / "app/modules/automation/skills/ui/ui-test-case-planner/scripts/plan_test_case.py"
    builder_spec = importlib.util.spec_from_file_location("quality_e2e_builder", builder_path)
    assert builder_spec and builder_spec.loader
    builder = importlib.util.module_from_spec(builder_spec)
    builder_spec.loader.exec_module(builder)
    planner_spec = importlib.util.spec_from_file_location("quality_e2e_planner", planner_path)
    assert planner_spec and planner_spec.loader
    planner = importlib.util.module_from_spec(planner_spec)
    sys.modules[planner_spec.name] = planner
    planner_spec.loader.exec_module(planner)

    fixture = json.loads((backend_root / "tests/fixtures/ui/login_page_elements.json").read_text(encoding="utf-8"))
    page_root = tmp_path / "page_objects"
    builder.build(fixture, page_root, "login")
    simple_plan = planner.build_plan("验证码登录", "1. 输入账号和密码\n2. 识别验证码\n3. 点击登录", page_root, None)
    blocked_plan = planner.build_plan(
        "发布自主规划agent",
        "1. 输入账号和密码\n2. 识别验证码\n3. 点击登录\n4. 进入智能体管理\n5. 点击新建\n6. 输入名称\n7. 选择模型\n8. 配置变量\n9. 保存智能体\n10. 发布智能体\n11. 返回列表\n12. 验证发布成功",
        page_root,
        None,
    )

    assert simple_plan["metadata"]["quality_gate"]["status"] == "passed"
    assert blocked_plan["metadata"]["quality_gate"]["status"] == "blocked"
    assert blocked_plan["metadata"]["can_compile_without_review"] is False
    assert any(item["status"] == "uncovered" for item in blocked_plan["requirements"])
