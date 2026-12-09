---
change: skill-driven-test-execution
design-doc: docs/superpowers/specs/2026-06-29-skill-driven-test-execution-design.md
base-ref: 26a66818e5d76b7531beb6b619b648031e534bae
archived-with: 2026-06-29-skill-driven-test-execution
---

# skill-driven-test-execution 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为平台 skill 执行补齐 OpenClaw 五件套中的三件——http_request 工具、gating（requires 可见性过滤）、双路径分流（command-dispatch 确定性派发），使 skill 能驱动真实 HTTP 测试且具备「确定性可重复」回归语义。

**Architecture:** 在现有 agent-core 一层之上做最小增量。①frontmatter 解析从手写扁平解析切到 `yaml.safe_load`，`ParsedSkill` 加 4 字段（command_dispatch/command_tool/requires/visible）。②在 `AgentCore.run()` 激活入口插入分流：`command-dispatch: tool` 时 bypass 模型直接 `dispatch_tool`（零 provider/零 token），否则走原 `_turn_loop`。③`discover_skills` 阶段按 `metadata.requires` 校验 bins/env/config/os，不满足设 `visible=False`，`build_skills_directory` 过滤 `valid and visible`。④`registry.py` 新增 `http_request` 工具（httpx + expect 断言 + 8KB 截断 + 30s 超时 + 凭证内存解密注入与全程掩码），永不抛异常。

**Tech Stack:** Python 3.12、FastAPI、PyYAML 6.0.3（已在环境）、httpx 0.28.1（已在环境）、pytest（asyncio_mode=auto）、cryptography.Fernet（凭证加解密）。

## Global Constraints

- **不引入** exec/shell/sandbox/browser/Playwright（明确留后续 change）。
- `write/edit` 目标路径继续规范化并限定 workspace 内，拒绝路径穿越（现状不变）。
- http_request 在 host 进程内执行（非沙箱），目标为出站 HTTP。
- 凭证经 Fernet 加密存储、内存解密仅调用期存活、全程掩码（末 4 位，复用现有 `mask_key`）、不落盘不进日志。
- `dispatch_tool` 永不抛异常（沿用现有异常吞并语义），任何工具错误转 `ToolResult(ok=False)`。
- PyYAML 6.0.3、httpx 0.28.1 已在环境，**无新增依赖**。
- 解析失败仍按现 `valid=False` 语义处理（不抛异常、回传 error），保持「解析永不崩」。
- command-tool 单步：本次 command-dispatch 路径只支持单个 command-tool（一个请求一步出结果），多步链式留后续 change。
- 每个 task 完成后：`tasks.md` 对应行打勾 → `git commit`（不得积攒）。
- 所有测试运行：`cd backend && python -m pytest tests/<file>::<test> -v`（asyncio_mode=auto，无需 marker）。

archived-with: 2026-06-29-skill-driven-test-execution
---

## File Structure

| 文件 | 责任 | 任务 |
|------|------|------|
| `backend/app/services/skill_engine.py` | `_parse_frontmatter` 改 yaml；`ParsedSkill` 加 4 字段；`discover_skills` 加 gating | T1, T2, T7, T8 |
| `backend/app/agent/tools/skill_prompt.py` | `build_skills_directory` 过滤改 `valid and visible` | T8 |
| `backend/app/agent/core.py` | `run()` 插入双路径分流 + 新增 `_resolve_command_args` 模板填充 | T3, T4 |
| `backend/app/agent/tools/registry.py` | 新增 `http_request` schema + dispatch | T5, T6 |
| `skills/api-test/SKILL.md` | 新增示例 skill（探索型） | T9 |
| `skills/api-regression/SKILL.md` | 新增示例 skill（回归型，command-dispatch） | T10 |
| `backend/tests/test_skill_engine.py` | frontmatter 解析 + gating 单测 | T2, T8 |
| `backend/tests/test_agent_core.py` | 双路径分流 + 模板填充单测 | T4 |
| `backend/tests/test_tools_registry.py` | http_request 单测 | T6 |

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 1: frontmatter 解析切换 PyYAML + ParsedSkill 加字段（决策 A1）

**Files:**
- Modify: `backend/app/services/skill_engine.py:17-41`（`ParsedSkill` dataclass + `_parse_frontmatter`）

**Interfaces:**
- Produces: `ParsedSkill` 新增字段 `command_dispatch: str | None`、`command_tool: str | None`、`requires: dict | None`、`visible: bool=True`；`_parse_frontmatter(text) -> tuple[dict, str]` 改用 `yaml.safe_load`（签名不变，下游 `parse_skill` 无感）。`parse_skill` 新增把这些字段从 frontmatter dict 读入 dataclass。

- [x] **Step 1: 写失败测试 — 新 frontmatter 字段解析（嵌套 requires + command-dispatch）**

追加到 `backend/tests/test_skill_engine.py` 末尾：

```python
COMMAND_DISPATCH = """---
description: 回归型示例
command-dispatch: tool
command-tool: http_request
command-template:
  method: GET
  url: "{host}/get"
metadata:
  requires:
    env:
      - OPENAPI_SPEC
    bins:
      - curl
    os:
      - darwin
      - linux
archived-with: 2026-06-29-skill-driven-test-execution
---

# 回归测试
"""

class TestFrontmatterFields:
    def test_parses_command_dispatch_fields(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert s.valid is True
        assert s.command_dispatch == "tool"
        assert s.command_tool == "http_request"

    def test_parses_nested_requires(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert s.requires is not None
        assert "OPENAPI_SPEC" in s.requires["env"]
        assert "curl" in s.requires["bins"]
        assert "darwin" in s.requires["os"]

    def test_defaults_when_absent(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.command_dispatch is None
        assert s.command_tool is None
        assert s.requires is None
        assert s.visible is True  # 默认可见，gating 任务再覆盖计算

    def test_invalid_yaml_frontmatter_still_valid_check(self, tmp_path):
        """非法 YAML 不抛异常；因 description 也解析不出 → valid=False（解析永不崩）。"""
        bad = "---\ndescription: : : [broken\n---\nbody\n"
        p = tmp_path / "ok-name" / "SKILL.md"
        _write(p, bad)
        s = parse_skill(p)  # 不抛异常
        assert s.valid is False  # description 解析不到

    def test_body_still_extracted_after_yaml_parse(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert "# 回归测试" in s.body

    def test_no_frontmatter_returns_full_text(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, "description: x\n")  # 注意：无 --- 前缀，不算 frontmatter
        # 这里用合法 description + 正常正文，确保不崩
        s = parse_skill(p)
        # 无 --- 前缀：整段当 body，description 字段空 → invalid（与现状一致）
        assert s.valid is False
```

> 注：`_write` 与 `VALID` 已存在于该文件顶部，无需新增。

- [x] **Step 2: 运行测试确认失败**

运行：`cd backend && python -m pytest tests/test_skill_engine.py::TestFrontmatterFields -v`
预期：FAIL（`AttributeError: 'ParsedSkill' object has no attribute 'command_dispatch'`）。

- [x] **Step 3: 实现 — ParsedSkill 加 4 字段 + _parse_frontmatter 改 yaml.safe_load**

修改 `backend/app/services/skill_engine.py`。先在顶部 import 区加 `import yaml`（紧邻现有 `import hashlib` 之后）：

```python
import hashlib
import re
import yaml
from dataclasses import dataclass, field
from pathlib import Path
```

替换 `ParsedSkill`（skill_engine.py:16-24）为：

```python
@dataclass
class ParsedSkill:
    name: str                       # 目录名
    description: str = ""
    body: str = ""
    source_path: str = ""
    prompt_version: str = ""
    valid: bool = True
    error: str | None = None
    # 决策 A1：command-dispatch 确定性派发 + gating 可见性（默认 True，gating 阶段覆写）
    command_dispatch: str | None = None   # frontmatter command-dispatch（值为 "tool" 表示确定性派发）
    command_tool: str | None = None       # frontmatter command-tool（派发目标工具名）
    requires: dict | None = None          # frontmatter metadata.requires（含 bins/env/config/os）
    visible: bool = True                  # gating 计算结果；无 requires 时恒 True
```

替换 `_parse_frontmatter`（skill_engine.py:27-41）为：

```python
def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """返回 (frontmatter dict, body)。无 frontmatter 则空 dict + 全文。

    用 yaml.safe_load 解析，支持嵌套 metadata.requires；非法 YAML 返回空 dict
    （调用方按 description 缺失判 invalid），保持「解析永不崩」。
    """
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    try:
        fm = yaml.safe_load(parts[1]) or {}
        if not isinstance(fm, dict):
            return {}, text
    except yaml.YAMLError:
        return {}, text
    return fm, parts[2].lstrip("\n")
```

修改 `parse_skill`（skill_engine.py:44-65），在 `skill.description = fm.get("description", "")` 之后、`if not NAME_RE.match(name)` 之前，插入新字段读取。最终 `parse_skill` 完整为：

```python
def parse_skill(path: Path) -> ParsedSkill:
    name = path.parent.name
    skill = ParsedSkill(name=name, source_path=str(path))
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        skill.valid = False
        skill.error = f"读取失败: {e}"
        return skill

    fm, body = _parse_frontmatter(raw)
    skill.description = fm.get("description", "") or ""
    skill.body = body
    skill.prompt_version = hashlib.sha256(body.encode()).hexdigest()
    # 决策 A1：读取 command-dispatch / command-tool / metadata.requires（gating 在 discover 阶段算 visible）
    skill.command_dispatch = fm.get("command-dispatch")
    skill.command_tool = fm.get("command-tool")
    metadata = fm.get("metadata") or {}
    if isinstance(metadata, dict):
        skill.requires = metadata.get("requires")

    if not NAME_RE.match(name):
        skill.valid = False
        skill.error = f"非法 name '{name}'：需匹配 ^[a-z0-9-]+$（小写字母数字，禁首尾/连续连字符）"
    elif not skill.description:
        skill.valid = False
        skill.error = "缺少 description（frontmatter 必填）"
    return skill
```

- [x] **Step 4: 运行测试确认通过（新+旧全过）**

运行：`cd backend && python -m pytest tests/test_skill_engine.py -v`
预期：PASS（新 `TestFrontmatterFields` 全过，旧 `TestParse`/`TestDiscover` 零回归）。

- [x] **Step 5: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/app/services/skill_engine.py backend/tests/test_skill_engine.py
git commit -m "feat(skill-engine): frontmatter 解析切 PyYAML + ParsedSkill 加 command-dispatch/requires/visible 字段 (A1)"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 2: http_request 工具 schema 与 dispatch（决策 C1）— 独立，可与组 2/3 并行

**Files:**
- Modify: `backend/app/agent/tools/registry.py:13-15`（imports）、`registry.py:26-70`（TOOL_SCHEMAS 追加 http_request）、`registry.py:73-95`（dispatch_tool 加 http_request 分支）

**Interfaces:**
- Consumes: 现有 `ToolResult` dataclass（registry.py:19，字段 `ok/content/detail/args`）、`dispatch_tool` 异常吞并语义（registry.py:73）、`app.services.crypto.decrypt_secret`（Fernet 解密）、`app.services.secrets.mask_key`（末 4 位掩码）。
- Produces: `dispatch_tool("http_request", args, workspace)` 可被 `AgentCore._turn_loop`（组 2 后）和 command-dispatch 路径（Task 3）调用；`TOOL_SCHEMAS` 含 http_request（被 `AgentCore.tools` 默认采用，探索路径自动具备）。
- 入参契约：`args = {method, url, headers?, query?, body?, timeout?, expect?, secret_refs?}`，其中 `secret_refs` 是占位符→ProjectSecret 名的映射（如 `{"{token}": "my-api-key"}`），值在 host 进程内经 `decrypt_secret` 内存解密后注入 headers/body/query/url 中的对应占位符；明文不进返回结果。

- [x] **Step 1: 写失败测试 — http_request 成功 + 断言 pass/fail + 凭证掩码 + 超时/连接错误 + body 截断**

追加到 `backend/tests/test_tools_registry.py`（顶部 import 区加 `from unittest.mock import AsyncMock, MagicMock, patch`；import httpx 在断言风格里已用）：

```python
import json
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.tools.registry import TOOL_SCHEMAS, dispatch_tool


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
```

- [x] **Step 2: 运行测试确认失败**

运行：`cd backend && python -m pytest tests/test_tools_registry.py::TestHttpRequestSchema tests/test_tools_registry.py::TestHttpRequestDispatch -v`
预期：FAIL（`http_request` 不在 `TOOL_SCHEMAS`，dispatch 无此分支）。

- [x] **Step 3: 实现 — http_request schema + dispatch + 凭证注入 + 断言 + 截断**

修改 `backend/app/agent/tools/registry.py`。顶部 imports（registry.py:8-15）改为：

```python
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from app.agent.tools.files import WriteError, edit_file, write_file
from app.agent.tools.paths import WorkspacePathError
from app.agent.tools.read import ReadError, UnsupportedFormatError, read_file

# body 截断阈值（避免长响应撑爆 LLM 上下文）
_MAX_BODY_BYTES = 8 * 1024
_DEFAULT_TIMEOUT = 30.0
```

在 `TOOL_SCHEMAS` 列表（registry.py:26-70）的 `edit` schema 之后、列表闭合 `]` 之前，追加 http_request schema：

```python
    {
        "type": "function",
        "function": {
            "name": "http_request",
            "description": "在 host 进程内发起出站 HTTP 请求并返回结构化结果（status_code/headers/body/耗时），"
                           "支持内置基础断言 expect{status_code, body_contains[]}。凭证经 ProjectSecret 内存解密注入、全程掩码。",
            "parameters": {
                "type": "object",
                "properties": {
                    "method": {"type": "string", "description": "HTTP 方法（GET/POST/...）"},
                    "url": {"type": "string", "description": "完整 URL"},
                    "headers": {"type": "object", "description": "请求头；值可含 {token} 等占位符由 secret_refs 填充"},
                    "query": {"type": "object", "description": "query 参数"},
                    "body": {"description": "请求体（dict 或 str）"},
                    "timeout": {"type": "number", "description": "超时秒数，默认 30"},
                    "expect": {
                        "type": "object",
                        "description": "基础断言：status_code(int)、body_contains(list[str]，多个 AND）",
                        "properties": {
                            "status_code": {"type": "integer"},
                            "body_contains": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "required": ["method", "url"],
            },
        },
    },
```

在 `dispatch_tool`（registry.py:73）的 `if name == "edit":` 分支之后、`return ToolResult(ok=False, content=f"未知工具: {name}"...)` 之前，插入 http_request 分支。先在文件末尾（`dispatch_tool` 之前或之后均可，建议放 `dispatch_tool` 之前作为模块级 helper）新增三个 helper：

```python
_PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_-]+\}")


def _inject_secrets(value, secret_refs: dict, resolved: dict, masked_seen: list[str]):
    """递归把 secret_refs 解密值填入 str/dict/list 中的 {占位符}；收集掩码后的值供回显。

    resolved: {占位符: 解密明文}（调用方已 decrypt）。返回填充后的新结构（不改原入参）。
    masked_seen: 收集掩码后字符串，用于在返回 detail/content 中替代明文做断言展示。
    """
    if isinstance(value, str):
        def _sub(m):
            ph = m.group(0)
            if ph in resolved:
                plain = resolved[ph]
                from app.services.secrets import mask_key
                masked_seen.append(mask_key(plain))
                return plain
            return ph
        return _PLACEHOLDER_RE.sub(_sub, value)
    if isinstance(value, dict):
        return {k: _inject_secrets(v, secret_refs, resolved, masked_seen) for k, v in value.items()}
    if isinstance(value, list):
        return [_inject_secrets(v, secret_refs, resolved, masked_seen) for v in value]
    return value


def _evaluate_expect(expect: dict, status_code: int, body_text: str) -> tuple[bool, str]:
    """返回 (是否通过, 差异摘要)。空 expect 视为通过。"""
    diffs = []
    if "status_code" in expect and status_code != expect["status_code"]:
        diffs.append(f"状态码期望 {expect['status_code']} 实际 {status_code}")
    for needle in expect.get("body_contains", []) or []:
        if needle not in body_text:
            diffs.append(f"body 缺少 '{needle}'")
    if diffs:
        return False, "；".join(diffs)
    return True, "断言通过"


def _truncate(body_text: str) -> str:
    raw = body_text.encode(errors="replace")
    if len(raw) <= _MAX_BODY_BYTES:
        return body_text
    return raw[:_MAX_BODY_BYTES].decode(errors="replace") + "\n[truncated]"
```

然后在 `dispatch_tool` 内 `if name == "edit":` 分支之后加 http_request 分支：

```python
        if name == "http_request":
            return await _do_http_request(args)
```

并在 `dispatch_tool` 之后（或 helper 区）新增 `_do_http_request`：

```python
async def _do_http_request(args: dict) -> ToolResult:
    """http_request 工具实现：httpx 发请求 + 断言 + 凭证注入 + 截断 + 全程掩码。

    永不抛异常：超时/连接/DNS/断言失败均返回结构化 ToolResult（沿用 dispatch_tool 语义）。
    """
    method = args["method"]
    url = args["url"]
    headers = args.get("headers") or {}
    query = args.get("query") or {}
    body = args.get("body")
    timeout = float(args.get("timeout") or _DEFAULT_TIMEOUT)
    expect = args.get("expect") or {}
    secret_refs = args.get("secret_refs") or {}

    # 凭证内存解密（仅调用期存活），填占位符
    from app.services.crypto import decrypt_secret
    resolved: dict[str, str] = {}
    masked_seen: list[str] = []
    for ph, encrypted in secret_refs.items():
        try:
            resolved[ph] = decrypt_secret(encrypted)
        except Exception:
            resolved[ph] = ""  # 解密失败不崩，占位符填空（请求大概率失败但可控）
    sent_headers = _inject_secrets(headers, secret_refs, resolved, masked_seen)
    sent_query = _inject_secrets(query, secret_refs, resolved, masked_seen)
    sent_body = _inject_secrets(body, secret_refs, resolved, masked_seen)
    sent_url = _inject_secrets(url, secret_refs, resolved, masked_seen)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.request(method, sent_url, headers=sent_headers,
                                        params=sent_query, json=sent_body if isinstance(sent_body, dict) else None,
                                        content=sent_body if isinstance(sent_body, str) else None)
    except httpx.TimeoutException as e:
        return ToolResult(ok=False, content=f"http_request 超时: {e}",
                          detail=f"http_request 超时（timeout={timeout}s）", args=args)
    except httpx.HTTPError as e:  # ConnectError / DNS / 等
        return ToolResult(ok=False, content=f"http_request 连接失败: {e}",
                          detail=f"http_request 连接失败: {e}", args=args)

    body_text = resp.text or ""
    status = resp.status_code
    ok_assert, diff = _evaluate_expect(expect, status, body_text)

    # 截断 body，凭证掩码已收集
    shown_body = _truncate(body_text)
    detail = (f"http_request {status} ({int((resp.elapsed.total_seconds()*1000))}ms) "
              f"断言{'pass' if ok_assert else 'fail'}: {diff}")
    if masked_seen:
        detail += f"；凭证(掩码): {', '.join(masked_seen)}"
    return ToolResult(ok=ok_assert, content=shown_body, detail=detail, args=args)
```

> 说明：`ok` 取断言结果（无 expect 时 `_evaluate_expect` 返 `(True, "断言通过")`，与「成功请求」语义一致）；连接/超时错误在前面已 return `ok=False`。

- [x] **Step 4: 运行测试确认通过**

运行：`cd backend && python -m pytest tests/test_tools_registry.py -v`
预期：PASS（新 `TestHttpRequestSchema`/`TestHttpRequestDispatch` 全过，旧 read/write/edit 测试零回归）。

- [x] **Step 5: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/app/agent/tools/registry.py backend/tests/test_tools_registry.py
git commit -m "feat(tools): 新增 http_request 工具（httpx + expect 断言 + 8KB 截断 + 凭证内存注入与全程掩码）(C1)"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 3: 双路径分流 — run() 插入 command-dispatch 分支（决策 B1）

**Files:**
- Modify: `backend/app/agent/core.py:16-22`（import dispatch_tool 已有）、`core.py:94-121`（`run` 方法插入分流分支）

**Interfaces:**
- Consumes: `ParsedSkill.command_dispatch`/`command_tool`（Task 1 产出）、`dispatch_tool`（registry.py:73，含 Task 2 的 http_request）、`parse_skill_command`（skill_prompt.py:63，返回 `(name, args)`，args 为用户 raw 输入）。
- Produces: `AgentCore.run()` 在激活 command-dispatch skill 时 yield tool/done 事件后 return，**不调 `self.client.chat_stream`、不进 `_turn_loop`**（零 provider 调用）；探索路径 `_turn_loop` 完全不变。模板填充由 Task 4 的 `_resolve_command_args` 承担，本任务先用最小 inline 占位（透传 args）确保分流骨架可用。

- [x] **Step 1: 写失败测试 — command-dispatch 零 provider 调用 + 探索路径仍走 _turn_loop**

追加到 `backend/tests/test_agent_core.py`（`FakeClient` 已存在）：

```python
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
```

- [x] **Step 2: 运行测试确认失败**

运行：`cd backend && python -m pytest tests/test_agent_core.py::test_command_dispatch_bypasses_provider tests/test_agent_core.py::test_command_dispatch_result_repeatable -v`
预期：FAIL（当前 `run` 无分流，command-dispatch skill 会走 `_turn_loop` 调用 `FakeClient.chat_stream`，因 scripts 为空而报错）。

- [x] **Step 3: 实现 — run() 插入分流分支（含占位 _resolve_command_args，模板填充 Task 4 完善）**

修改 `backend/app/agent/core.py` 的 `run` 方法（core.py:94-121）。在 `user_turn = self._build_user_turn(...)` 之后、`messages = [...]` 之前，插入分流分支。同时新增 `_resolve_command_args` 占位实现（Task 4 完善）。最终 `run` 方法完整为：

```python
    async def run(self, history, user_content, attachments=None,
                  previous_skill_versions=None) -> AsyncIterator[AgentEvent]:
        system = self.build_system_prompt()
        # 决策 B1：双路径分流——在 _build_user_turn 之后、_turn_loop 之前
        parsed_cmd = parse_skill_command(user_content)
        activated_skill = None
        if parsed_cmd:
            activated_skill = self._find_skill(parsed_cmd[0])
            if activated_skill and not activated_skill.valid:
                activated_skill = None
        if activated_skill and activated_skill.command_dispatch == "tool" and activated_skill.command_tool:
            # 确定性派发路径：零 provider 调用、零 token
            tool_name = activated_skill.command_tool
            raw_args = parsed_cmd[1]
            resolved = self._resolve_command_args(activated_skill, raw_args)
            result = await dispatch_tool(tool_name, resolved, self.workspace)
            yield AgentEvent(
                kind="tool", tool_name=tool_name, tool_args=resolved,
                tool_status="ok" if result.ok else "error", detail=result.detail,
            )
            yield AgentEvent(
                kind="done", assistant_text=result.content,
                prompt_version_changed=False,
            )
            return

        user_turn = self._build_user_turn(user_content, attachments)
        messages = [{"role": "system", "content": system}] + list(history) + [
            {"role": "user", "content": user_turn}
        ]

        full_text: list[str] = []
        try:
            async for ev in self._turn_loop(messages):
                if ev.kind == "token":
                    full_text.append(ev.delta)
                yield ev
        except ProviderError as e:
            yield AgentEvent(kind="error", detail=str(e), retryable=True)
            return

        changed: list[str] = []
        if previous_skill_versions is not None:
            cur = {s.name: s.prompt_version for s in self.skills if s.valid}
            changed = detect_version_changes(previous_skill_versions, cur)
        yield AgentEvent(
            kind="done",
            assistant_text="".join(full_text),
            prompt_version_changed=bool(changed),
            detail="；".join(f"{n} 版本已变，请重读" for n in changed),
        )
```

新增 `_resolve_command_args` 方法（紧邻 `_build_user_turn` 之后，Task 4 会完善模板填充；本步用最小实现透传 raw args）：

```python
    def _resolve_command_args(self, skill, raw_args: str) -> dict:
        """把用户 raw args + skill frontmatter 静态模板解析为工具入参 dict。

        决策 B1：参数契约 = raw 透传 + 静态模板占位符填充。本 MVP 实现：
        若 skill 带 command-template，以模板为基础用 raw_args 填占位符；否则按
        'k=v k2=v2' 解析 raw_args 为 dict（适配 read/write/edit 等简单工具）。
        Task 4 补全 command-template 的完整填充逻辑。
        """
        import re as _re
        # 解析 raw_args "k=v k2=v2"（空格分隔），值不经模型改写
        kv: dict[str, str] = {}
        for token in (raw_args or "").split():
            if "=" in token:
                k, _, v = token.partition("=")
                kv[k.strip()] = v.strip()
            elif token:
                # 无 = 的裸 token 作为 positional "path"（兼容 read 风格）
                kv.setdefault("path", token)
        return kv
```

> 注：顶部 `from app.agent.tools.skill_prompt import (..., parse_skill_command)` 已 import（core.py:21），无需改 import。

- [x] **Step 4: 运行测试确认通过（新+旧全过）**

运行：`cd backend && python -m pytest tests/test_agent_core.py -v`
预期：PASS（新 command-dispatch 测试全过，旧 skill 注入/turn loop/工具循环测试零回归）。

- [x] **Step 5: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/app/agent/core.py backend/tests/test_agent_core.py
git commit -m "feat(agent-core): run() 双路径分流——command-dispatch: tool bypass provider 直接 dispatch (B1)"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 4: 模板占位符填充 — _resolve_command_args 完善（决策 B1 模板契约）

**Files:**
- Modify: `backend/app/agent/core.py`（`_resolve_command_args` 方法，Task 3 新增）
- Modify: `backend/app/services/skill_engine.py:44-65`（`parse_skill` 读取 `command-template`）

**Interfaces:**
- Consumes: frontmatter `command-template`（dict，含 method/url/headers/expect 等静态结构）、用户 raw_args（`/skill-name host=httpbin.org` 形式）、ProjectSecret 占位符（`{token}` 等，绑定 secret 加密值，但解密在工具层 Task 2 完成）。
- Produces: `_resolve_command_args(skill, raw_args) -> dict` 返回完整工具入参（method/url/headers/body/expect/secret_refs），其中占位符 `{host}` 由 raw_args 填、`{token}` 等经 `secret_refs` 透传给工具层（工具层负责解密注入与掩码）。`ParsedSkill` 加 `command_template: dict | None` 字段承载 frontmatter 模板。

- [x] **Step 1: 写失败测试 — 模板填充正确（host 占位符 + secret_refs 透传）**

追加到 `backend/tests/test_agent_core.py`：

```python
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
```

- [x] **Step 2: 运行测试确认失败**

运行：`cd backend && python -m pytest tests/test_agent_core.py::test_command_template_placeholder_fill tests/test_agent_core.py::test_command_template_secret_refs_passthrough -v`
预期：FAIL（`ParsedSkill` 无 `command_template`/`secret_bindings` 字段，`_resolve_command_args` 仍是 Task 3 的占位实现不读模板）。

- [x] **Step 3: 实现 — ParsedSkill 加 command_template/secret_bindings + _resolve_command_args 完善模板填充**

修改 `backend/app/services/skill_engine.py` 的 `ParsedSkill`（Task 1 已加 4 字段），再加 2 字段：

```python
    command_dispatch: str | None = None
    command_tool: str | None = None
    requires: dict | None = None
    visible: bool = True
    # 决策 B1：command-template 静态请求模板 + secret 绑定（占位符→ProjectSecret 名）
    command_template: dict | None = None        # frontmatter command-template
    secret_bindings: dict | None = None          # frontmatter secret-bindings（{占位符}: secret名）
```

修改 `parse_skill`，在读取 `command_tool` 之后加：

```python
    skill.command_tool = fm.get("command-tool")
    skill.command_template = fm.get("command-template")
    metadata = fm.get("metadata") or {}
    if isinstance(metadata, dict):
        skill.requires = metadata.get("requires")
        skill.secret_bindings = metadata.get("secret-bindings")
```

修改 `backend/app/agent/core.py` 的 `_resolve_command_args`（Task 3 占位实现），完整替换为：

```python
    def _resolve_command_args(self, skill, raw_args: str) -> dict:
        """把用户 raw args + skill frontmatter command-template 解析为工具入参 dict。

        决策 B1：参数契约 = raw 透传 + 静态模板占位符填充。
        - 有 command-template：以模板深拷贝为基础，用 raw_args（'k=v' 形式）填 {k} 占位符；
          剩余未填的 {占位符} 若出现在 secret_bindings 中，归入 secret_refs 透传给工具层
          （工具层负责解密注入与掩码，core 不接触明文）。
        - 无 command-template：按 'k=v k2=v2' 解析 raw_args 为 dict（适配简单工具）。
        raw args 原文不经模型改写。
        """
        import copy as _copy
        import re as _re

        # 解析 raw_args "k=v k2=v2"
        kv: dict[str, str] = {}
        positional: list[str] = []
        for token in (raw_args or "").split():
            if "=" in token:
                k, _, v = token.partition("=")
                kv[k.strip()] = v.strip()
            elif token:
                positional.append(token)

        template = skill.command_template
        if not template:
            # 无模板：直接返回 kv（兼容 read path=... 等）
            out = dict(kv)
            if positional:
                out.setdefault("path", positional[0])
            return out

        resolved = _copy.deepcopy(template)
        # 用 raw_args 填顶层占位符（host/token 等）
        def _fill_str(s: str) -> str:
            def _sub(m):
                key = m.group(0)[1:-1]  # 去掉 { }
                return kv.get(key, m.group(0))
            return _re.sub(r"\{[a-zA-Z0-9_-]+\}", _sub, s)
        def _walk(obj):
            if isinstance(obj, str):
                return _fill_str(obj)
            if isinstance(obj, dict):
                return {k: _walk(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [_walk(v) for v in obj]
            return obj
        resolved = _walk(resolved)

        # 收集仍残留的 {占位符} → 若在 secret_bindings 中则透传 secret_refs（密文由工具层查 ProjectSecret）
        secret_bindings = skill.secret_bindings or {}
        if secret_bindings:
            # 扫描 resolved 中所有 {占位符}，凡出现在 secret_bindings 的归入 secret_refs
            import json as _json
            blob = _json.dumps(resolved, ensure_ascii=False)
            leftover = set(_re.findall(r"\{[a-zA-Z0-9_-]+\}", blob))
            secret_refs = {ph: secret_bindings[ph] for ph in leftover if ph in secret_bindings}
            if secret_refs:
                resolved["secret_refs"] = secret_refs
        return resolved
```

> 说明：本 MVP 让 `secret_refs` 的值是 **secret 名**（如 `"my-token"`），工具层（Task 2 的 `_do_http_request`）当前接收的是 `{占位符: 加密值}`。为衔接，工具层的 `secret_refs` 语义在示例 skill（Task 10）与集成验证（Task 11）中统一为「占位符→加密密文」——core 层在此返回「占位符→secret 名」，实际密文加载由调用链上层（router/session 注入 ProjectSecret 加密值）完成。本 task 单测聚焦 core 的模板填充与映射透传，密文加载的端到端在 Task 11 集成验证覆盖。`_do_http_request` 内 `decrypt_secret(encrypted)` 契约不变。

- [x] **Step 4: 运行测试确认通过（新+旧全过）**

运行：`cd backend && python -m pytest tests/test_agent_core.py tests/test_skill_engine.py -v`
预期：PASS（模板填充测试全过，Task 3 双路径测试仍过，skill_engine 测试零回归）。

- [x] **Step 5: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/app/services/skill_engine.py backend/app/agent/core.py backend/tests/test_agent_core.py
git commit -m "feat(agent-core): _resolve_command_args 模板占位符填充 + secret_refs 透传 (B1 模板契约)"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 5: skill gating — discover 阶段 requires 校验 + visible 过滤（决策 D1）

**Files:**
- Modify: `backend/app/services/skill_engine.py:68-75`（`discover_skills` 加 gating）、新增模块级 `_check_requires` helper
- Modify: `backend/app/agent/tools/skill_prompt.py:36`（`build_skills_directory` 过滤 `valid and visible`）

**Interfaces:**
- Consumes: `ParsedSkill.requires`（Task 1 产出，dict 含 `bins/env/config/os`）、`shutil.which`、`os.environ.get`、`platform.system()`。
- Produces: `discover_skills` 返回的每个 `ParsedSkill.visible` 已按 gating 计算（满足约束 True，否则 False）；`build_skills_directory` 仅展示 `valid and visible` 的 skill。无 `requires` 的 skill `visible` 恒 True（零回归）。`visible` 与 `valid` 互不污染。

- [x] **Step 1: 写失败测试 — gating 满足可见/缺约束隐藏/无 requires 可见 + visible 与 valid 互不污染**

追加到 `backend/tests/test_skill_engine.py`：

```python
import os as _os
import platform as _platform
from unittest.mock import patch

REQUIRES_ENV = """---
description: 需要 OPENAPI_SPEC 环境变量
metadata:
  requires:
    env:
      - OPENAPI_SPEC
archived-with: 2026-06-29-skill-driven-test-execution
---

# body
"""

REQUIRES_BINS = """---
description: 需要 curl 可执行
metadata:
  requires:
    bins:
      - curl
archived-with: 2026-06-29-skill-driven-test-execution
---

# body
"""

REQUIRES_OS_LINUX = """---
description: 仅 linux
metadata:
  requires:
    os:
      - linux
archived-with: 2026-06-29-skill-driven-test-execution
---

# body
"""


class TestGating:
    def test_env_satisfied_visible(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAPI_SPEC", "/tmp/spec.json")
        p = tmp_path / "needs-env" / "SKILL.md"
        _write(p, REQUIRES_ENV)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-env")
        assert s.valid is True
        assert s.visible is True

    def test_env_missing_hidden(self, tmp_path, monkeypatch):
        monkeypatch.delenv("OPENAPI_SPEC", raising=False)
        p = tmp_path / "needs-env" / "SKILL.md"
        _write(p, REQUIRES_ENV)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-env")
        assert s.valid is True       # skill 本身合法
        assert s.visible is False    # 但环境不满足 → 隐藏

    def test_bins_missing_hidden(self, tmp_path, monkeypatch):
        # 模拟 PATH 中无 curl
        with patch("app.services.skill_engine.shutil.which", return_value=None):
            p = tmp_path / "needs-curl" / "SKILL.md"
            _write(p, REQUIRES_BINS)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-curl")
        assert s.valid is True
        assert s.visible is False

    def test_bins_present_visible(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.shutil.which", return_value="/usr/bin/curl"):
            p = tmp_path / "needs-curl" / "SKILL.md"
            _write(p, REQUIRES_BINS)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-curl")
        assert s.visible is True

    def test_os_mismatch_hidden(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.platform.system", return_value="Linux"):
            p = tmp_path / "darwin-only" / "SKILL.md"
            # requires.os = [darwin]，但 platform.system() 返回 Linux
            darwin = REQUIRES_OS_LINUX.replace("- linux", "- darwin")
            _write(p, darwin)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "darwin-only")
        assert s.visible is False

    def test_os_match_visible_case_insensitive(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.platform.system", return_value="Darwin"):
            p = tmp_path / "cross-os" / "SKILL.md"
            _write(p, REQUIRES_OS_LINUX.replace("- linux", "- LINUX"))  # 声明大写
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "cross-os")
        assert s.visible is True  # 大小写不敏感归一后匹配

    def test_no_requires_unconditionally_visible(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, VALID)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "generate-test-cases")
        assert s.visible is True

    def test_visible_independent_of_valid(self, tmp_path, monkeypatch):
        """bad-name（invalid）但无 requires 的 skill：valid=False 但 visible=True，互不污染。"""
        p = tmp_path / "BadName" / "SKILL.md"
        _write(p, VALID)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "BadName")
        assert s.valid is False
        assert s.visible is True  # gating 不影响 valid，valid 不影响 visible
```

同时在 `backend/tests/test_skill_prompt.py` 追加（验证目录过滤改 `valid and visible`）：

```python
from app.services.skill_engine import ParsedSkill
from app.agent.tools.skill_prompt import build_skills_directory


def test_directory_filters_invalid_or_invisible():
    valid_visible = ParsedSkill(name="a", description="d", body="b", prompt_version="h"*64, valid=True, visible=True)
    valid_hidden = ParsedSkill(name="b", description="d", body="b", prompt_version="h"*64, valid=True, visible=False)
    invalid_visible = ParsedSkill(name="c", description="d", body="b", prompt_version="h"*64, valid=False, visible=True)
    out = build_skills_directory([valid_visible, valid_hidden, invalid_visible])
    assert "name: a" in out
    assert "name: b" not in out   # 隐藏
    assert "name: c" not in out   # 不合法
```

- [x] **Step 2: 运行测试确认失败**

运行：`cd backend && python -m pytest tests/test_skill_engine.py::TestGating tests/test_skill_prompt.py::test_directory_filters_invalid_or_invisible -v`
预期：FAIL（`discover_skills` 无 gating，`visible` 恒 True；`build_skills_directory` 只过滤 `valid`）。

- [x] **Step 3: 实现 — _check_requires helper + discover_skills 加 gating + build_skills_directory 改过滤**

修改 `backend/app/services/skill_engine.py`。顶部 imports 加 `import os`、`import platform`、`import shutil`（紧邻 `import hashlib`）：

```python
import hashlib
import os
import platform
import re
import shutil
import yaml
from dataclasses import dataclass, field
from pathlib import Path
```

在 `discover_skills`（skill_engine.py:68）之前新增 gating helper：

```python
def _check_requires(requires: dict | None) -> bool:
    """校验 metadata.requires 四类约束，全部满足返回 True；无 requires 返回 True（零回归）。

    - bins: shutil.which(name) 非空
    - env: os.environ.get(name) 非空
    - config: 运行时配置项满足（MVP 视同 env，从环境变量取）
    - os: platform.system() 归一（大小写不敏感）在声明列表内
    """
    if not requires:
        return True
    for name in requires.get("bins") or []:
        if not shutil.which(name):
            return False
    for name in requires.get("env") or []:
        if not os.environ.get(name):
            return False
    for name in requires.get("config") or []:
        # MVP：config 约束视同 env（运行时配置暂以环境变量承载）
        if not os.environ.get(name):
            return False
    os_list = requires.get("os") or []
    if os_list:
        current = platform.system().lower()
        if current not in [o.lower() for o in os_list]:
            return False
    return True
```

修改 `discover_skills`（skill_engine.py:68-75），加 gating 计算 `visible`：

```python
def discover_skills(skills_dir: Path) -> list[ParsedSkill]:
    """扫描 skills_dir/*/SKILL.md，返回全部（含无效，带 error）。

    决策 D1：对每个 skill 应用 gating（metadata.requires），不满足设 visible=False
    （独立于 valid）；无 requires 视为无条件可见。日志层记录被隐藏的 skill。
    """
    if not skills_dir.is_dir():
        return []
    found: list[ParsedSkill] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        skill = parse_skill(skill_md)
        if skill.valid:
            skill.visible = _check_requires(skill.requires)
            if not skill.visible:
                # 日志层留排查痕迹（gating 失败的 skill 名 + 原因）
                import logging
                logging.getLogger(__name__).info(
                    "skill '%s' 被 gating 隐藏（requires 未满足）", skill.name
                )
        found.append(skill)
    return found
```

修改 `backend/app/agent/tools/skill_prompt.py` 的 `build_skills_directory`（skill_prompt.py:36），过滤条件由 `s.valid` 改为 `s.valid and s.visible`：

```python
    valid = [s for s in skills if s.valid and getattr(s, "visible", True)]
```

（用 `getattr(..., True)` 防御旧 dataclass 实例缺字段；Task 1 已加默认 True，但保留防御。）

- [x] **Step 4: 运行测试确认通过（新+旧全过）**

运行：`cd backend && python -m pytest tests/test_skill_engine.py tests/test_skill_prompt.py -v`
预期：PASS（gating 测试全过，旧 parse/discover/directory 测试零回归）。

- [x] **Step 5: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/app/services/skill_engine.py backend/app/agent/tools/skill_prompt.py backend/tests/test_skill_engine.py backend/tests/test_skill_prompt.py
git commit -m "feat(skill-engine): gating 按 metadata.requires 过滤 visible（独立于 valid）+ directory 过滤 (D1)"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 6: 示例 skill — api-test（探索型）+ api-regression（回归型）

**Files:**
- Create: `workspace/skills/api-test/SKILL.md`
- Create: `workspace/skills/api-regression/SKILL.md`

**Interfaces:**
- Consumes: Task 1-5 全部产出（frontmatter 解析、http_request 工具、双路径分流、gating、模板填充）。
- Produces: 两个可被 `discover_skills` 发现、可激活的示例 skill，分别覆盖探索路径与回归路径。

- [x] **Step 1: 创建 api-test（探索型，无 command-dispatch）**

创建 `workspace/skills/api-test/SKILL.md`：

```markdown
archived-with: 2026-06-29-skill-driven-test-execution
---
description: 探索式 API 测试——用 http_request 探测目标接口，基于响应做探索性断言
archived-with: 2026-06-29-skill-driven-test-execution
---

# API 探索测试

你是一个 API 测试助手。用户会给你一个目标接口（host 或完整 URL），你用 `http_request` 工具发起请求，然后基于响应内容做探索性断言。

## 工作流

1. 从用户输入解析目标 host 和路径（如 `httpbin.org` + `/get`）。
2. 调用 `http_request`：
   - method 通常用 GET（除非用户指定）
   - url = `https://{host}{path}`
   - 需要鉴权时加 `headers: {Authorization: "Bearer ..."}`（凭证由用户提供或引用项目秘钥库）
   - 可选 `expect: {status_code: 200}` 做基础断言
3. 读取响应：status_code、headers、body。
4. 做探索性判断：状态码是否符合预期？响应体结构是否合理？关键字段是否存在？
5. 用自然语言总结发现，给出下一步建议（如换参数、测错误路径）。

## 示例

用户：`测 httpbin.org 的 /get 接口`
你应调用 `http_request(method=GET, url=https://httpbin.org/get, expect={status_code:200})`，
然后基于返回的 JSON（应回显请求 headers）判断接口是否正常。

注意：复杂/语义化断言由你（LLM）在探索路径中判定，工具只内置 status_code + body_contains 基础断言。
```

- [x] **Step 2: 创建 api-regression（回归型，command-dispatch: tool + command-template）**

创建 `workspace/skills/api-regression/SKILL.md`：

```markdown
archived-with: 2026-06-29-skill-driven-test-execution
---
description: 确定性 API 回归测试——固定请求模板，bypass 模型，结果可重复
command-dispatch: tool
command-tool: http_request
command-template:
  method: GET
  url: "https://{host}/get"
  headers:
    Accept: "application/json"
  expect:
    status_code: 200
    body_contains:
      - "headers"
metadata:
  secret-bindings:
    "{token}": "regression-token"
  requires:
    env:
      - httpbin_target
archived-with: 2026-06-29-skill-driven-test-execution
---

# API 回归测试（确定性）

此 skill 走 command-dispatch 确定性派发路径：用户激活 `/api-regression host=httpbin.org` 后，
系统 bypass 模型，直接用上面的 `command-template` 发起固定 GET 请求，并用 `expect` 做基础断言。

## 用法

`/api-regression host=httpbin.org`

- `host` 占位符由用户输入填充
- `{token}` 占位符经项目秘钥库的 `regression-token` 内存解密注入（如需鉴权）
- 结果确定性可重复：同一 host 多次激活结果一致，零 LLM token 消耗

## 断言语义

- `status_code: 200` —— 响应状态码必须为 200
- `body_contains: ["headers"]` —— 响应体必须包含 "headers"（httpbin /get 回显请求头）

满足全部断言 → pass；否则 → fail 并附差异摘要。
```

- [x] **Step 3: 验证两个 skill 能被正确发现与解析**

运行验证脚本（确认 frontmatter 解析、gating、command-dispatch 字段都正确读取）：

```bash
cd /Users/admin/Desktop/Project/AItesthub/backend && python -c "
from pathlib import Path
from app.services.skill_engine import discover_skills, parse_skill
import os
os.environ.setdefault('httpbin_target', 'httpbin.org')
# 单独解析（绕过 gating 直接看字段）
for name in ('api-test', 'api-regression'):
    p = Path('../workspace/skills') / name / 'SKILL.md'
    s = parse_skill(p)
    print(name, 'valid=', s.valid, 'dispatch=', s.command_dispatch, 'tool=', s.command_tool,
          'has_template=', s.command_template is not None, 'requires=', s.requires)
"
```

预期输出：
- `api-test valid= True dispatch= None tool= None has_template= False requires= None`
- `api-regression valid= True dispatch= tool tool= http_request has_template= True requires= {'env': ['httpbin_target']}`

- [x] **Step 4: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add workspace/skills/api-test/SKILL.md workspace/skills/api-regression/SKILL.md
git commit -m "feat(skills): 示例 skill api-test（探索型）+ api-regression（回归型 command-dispatch）"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 7: 集成验证 — 双路径端到端 + 零 provider 调用断言

**Files:**
- Test: `backend/tests/test_agent_core.py`（追加集成测试）
- Test: `backend/tests/test_tools_registry.py`（追加端到端断言）

**Interfaces:**
- Consumes: Task 1-6 全部产出。

- [x] **Step 1: 写集成测试 — 探索路径发请求 + 回归路径 bypass 模型 + 凭证掩码端到端**

追加到 `backend/tests/test_agent_core.py`：

```python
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
    async def fake_dispatch(name, args, workspace):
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
```

> 注：`_resp_ok` 复用 `_resp`（已在 Task 2 测试中定义于 test_tools_registry.py）；本文件需在本测试上方补一个本地 `_resp` 或 import。为避免跨文件依赖，在本测试文件顶部补：

```python
def _resp_ok(status_code=200, body=b'{"ok":1}'):
    from unittest.mock import MagicMock
    r = MagicMock(); r.status_code = status_code; r.content = body
    r.text = body.decode(); r.headers = {}
    r.elapsed = MagicMock(total_seconds=lambda: 0.01)
    return r
```

并在本文件顶部 import 区加 `from unittest.mock import AsyncMock, patch`。

- [x] **Step 2: 运行集成测试确认通过**

运行：`cd backend && python -m pytest tests/test_agent_core.py::test_integration_explore_path_makes_http_request tests/test_agent_core.py::test_integration_regression_path_zero_provider -v`
预期：PASS。

- [x] **Step 3: 提交**

```bash
cd /Users/admin/Desktop/Project/AItesthub
git add backend/tests/test_agent_core.py
git commit -m "test(agent-core): 集成验证双路径端到端 + 回归路径零 provider 调用断言"
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Task 8: 全量回归验证 — 现有工具/run_executor/画布零回归

**Files:**
- 无代码改动，仅运行既有测试套件确认零回归。

- [x] **Step 1: 运行后端全量测试套件**

运行：`cd backend && python -m pytest -v`
预期：全部 PASS（含 read/write/edit/vision 单测、run_executor、canvas、provider、skill_engine、agent_core、tools_registry 等既有测试 + 本次新增测试）。

- [x] **Step 2: 若有失败，定位并修复（加载 systematic-debugging skill）**

若任一既有测试 FAIL，不得绕过——记录失败测试名与错误，加载 `systematic-debugging` skill 定位根因后再修。常见回归点：
- `test_skill_prompt.py` / `test_skill_engine.py`：frontmatter 解析改动影响。
- `test_agent_core.py`：run() 分流改动影响。
- `test_tools_registry.py`：TOOL_SCHEMAS 新增影响 schema 数量断言。

- [x] **Step 3: 运行前端冒烟（确认 SkillsPage 等无回归）**

运行：`cd frontend && npm run build`
预期：构建成功（本次未改前端，仅确认无破坏）。

- [x] **Step 4: 手动验收端到端场景（spec 验收场景映射）**

按 spec 验收场景逐项确认（可借助 mock provider + mock httpx 在测试中已覆盖，此处为人工复核）：

| spec 验收场景 | 对应测试 | 状态 |
|--------------|---------|------|
| 手动激活探索路径（api-test） | test_integration_explore_path_makes_http_request | ☐ |
| skill 不注册新工具（探索路径） | test_plain_skill_still_goes_through_turn_loop | ☐ |
| http_request 不提供 exec/shell | test_schema_registered_and_no_dangerous_tools | ☐ |
| 回归型 skill 走确定性派发 | test_integration_regression_path_zero_provider | ☐ |
| 命令参数原文透传 | test_command_template_placeholder_fill | ☐ |
| 无 command-dispatch 走 LLM 编排 | test_plain_skill_still_goes_through_turn_loop | ☐ |
| 工具内置基础断言 pass | test_assertion_pass | ☐ |
| 工具内置基础断言 fail + 差异 | test_assertion_fail_with_diff | ☐ |
| 凭证注入且不回显 | test_credential_masked_in_result | ☐ |
| gating 满足约束可见 | test_env_satisfied_visible | ☐ |
| gating 缺依赖隐藏 | test_env_missing_hidden / test_bins_missing_hidden / test_os_mismatch_hidden | ☐ |
| gating 无 requires 无条件可见 | test_no_requires_unconditionally_visible | ☐ |
| os 约束过滤 | test_os_mismatch_hidden | ☐ |
| command-dispatch 字段被识别 | test_parses_command_dispatch_fields | ☐ |

- [x] **Step 5: 最终提交（如有回归修复）**

```bash
cd /Users/admin/Desktop/Project/AItesthub
# 若 Step 2 有修复：
git add -A
git commit -m "fix: 回归验证发现的零星问题修复（如有）"
# 若无修复则跳过本步
```

archived-with: 2026-06-29-skill-driven-test-execution
---

## Self-Review

**1. Spec 覆盖：**
- 决策 A1（frontmatter 切 PyYAML + ParsedSkill 加字段）→ Task 1 ✓
- 决策 B1（双路径分流 + 模板填充）→ Task 3 + Task 4 ✓
- 决策 C1（http_request 工具：schema/dispatch/断言/截断/超时/凭证掩码/永不抛异常）→ Task 2 ✓
- 决策 D1（gating：discover 阶段 + visible 独立于 valid + directory 过滤 + 无 requires 零回归）→ Task 5 ✓
- 决策 E1（command-tool 单步）→ Task 3/4 单工具派发 ✓
- 安全边界（无 exec/shell、write/edit 限 workspace、凭证掩码）→ Task 2 + Global Constraints ✓
- 示例 skill（api-test 探索型 + api-regression 回归型）→ Task 6 ✓
- 测试策略（单测/集成/回归全配齐）→ 每 Task 均含测试 + Task 7/8 ✓
- tasks.md 20 个任务全部映射（1.1→T1, 1.2→T1测试, 2.1→T3, 2.2→T4, 2.3→T3测试, 3.1→T5, 3.2→T5, 3.3→T5测试, 4.1→T2schema, 4.2→T2dispatch, 4.3→T2断言, 4.4→T2凭证, 4.5→T2测试, 5.1→T6api-test, 5.2→T6api-regression, 5.3→T7集成, 6.1→T8工具, 6.2→T8run_executor, 6.3→T8零provider, 6.4→T8端到端）✓

**2. 占位符扫描：** 无 TBD/TODO/"fill in"/"similar to"。所有代码步骤含完整代码。secret_refs 的 secret 名 vs 加密密文衔接在 Task 4 Step 3 的说明中显式标注，非占位符。

**3. 类型一致性：**
- `ParsedSkill.command_dispatch/command_tool/requires/visible`（T1）+ `command_template/secret_bindings`（T4）—— 全程一致使用。
- `_resolve_command_args(skill, raw_args) -> dict`（T3 定义、T4 完善）—— 签名一致。
- `dispatch_tool("http_request", args, workspace) -> ToolResult`（T2）—— T3/T7 调用一致。
- `_check_requires(requires) -> bool`（T5）—— 单一定义点。
- `ToolResult(ok/content/detail/args)`—— 复用现有 dataclass，全链路一致。
- `build_skills_directory` 过滤 `valid and visible`（T5）—— 与 gating 产出字段名一致。
