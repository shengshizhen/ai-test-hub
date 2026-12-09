"""LLM Provider 适配器（Phase 2：连通性；Phase 4：chat_stream 流式 + tool-use）。

OpenAI 兼容适配器覆盖 openai 与 openai-compatible（后者带 base_url）；
Anthropic 用原生 SDK。api_key 经 ProjectSecret 加密落盘，调用时按 secret_id
内存解密喂 SDK——解密值不持久化（仅作 SDK 入参，用毕即弃）。

agent core 以 OpenAI 消息格式构造会话；Anthropic 适配器内部做格式转换，
使上层无需感知 provider 差异。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import AsyncIterator

from app.db.models import ModelConfig, ProjectSecret


class ProviderError(Exception):
    """provider 调用失败（key 错、网络不通、模型名错等）。"""


async def _load_secret(cfg: ModelConfig) -> ProjectSecret | None:
    """按 cfg.secret_id 加载 ProjectSecret 行（模块级，便于测试 monkeypatch）。

    走生产 SessionLocal；测试经 `monkeypatch.setattr("app.services.provider._load_secret", ...)`
    替换以脱离 DB。跨项目校验与解密在调用方 _ensure 完成。
    """
    from app.db.session import SessionLocal
    async with SessionLocal() as db:
        return await db.get(ProjectSecret, cfg.secret_id)


@dataclass
class ProviderEvent:
    """provider 流式事件（统一 OpenAI/Anthropic）。"""
    kind: str                       # "token" | "tool_call" | "finish"
    text: str = ""
    tool_id: str = ""
    tool_name: str = ""
    tool_args: dict = field(default_factory=dict)
    finish_reason: str = ""


class ModelClient:
    async def test_connection(self) -> None:
        raise NotImplementedError

    async def chat_stream(self, messages: list[dict], tools: list[dict] | None = None) -> AsyncIterator[ProviderEvent]:
        raise NotImplementedError
        yield  # pragma: no cover  (标记为异步生成器)

    async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
        """非流式完整输出（评测裸调用：单轮 user prompt → 完整文本）。

        供 run 执行器取模型完整输出以喂 matcher 判定；与 chat_stream 共用 _ensure
        密钥处理，仅取完整 output 而不吐 token 流。
        """
        raise NotImplementedError


class _OpenAICompatClient(ModelClient):
    """openai 与 openai-compatible 共用。"""

    def __init__(self, config: ModelConfig, client=None):
        self.config = config
        self._client = client  # 可注入，便于测试

    async def _ensure(self):
        if self._client is None:
            from openai import AsyncOpenAI
            from app.services.crypto import decrypt_secret
            cfg = self.config
            # appkey 优先于 secret_id：直接配置的 appkey 更便捷
            if cfg.appkey_encrypted is not None:
                api_key = decrypt_secret(cfg.appkey_encrypted)
            elif cfg.secret_id is not None:
                secret = await _load_secret(cfg)
                if secret is None or secret.project_id != cfg.project_id:
                    raise ProviderError("秘钥配置异常")   # 防跨项目引用 / 秘钥被删
                api_key = decrypt_secret(secret.encrypted_value)
            else:
                raise ProviderError("未配置 api_key（请填写 AppKey 或在项目秘钥库设置秘钥）")
            try:
                self._client = AsyncOpenAI(api_key=api_key, base_url=cfg.base_url)
            finally:
                del api_key   # 内存解密值不持久化：仅作 SDK 入参，用毕即弃
        return self._client

    async def test_connection(self) -> None:
        client = await self._ensure()
        try:
            await client.chat.completions.create(
                model=self.config.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
        except Exception as e:
            raise ProviderError(str(e)) from e

    async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
        """非流式完整输出：stream=False 拿 choices[0].message.content。"""
        client = await self._ensure()
        try:
            resp = await client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                max_tokens=max_tokens,
                stream=False,
            )
        except Exception as e:
            raise ProviderError(str(e)) from e
        return getattr(resp.choices[0].message, "content", None) or ""

    async def chat_stream(self, messages, tools=None) -> AsyncIterator[ProviderEvent]:
        from openai import NOT_GIVEN
        client = await self._ensure()
        try:
            stream = await client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                stream=True,
                tools=tools if tools else NOT_GIVEN,
                tool_choice="auto" if tools else NOT_GIVEN,
            )
        except Exception as e:
            raise ProviderError(str(e)) from e

        acc: dict[int, dict] = {}
        finish = ""
        async for chunk in stream:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            delta = choice.delta
            if getattr(delta, "content", None):
                yield ProviderEvent(kind="token", text=delta.content)
            for tc in getattr(delta, "tool_calls", None) or []:
                slot = acc.setdefault(tc.index, {"id": "", "name": "", "buf": ""})
                if tc.id:
                    slot["id"] = tc.id
                fn = getattr(tc, "function", None)
                if fn and getattr(fn, "name", None):
                    slot["name"] = fn.name
                if fn and getattr(fn, "arguments", None):
                    slot["buf"] += fn.arguments
            if getattr(choice, "finish_reason", None):
                finish = choice.finish_reason

        for idx in sorted(acc):
            slot = acc[idx]
            try:
                args = json.loads(slot["buf"]) if slot["buf"] else {}
            except json.JSONDecodeError:
                args = {}
            yield ProviderEvent(kind="tool_call", tool_id=slot["id"],
                                tool_name=slot["name"], tool_args=args)
        yield ProviderEvent(kind="finish", finish_reason=finish or "stop")


def _to_anthropic_tools(tools):
    out = []
    for t in tools or []:
        fn = t.get("function", {})
        out.append({
            "name": fn.get("name"),
            "description": fn.get("description", ""),
            "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
        })
    return out


def _to_anthropic_messages(messages):
    """OpenAI 消息格式 → Anthropic（system 抽离；tool 结果→tool_result 块）。"""
    system_parts, out = [], []
    for m in messages:
        role = m.get("role")
        if role == "system":
            if m.get("content"):
                system_parts.append(m["content"])
            continue
        if role == "tool":  # OpenAI tool 结果 → Anthropic tool_result 块（并入 user）
            block = {"type": "tool_result", "tool_use_id": m.get("tool_call_id", ""),
                     "content": m.get("content", "")}
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list) \
                    and all(b.get("type") == "tool_result" for b in out[-1]["content"]):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
            continue
        if role == "assistant" and m.get("tool_calls"):
            blocks = []
            if m.get("content"):
                blocks.append({"type": "text", "text": m["content"]})
            for tc in m["tool_calls"]:
                fn = tc.get("function", {})
                try:
                    inp = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    inp = {}
                blocks.append({"type": "tool_use", "id": tc.get("id", ""),
                               "name": fn.get("name", ""), "input": inp})
            out.append({"role": "assistant", "content": blocks})
            continue
        out.append({"role": role, "content": m.get("content", "")})
    return ("\n\n".join(system_parts) if system_parts else None), out


class _AnthropicClient(ModelClient):
    def __init__(self, config: ModelConfig, client=None):
        self.config = config
        self._client = client

    async def _ensure(self):
        if self._client is None:
            from anthropic import AsyncAnthropic
            from app.services.crypto import decrypt_secret
            cfg = self.config
            # appkey 优先于 secret_id：直接配置的 appkey 更便捷
            if cfg.appkey_encrypted is not None:
                api_key = decrypt_secret(cfg.appkey_encrypted)
            elif cfg.secret_id is not None:
                secret = await _load_secret(cfg)
                if secret is None or secret.project_id != cfg.project_id:
                    raise ProviderError("秘钥配置异常")   # 防跨项目引用 / 秘钥被删
                api_key = decrypt_secret(secret.encrypted_value)
            else:
                raise ProviderError("未配置 api_key（请填写 AppKey 或在项目秘钥库设置秘钥）")
            try:
                self._client = AsyncAnthropic(api_key=api_key, base_url=cfg.base_url)
            finally:
                del api_key   # 内存解密值不持久化：仅作 SDK 入参，用毕即弃
        return self._client

    async def test_connection(self) -> None:
        client = await self._ensure()
        try:
            await client.messages.create(
                model=self.config.model, max_tokens=1,
                messages=[{"role": "user", "content": "ping"}],
            )
        except Exception as e:
            raise ProviderError(str(e)) from e

    async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
        """非流式完整输出：拼接 content 中的 text 块。"""
        from anthropic import NOT_GIVEN
        client = await self._ensure()
        system, anth_msgs = _to_anthropic_messages(messages)
        try:
            resp = await client.messages.create(
                model=self.config.model,
                max_tokens=max_tokens,
                system=system if system else NOT_GIVEN,
                messages=anth_msgs,
            )
        except Exception as e:
            raise ProviderError(str(e)) from e
        return "".join(
            getattr(b, "text", "") for b in resp.content
            if getattr(b, "type", None) == "text"
        )

    async def chat_stream(self, messages, tools=None) -> AsyncIterator[ProviderEvent]:
        from anthropic import NOT_GIVEN
        client = await self._ensure()
        system, anth_msgs = _to_anthropic_messages(messages)
        anth_tools = _to_anthropic_tools(tools) if tools else None
        try:
            async with client.messages.stream(
                model=self.config.model, max_tokens=4096,
                system=system if system else NOT_GIVEN,
                messages=anth_msgs,
                tools=anth_tools if anth_tools else NOT_GIVEN,
            ) as stream:
                current = None
                async for ev in stream:
                    if ev.type == "content_block_start":
                        cb = ev.content_block
                        if cb.type == "tool_use":
                            current = {"id": cb.id, "name": cb.name, "buf": ""}
                    elif ev.type == "content_block_delta":
                        d = ev.delta
                        if d.type == "text_delta":
                            yield ProviderEvent(kind="token", text=d.text)
                        elif d.type == "input_json_delta" and current is not None:
                            current["buf"] += d.partial_json
                    elif ev.type == "content_block_stop":
                        if current:
                            try:
                                args = json.loads(current["buf"]) if current["buf"] else {}
                            except json.JSONDecodeError:
                                args = {}
                            yield ProviderEvent(kind="tool_call", tool_id=current["id"],
                                                tool_name=current["name"], tool_args=args)
                            current = None
                final = await stream.get_final_message()
                stop = final.stop_reason or "stop"
        except Exception as e:
            raise ProviderError(str(e)) from e
        yield ProviderEvent(kind="finish", finish_reason=stop)


def get_client(config: ModelConfig, client=None) -> ModelClient:
    """按 provider 类型选适配器。"""
    if config.provider in ("openai", "openai-compatible"):
        return _OpenAICompatClient(config, client)
    if config.provider == "anthropic":
        return _AnthropicClient(config, client)
    raise ProviderError(f"unsupported provider: {config.provider}")
