"""工具注册表与分发测试：read/write/edit schema 与 dispatch。"""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agent.tools.registry import TOOL_SCHEMAS, dispatch_tool


def test_schemas_cover_read_write_edit():
    names = {t["function"]["name"] for t in TOOL_SCHEMAS}
    assert {"read", "write", "edit"} <= names
    assert "exec" not in names and "shell" not in names  # 不含危险工具


def test_read_schema_args():
    read = next(t["function"] for t in TOOL_SCHEMAS if t["function"]["name"] == "read")
    assert "path" in read["parameters"]["properties"]
    assert read["parameters"]["required"] == ["path"]


class TestDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_read(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "a.txt").write_text("hello", encoding="utf-8")
        r = await dispatch_tool("read", {"path": "a.txt"}, ws)
        assert r.ok is True
        assert r.content == "hello"

    @pytest.mark.asyncio
    async def test_dispatch_write(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        content = "完整测试内容" * 10
        r = await dispatch_tool("write", {"path": "out.md", "content": content}, ws)
        assert r.ok is True
        assert (ws / "out.md").read_text() == content

    @pytest.mark.asyncio
    async def test_dispatch_edit(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "f.md").write_text("red", encoding="utf-8")
        r = await dispatch_tool("edit", {"path": "f.md", "old_string": "red", "new_string": "blue"}, ws)
        assert r.ok is True
        assert (ws / "f.md").read_text() == "blue"

    @pytest.mark.asyncio
    async def test_dispatch_traversal_error(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        r = await dispatch_tool("read", {"path": "../../etc/passwd"}, ws)
        assert r.ok is False
        assert "workspace" in r.content or "越" in r.content

    @pytest.mark.asyncio
    async def test_dispatch_missing_path_arg(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        r = await dispatch_tool("read", {}, ws)
        assert r.ok is False

    @pytest.mark.asyncio
    async def test_dispatch_unknown_tool(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        r = await dispatch_tool("exec", {"cmd": "rm -rf"}, ws)
        assert r.ok is False

    @pytest.mark.asyncio
    async def test_dispatch_unsupported_format(self, tmp_path):
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / "x.xlsx").write_bytes(b"fake")
        r = await dispatch_tool("read", {"path": "x.xlsx"}, ws)
        assert r.ok is False
        assert "暂不支持" in r.content


def _resp(status_code=200, body=b"ok", headers=None, elapsed_ms=12):
    """构造一个假 httpx.Response（仅用到的字段）。"""
    r = MagicMock()
    r.status_code = status_code
    r.headers = headers or {"content-type": "application/json"}
    r.content = body if isinstance(body, bytes) else body.encode()
    r.text = r.content.decode(errors="replace")
    r.elapsed = MagicMock(total_seconds=lambda: elapsed_ms / 1000)
    return r


class TestHttpRequestSchema:
    def test_schema_registered_and_no_dangerous_tools(self):
        names = {t["function"]["name"] for t in TOOL_SCHEMAS}
        assert "http_request" in names
        assert "exec" not in names and "shell" not in names

    def test_schema_args_contract(self):
        hr = next(t["function"] for t in TOOL_SCHEMAS if t["function"]["name"] == "http_request")
        props = hr["parameters"]["properties"]
        for f in ("method", "url", "headers", "query", "body", "timeout", "expect"):
            assert f in props
        assert hr["parameters"]["required"] == ["method", "url"]


class TestHttpRequestDispatch:
    @pytest.mark.asyncio
    async def test_success_basic(self, tmp_path):
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(return_value=_resp(200, b'{"ok":1}'))
            r = await dispatch_tool("http_request",
                {"method": "GET", "url": "https://httpbin.org/get"}, ws)
        assert r.ok is True
        assert "200" in r.detail
        client.request.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_assertion_pass(self, tmp_path):
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(return_value=_resp(200, b'{"ok":true}'))
            r = await dispatch_tool("http_request", {
                "method": "GET", "url": "https://httpbin.org/get",
                "expect": {"status_code": 200, "body_contains": ["ok"]},
            }, ws)
        assert r.ok is True
        assert "pass" in r.detail.lower()

    @pytest.mark.asyncio
    async def test_assertion_fail_with_diff(self, tmp_path):
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(return_value=_resp(500, b'error boom'))
            r = await dispatch_tool("http_request", {
                "method": "GET", "url": "https://httpbin.org/get",
                "expect": {"status_code": 200, "body_contains": ["ok"]},
            }, ws)
        assert r.ok is False
        assert "fail" in r.detail.lower() or "断言" in r.detail
        assert "500" in r.detail  # 实际状态码

    @pytest.mark.asyncio
    async def test_credential_masked_in_result(self, tmp_path):
        """凭证经内存解密注入 Authorization，返回结果全程掩码（末 4 位），明文不外泄。"""
        from app.services.crypto import decrypt_secret, encrypt_secret
        ws = tmp_path / "workspace"; ws.mkdir()
        plaintext = "sk-secret-1234"
        encrypted = encrypt_secret(plaintext)
        captured = {}
        async def fake_request(method, url, **kw):
            captured["headers"] = kw.get("headers") or {}
            return _resp(200, b'{"ok":1}')
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = fake_request
            r = await dispatch_tool("http_request", {
                "method": "GET", "url": "https://httpbin.org/get",
                "headers": {"Authorization": "Bearer {token}"},
                "secret_refs": {"{token}": encrypted},
            }, ws)
        # 凭证确实被注入请求（内存解密生效）
        assert captured["headers"]["Authorization"] == f"Bearer {plaintext}"
        # 返回结果中凭证被掩码，明文不外泄
        blob = r.detail + r.content + json.dumps(r.args, ensure_ascii=False)
        assert plaintext not in blob
        assert "1234" in blob  # 末 4 位保留

    @pytest.mark.asyncio
    async def test_timeout_returns_ok_false(self, tmp_path):
        import httpx as _httpx
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(side_effect=_httpx.TimeoutException("read timeout"))
            r = await dispatch_tool("http_request",
                {"method": "GET", "url": "https://httpbin.org/delay/60", "timeout": 0.01}, ws)
        assert r.ok is False
        assert "超时" in r.detail or "timeout" in r.detail.lower()

    @pytest.mark.asyncio
    async def test_connection_error_returns_ok_false(self, tmp_path):
        import httpx as _httpx
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(side_effect=_httpx.ConnectError("dns fail"))
            r = await dispatch_tool("http_request",
                {"method": "GET", "url": "https://no-such-host.invalid/"}, ws)
        assert r.ok is False
        assert "连接" in r.detail or "connect" in r.detail.lower()

    @pytest.mark.asyncio
    async def test_body_truncated_8kb(self, tmp_path):
        ws = tmp_path / "workspace"; ws.mkdir()
        big = b"x" * (8 * 1024 + 500)
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(return_value=_resp(200, big))
            r = await dispatch_tool("http_request",
                {"method": "GET", "url": "https://httpbin.org/big"}, ws)
        assert r.ok is True
        assert len(r.content) <= 8 * 1024 + 200  # 截断后含标记
        assert "[truncated]" in r.content or "截断" in r.content

    @pytest.mark.asyncio
    async def test_default_timeout_30s(self, tmp_path):
        """timeout 缺省时传给 httpx 的应为 30。"""
        ws = tmp_path / "workspace"; ws.mkdir()
        with patch("app.agent.tools.registry.httpx.AsyncClient") as MC:
            client = MC.return_value.__aenter__.return_value
            client.request = AsyncMock(return_value=_resp(200, b"ok"))
            await dispatch_tool("http_request",
                {"method": "GET", "url": "https://httpbin.org/get"}, ws)
            # httpx.AsyncClient(timeout=30) 在构造期传；验证构造被调用且 timeout=30
            MC.assert_called_with(timeout=30.0)
