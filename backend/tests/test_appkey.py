"""baseline-wip-intake Task 3：AppKey 直填路径测试。

覆盖 model-configuration delta spec 的 4 个 Scenario：
- AppKey 直填密文落盘（非明文、可还原）
- AppKey 优先于绑定秘钥（_ensure 用 appkey 而非 secret_id）
- 两者皆无调用报错（ProviderError）
- 全程掩码（masked_appkey 末 4 位 / <unset>）
"""
import pytest

from app.db.models import ModelConfig
from app.services.crypto import decrypt_secret, encrypt_secret
from app.services.provider import (
    _AnthropicClient,
    _OpenAICompatClient,
    ProviderError,
)


def _cfg(provider="openai", base_url=None, secret_id=None,
         appkey_encrypted=None, project_id=1):
    return ModelConfig(project_id=project_id, provider=provider,
                       base_url=base_url, model="m",
                       secret_id=secret_id, appkey_encrypted=appkey_encrypted)


class TestAppKeyDirectFill:
    def test_appkey_persists_as_ciphertext_not_plaintext(self):
        """直填 AppKey 以密文存储，非明文，且可解密还原。"""
        cfg = _cfg(appkey_encrypted=encrypt_secret("sk-direct-1234567890"))
        assert cfg.appkey_encrypted != "sk-direct-1234567890"
        assert decrypt_secret(cfg.appkey_encrypted) == "sk-direct-1234567890"


class TestAppKeyPriorityOverSecret:
    """AppKey 与 secret_id 同时存在时，_ensure 用 AppKey 解密值喂 SDK。"""

    @pytest.mark.asyncio
    async def test_openai_appkey_wins_over_secret(self, monkeypatch):
        async def fake_load(cfg):
            class _S:
                project_id = cfg.project_id
                encrypted_value = encrypt_secret("sk-from-secret-zzzz")
            return _S()
        monkeypatch.setattr("app.services.provider._load_secret", fake_load)

        captured = {}

        class _Capturing:
            def __init__(self, **kw):
                captured["api_key"] = kw.get("api_key")

        monkeypatch.setattr("openai.AsyncOpenAI", _Capturing)

        cfg = _cfg(secret_id=7, appkey_encrypted=encrypt_secret("sk-from-appkey-yyyy"))
        await _OpenAICompatClient(cfg, client=None)._ensure()
        assert captured["api_key"] == "sk-from-appkey-yyyy"  # appkey 胜出，非 secret

    @pytest.mark.asyncio
    async def test_anthropic_appkey_wins_over_secret(self, monkeypatch):
        async def fake_load(cfg):
            class _S:
                project_id = cfg.project_id
                encrypted_value = encrypt_secret("sk-from-secret-zzzz")
            return _S()
        monkeypatch.setattr("app.services.provider._load_secret", fake_load)

        captured = {}

        class _Capturing:
            def __init__(self, **kw):
                captured["api_key"] = kw.get("api_key")

        monkeypatch.setattr("anthropic.AsyncAnthropic", _Capturing)

        cfg = _cfg(provider="anthropic", secret_id=7,
                   appkey_encrypted=encrypt_secret("sk-from-appkey-yyyy"))
        await _AnthropicClient(cfg, client=None)._ensure()
        assert captured["api_key"] == "sk-from-appkey-yyyy"


class TestNoKeyRaises:
    """AppKey 与 secret_id 均无 → ProviderError（不静默降级）。"""

    @pytest.mark.asyncio
    async def test_openai_raises_when_neither_appkey_nor_secret(self):
        c = _OpenAICompatClient(_cfg(secret_id=None, appkey_encrypted=None), client=None)
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "未配置" in str(exc.value)

    @pytest.mark.asyncio
    async def test_anthropic_raises_when_neither_appkey_nor_secret(self):
        c = _AnthropicClient(
            _cfg(provider="anthropic", secret_id=None, appkey_encrypted=None),
            client=None,
        )
        with pytest.raises(ProviderError) as exc:
            await c._ensure()
        assert "未配置" in str(exc.value)


class TestAppKeyMasking:
    def test_masked_appkey_shows_last4_only(self):
        cfg = _cfg(appkey_encrypted=encrypt_secret("sk-abcdefghijklmno"))
        masked = cfg.masked_appkey()
        assert masked.endswith("lmno")
        assert "abcdefghijklmno" not in masked  # 不含明文

    def test_masked_appkey_unset_when_none(self):
        assert _cfg(appkey_encrypted=None).masked_appkey() == "<unset>"
