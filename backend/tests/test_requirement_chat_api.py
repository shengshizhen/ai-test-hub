from collections import deque
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from app.services.provider import ProviderEvent
from app.agent.tools.registry import ToolResult

from app.config import settings
from app.db import session as db_session
from app.db.models import ModelConfig, ProjectMember, Skill, SkillInvocation


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def isolated_requirement_chat_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")


VALID_SKILL = """---
name: requirement-writer
description: 将讨论整理成结构化需求文档
---

# 需求文档

根据需求上下文和共享对话，整理一份清晰的需求文档。
"""

TOOL_DISPATCH_SKILL = """---
name: test-skill-case-sync
description: 将最终测试用例上传到融智链
command-dispatch: tool
command-tool: teamcycle_case_sync
command-template:
  raw_context: "{raw_args}"
---

# 融智链测试用例同步
"""


class _OrderedModelClient:
    def __init__(self, *responses: str):
        self.responses = deque(responses)
        self.calls: list[tuple[list[dict], int]] = []

    async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
        self.calls.append((messages, max_tokens))
        return self.responses.popleft()

    async def chat_stream(self, messages, tools=None):
        self.calls.append((messages, -1))
        for token in self.responses.popleft():
            yield ProviderEvent(kind="token", text=token)
        yield ProviderEvent(kind="finish", finish_reason="stop")


async def _login(client, username: str) -> None:
    await client.post(
        "/api/auth/register",
        json={"username": username, "password": "secret123"},
    )
    response = await client.post(
        "/api/auth/login",
        json={"username": username, "password": "secret123"},
    )
    assert response.status_code == 200


async def _project_and_requirement(client, owner: str = "chat_owner") -> tuple[int, int]:
    await _login(client, owner)
    project = await client.post("/api/projects", json={"name": "需求协作项目"})
    assert project.status_code == 201, project.text
    pid = project.json()["id"]
    requirement = await client.post(
        f"/api/projects/{pid}/requirements",
        json={"title": "共享需求对话", "manager": "产品经理"},
    )
    assert requirement.status_code == 201, requirement.text
    return pid, requirement.json()["id"]


async def _add_default_model(pid: int) -> None:
    async with db_session.SessionLocal() as db:
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai",
                model="test-model",
                secret_id=None,
                is_default=True,
            )
        )
        await db.commit()


def _install_model(monkeypatch, *responses: str) -> _OrderedModelClient:
    from app.services import requirement_chat_service

    fake = _OrderedModelClient(*responses)
    monkeypatch.setattr(requirement_chat_service, "get_client", lambda _config: fake)
    return fake


async def test_mysql_init_repairs_requirement_chat_table(monkeypatch):
    calls: list[str] = []

    class _FakeConnection:
        dialect = SimpleNamespace(name="mysql")

        async def run_sync(self, _function):
            calls.append("create_all")

    class _FakeBegin:
        async def __aenter__(self):
            return _FakeConnection()

        async def __aexit__(self, exc_type, exc, traceback):
            return False

    class _FakeEngine:
        dialect = SimpleNamespace(name="mysql")

        def begin(self):
            return _FakeBegin()

    async def _noop(_connection):
        return None

    async def _record_chat_repair(_connection):
        calls.append("requirement_chat")

    monkeypatch.setattr(db_session, "engine", _FakeEngine())
    for helper_name in (
        "_ensure_requirements_extra_columns",
        "_ensure_pipeline_runs_requirement_id",
        "_ensure_workflow_node_runs_message_column",
        "_ensure_teamcycle_project_columns",
        "_ensure_project_git_columns",
        "_ensure_teamcycle_requirement_columns",
        "_ensure_user_git_credentials_table",
    ):
        monkeypatch.setattr(db_session, helper_name, _noop)
    monkeypatch.setattr(
        db_session,
        "_ensure_requirement_chat_messages_table",
        _record_chat_repair,
    )

    await db_session.init_db()

    assert calls == ["create_all", "requirement_chat"]


async def test_requirement_chat_is_shared_between_project_members(client, monkeypatch):
    pid, rid = await _project_and_requirement(client)
    await client.post(
        "/api/auth/register",
        json={"username": "chat_member", "password": "secret123"},
    )
    added = await client.post(
        f"/api/projects/{pid}/members",
        json={"username": "chat_member"},
    )
    assert added.status_code == 201, added.text
    await _add_default_model(pid)
    _install_model(monkeypatch, '{"skillKey": null}', "这是共享回答")

    sent = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "请评审这个需求"},
    )
    assert sent.status_code == 201, sent.text
    assert [item["role"] for item in sent.json()] == ["user", "assistant"]

    await client.post(
        "/api/auth/login",
        json={"username": "chat_member", "password": "secret123"},
    )
    listed = await client.get(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages"
    )
    assert listed.status_code == 200, listed.text
    assert [item["content"] for item in listed.json()] == [
        "请评审这个需求",
        "这是共享回答",
    ]


async def test_requirement_chat_requires_default_model(client):
    pid, rid = await _project_and_requirement(client)

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "开始讨论"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "请先去模型管理配置模型"


async def test_requirement_chat_routes_to_valid_skill_and_records_skill_key(
    client, monkeypatch, tmp_path,
):
    workspace = tmp_path / "workspace"
    skill_dir = workspace / "skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    monkeypatch.setattr(settings, "workspace_dir", workspace)

    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    async with db_session.SessionLocal() as db:
        db.add(
            Skill(
                name="requirement-writer",
                description="将讨论整理成结构化需求文档",
                enabled=True,
            )
        )
        await db.commit()
    fake = _install_model(
        monkeypatch,
        '{"action": "skill", "skillKey": "requirement-writer"}',
        "已按需求文档 Skill 整理",
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "请整理为需求文档"},
    )

    assert response.status_code == 201, response.text
    user_message, assistant_message = response.json()
    assert user_message["skill_key"] is None
    assert assistant_message["skill_key"] == "requirement-writer"
    final_system = fake.calls[1][0][0]["content"]
    assert "# 需求文档" in final_system
    assert f"tasks/{rid}-共享需求对话/requirement-writer" in final_system
    output_dir = workspace / final_system.split("输出目录：", 1)[1].splitlines()[0]
    assert output_dir.is_dir()
    generated = list(output_dir.glob("response-*.md"))
    assert len(generated) == 1
    assert generated[0].read_text(encoding="utf-8") == "已按需求文档 Skill 整理"


async def test_invalid_router_output_falls_back_to_plain_chat(
    client, monkeypatch, tmp_path,
):
    workspace = tmp_path / "workspace"
    skill_dir = workspace / "skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    fake = _install_model(monkeypatch, "not-json", "普通对话回答")

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "随便聊聊"},
    )

    assert response.status_code == 201, response.text
    assert response.json()[1]["skill_key"] is None
    assert "# 需求文档" not in fake.calls[1][0][0]["content"]
    assert not any(
        path.name == "requirement-writer"
        for path in workspace.rglob("requirement-writer")
        if "output" in path.parts
    )


async def test_requirement_chat_does_not_run_skill_without_explicit_skill_action(
    client, monkeypatch,
):
    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    skill_dir = project_root / "Skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    fake = _install_model(
        monkeypatch,
        '{"skillKey": "requirement-writer"}',
        "这是普通模型回答",
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/stream",
        json={"content": "这个需求你怎么看？", "references": []},
    )

    assert response.status_code == 200, response.text
    assert "event: skill" not in response.text
    history = (
        await client.get(
            f"/api/projects/{pid}/requirements/{rid}/chat/messages"
        )
    ).json()
    assert history[-1]["content"] == "这是普通模型回答"
    assert history[-1]["skill_key"] is None
    assert len(fake.calls) == 2


async def test_first_chat_creates_log_without_input_or_output_directories(
    client, monkeypatch, tmp_path,
):
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    _install_model(monkeypatch, '{"skillKey": null}', "首次回答")

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "第一次对话"},
    )

    assert response.status_code == 201, response.text
    requirement_roots = list(workspace.glob("*-需求协作项目/tasks/*-共享需求对话"))
    assert len(requirement_roots) == 1
    assert not (requirement_roots[0] / "input").exists()
    assert not (requirement_roots[0] / "output").exists()
    assert (requirement_roots[0] / "execution-log.json").is_file()


async def test_non_member_cannot_read_or_send_requirement_chat(client, monkeypatch):
    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    await _login(client, "chat_outsider")

    read = await client.get(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages"
    )
    sent = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "越权消息"},
    )

    assert read.status_code == 403
    assert sent.status_code == 403


async def test_requirement_chat_previews_an_allowed_reference(client):
    pid, rid = await _project_and_requirement(client)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    knowledge = project_root / "kb" / "产品规范.md"
    knowledge.write_text("# 产品规范\n支持在线查看", encoding="utf-8")

    response = await client.get(
        f"/api/projects/{pid}/requirements/{rid}/chat/sources/preview",
        params={"path": "kb/产品规范.md"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "name": "产品规范.md",
        "path": "kb/产品规范.md",
        "content": "# 产品规范\n支持在线查看",
    }


async def test_requirement_chat_streams_tokens_and_persists_references(
    client, monkeypatch,
):
    pid, rid = await _project_and_requirement(client)
    await _add_default_model(pid)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    skill_dir = project_root / "Skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    knowledge = project_root / "kb" / "产品规范.md"
    knowledge.write_text("# 产品规范\n必须支持流式输出", encoding="utf-8")
    _install_model(
        monkeypatch,
        '{"action": "skill", "skillKey": "requirement-writer"}',
        ["流", "式", "回答"],
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/stream",
        json={
            "content": "请回答",
            "references": ["kb/产品规范.md"],
        },
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: token" in response.text
    assert '"delta": "流"' in response.text
    assert "event: done" in response.text
    history = (
        await client.get(
            f"/api/projects/{pid}/requirements/{rid}/chat/messages"
        )
    ).json()
    assert history[0]["references"] == ["kb/产品规范.md"]
    assert history[1]["content"] == "流式回答"
    generated = list(
        (
            project_root
            / "tasks"
            / f"{rid}-共享需求对话"
            / "requirement-writer"
        ).glob("response-*.md")
    )
    assert len(generated) == 1
    assert generated[0].read_text(encoding="utf-8") == "流式回答"
    requirement_root = project_root / "tasks" / f"{rid}-共享需求对话"
    assert not (requirement_root / "input").exists()
    assert not (requirement_root / "output").exists()
    execution_log = json.loads(
        (requirement_root / "execution-log.json").read_text(encoding="utf-8")
    )
    assert execution_log["requirement"]["id"] == rid
    assert execution_log["executions"][-1]["execution_type"] == "skill"
    assert execution_log["executions"][-1]["skill_key"] == "requirement-writer"
    assert execution_log["executions"][-1]["response_file"].endswith(
        "/requirement-writer/response-2.md"
    )


async def test_requirement_chat_dispatches_deterministic_sync_tool_instead_of_faking_report(
    client, monkeypatch,
):
    pid, rid = await _project_and_requirement(client, owner="sync_owner")
    await _add_default_model(pid)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    skill_dir = project_root / "Skills" / "test-skill-case-sync"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(TOOL_DISPATCH_SKILL, encoding="utf-8")
    cases = project_root / "kb" / "最终采纳测试用例.md"
    cases.parent.mkdir(parents=True, exist_ok=True)
    cases.write_text("# 测试用例\n\n### tc-p1:登录成功", encoding="utf-8")
    fake = _install_model(
        monkeypatch,
        '{"action": "skill", "skillKey": "test-skill-case-sync"}',
    )
    dispatched = {}

    async def fake_dispatch(name, args, workspace, write_base=None):
        dispatched.update({
            "name": name,
            "args": args,
            "workspace": workspace,
            "write_base": write_base,
        })
        return ToolResult(
            ok=True,
            content="# 融智链上传报告\n\n上传成功：1",
            detail="上传完成：总数 1，成功 1，失败 0",
            args={"raw_context": "[已省略]"},
        )

    monkeypatch.setattr(
        "app.services.requirement_chat_service.dispatch_tool",
        fake_dispatch,
        raising=False,
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/stream",
        json={
            "content": "把最终用例上传到融智链",
            "references": ["kb/最终采纳测试用例.md"],
        },
    )

    assert response.status_code == 200, response.text
    assert dispatched["name"] == "teamcycle_case_sync"
    assert dispatched["workspace"] == project_root
    assert dispatched["write_base"].name == "test-skill-case-sync"
    assert "- 项目名称：需求协作项目" in dispatched["args"]["raw_context"]
    assert "- 绑定需求名称：共享需求对话" in dispatched["args"]["raw_context"]
    assert "- 当前登录用户：sync_owner" in dispatched["args"]["raw_context"]
    assert "# 测试用例" in dispatched["args"]["raw_context"]
    assert "# 融智链上传报告" in response.text
    assert len(fake.calls) == 1


async def test_requirement_chat_upload_and_sources_are_requirement_scoped(
    client,
):
    pid, rid = await _project_and_requirement(client)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    knowledge = project_root / "kb" / "接口约束.md"
    knowledge.write_text("# 接口约束", encoding="utf-8")
    artifact = (
        project_root
        / "tasks"
        / f"{rid}-共享需求对话"
        / "writer"
        / "需求文档.md"
    )
    artifact.parent.mkdir(parents=True)
    artifact.write_text("# 需求文档", encoding="utf-8")

    uploaded = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/upload",
        files={"file": ("补充说明.md", b"# supplement", "text/markdown")},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["path"].endswith("/attachments/补充说明.md")

    sources = await client.get(
        f"/api/projects/{pid}/requirements/{rid}/chat/sources"
    )
    assert sources.status_code == 200, sources.text
    assert [item["path"] for item in sources.json()["knowledge"]] == [
        "kb/接口约束.md"
    ]
    assert [item["path"] for item in sources.json()["artifacts"]] == [
        f"tasks/{rid}-共享需求对话/writer/需求文档.md"
    ]


async def test_requirement_chat_skill_usage_records_automatic_invocation(client, monkeypatch):
    pid, rid = await _project_and_requirement(client, owner="usage_owner")
    await _add_default_model(pid)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    skill_dir = project_root / "Skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    _install_model(monkeypatch, '{"action": "skill", "skillKey": "requirement-writer"}', "unchanged answer")
    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/messages",
        json={"content": "write the requirement"},
    )
    assert response.status_code == 201, response.text
    assert response.json()[1]["content"] == "unchanged answer"
    async with db_session.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
        member = (await db.execute(select(ProjectMember).where(ProjectMember.project_id == pid))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.requirement_id == rid
    assert invocation.skill_name == "requirement-writer"
    assert invocation.skill_source == "project"
    assert invocation.caller_type == "user"
    assert invocation.invocation_kind == "automatic"
    assert invocation.source_module == "requirement_chat"
    assert invocation.user_id == member.user_id
    assert invocation.status == "succeeded"


async def test_requirement_chat_stream_skill_usage_records_success(client, monkeypatch):
    pid, rid = await _project_and_requirement(client, owner="stream_usage_owner")
    await _add_default_model(pid)
    project_root = settings.workspace_dir / f"{pid}-需求协作项目"
    skill_dir = project_root / "Skills" / "requirement-writer"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(VALID_SKILL, encoding="utf-8")
    _install_model(monkeypatch, '{"action": "skill", "skillKey": "requirement-writer"}', ["streamed answer"])
    response = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/chat/stream",
        json={"content": "write the requirement", "references": []},
    )
    assert response.status_code == 200, response.text
    assert "event: done" in response.text
    async with db_session.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.status == "succeeded"
    assert invocation.source_module == "requirement_chat"
