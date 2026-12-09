import pytest

pytestmark = pytest.mark.asyncio


async def test_execute_workflow_uses_done_assistant_text_when_no_tokens(monkeypatch):
    from types import SimpleNamespace

    from app.agent.core import AgentEvent
    from app.services.workflow_executor import execute_workflow

    class FakeAgentCore:
        def __init__(self, **_kwargs):
            pass

        async def run(self, **_kwargs):
            yield AgentEvent(kind="done", assistant_text="# 测试用例\n\n## 登录模块")

    monkeypatch.setattr("app.services.workflow_executor.AgentCore", FakeAgentCore)
    monkeypatch.setattr(
        "app.services.workflow_executor.discover_skills",
        lambda _skills_dir: [SimpleNamespace(
            name="generate-functional-test-cases",
            valid=True,
            body="# Generate Functional Test Cases",
        )],
    )
    monkeypatch.setattr("app.services.workflow_executor.get_client", lambda _config: object())

    events = [
        event async for event in execute_workflow(
            content="需求内容",
            nodes=[{
                "id": "cases",
                "type": "case-generation",
                "data": {
                    "label": "用例生成",
                    "skill": "generate-functional-test-cases",
                },
            }],
            edges=[],
            model_config=SimpleNamespace(provider="openai"),
        )
    ]

    node_end = next(event for event in events if event["kind"] == "node_end")
    assert node_end["output"] == "# 测试用例\n\n## 登录模块"


async def test_execute_workflow_retries_when_model_only_echoes_skill_command(monkeypatch):
    from types import SimpleNamespace

    from app.agent.core import AgentEvent
    from app.services.workflow_executor import execute_workflow

    calls = []

    class FakeAgentCore:
        def __init__(self, **_kwargs):
            pass

        async def run(self, **kwargs):
            calls.append(kwargs["user_content"])
            if len(calls) == 1:
                yield AgentEvent(
                    kind="done",
                    assistant_text="/requirements-analysis 分析需求文档",
                )
            else:
                yield AgentEvent(
                    kind="done",
                    assistant_text="# 需求分析\n\n已完成有效分析。",
                )

    skill = SimpleNamespace(
        name="requirements-analysis",
        valid=True,
        body="# Requirements Analysis",
        source_path="workspace/Skills/requirements-analysis/SKILL.md",
    )
    monkeypatch.setattr("app.services.workflow_executor.AgentCore", FakeAgentCore)
    monkeypatch.setattr(
        "app.services.workflow_executor.discover_skills",
        lambda _skills_dir: [skill],
    )
    monkeypatch.setattr(
        "app.services.workflow_executor.get_client",
        lambda _config: object(),
    )

    events = [
        event async for event in execute_workflow(
            content="需求内容",
            nodes=[{
                "id": "analysis",
                "type": "analysis",
                "data": {
                    "label": "需求分析",
                    "skill": "requirements-analysis",
                },
            }],
            edges=[],
            model_config=SimpleNamespace(provider="openai"),
        )
    ]

    node_end = next(event for event in events if event["kind"] == "node_end")
    assert node_end["output"] == "# 需求分析\n\n已完成有效分析。"
    assert len(calls) == 2
    assert "上一次仅返回了 Skill 调用命令" in calls[1]


async def test_execute_workflow_injects_bound_skill_without_slash_command(monkeypatch):
    from types import SimpleNamespace

    from app.agent.core import AgentEvent
    from app.services.workflow_executor import execute_workflow

    captured = {}

    class FakeAgentCore:
        def __init__(self, **_kwargs):
            pass

        async def run(self, **kwargs):
            captured["user_content"] = kwargs["user_content"]
            yield AgentEvent(kind="done", assistant_text="# 测试用例\n\n## 登录模块")

    skill = SimpleNamespace(
        name="generate-functional-test-cases",
        valid=True,
        body="# Generate Functional Test Cases\n\n只输出测试用例。",
        source_path="workspace/skills/generate-functional-test-cases/SKILL.md",
    )

    monkeypatch.setattr("app.services.workflow_executor.AgentCore", FakeAgentCore)
    monkeypatch.setattr("app.services.workflow_executor.discover_skills", lambda _skills_dir: [skill])
    monkeypatch.setattr("app.services.workflow_executor.get_client", lambda _config: object())

    events = [
        event async for event in execute_workflow(
            content="需求内容",
            nodes=[{
                "id": "cases",
                "type": "case-generation",
                "data": {
                    "label": "用例生成",
                    "skill": "generate-functional-test-cases",
                },
            }],
            edges=[],
            model_config=SimpleNamespace(provider="openai"),
        )
    ]

    assert events[-1]["kind"] == "done"
    assert not captured["user_content"].startswith("/generate-functional-test-cases")
    assert '<skill name="generate-functional-test-cases"' in captured["user_content"]
    assert "禁止只返回、复述或解释 `/skill` 调用命令" in captured["user_content"]
    assert "## 工作流输入\n\n需求内容" in captured["user_content"]


async def test_execute_workflow_dispatches_tool_skill_without_llm(monkeypatch):
    from types import SimpleNamespace

    from app.services.workflow_executor import execute_workflow

    called = {}

    async def fake_dispatch_tool(name, args, workspace, write_base):
        from app.agent.tools.registry import ToolResult

        called["name"] = name
        called["args"] = args
        return ToolResult(
            ok=True,
            content="# 融智链上传报告\n\n上传成功 3 条，失败 0 条。",
            detail="上传完成：总数 3，成功 3，失败 0",
        )

    skill = SimpleNamespace(
        name="test-skill-case-sync",
        valid=True,
        command_dispatch="tool",
        command_tool="teamcycle_case_sync",
        command_template={"raw_context": "{raw_args}"},
    )
    monkeypatch.setattr("app.services.workflow_executor.discover_skills", lambda _skills_dir: [skill])
    monkeypatch.setattr("app.services.workflow_executor.get_client", lambda _config: object())
    monkeypatch.setattr("app.services.workflow_executor.dispatch_tool", fake_dispatch_tool)

    events = [
        event async for event in execute_workflow(
            content="## 当前需求上下文\n\n- 项目名称：百工\n\n# 测试用例",
            nodes=[{
                "id": "sync",
                "data": {"label": "上传融智链", "skill": "test-skill-case-sync"},
            }],
            edges=[],
            model_config=SimpleNamespace(provider="openai"),
        )
    ]

    assert called["name"] == "teamcycle_case_sync"
    assert called["args"]["raw_context"].startswith("## 当前需求上下文")
    assert any(event["kind"] == "tool" and event["tool_status"] == "ok" for event in events)
    node_end = next(event for event in events if event["kind"] == "node_end")
    assert node_end["output"].startswith("# 融智链上传报告")
