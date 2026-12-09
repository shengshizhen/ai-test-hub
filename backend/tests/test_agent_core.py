"""AgentCore 编排测试：skill 注入、turn 循环、工具执行、错误处理。"""
import json

import pytest
from unittest.mock import AsyncMock, patch

from app.agent.core import AgentCore
from app.services.provider import ProviderEvent
from app.services.skill_engine import ParsedSkill


def _resp_ok(status_code=200, body=b'{"ok":1}'):
    from unittest.mock import MagicMock
    r = MagicMock(); r.status_code = status_code; r.content = body
    r.text = body.decode(); r.headers = {}
    r.elapsed = MagicMock(total_seconds=lambda: 0.01)
    return r


class FakeClient:
    """按 scripts 序列依次返回 chat_stream 事件；记录收到的 messages。"""

    def __init__(self, scripts, provider="openai"):
        self.scripts = list(scripts)
        self.received = []
        self.provider = provider

    async def chat_stream(self, messages, tools=None):
        self.received.append(messages)
        for ev in self.scripts.pop(0):
            yield ev


def _skill(name="gen", body="指令正文 XYZ"):
    return ParsedSkill(name=name, description=f"d-{name}", body=body,
                       source_path=f"workspace/skills/{name}/SKILL.md",
                       prompt_version="h" * 64, valid=True)


def _ev_token(t):
    return ProviderEvent(kind="token", text=t)


def _ev_tool(name="read", args=None, tid="c1"):
    return ProviderEvent(kind="tool_call", tool_id=tid, tool_name=name, tool_args=args or {})


def _ev_finish(reason="stop"):
    return ProviderEvent(kind="finish", finish_reason=reason)


@pytest.mark.asyncio
async def test_plain_text_turn(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    core = AgentCore(workspace=ws, client=FakeClient([[_ev_token("hel"), _ev_token("lo"), _ev_finish()]]))
    events = [e async for e in core.run(history=[], user_content="你好")]
    tokens = "".join(e.delta for e in events if e.kind == "token")
    assert tokens == "hello"
    assert events[-1].kind == "done"
    assert events[-1].assistant_text == "hello"


@pytest.mark.asyncio
async def test_skill_activation_injects_xml(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    fake = FakeClient([[_ev_finish()]])
    core = AgentCore(workspace=ws, client=fake, skills=[_skill()])
    [e async for e in core.run(history=[], user_content="/gen 读 a.md")]
    user_msg = fake.received[0][-1]
    assert user_msg["role"] == "user"
    assert "<skill" in user_msg["content"]
    assert "指令正文 XYZ" in user_msg["content"]
    assert "读 a.md" in user_msg["content"]


@pytest.mark.asyncio
async def test_tool_use_loop(tmp_path):
    """模型先调 read，看到结果后再输出文本。"""
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "a.txt").write_text("文件内容 ABC", encoding="utf-8")
    scripts = [
        [_ev_tool("read", {"path": "a.txt"}), _ev_finish("tool_calls")],  # 第一轮：调工具
        [_ev_token("已读取到："), _ev_token("文件内容 ABC"), _ev_finish()],   # 第二轮：输出
    ]
    fake = FakeClient(scripts)
    core = AgentCore(workspace=ws, client=fake)
    events = [e async for e in core.run(history=[], user_content="读 a.txt")]
    tool_events = [e for e in events if e.kind == "tool"]
    assert len(tool_events) == 1
    assert tool_events[0].tool_name == "read" and tool_events[0].tool_status == "ok"
    # 第二轮的 messages 含 tool 结果
    second = fake.received[1]
    tool_result_msgs = [m for m in second if m.get("role") == "tool"]
    assert tool_result_msgs and "文件内容 ABC" in tool_result_msgs[0]["content"]
    tokens = "".join(e.delta for e in events if e.kind == "token")
    assert "文件内容 ABC" in tokens


@pytest.mark.asyncio
async def test_write_base_scopes_writes_without_breaking_reads(tmp_path):
    """Requirement workflow can keep skill references readable while writing artifacts under node dir."""
    ws = tmp_path / "workspace"
    node_dir = ws / "projects" / "demo" / "运行-1" / "用例生成-n5"
    (ws / "references").mkdir(parents=True)
    node_dir.mkdir(parents=True)
    (ws / "references" / "generation-rules.md").write_text("旧格式规则", encoding="utf-8")
    long_content = "x" * 80
    scripts = [
        [
            _ev_tool("read", {"path": "references/generation-rules.md"}, "r1"),
            _ev_tool("write", {"path": "功能测试用例.md", "content": long_content}, "w1"),
            _ev_finish("tool_calls"),
        ],
        [_ev_token("done"), _ev_finish()],
    ]
    fake = FakeClient(scripts)
    core = AgentCore(workspace=ws, write_base=node_dir, client=fake)

    events = [e async for e in core.run(history=[], user_content="生成用例")]

    tool_events = [event for event in events if event.kind == "tool"]
    assert [(event.tool_name, event.tool_status) for event in tool_events] == [
        ("read", "ok"),
        ("write", "ok"),
    ]
    assert (node_dir / "功能测试用例.md").read_text(encoding="utf-8") == long_content
    assert not (ws / "功能测试用例.md").exists()
    assert "已读取 references/generation-rules.md" in tool_events[0].detail
    assert "projects/demo/运行-1/用例生成-n5/功能测试用例.md" in tool_events[1].detail


@pytest.mark.asyncio
async def test_empty_write_gets_context_retry_prompt(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    scripts = [
        [_ev_tool("write", {"path": "report.md", "content": ""}), _ev_finish("tool_calls")],
        [_ev_token("retry-ready"), _ev_finish()],
    ]
    fake = FakeClient(scripts)
    core = AgentCore(workspace=ws, client=fake)

    events = [e async for e in core.run(history=[], user_content="Context: selected document ABC")]

    tool_events = [event for event in events if event.kind == "tool"]
    assert tool_events[0].tool_name == "write"
    assert tool_events[0].tool_status == "error"
    second_messages = fake.received[1]
    tool_messages = [message for message in second_messages if message.get("role") == "tool"]
    assert tool_messages
    assert "Context: selected document ABC" in tool_messages[-1]["content"]
    assert "完整 Markdown 正文" in tool_messages[-1]["content"]
    assert "retry-ready" in "".join(event.delta for event in events if event.kind == "token")


@pytest.mark.asyncio
async def test_assistant_tool_call_message_has_type_field(tmp_path):
    """发给 provider 的 assistant tool_call 消息必须含 type=function（OpenAI/DeepSeek 兼容必需）。

    DeepSeek 等严格 OpenAI 兼容服务反序列化时要求 tool_calls[].type，缺失报
    'missing field type'。标准 OpenAI 对此宽松，故需显式断言。
    """
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "a.txt").write_text("x", encoding="utf-8")
    scripts = [
        [_ev_tool("read", {"path": "a.txt"}), _ev_finish("tool_calls")],
        [_ev_finish()],
    ]
    fake = FakeClient(scripts)
    core = AgentCore(workspace=ws, client=fake)
    [e async for e in core.run(history=[], user_content="读 a.txt")]

    # 第二轮收到的 messages 含第一轮追加的 assistant tool_call 消息
    second = fake.received[1]
    assistant_calls = [m for m in second if m.get("role") == "assistant" and m.get("tool_calls")]
    assert assistant_calls, "应有 assistant tool_call 消息"
    for tc in assistant_calls[0]["tool_calls"]:
        assert tc.get("type") == "function", f"tool_call 缺 type=function: {tc}"
        assert "function" in tc and "name" in tc["function"] and "arguments" in tc["function"]


@pytest.mark.asyncio
async def test_skill_not_found_falls_back(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    fake = FakeClient([[_ev_finish()]])
    core = AgentCore(workspace=ws, client=fake, skills=[_skill("gen")])
    [e async for e in core.run(history=[], user_content="/unknown 做点什么")]
    user_msg = fake.received[0][-1]
    assert "<skill" not in user_msg["content"]
    assert "不可用" in user_msg["content"]


@pytest.mark.asyncio
async def test_provider_error_emits_error_event(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()

    from app.services.provider import ProviderError

    class PErrClient:
        provider = "openai"

        async def chat_stream(self, messages, tools=None):
            raise ProviderError("网络失败")
            yield  # noqa: 使其为异步生成器（与真实 client 契约一致：错误在首次迭代抛出）

    core = AgentCore(workspace=ws, client=PErrClient())
    events = [e async for e in core.run(history=[], user_content="hi")]
    err = [e for e in events if e.kind == "error"]
    assert len(err) == 1
    assert "网络失败" in err[0].detail


@pytest.mark.asyncio
async def test_system_prompt_has_skills_directory(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    fake = FakeClient([[_ev_finish()]])
    core = AgentCore(workspace=ws, client=fake, skills=[_skill("gen")])
    [e async for e in core.run(history=[], user_content="hi")]
    system_msg = fake.received[0][0]
    assert system_msg["role"] == "system"
    assert "<available_skills>" in system_msg["content"]
    assert "gen" in system_msg["content"]


@pytest.mark.asyncio
async def test_tool_failure_keeps_loop(tmp_path):
    """工具失败（穿越）不打断 turn，模型继续。"""
    ws = tmp_path / "workspace"
    ws.mkdir()
    scripts = [
        [_ev_tool("read", {"path": "../../etc/passwd"}), _ev_finish("tool_calls")],
        [_ev_token("无法读取"), _ev_finish()],
    ]
    core = AgentCore(workspace=ws, client=FakeClient(scripts))
    events = [e async for e in core.run(history=[], user_content="读")]
    tool_events = [e for e in events if e.kind == "tool"]
    assert tool_events[0].tool_status == "error"
    assert events[-1].kind == "done"


@pytest.mark.asyncio
async def test_command_dispatch_bypasses_provider(tmp_path):
    """command-dispatch: tool 的 skill 激活时不调用 provider，直接 dispatch 并返回确定性结果。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    fake = FakeClient([[_ev_finish()]])  # 若误走 _turn_loop 会消耗
    # 用一个 command-dispatch skill，command_tool 指向 read（确定性、不依赖网络）
    skill = ParsedSkill(name="regression-skill", description="d", body="b",
                        source_path="x", prompt_version="h"*64, valid=True,
                        command_dispatch="tool", command_tool="read")
    (ws / "fixed.txt").write_text("FIXED-RESULT", encoding="utf-8")
    core = AgentCore(workspace=ws, client=fake, skills=[skill])
    events = [e async for e in core.run(history=[], user_content="/regression-skill fixed.txt")]
    # provider 从未被调用
    assert fake.received == []
    tool_events = [e for e in events if e.kind == "tool"]
    assert len(tool_events) == 1
    assert tool_events[0].tool_name == "read"
    assert tool_events[0].tool_status == "ok"
    assert events[-1].kind == "done"
    assert "FIXED-RESULT" in events[-1].assistant_text or "FIXED-RESULT" in tool_events[0].detail


@pytest.mark.asyncio
async def test_command_dispatch_result_repeatable(tmp_path):
    """同一 command-dispatch skill 多次激活结果一致（确定性可重复）。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    (ws / "fixed.txt").write_text("STABLE", encoding="utf-8")
    skill = ParsedSkill(name="regression-skill", description="d", body="b",
                        source_path="x", prompt_version="h"*64, valid=True,
                        command_dispatch="tool", command_tool="read")
    core = AgentCore(workspace=ws, client=FakeClient([]), skills=[skill])
    ev1 = [e async for e in core.run([], "/regression-skill fixed.txt")]
    ev2 = [e async for e in core.run([], "/regression-skill fixed.txt")]
    t1 = [e for e in ev1 if e.kind == "tool"][0]
    t2 = [e for e in ev2 if e.kind == "tool"][0]
    assert t1.detail == t2.detail  # 确定性


@pytest.mark.asyncio
async def test_plain_skill_still_goes_through_turn_loop(tmp_path):
    """无 command-dispatch 的 skill 仍走 LLM 编排（探索路径零回归）。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    fake = FakeClient([[_ev_token("hi"), _ev_finish()]])
    skill = ParsedSkill(name="explore-skill", description="d", body="b",
                        source_path="x", prompt_version="h"*64, valid=True)  # 无 command_dispatch
    core = AgentCore(workspace=ws, client=fake, skills=[skill])
    events = [e async for e in core.run(history=[], user_content="/explore-skill 测一下")]
    assert len(fake.received) == 1  # provider 被调用一次
    assert "hi" in "".join(e.delta for e in events if e.kind == "token")


@pytest.mark.asyncio
async def test_command_template_placeholder_fill(tmp_path):
    """command-template 中 {host} 由用户 raw_args 填充，{token} 走 secret_refs 透传。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    # 模板型 skill，command_tool 用 http_request（mock 掉实际网络）
    skill = ParsedSkill(
        name="api-regression", description="d", body="b",
        source_path="x", prompt_version="h"*64, valid=True,
        command_dispatch="tool", command_tool="http_request",
        command_template={
            "method": "GET",
            "url": "https://{host}/get",
            "headers": {"Authorization": "Bearer {token}"},
            "expect": {"status_code": 200},
        },
    )
    captured = {}
    async def fake_dispatch(name, args, workspace):
        captured["name"] = name; captured["args"] = args
        from app.agent.tools.registry import ToolResult
        return ToolResult(ok=True, content='{"ok":1}', detail="ok", args=args)
    # 直接测 _resolve_command_args 纯函数
    core = AgentCore(workspace=ws, client=FakeClient([]), skills=[skill])
    resolved = core._resolve_command_args(skill, "host=httpbin.org")
    assert resolved["method"] == "GET"
    assert resolved["url"] == "https://httpbin.org/get"
    # {token} 仍在 headers 中（未在 raw_args 提供），保持占位等待工具层/secret 注入
    assert "Bearer {token}" == resolved["headers"]["Authorization"]
    assert resolved["expect"] == {"status_code": 200}


@pytest.mark.asyncio
async def test_command_template_raw_args_placeholder(tmp_path):
    """{raw_args}/{args} should preserve the user's original skill arguments."""
    ws = tmp_path / "workspace"; ws.mkdir()
    skill = ParsedSkill(
        name="workspace-git-sync", description="d", body="b",
        source_path="x", prompt_version="h"*64, valid=True,
        command_dispatch="tool", command_tool="bash",
        command_template={
            "command": ". workspace/skills/workspace-git-sync/scripts/sync.sh {raw_args}",
            "timeout": 120,
        },
    )
    core = AgentCore(workspace=ws, client=FakeClient([]), skills=[skill])

    resolved = core._resolve_command_args(skill, "--dry-run --push=false")

    assert resolved["command"].endswith("sync.sh --dry-run --push=false")
    assert "{raw_args}" not in resolved["command"]
    assert resolved["timeout"] == 120


@pytest.mark.asyncio
async def test_command_template_ignores_common_chinese_filler_args(tmp_path):
    """Common conversational filler after a slash command should not reach bash."""
    ws = tmp_path / "workspace"; ws.mkdir()
    skill = ParsedSkill(
        name="workspace-git-sync", description="d", body="b",
        source_path="x", prompt_version="h"*64, valid=True,
        command_dispatch="tool", command_tool="bash",
        command_template={
            "command": ". workspace/skills/workspace-git-sync/scripts/sync.sh {raw_args}",
            "timeout": 120,
        },
    )
    core = AgentCore(workspace=ws, client=FakeClient([]), skills=[skill])

    resolved = core._resolve_command_args(skill, "执行一下 --dry-run")

    assert resolved["command"].endswith("sync.sh --dry-run")
    assert "执行一下" not in resolved["command"]

    resolved = core._resolve_command_args(skill, "???? --dry-run")

    assert resolved["command"].endswith("sync.sh --dry-run")
    assert "????" not in resolved["command"]


@pytest.mark.asyncio
async def test_command_template_secret_refs_passthrough(tmp_path):
    """secret_refs 应收集模板中所有 {占位符}→ProjectSecret 名映射，透传给工具层解密。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    skill = ParsedSkill(
        name="api-regression", description="d", body="b",
        source_path="x", prompt_version="h"*64, valid=True,
        command_dispatch="tool", command_tool="http_request",
        command_template={
            "method": "GET", "url": "https://{host}/get",
            "headers": {"Authorization": "Bearer {token}", "X-Key": "{api_key}"},
        },
        # frontmatter 中可声明 secret 绑定（占位符 → secret 名）
        secret_bindings={"{token}": "my-token", "{api_key}": "my-key"},
    )
    core = AgentCore(workspace=ws, client=FakeClient([]), skills=[skill])
    resolved = core._resolve_command_args(skill, "host=httpbin.org")
    # secret_refs 是占位符 → secret 名映射（工具层再用 secret 名查密文）
    assert resolved.get("secret_refs") == {"{token}": "my-token", "{api_key}": "my-key"}


@pytest.mark.asyncio
async def test_integration_explore_path_makes_http_request(tmp_path):
    """激活探索型 skill 走 LLM 编排，模型调 http_request 发请求（mock 网络）。"""
    ws = tmp_path / "workspace"; ws.mkdir()
    skill = ParsedSkill(name="api-test", description="d", body="用 http_request 测接口",
                        source_path="x", prompt_version="h"*64, valid=True)  # 无 command-dispatch
    scripts = [
        [_ev_tool("http_request", {"method": "GET", "url": "https://httpbin.org/get",
                                    "expect": {"status_code": 200}}), _ev_finish("tool_calls")],
        [_ev_token("接口正常"), _ev_finish()],
    ]
    fake = FakeClient(scripts)
    core = AgentCore(workspace=ws, client=fake, skills=[skill])
    with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
        client = MC.return_value.__aenter__.return_value
        client.request = AsyncMock(return_value=_resp_ok(200, b'{"headers":{}}'))
        events = [e async for e in core.run(history=[], user_content="/api-test 测 httpbin.org/get")]
    tool_events = [e for e in events if e.kind == "tool"]
    assert any(e.tool_name == "http_request" for e in tool_events)
    assert "接口正常" in "".join(e.delta for e in events if e.kind == "token")
    assert len(fake.received) == 2  # provider 被调两次（工具调用 + 输出）


@pytest.mark.asyncio
async def test_integration_regression_path_zero_provider(tmp_path):
    """激活回归型 skill bypass 模型，零 provider 调用，结果确定性可重复。"""
    from app.agent.tools.registry import ToolResult
    ws = tmp_path / "workspace"; ws.mkdir()
    skill = ParsedSkill(
        name="api-regression", description="d", body="b",
        source_path="x", prompt_version="h"*64, valid=True,
        command_dispatch="tool", command_tool="http_request",
        command_template={"method": "GET", "url": "https://{host}/get",
                          "expect": {"status_code": 200}},
    )
    call_count = {"n": 0}
    async def fake_dispatch(name, args, workspace, write_base=None):
        call_count["n"] += 1
        return ToolResult(ok=True, content='{"headers":{}}', detail="断言pass", args=args)
    # patch dispatch_tool 在 core 模块的名字
    with patch("app.agent.core.dispatch_tool", side_effect=fake_dispatch):
        fake_client = FakeClient([])
        core = AgentCore(workspace=ws, client=fake_client, skills=[skill])
        ev1 = [e async for e in core.run([], "/api-regression host=httpbin.org")]
        ev2 = [e async for e in core.run([], "/api-regression host=httpbin.org")]
    # 零 provider 调用
    assert fake_client.received == []
    # 两次结果一致（确定性）
    t1 = [e for e in ev1 if e.kind == "tool"][0]
    t2 = [e for e in ev2 if e.kind == "tool"][0]
    assert t1.detail == t2.detail == "断言pass"
    assert call_count["n"] == 2
