"""provider 流式接口测试：OpenAI 兼容 token 流 + tool_call 累积 + 错误封装。"""
import json

import pytest

from app.db.models import ModelConfig
from app.services.provider import ProviderError, ProviderEvent, get_client


# ---- fake OpenAI streaming SDK ----
class _F:
    pass


class FakeToolCallDelta:
    def __init__(self, index, id=None, name=None, args=None):
        self.index = index
        self.id = id
        self.function = _F()
        self.function.name = name
        self.function.arguments = args


class FakeChunk:
    def __init__(self, content=None, tool_calls=None, finish_reason=None):
        d = _F()
        d.content = content
        d.tool_calls = tool_calls
        self.choices = [_F()]
        self.choices[0].delta = d
        self.choices[0].finish_reason = finish_reason


class FakeStream:
    def __init__(self, chunks):
        self._chunks = chunks

    def __aiter__(self):
        async def gen():
            for c in self._chunks:
                yield c
        return gen()


class FakeOpenAI:
    def __init__(self, chunks=None, exc=None):
        self._chunks = chunks
        self._exc = exc
        self.chat = _F()

    async def _create(self, **kw):
        if self._exc:
            raise self._exc
        return FakeStream(self._chunks)

    def __post_init(self):
        pass


def _openai_client(chunks=None, exc=None):
    client = FakeOpenAI(chunks, exc)
    client.chat.completions = _F()
    client.chat.completions.create = client._create
    return client


def _cfg(provider="openai"):
    # client 经构造器注入，_ensure 解密路径不触发；secret_id 留 None 即可。
    return ModelConfig(id=1, project_id=1, provider=provider, base_url=None, model="gpt-4o", secret_id=None)


@pytest.mark.asyncio
async def test_streams_tokens(monkeypatch):
    chunks = [FakeChunk(content="hel"), FakeChunk(content="lo"), FakeChunk(finish_reason="stop")]
    c = get_client(_cfg(), client=_openai_client(chunks))
    events = [e async for e in c.chat_stream([{"role": "user", "content": "hi"}])]
    tokens = "".join(e.text for e in events if e.kind == "token")
    assert tokens == "hello"
    assert events[-1].kind == "finish"


@pytest.mark.asyncio
async def test_accumulates_tool_call(monkeypatch):
    chunks = [
        FakeChunk(tool_calls=[FakeToolCallDelta(0, id="call_1", name="read", args='{"path":')]),
        FakeChunk(tool_calls=[FakeToolCallDelta(0, args=' "a.txt"}')]),
        FakeChunk(finish_reason="tool_calls"),
    ]
    c = get_client(_cfg(), client=_openai_client(chunks))
    events = [e async for e in c.chat_stream([{"role": "user", "content": "读"}], tools=[{"type": "function", "function": {"name": "read"}}])]
    tc = [e for e in events if e.kind == "tool_call"]
    assert len(tc) == 1
    assert tc[0].tool_name == "read"
    assert tc[0].tool_args == {"path": "a.txt"}
    assert tc[0].tool_id == "call_1"


@pytest.mark.asyncio
async def test_provider_error_wrapped(monkeypatch):
    c = get_client(_cfg(), client=_openai_client(exc=RuntimeError("network down")))
    with pytest.raises(ProviderError):
        [e async for e in c.chat_stream([{"role": "user", "content": "hi"}])]


@pytest.mark.asyncio
async def test_unsupported_provider_raises():
    with pytest.raises(ProviderError):
        get_client(_cfg(provider="bogus"))


# ---- Anthropic 消息格式转换（确定性，不依赖 SDK）----
from app.services.provider import _to_anthropic_messages  # noqa: E402


def test_anthropic_system_extracted():
    system, msgs = _to_anthropic_messages([
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": "hi"},
    ])
    assert system == "你是助手"
    assert msgs == [{"role": "user", "content": "hi"}]


def test_anthropic_tool_calls_and_results():
    msgs_in = [
        {"role": "user", "content": "读 a.txt"},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "c1", "function": {"name": "read", "arguments": '{"path": "a.txt"}'}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "文件内容"},
    ]
    system, msgs = _to_anthropic_messages(msgs_in)
    assert system is None
    # assistant tool_calls → tool_use block
    assert msgs[1]["role"] == "assistant"
    tu = [b for b in msgs[1]["content"] if b["type"] == "tool_use"]
    assert tu and tu[0]["name"] == "read" and tu[0]["input"] == {"path": "a.txt"}
    # tool result → user/tool_result block
    assert msgs[2]["role"] == "user"
    tr = msgs[2]["content"][0]
    assert tr["type"] == "tool_result" and tr["tool_use_id"] == "c1" and tr["content"] == "文件内容"

