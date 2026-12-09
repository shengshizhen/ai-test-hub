"""Provider 适配器测试：工厂路由 + 内存解密 _ensure 路径（Task 3.2）。

解密值不持久化：api_key 仅作 SDK 入参，try/finally 后即 del。
secret_id=None → ProviderError("未配置…")；secret 存在 → 内存解密喂 SDK。
"""
import pytest

from app.db.models import ModelConfig
from app.services.provider import (
    _AnthropicClient,
    _OpenAICompatClient,
    ProviderError,
    get_client,
)


def _cfg(provider, base_url=None, secret_id=None, project_id=1):
    return ModelConfig(
        project_id=project_id, provider=provider,
        base_url=base_url, model="m", secret_id=secret_id,
    )


class TestFactory:
    def test_openai_routes_to_compat(self):
        assert isinstance(get_client(_cfg("openai")), _OpenAICompatClient)

    def test_openai_compatible_routes_to_compat(self):
        assert isinstance(get_client(_cfg("openai-compatible", "https://gw/v1")), _OpenAICompatClient)

    def test_anthropic_routes_to_anthropic(self):
        assert isinstance(get_client(_cfg("anthropic")), _AnthropicClient)

    def test_unknown_provider_raises(self):
        with pytest.raises(ProviderError):
            get_client(_cfg("google"))


class TestEnsureNoSecret:
    """secret_id 缺失 → ProviderError('未配置…')，两种 provider 同构。"""

    @pytest.mark.asyncio
    async def test_openai_raises_when_no_secret(self):
        c = _OpenAICompatClient(_cfg("openai", secret_id=None), client=None)
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "未配置" in str(exc.value)

    @pytest.mark.asyncio
    async def test_anthropic_raises_when_no_secret(self):
        c = _AnthropicClient(_cfg("anthropic", secret_id=None), client=None)
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "未配置" in str(exc.value)


class TestEnsureDecryptsToSDK:
    """secret_id 存在 → _load_secret 加载 → 内存解密喂 SDK；解密值不持久化。"""

    @pytest.mark.asyncio
    async def test_openai_decrypts_secret_to_sdk(self, monkeypatch):
        from app.services import crypto

        async def fake_load(cfg):
            class _S:
                project_id = cfg.project_id
                encrypted_value = crypto.encrypt_secret("sk-real-1234567890")
            return _S()

        monkeypatch.setattr("app.services.provider._load_secret", fake_load)

        captured = {}

        class _CapturingOpenAI:
            def __init__(self, **kw):
                captured["api_key"] = kw.get("api_key")
                captured["base_url"] = kw.get("base_url")

        monkeypatch.setattr("openai.AsyncOpenAI", _CapturingOpenAI)

        cfg = _cfg("openai", base_url="https://gw/v1", secret_id=7, project_id=1)
        c = _OpenAICompatClient(cfg, client=None)
        await c._ensure()
        assert captured["api_key"] == "sk-real-1234567890"
        assert captured["base_url"] == "https://gw/v1"

    @pytest.mark.asyncio
    async def test_anthropic_decrypts_secret_to_sdk(self, monkeypatch):
        from app.services import crypto

        async def fake_load(cfg):
            class _S:
                project_id = cfg.project_id
                encrypted_value = crypto.encrypt_secret("sk-ant-real-XYZ")
            return _S()

        monkeypatch.setattr("app.services.provider._load_secret", fake_load)

        captured = {}

        class _CapturingAnthropic:
            def __init__(self, **kw):
                captured["api_key"] = kw.get("api_key")

        monkeypatch.setattr("anthropic.AsyncAnthropic", _CapturingAnthropic)

        cfg = _cfg("anthropic", secret_id=9, project_id=2)
        c = _AnthropicClient(cfg, client=None)
        await c._ensure()
        assert captured["api_key"] == "sk-ant-real-XYZ"


class TestEnsureCrossProjectGuard:
    """secret.project_id != cfg.project_id → ProviderError（防跨项目引用）。"""

    @pytest.mark.asyncio
    async def test_cross_project_secret_rejected(self, monkeypatch):
        async def fake_load(cfg):
            class _S:
                project_id = 999   # 属他项目
                encrypted_value = "irrelevant"
            return _S()

        monkeypatch.setattr("app.services.provider._load_secret", fake_load)
        cfg = _cfg("openai", secret_id=7, project_id=1)
        c = _OpenAICompatClient(cfg, client=None)
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "异常" in str(exc.value)

    @pytest.mark.asyncio
    async def test_missing_secret_record_rejected(self, monkeypatch):
        async def fake_load(cfg):
            return None   # 秘钥被删

        monkeypatch.setattr("app.services.provider._load_secret", fake_load)
        cfg = _cfg("openai", secret_id=7, project_id=1)
        c = _OpenAICompatClient(cfg, client=None)
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "异常" in str(exc.value)


class TestConnectionViaInjectedClient:
    """构造器注入 client 路径不触发 _ensure 解密——保持原连通性测试语义。"""

    class FakeCompletions:
        def __init__(self, exc=None):
            self.exc = exc

        async def create(self, **kw):
            if self.exc:
                raise self.exc
            return {"ok": True}

    class FakeOpenAI:
        def __init__(self, exc=None):
            self.chat = type("C", (), {"completions": TestConnectionViaInjectedClient.FakeCompletions(exc)})()

    class FakeMessages:
        def __init__(self, exc=None):
            self.exc = exc

        async def create(self, **kw):
            if self.exc:
                raise self.exc
            return {"ok": True}

    class FakeAnthropic:
        def __init__(self, exc=None):
            self.messages = TestConnectionViaInjectedClient.FakeMessages(exc)

    @pytest.mark.asyncio
    async def test_openai_success(self):
        client = get_client(_cfg("openai"), client=self.FakeOpenAI())
        await client.test_connection()

    @pytest.mark.asyncio
    async def test_openai_failure_wrapped(self):
        client = get_client(_cfg("openai"), client=self.FakeOpenAI(exc=RuntimeError("401 unauthorized")))
        with pytest.raises(ProviderError, match="401"):
            await client.test_connection()

    @pytest.mark.asyncio
    async def test_anthropic_success(self):
        client = get_client(_cfg("anthropic"), client=self.FakeAnthropic())
        await client.test_connection()


class TestPostCallNoPlaintext:
    """端到端安全验收（Task 6.2）：provider _ensure 内存解密后调用 SDK，
    解密值用毕即弃（finally del api_key），绝不回写 DB。

    用真实 client fixture 建项目+秘钥（走真实加密落盘）+ default config，
    注入 fake SDK 让 _ensure 跑通真实解密路径，调用后再 grep 落盘 sqlite
    字节流断言明文不在其中——证明内存解密值未持久化。
    """

    @pytest.mark.asyncio
    async def test_provider_call_leaves_no_plaintext_in_db(self, client, tmp_path, monkeypatch):
        # 1) 经真实 API 落盘一条加密秘钥（走 Fernet，明文不入库）
        await client.post("/api/auth/register", json={"username": "owner", "password": "secret123"})
        await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
        pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
        plain = "sk-CALL-PLAIN-abcdef123456"
        await client.post(
            f"/api/projects/{pid}/secrets",
            json={"name": "OPENAI", "value": plain},
        )

        # 2) 读回 secret.id，造一条引用它的 default config（让 _ensure 有 secret_id）
        from app.db import session as dbs
        from app.db.models import ProjectSecret
        from sqlalchemy import select

        async with dbs.SessionLocal() as db:
            secret = (
                await db.execute(
                    select(ProjectSecret).where(ProjectSecret.project_id == pid)
                )
            ).scalar_one()

        # 3) 注入 fake SDK：让 _ensure 跑真实解密 → 喂 fake client（不触网）
        #    _ensure 内部 import openai.AsyncOpenAI，故 patch 该符号即可拦截。
        class _FakeCompletions:
            async def create(self, **kw):
                return {"ok": True}

        class _FakeChat:
            def __init__(self):
                self.completions = _FakeCompletions()

        class _FakeOpenAI:
            def __init__(self, **kw):
                self.chat = _FakeChat()

        monkeypatch.setattr("openai.AsyncOpenAI", _FakeOpenAI)

        # 4) 调用：_ensure 会真实解密 secret.encrypted_value 喂 fake client
        from app.db.models import ModelConfig
        from app.services.provider import get_client

        cfg = ModelConfig(
            project_id=pid, provider="openai", model="gpt-4o",
            base_url=None, secret_id=secret.id,
        )
        c = get_client(cfg, client=None)   # client=None 强制走 _ensure 解密路径
        await c.test_connection()           # 触发 _ensure → 解密 → 调用 → finally del

        # 5) 断言：落盘 sqlite 字节流无明文（解密值未持久化）
        db_bytes = (tmp_path / "test.db").read_bytes()
        assert plain.encode() not in db_bytes
        # 反向佐证：Fernet 密文仍在库内（不是被清空，而是仍是密文）
        assert b"gAAAAA" in db_bytes


class TestCompleteViaInjectedClient:
    """complete() 非流式入口：复用 _ensure，返回完整文本，不走流式。

    评测裸调用语义：run 执行器传 [{"role":"user","content":prompt}]，
    取模型完整输出喂 matcher 判定。与 chat_stream 仅"取完整 output"不同。
    """

    # —— OpenAI 兼容侧 ——

    class _FakeMsg:
        def __init__(self, content):
            self.content = content

    class _FakeChoice:
        def __init__(self, content):
            self.message = TestCompleteViaInjectedClient._FakeMsg(content)

    class _FakeResp:
        def __init__(self, content):
            self.choices = [TestCompleteViaInjectedClient._FakeChoice(content)]

    class FakeCompletionsComplete:
        def __init__(self, content="hello world", exc=None):
            self.content = content
            self.exc = exc
            self.captured = {}

        async def create(self, **kw):
            self.captured.update(kw)
            if self.exc:
                raise self.exc
            return TestCompleteViaInjectedClient._FakeResp(self.content)

    class FakeOpenAIComplete:
        def __init__(self, content="hello world", exc=None):
            comps = TestCompleteViaInjectedClient.FakeCompletionsComplete(content, exc)
            self.chat = type("C", (), {"completions": comps})()

    @pytest.mark.asyncio
    async def test_openai_complete_returns_full_output(self):
        """stream=False，返回 choices[0].message.content。"""
        fake = self.FakeOpenAIComplete(content="hello world")
        c = _OpenAICompatClient(_cfg("openai"), client=fake)
        out = await c.complete([{"role": "user", "content": "hi"}], max_tokens=512)
        assert out == "hello world"
        # 非流式：stream 显式 False
        assert fake.chat.completions.captured["stream"] is False
        assert fake.chat.completions.captured["max_tokens"] == 512
        assert fake.chat.completions.captured["messages"] == [{"role": "user", "content": "hi"}]

    @pytest.mark.asyncio
    async def test_openai_complete_wraps_sdk_error(self):
        """SDK 异常 → ProviderError（对齐 chat_stream/test_connection 模式）。"""
        fake = self.FakeOpenAIComplete(exc=RuntimeError("boom"))
        c = _OpenAICompatClient(_cfg("openai"), client=fake)
        with pytest.raises(ProviderError, match="boom"):
            await c.complete([{"role": "user", "content": "hi"}])

    @pytest.mark.asyncio
    async def test_openai_complete_empty_content_returns_empty_string(self):
        """content 为 None/空 → 返回 ''（不抛 IndexError/AttributeError）。"""
        fake = self.FakeOpenAIComplete(content=None)
        c = _OpenAICompatClient(_cfg("openai"), client=fake)
        assert await c.complete([{"role": "user", "content": "hi"}]) == ""

    # —— Anthropic 侧 ——

    class _Block:
        def __init__(self, text, btype="text"):
            self.type = btype
            self.text = text

    class FakeMessagesComplete:
        def __init__(self, blocks=None, exc=None):
            self.blocks = blocks if blocks is not None else [
                TestCompleteViaInjectedClient._Block("foo"),
                TestCompleteViaInjectedClient._Block("bar"),
            ]
            self.exc = exc
            self.captured = {}

        async def create(self, **kw):
            self.captured.update(kw)
            if self.exc:
                raise self.exc
            r = type("R", (), {})()
            r.content = self.blocks
            return r

    class FakeAnthropicComplete:
        def __init__(self, blocks=None, exc=None):
            self.messages = TestCompleteViaInjectedClient.FakeMessagesComplete(blocks, exc)

    @pytest.mark.asyncio
    async def test_anthropic_complete_concats_text_blocks(self):
        """拼接 content 中 type==text 的块，忽略非文本块。"""
        blocks = [self._Block("foo"), self._Block("bar"), self._Block("zzz", btype="tool_use")]
        fake = self.FakeAnthropicComplete(blocks=blocks)
        c = _AnthropicClient(_cfg("anthropic"), client=fake)
        out = await c.complete([{"role": "user", "content": "hi"}])
        assert out == "foobar"  # tool_use 块被忽略
        # max_tokens 透传
        assert fake.messages.captured["max_tokens"] == 1024

    @pytest.mark.asyncio
    async def test_anthropic_complete_system_extracted(self):
        """system 角色抽离喂 system= 参数（对齐 _to_anthropic_messages）。"""
        fake = self.FakeAnthropicComplete(blocks=[self._Block("ok")])
        c = _AnthropicClient(_cfg("anthropic"), client=fake)
        await c.complete([
            {"role": "system", "content": "be brief"},
            {"role": "user", "content": "hi"},
        ])
        assert fake.messages.captured["system"] == "be brief"
        assert fake.messages.captured["messages"] == [{"role": "user", "content": "hi"}]

    @pytest.mark.asyncio
    async def test_anthropic_complete_wraps_sdk_error(self):
        fake = self.FakeAnthropicComplete(exc=RuntimeError("rate limit"))
        c = _AnthropicClient(_cfg("anthropic"), client=fake)
        with pytest.raises(ProviderError, match="rate limit"):
            await c.complete([{"role": "user", "content": "hi"}])
