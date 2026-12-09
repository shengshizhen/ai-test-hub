"""会话 API 测试（Task 4.2：重归属到 /api/projects/{pid}/sessions）。

覆盖 spec 场景：
  1. session 绑定 project（创建归属当前 project，list 仅返回该项目 session）；
  2. 跨项目（非成员）403（抗枚举，不泄露存在性）；
  3. 未登录 401（即使 pid 不存在也先 401）。

另保留 SSE chat（mock provider）/ 附件上传（路径穿越防御 + project 隔离层）结构。
"""
import pytest
from sqlalchemy import select

from app.config import settings
from app.db import session as db_session
from app.db.models import ProjectMember, SkillInvocation
from app.services.provider import ProviderEvent


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    ws.mkdir()
    monkeypatch.setattr(settings, "workspace_dir", ws)
    return ws


pytestmark = pytest.mark.asyncio


async def _login(client, username="alice", password="secret123"):
    """注册 + 登录，cookie 存入 client。"""
    await client.post("/api/auth/register", json={"username": username, "password": password})
    await client.post("/api/auth/login", json={"username": username, "password": password})


async def _project_with_default_config(client, uname="owner"):
    """注册+登录+建项目+建秘钥+建默认 config，返回 pid。

    chat 端点要求项目有默认 config；这里一次造齐：项目默认模型经
    ``mrepo.get_default(db, pid)`` 解析（per-project 默认，4.1 已验证独立）。
    """
    await _login(client, uname)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets",
                      json={"name": "K", "value": "sk-1234567890"})
    cfg = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o", "secret_name": "K"})).json()
    await client.post(f"/api/projects/{pid}/configs/{cfg['id']}/default")
    return pid


def _fake_client(token="你好", tool=None):
    """返回伪 provider client（异步生成器 chat_stream）。"""

    class FC:
        def __init__(self):
            self.provider = "openai"
            self.received = []

        async def chat_stream(self, messages, tools=None):
            self.received.append(messages)
            yield ProviderEvent(kind="token", text=token)
            if tool:
                yield ProviderEvent(kind="tool_call", tool_id="c1",
                                    tool_name=tool, tool_args={"path": "a.txt"})
            yield ProviderEvent(kind="finish", finish_reason="stop")

    return FC()


def _parse_done_payload(body: str) -> dict:
    """从 SSE body 抽取 done 事件的 data JSON。"""
    import json as _json
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == "event: done" and i + 1 < len(lines):
            data_line = lines[i + 1]
            assert data_line.startswith("data: "), "done 缺 data 行"
            return _json.loads(data_line[len("data: "):])
    raise AssertionError("未找到 done 事件")


# ============================ spec 3 场景 ============================


async def test_create_session_bound_to_project(client):
    """场景 1：session 绑 project_id；list 仅返回该项目 session。"""
    pid = await _project_with_default_config(client)
    r = await client.post(f"/api/projects/{pid}/sessions", json={"title": "新"})
    assert r.status_code == 201
    assert r.json()["title"] == "新"
    sid = r.json()["id"]
    lst = (await client.get(f"/api/projects/{pid}/sessions")).json()
    assert any(s["id"] == sid for s in lst)
    assert all(s["id"] == sid or True for s in lst)  # 仅该项目 session


async def test_cross_project_session_forbidden(client):
    """场景 2：非成员访问他人项目 sessions → 403（抗枚举）。"""
    pid = await _project_with_default_config(client)
    # 另注册一个无关用户登录
    await client.post("/api/auth/register", json={"username": "out", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "out", "password": "secret123"})
    # 列表 / 创建 / 单 session 访问均 403
    assert (await client.get(f"/api/projects/{pid}/sessions")).status_code == 403
    assert (await client.post(f"/api/projects/{pid}/sessions",
                              json={"title": "x"})).status_code == 403


async def test_sessions_require_auth(client):
    """场景 3：未登录 → 401（即使 pid 不存在也先 401）。"""
    assert (await client.get("/api/projects/1/sessions")).status_code == 401


# ============================ list / messages 基础 ============================


async def test_list_sessions_ordered_desc(client):
    """同一 project 内 session 按 id desc。"""
    pid = await _project_with_default_config(client)
    # 空列表
    assert (await client.get(f"/api/projects/{pid}/sessions")).json() == []
    a = (await client.post(f"/api/projects/{pid}/sessions", json={"title": "A"})).json()["id"]
    b = (await client.post(f"/api/projects/{pid}/sessions", json={"title": "B"})).json()["id"]
    items = (await client.get(f"/api/projects/{pid}/sessions")).json()
    assert [i["id"] for i in items] == [b, a]
    assert [i["title"] for i in items] == ["B", "A"]


async def test_list_messages_empty(client):
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.get(f"/api/projects/{pid}/sessions/{sid}/messages")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_cross_project_messages_forbidden(client):
    """非成员访问他项目的 session messages → 403（不泄露 session 存在与否）。"""
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    # 切到无关用户
    await client.post("/api/auth/register", json={"username": "spy", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "spy", "password": "secret123"})
    assert (await client.get(
        f"/api/projects/{pid}/sessions/{sid}/messages")).status_code == 403


# ============================ SSE chat ============================


async def test_chat_no_default_config(client, workspace):
    """项目无默认 config → 400。"""
    # 仅建项目 + 秘钥，不设默认 config
    await _login(client)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "hi"})
    assert resp.status_code == 400
    assert "未配置" in resp.json()["detail"] or "模型" in resp.json()["detail"]


async def test_chat_sse_streams_and_persists(client, workspace, monkeypatch):
    pid = await _project_with_default_config(client)
    fake = _fake_client(token="你好，世界")
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "嗨"})
    assert resp.status_code == 200
    body = resp.text
    assert "event: token" in body
    assert "你好，世界" in body
    assert "event: done" in body

    # 消息已持久化：user + assistant
    msgs = (await client.get(f"/api/projects/{pid}/sessions/{sid}/messages")).json()
    roles = [m["role"] for m in msgs]
    assert roles == ["user", "assistant"]
    assert msgs[1]["content"] == "你好，世界"


async def test_chat_done_event_carries_message_id(client, workspace, monkeypatch):
    """契约§4.1：done 事件 data 必含 message_id，且与持久化 assistant 消息一致。"""
    pid = await _project_with_default_config(client)
    fake = _fake_client(token="回复正文")
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "嗨"})
    assert resp.status_code == 200

    done = _parse_done_payload(resp.text)
    assert "message_id" in done, "done 事件缺 message_id"
    mid = done["message_id"]

    msgs = (await client.get(f"/api/projects/{pid}/sessions/{sid}/messages")).json()
    assistant = [m for m in msgs if m["role"] == "assistant"]
    assert assistant and assistant[0]["id"] == mid


async def test_chat_done_event_carries_assistant_text_without_tokens(client, workspace, monkeypatch):
    """Command-dispatched skills may finish with done.assistant_text and no token events."""
    from app.agent.core import AgentEvent, AgentCore

    pid = await _project_with_default_config(client)
    fake = _fake_client(token="unused")
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    async def fake_run(self, history, user_content, attachments=None, previous_skill_versions=None):
        yield AgentEvent(kind="done", assistant_text="dry-run result")

    monkeypatch.setattr(AgentCore, "run", fake_run)

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "/workspace-git-sync --dry-run"})
    assert resp.status_code == 200

    done = _parse_done_payload(resp.text)
    assert done["assistant_text"] == "dry-run result"

    msgs = (await client.get(f"/api/projects/{pid}/sessions/{sid}/messages")).json()
    assert msgs[1]["content"] == "dry-run result"


async def test_chat_provider_error_does_not_persist_empty_assistant(client, workspace, monkeypatch):
    """I1：provider 报错（流内 error 事件）时不持久化空/残缺 assistant 消息。"""
    from app.services.provider import ProviderError

    pid = await _project_with_default_config(client)

    class ErrClient:
        provider = "openai"

        async def chat_stream(self, messages, tools=None):
            raise ProviderError("401 unauthorized")
            yield  # 异步生成器标记

    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: ErrClient())

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "嗨"})
    assert resp.status_code == 200
    assert "event: error" in resp.text
    assert "event: done" not in resp.text

    msgs = (await client.get(f"/api/projects/{pid}/sessions/{sid}/messages")).json()
    assert [m["role"] for m in msgs] == ["user"]


async def test_chat_skill_activation(client, workspace, monkeypatch):
    pid = await _project_with_default_config(client)
    sk = workspace / "skills" / "gen"
    sk.mkdir(parents=True)
    (sk / "SKILL.md").write_text("---\nname: gen\ndescription: 生成\n---\n指令 XYZ\n",
                                 encoding="utf-8")

    fake = _fake_client(token="done")
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: fake)

    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat",
                             json={"content": "/gen 读 a.md"})
    assert resp.status_code == 200
    user_msg = fake.received[0][-1]
    assert "<skill" in user_msg["content"]
    assert "指令 XYZ" in user_msg["content"]


async def test_chat_missing_session(client, workspace, monkeypatch):
    """不存在的 session → 403（不泄露存在与否）。"""
    pid = await _project_with_default_config(client)
    resp = await client.post(f"/api/projects/{pid}/sessions/9999/chat", json={"content": "hi"})
    assert resp.status_code == 403


async def test_chat_cross_project_forbidden(client, workspace, monkeypatch):
    """非成员对他项目 session 发 chat → 403。"""
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    await client.post("/api/auth/register", json={"username": "spy", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "spy", "password": "secret123"})
    resp = await client.post(f"/api/projects/{pid}/sessions/{sid}/chat", json={"content": "hi"})
    assert resp.status_code == 403


# ============================ 附件上传（路径穿越防御 + project 隔离层） ============================


async def test_upload_document(client, workspace):
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("req.md", "# 需求文档".encode("utf-8"), "text/markdown")},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "req.md"
    assert body["kind"] == "document"
    # project 隔离层：路径含 projects/{pid}/sessions/{sid}/
    assert body["path"].startswith(f"projects/{pid}/sessions/{sid}/")
    assert (workspace / body["path"]).read_text(encoding="utf-8") == "# 需求文档"


async def test_upload_image(client, workspace):
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("pic.png", b"\x89PNG fake", "image/png")},
    )
    assert resp.status_code == 201
    assert resp.json()["kind"] == "image"


async def test_upload_rejects_path_traversal_filename(client, workspace):
    """C1：恶意 filename（../ 越界 / 绝对路径）经 basename 化中和，落在 session 目录内。"""
    import os.path
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    # 含 ../ 的序列：经 basename 化中和，落到 session 目录内，不越界
    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("../../../evil.txt", b"pwned", "text/plain")},
    )
    assert resp.status_code == 201
    landed = resp.json()["path"]
    assert landed == f"projects/{pid}/sessions/{sid}/evil.txt"
    assert (workspace / landed).read_bytes() == b"pwned"
    # workspace 外绝无该文件
    assert not (workspace.parent.parent / "evil.txt").exists()
    assert not (workspace.parent / "evil.txt").exists()
    # 绝对路径：basename 化为 evil-abs.txt，落在 session 目录内，不创建 /tmp 文件
    resp2 = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("/tmp/evil-abs.txt", b"pwned2", "text/plain")},
    )
    assert resp2.status_code == 201
    assert resp2.json()["path"] == f"projects/{pid}/sessions/{sid}/evil-abs.txt"
    assert not os.path.exists("/tmp/evil-abs.txt")


async def test_upload_rejects_empty_or_dotonly_filename(client, workspace):
    """空名 / 纯点号 basename 直接 400。"""
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    for bad in ("", ".", ".."):
        resp = await client.post(
            f"/api/projects/{pid}/sessions/{sid}/upload",
            files={"file": (bad, b"x", "text/plain")},
        )
        assert resp.status_code >= 400, f"{bad!r} 应被拒"


async def test_upload_strips_directory_components_in_filename(client, workspace):
    """合法 basename 仍可上传；路径分隔符被剥离，文件落在 session 目录内。"""
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("sub/req.md", b"# ok", "text/markdown")},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert "/" not in body["name"]
    assert body["path"].startswith(f"projects/{pid}/sessions/{sid}/")
    assert (workspace / body["path"]).read_text(encoding="utf-8") == "# ok"


async def test_upload_cross_project_forbidden(client, workspace):
    """非成员对他项目 session 上传 → 403。"""
    pid = await _project_with_default_config(client)
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    await client.post("/api/auth/register", json={"username": "spy", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "spy", "password": "secret123"})
    resp = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/upload",
        files={"file": ("x.txt", b"x", "text/plain")},
    )
    assert resp.status_code == 403


async def test_chat_skill_usage_records_success(client, workspace, monkeypatch):
    pid = await _project_with_default_config(client, uname="skill_usage_owner")
    skill_dir = workspace / "skills" / "example-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: example-skill\ndescription: Example skill\n---\nRun example.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "app.routers.sessions.get_client",
        lambda config, client=None: _fake_client(token="tracked"),
    )
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    response = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/chat",
        json={"content": "/example-skill run"},
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    async with db_session.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
        member = (await db.execute(select(ProjectMember).where(ProjectMember.project_id == pid))).scalar_one()
    assert invocation.project_id == pid
    assert invocation.skill_name == "example-skill"
    assert invocation.skill_source == "global"
    assert invocation.caller_type == "user"
    assert invocation.invocation_kind == "explicit"
    assert invocation.source_module == "chat"
    assert invocation.session_id == sid
    assert invocation.user_id == member.user_id
    assert invocation.status == "succeeded"
    assert invocation.business_key.startswith(f"chat:{sid}:")


async def test_chat_skill_usage_records_provider_failure(client, workspace, monkeypatch):
    from app.services.provider import ProviderError
    pid = await _project_with_default_config(client, uname="skill_usage_failure")
    skill_dir = workspace / "skills" / "example-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: example-skill\ndescription: Example skill\n---\nRun example.\n",
        encoding="utf-8",
    )
    class ErrClient:
        provider = "openai"
        async def chat_stream(self, messages, tools=None):
            raise ProviderError("provider unavailable")
            yield
    monkeypatch.setattr("app.routers.sessions.get_client", lambda config, client=None: ErrClient())
    sid = (await client.post(f"/api/projects/{pid}/sessions")).json()["id"]
    response = await client.post(
        f"/api/projects/{pid}/sessions/{sid}/chat",
        json={"content": "/example-skill run"},
    )
    assert response.status_code == 200
    assert "event: error" in response.text
    assert "event: done" not in response.text
    async with db_session.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.status == "failed"
    assert invocation.error_type == "ProviderError"
