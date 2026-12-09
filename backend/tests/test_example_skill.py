"""受版本控制的示例技能 api-test 集成验证。

验证真实 workspace/skills/api-test/SKILL.md 可被发现、合法且受 Git 跟踪，
并能被 AgentCore 注入 <skill> 正文（用伪 provider，无需真实 LLM）。
"""
import pytest
from pathlib import Path

from app.agent.core import AgentCore
from app.agent.tools.skill_prompt import format_skill_invocation
from app.services.provider import ProviderEvent
from app.services.skill_engine import discover_skills

EXAMPLE_SKILL = "api-test"
REPO_ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_PROJECT_ROOT = REPO_ROOT / "workspace" / "68-百工"
EXAMPLE_SKILLS_DIR = EXAMPLE_PROJECT_ROOT / "Skills"


class _FakeClient:
    provider = "openai"

    def __init__(self):
        self.received = []

    async def chat_stream(self, messages, tools=None):
        self.received.append(messages)
        yield ProviderEvent(kind="finish", finish_reason="stop")


def test_example_skill_discovered_and_valid():
    skills = {s.name: s for s in discover_skills(EXAMPLE_SKILLS_DIR)}
    assert EXAMPLE_SKILL in skills
    s = skills[EXAMPLE_SKILL]
    assert s.valid is True
    assert s.description                # 必填 description
    assert s.prompt_version             # 内容哈希
    assert "http_request" in s.body      # 核心工具指令存在
    assert Path(s.source_path).is_file()


def test_format_invocation_contains_instructions():
    skills = {s.name: s for s in discover_skills(EXAMPLE_SKILLS_DIR)}
    s = skills[EXAMPLE_SKILL]
    out = format_skill_invocation(s)
    assert out.startswith("<skill ")
    assert f'name="{EXAMPLE_SKILL}"' in out
    assert "## 工作流" in out              # 关键指令进注入文本


@pytest.mark.asyncio
async def test_invocable_via_agent_core():
    ws = EXAMPLE_PROJECT_ROOT
    skills = discover_skills(EXAMPLE_SKILLS_DIR)
    fake = _FakeClient()
    core = AgentCore(workspace=ws, client=fake, skills=skills, provider="openai")
    events = [e async for e in core.run(history=[], user_content="/api-test 测 httpbin.org/get")]
    # 正常结束
    assert events[-1].kind == "done"
    # user turn 注入了 <skill> 正文 + 用户参数
    user_msg = fake.received[0][-1]
    assert "<skill" in user_msg["content"]
    assert EXAMPLE_SKILL in user_msg["content"]
    assert "测 httpbin.org/get" in user_msg["content"]
    # 工具集未因 skill 改变（read/write/edit 仍在）
    assert any(t["function"]["name"] == "read" for t in core.tools)
