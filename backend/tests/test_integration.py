"""Phase 7 集成测试（project-scoped）：贯穿 API 栈的端到端（伪 provider，无需真实 LLM）。

覆盖（原测试意图保留，路径/签名迁到 per-project）：
- 7.1 /skill → <skill> 注入 → agent turn（真实 read 工具抽取文档）→ SSE token/tool/done
- 7.2 自定义技能自动发现并可调用
- 7.3 边界：provider 调用失败 → SSE error 事件（流前已 200 开流）

迁移动作（Task 4.4）：
  - mrepo.create_config(owner_id=..., key_env=...) → create_config(project_id=..., secret_id=...)
  - /api/sessions → /api/projects/{pid}/sessions（project-scoped）
  - 造 project + ProjectSecret + 默认 config 取代直接 owner_id 绑定
"""
import pytest

from sqlalchemy import select

from app.config import settings
from app.db import session as db_session
from app.db.models import Project, ProjectSecret, User
from app.services import model_repository as mrepo
from app.services.provider import ProviderError, ProviderEvent


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    (ws / "skills").mkdir(parents=True)
    monkeypatch.setattr(settings, "workspace_dir", ws)
    return ws


async def _login(client, username="alice", password="secret123"):
    await client.post("/api/auth/register", json={"username": username, "password": password})
    await client.post("/api/auth/login", json={"username": username, "password": password})


async def _seed_default_config(client, username="alice"):
    """造 project + 秘钥 + 默认 config，返回 pid。

    替代旧 owner_id 直接绑定：经 project-scoped API 建 project/secret/config，
    再用 mrepo.set_default(db, cfg.id, pid) 置默认。chat 端点经
    ``mrepo.get_default(db, pid)`` 解析（per-project 默认）。
    """
    await _login(client, username)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets",
                      json={"name": "K", "value": "sk-1234567890"})
    cfg = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o", "secret_name": "K"})).json()
    await client.post(f"/api/projects/{pid}/configs/{cfg['id']}/default")
    return pid


class _ReadThenAnswerClient:
    """第一次 turn 要求 read 工具；拿到工具结果后第二次 turn 产出用例文本。"""

    provider = "openai"

    def __init__(self, answer):
        self.answer = answer
        self.doc_path = None
        self.turns = 0
        self.received = []

    async def chat_stream(self, messages, tools=None):
        # 快照：messages 在 turn 间被 in-place 追加，存引用会污染历史断言
        self.received.append([dict(m) for m in messages])
        self.turns += 1
        if self.turns == 1:
            yield ProviderEvent(kind="tool_call", tool_id="c1", tool_name="read",
                                tool_args={"path": self.doc_path})
        else:
            yield ProviderEvent(kind="token", text=self.answer)
            yield ProviderEvent(kind="finish", finish_reason="stop")


class _SimpleClient:
    provider = "openai"

    def __init__(self, token="ok"):
        self.token = token
        self.received = []

    async def chat_stream(self, messages, tools=None):
        self.received.append([dict(m) for m in messages])
        yield ProviderEvent(kind="token", text=self.token)
        yield ProviderEvent(kind="finish", finish_reason="stop")


@pytest.mark.asyncio
async def test_full_skill_turn_reads_doc_and_streams(client, workspace, monkeypatch):
    """7.1：配模型 → 上传需求 → /skill 读 <path> → read 抽取 → 流式产出测试用例。"""
    pid = await _seed_default_config(client)

    sk = workspace / "skills" / "gen"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: gen\ndescription: 生成用例\n---\n读取需求并生成结构化测试用例\n",
        encoding="utf-8",
    )

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    up = (
        await client.post(
            f"/api/projects/{pid}/sessions/{sid}/upload",
            files={"file": ("req.md", "# 需求\n登录功能".encode("utf-8"), "text/markdown")},
        )
    ).json()

    fake = _ReadThenAnswerClient("## TC-01 登录用例\n- **优先级**：P0")
    fake.doc_path = up["path"]
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/chat",
        json={"content": f"/gen 读 {up['path']}"},
    )
    assert resp.status_code == 200
    body = resp.text

    # skill 正文注入到 user turn
    assert "<skill" in fake.received[0][-1]["content"]

    # read 工具真实抽取了文档内容（第二 turn 的 tool 结果消息含原文）
    tool_msgs = [m for m in fake.received[1] if m.get("role") == "tool"]
    assert any("登录功能" in m["content"] for m in tool_msgs)

    # SSE：tool 事件 + token（用例文本）+ done
    assert "event: tool" in body
    assert "read" in body
    assert "event: token" in body
    assert "TC-01" in body
    assert "event: done" in body


@pytest.mark.asyncio
async def test_custom_skill_auto_discovered_and_invocable(client, workspace, monkeypatch):
    """7.2：新增 <my-skill>/SKILL.md → 列表识别 → /my-skill 注入其正文。"""
    sk = workspace / "skills" / "my-review"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text(
        "---\nname: my-review\ndescription: 用例评审\n---\n特殊评审指令 XYZ\n",
        encoding="utf-8",
    )
    from app.db import session as dbs
    from app.routers.skills import seed_skills_from_filesystem
    async with dbs.SessionLocal() as db:
        await seed_skills_from_filesystem(db)

    pid = await _seed_default_config(client)

    names = [s["name"] for s in (await client.get("/api/skills")).json()]
    assert "my-review" in names

    fake = _SimpleClient(token="评审完成")
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    await client.post(f"/api/projects/{pid}/sessions/{sid}/chat",
                      json={"content": "/my-review 看用例"})

    user_msg = fake.received[0][-1]
    assert "<skill" in user_msg["content"]
    assert "特殊评审指令 XYZ" in user_msg["content"]


@pytest.mark.asyncio
async def test_provider_error_emits_sse_error(client, workspace, monkeypatch):
    """7.3：provider 调用失败 → 流已开（200）→ SSE error 事件，非 HTTP 5xx。"""
    pid = await _seed_default_config(client)

    class ErrClient:
        provider = "openai"

        async def chat_stream(self, messages, tools=None):
            raise ProviderError("401 unauthorized")
            yield  # 使其为异步生成器（错误在首次迭代抛出）

    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: ErrClient())

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat",
                             json={"content": "hi"})
    assert resp.status_code == 200
    assert "event: error" in resp.text
    assert "401" in resp.text
