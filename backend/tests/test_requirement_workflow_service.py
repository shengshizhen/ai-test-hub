import pytest
from datetime import date


def test_ordered_nodes_excludes_boundaries_and_follows_edges():
    from app.services.requirement_workflow_service import ordered_workflow_nodes

    graph = {
        "nodes": [
            {"id": "end", "type": "end"},
            {"id": "design", "type": "plan-design", "data": {"label": "方案设计"}},
            {"id": "start", "type": "start"},
            {"id": "analyze", "type": "requirement-analysis", "data": {"label": "需求分析"}},
        ],
        "edges": [
            {"source": "start", "target": "analyze"},
            {"source": "analyze", "target": "design"},
            {"source": "design", "target": "end"},
        ],
    }

    assert [node["id"] for node in ordered_workflow_nodes(graph)] == ["analyze", "design"]


def test_ordered_nodes_rejects_cycle():
    from app.services.requirement_workflow_service import WorkflowStateError, ordered_workflow_nodes

    graph = {
        "nodes": [{"id": "a", "type": "plan-design"}, {"id": "b", "type": "case-design"}],
        "edges": [{"source": "a", "target": "b"}, {"source": "b", "target": "a"}],
    }

    with pytest.raises(WorkflowStateError, match="环"):
        ordered_workflow_nodes(graph)


def test_build_node_input_orders_original_then_previous_reports():
    from app.services.requirement_workflow_service import build_node_input

    content = build_node_input(
        source_refs=["design", "original", "analyze"],
        original_content="原始需求正文",
        prior_reports={"analyze": "分析报告", "design": "设计报告"},
        ordered_prior_ids=["analyze", "design"],
    )

    assert content.index("原始需求正文") < content.index("分析报告") < content.index("设计报告")


def test_build_node_input_includes_requirement_workflow_context():
    from app.services.requirement_workflow_service import build_node_input

    content = build_node_input(
        source_refs=["original"],
        original_content="原始需求正文",
        prior_reports={},
        ordered_prior_ids=[],
        workflow_context={
            "project_name": "百工",
            "requirement_title": "需求上传融智链",
            "current_username": "alice",
        },
    )

    assert "## 当前需求上下文" in content
    assert "- 项目名称：百工" in content
    assert "- 绑定需求名称：需求上传融智链" in content
    assert "- 当前登录用户：alice" in content
    assert content.index("当前需求上下文") < content.index("原始需求正文")


def test_build_node_input_rejects_unknown_source():
    from app.services.requirement_workflow_service import WorkflowStateError, build_node_input

    with pytest.raises(WorkflowStateError, match="数据来源"):
        build_node_input(
            source_refs=["future"],
            original_content="原始需求正文",
            prior_reports={"analyze": "分析报告"},
            ordered_prior_ids=["analyze"],
        )


def test_build_adopted_testcase_markdown_keeps_only_selected_steps():
    from app.services.requirement_workflow_service import build_adopted_testcase_markdown

    content = """# 测试用例

## 登录模块

### tc-p1:正确账号密码登录
##### pc:前置条件
###### 用户已注册且账号状态正常
##### 步骤1:打开登录页面
###### 结果1:显示用户名和密码输入框
##### 步骤2:输入正确账号密码并点击登录
###### 结果2:登录成功并进入首页

### tc-p2:错误密码登录失败
##### pc:前置条件
###### 用户已注册
##### 步骤1:输入错误密码并点击登录
###### 结果1:提示账号或密码错误
<!-- adopted-step:tc-p1:正确账号密码登录#step:2 -->
"""

    adopted = build_adopted_testcase_markdown(content)

    assert adopted.startswith("# 测试用例")
    assert "## 登录模块" in adopted
    assert "### tc-p1:正确账号密码登录" in adopted
    assert "##### 步骤2:输入正确账号密码并点击登录" in adopted
    assert "###### 结果2:登录成功并进入首页" in adopted
    assert "步骤1:打开登录页面" not in adopted
    assert "tc-p2:错误密码登录失败" not in adopted
    assert "adopted-step" not in adopted


def test_build_testcase_adoption_analysis_markdown_adds_case_level_marks():
    from app.services.requirement_workflow_service import build_testcase_adoption_analysis_markdown

    content = """# 测试用例

## 登录模块

#### tc-p1:正确账号密码登录
##### pc:前置条件
###### 用户已注册且账号状态正常
##### 步骤1:打开登录页面
###### 结果1:显示用户名和密码输入框
##### 步骤2:输入正确账号密码并点击登录
###### 结果2:登录成功并进入首页

#### tc-p2:错误密码登录失败
##### pc:前置条件
###### 用户已注册
##### 步骤1:输入错误密码并点击登录
###### 结果1:提示账号或密码错误
<!-- adopted-step:tc-p1:正确账号密码登录#step:2 -->
"""

    analysis_input = build_testcase_adoption_analysis_markdown(content)

    assert analysis_input.startswith("# 测试用例")
    assert "#### tc-p1:正确账号密码登录" in analysis_input
    assert "#### tc-p2:错误密码登录失败" in analysis_input
    assert "<!-- adopted:tc-p1:正确账号密码登录 -->" in analysis_input
    assert "<!-- adopted:tc-p2:错误密码登录失败 -->" not in analysis_input
    assert "adopted-step" not in analysis_input


def test_build_adopted_testcase_markdown_accepts_case_level_marks():
    from app.services.requirement_workflow_service import build_adopted_testcase_markdown

    content = """# 测试用例

## 登录模块

#### tc-p1:正确账号密码登录
##### pc:前置条件
###### 用户已注册且账号状态正常
##### 步骤1:打开登录页面
###### 结果1:显示用户名和密码输入框

#### tc-p2:错误密码登录失败
##### pc:前置条件
###### 用户已注册
##### 步骤1:输入错误密码并点击登录
###### 结果1:提示账号或密码错误
<!-- adopted:tc-p1:正确账号密码登录 -->
"""

    adopted = build_adopted_testcase_markdown(content)

    assert "#### tc-p1:正确账号密码登录" not in adopted
    assert "### tc-p1:正确账号密码登录" in adopted
    assert "步骤1:打开登录页面" in adopted
    assert "tc-p2:错误密码登录失败" not in adopted
    assert "adopted:" not in adopted


def test_workflow_node_name_matches_canvas_builtin_type_name():
    from app.services.requirement_workflow_service import workflow_node_name

    node = {
        "id": "custom-id",
        "type": "plan-design",
        "data": {"label": "错误的旧名称"},
    }

    assert workflow_node_name(node) == "方案设计"


def test_workflow_document_directory_uses_readable_stable_hierarchy():
    from app.services.requirement_workflow_service import workflow_node_directory

    assert workflow_node_directory(
        project_name="项目 / Alpha", project_id=7,
        requirement_title="邮件: 触发器", requirement_id=12,
        create_date=date(2026, 7, 14), run_id=21,
        node_name="需求分析", node_id="analyze",
    ) == (
        "7-项目-Alpha/tasks/12-邮件-触发器/"
        "output/需求分析-analyze"
    )


def test_normalize_node_output_extracts_written_markdown():
    from app.services.requirement_workflow_service import normalize_node_output

    raw = (
        '[调用 write] {"path":"测试报告.md","content":"# 标题\\n\\n| A | B |\\n| --- | --- |\\n| 1 | 2 |"}'
    )

    assert normalize_node_output(raw) == "# 标题\n\n| A | B |\n| --- | --- |\n| 1 | 2 |"


def test_normalize_node_output_keeps_plain_markdown():
    from app.services.requirement_workflow_service import normalize_node_output

    text = "# 标题\n\n- 项目 A\n- 项目 B"

    assert normalize_node_output(text) == text


def test_recover_written_report_uses_explicit_write_path(tmp_path, monkeypatch):
    from app.config import settings
    from app.services.requirement_workflow_service import recover_written_report

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    content = (
        "# Scope Report\n\n"
        "This report was written before the workflow raised an error.\n\n"
        "| Area | Risk |\n"
        "| --- | --- |\n"
        "| Login | Medium |\n"
    )
    content += (
        "\n## 1. Change Summary\n\n"
        "The workflow created a complete report before a later tool failure stopped execution.\n\n"
        "## 2. Impact Analysis\n\n"
        "The affected modules include authentication, asset registration, approval routing, and audit logs.\n\n"
        "## 3. Test Scope\n\n"
        "P0 covers the main happy path and blocking permission checks. P1 covers query, export, and batch operations. "
        "P2 covers compatibility, performance, security, and migration verification for non-blocking risk areas.\n\n"
        "## 4. Risk Assessment\n\n"
        "The main risks are inconsistent workflow state, missing audit records, and unauthorized data access. "
        "Each risk must have targeted positive, negative, and regression scenarios before release.\n"
    )
    target = workspace / "output" / "scope.md"
    target.parent.mkdir(parents=True)
    target.write_text(content, encoding="utf-8")

    assert recover_written_report(
        node_name="scope",
        scan_dirs=["missing"],
        written_paths=["output/scope.md"],
    ) == ("output/scope.md", content)


def test_recover_written_report_rejects_short_written_file(tmp_path, monkeypatch):
    from app.config import settings
    from app.services.requirement_workflow_service import recover_written_report

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    target = workspace / "test-write.md"
    target.parent.mkdir(parents=True)
    target.write_text(
        "# 测试范围分析报告\n\n## 1. 变更概述\n\n### 1.1 项目基本信",
        encoding="utf-8",
    )

    assert recover_written_report(
        node_name="测试范围分析",
        scan_dirs=["missing"],
        written_paths=["test-write.md"],
    ) is None


def test_build_skill_failure_analysis_summarizes_tool_events():
    from datetime import datetime
    from types import SimpleNamespace

    from app.services.requirement_workflow_service import build_skill_failure_analysis

    report = build_skill_failure_analysis(
        run=SimpleNamespace(id=152),
        node=SimpleNamespace(
            id=93,
            node_name="架构图生成",
            started_at=datetime(2026, 7, 21, 12, 50, 46),
        ),
        error_text="工具执行失败次数过多，已停止",
        tool_events=[
            {
                "time": datetime(2026, 7, 21, 12, 53, 23),
                "name": "read",
                "status": "error",
                "detail": "暂不支持读取此格式: .mmd",
            },
            {
                "time": datetime(2026, 7, 21, 12, 53, 24),
                "name": "write",
                "status": "ok",
                "detail": "已写入 架构图.md（2150 字符）",
            },
        ],
        written_paths=["output/架构图.md"],
    )

    assert "# Run#152 - 架构图生成异常分析" in report
    assert "| 20:53:23 | read | 失败：暂不支持读取此格式: .mmd |" in report
    assert "read 工具执行失败" in report
    assert "`output/架构图.md`" in report


async def test_next_attempt_no_allocates_increasing_attempts():
    from app.db import session as dbs
    from app.db.models import Project, User
    from app.services.skill_usage_service import next_attempt_no

    async with dbs.SessionLocal() as db:
        user = User(username="attempt_owner", password_hash="x")
        db.add(user)
        await db.flush()
        project = Project(name="Attempt Project", owner_id=user.id)
        db.add(project)
        await db.commit()
        project_id = project.id

    first = await next_attempt_no(project_id, "workflow:1:node:1")
    second = await next_attempt_no(project_id, "workflow:1:node:1")
    third = await next_attempt_no(project_id, "workflow:1:node:2")
    assert (first, second, third) == (1, 2, 1)


async def test_execute_node_task_records_skill_invocation(client, monkeypatch):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import (
        ModelConfig,
        PipelineRun,
        Requirement,
        SkillInvocation,
        TestSuite,
        User,
        WorkflowNodeRun,
    )

    await client.post(
        "/api/auth/register",
        json={"username": "wf_node_owner", "password": "secret123"},
    )
    await client.post(
        "/api/auth/login",
        json={"username": "wf_node_owner", "password": "secret123"},
    )
    pid = (await client.post("/api/projects", json={"name": "Workflow Project"})).json()["id"]

    async with dbs.SessionLocal() as db:
        user = await db.scalar(
            select(User).where(User.username == "wf_node_owner")
        )
        suite = TestSuite(project_id=pid, name="Suite")
        db.add(suite)
        await db.flush()
        requirement = Requirement(
            project_id=pid,
            title="邮件触发器",
            type="功能需求",
            manager=user.username if user is not None else "owner",
        )
        db.add(requirement)
        await db.flush()
        run = PipelineRun(
            project_id=pid,
            suite_id=suite.id,
            model_config_ids=[],
            requirement_id=requirement.id,
            status="running",
            workflow_status="running",
            trigger_context={"source": "requirement", "material_content": "需求材料"},
            graph_snapshot={
                "nodes": [{
                    "id": "analyze",
                    "type": "requirement-analysis",
                    "data": {"label": "需求分析", "skill": "requirement-analysis"},
                }],
                "edges": [],
            },
        )
        db.add(run)
        await db.flush()
        node = WorkflowNodeRun(
            run_id=run.id,
            node_id="analyze",
            node_name="需求分析",
            node_type="requirement-analysis",
            position=0,
            status="running",
            source_refs=["original"],
        )
        db.add(node)
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai",
                model="test",
                secret_id=None,
                is_default=True,
            )
        )
        await db.commit()
        run_id = run.id
        node_row_id = node.id
        requirement_id = requirement.id

    async def fake_execute_workflow(**kwargs):
        yield {"kind": "node_start", "node_id": "analyze", "node_name": "需求分析"}
        yield {"kind": "node_end", "node_id": "analyze", "output": "需求分析报告"}
        yield {"kind": "done", "full_output": "需求分析报告"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )

    from app.services.requirement_workflow_service import _execute_node_task

    await _execute_node_task(run_id, node_row_id)

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.skill_name == "requirement-analysis"
    assert invocation.skill_source == "project"
    assert invocation.caller_type == "system"
    assert invocation.invocation_kind == "workflow"
    assert invocation.source_module == "requirement_workflow"
    assert invocation.requirement_id == requirement_id
    assert invocation.pipeline_run_id == run_id
    assert invocation.node_run_id == node_row_id
    assert invocation.business_key == f"workflow:{run_id}:node:{node_row_id}"
    assert invocation.attempt_no == 1
    assert invocation.status == "succeeded"
