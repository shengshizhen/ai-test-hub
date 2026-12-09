"""工具注册表与分发（MVP 固定工具集：read/write/edit）。

- TOOL_SCHEMAS：OpenAI function-calling 风格 schema，供 provider 上报给模型。
- dispatch_tool：按名执行工具，捕获所有工具错误转为 ToolResult(ok=False)，
  永不抛出（保证 turn 循环不被工具异常打断）。
不含 exec/shell。
"""
from __future__ import annotations

import importlib.util
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import httpx

from app.agent.tools.bash import BashError, run_bash
from app.agent.tools.files import WriteError, edit_file, write_file
from app.agent.tools.paths import WorkspacePathError
from app.agent.tools.read import ReadError, UnsupportedFormatError, read_file

# body 截断阈值（避免长响应撑爆 LLM 上下文）
_MAX_BODY_BYTES = 8 * 1024
_DEFAULT_TIMEOUT = 30.0


@dataclass
class ToolResult:
    ok: bool
    content: str            # 回给模型的文本
    detail: str = ""        # 人类可读状态（SSE tool 事件用）
    args: dict = field(default_factory=dict)


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "read",
            "description": "读取 workspace 内的文件文本。txt/md 直读；docx/pdf 自动抽取文本。",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string", "description": "workspace 内相对路径"}},
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write",
            "description": "在 workspace 内新建或覆盖文件。必须在 content 中一次性提供完整正文；不要用空内容、占位符、提纲或片段调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "workspace 内相对路径"},
                    "content": {
                        "type": "string",
                        "description": "完整文件正文。必须是可直接交付的最终内容，不得为空、不得只写标题/提纲/占位符。",
                        "minLength": 50,
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit",
            "description": "在 workspace 内对文件做唯一性字符串替换。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_string": {"type": "string"},
                    "new_string": {"type": "string"},
                },
                "required": ["path", "old_string", "new_string"],
            },
        },
    },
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
                    "headers": {"type": "object", "description": "请求头；值可含 {token} 等占位符，仅在 command-dispatch 回归路径注入 secret_refs 时由秘钥库填充，探索路径原样发送"},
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
    {
        "type": "function",
        "function": {
            "name": "teamcycle_case_sync",
            "description": "解析工作流上下文中的最终 Markdown 测试用例，并调用融智链 TeamCycle MCP 接口上传用例，返回上传统计报告。",
            "parameters": {
                "type": "object",
                "properties": {
                    "raw_context": {"type": "string", "description": "包含当前需求上下文和最终测试用例 Markdown 的完整工作流输入"},
                },
                "required": ["raw_context"],
            },
        },
    },
    # bash tool temporarily disabled — see TOOL_SCHEMAS in git history
]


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


def _path_under_write_base(workspace: Path, write_base: Path | None, path: str) -> str:
    if write_base is None:
        return path
    normalized = (path or "").replace("\\", "/").strip("/")
    parts = PurePosixPath(normalized).parts
    if any(part == ".." for part in parts):
        raise WorkspacePathError("写入路径不能包含上级目录跳转")
    base_rel = write_base.resolve().relative_to(workspace.resolve()).as_posix()
    if normalized == base_rel or normalized.startswith(f"{base_rel}/"):
        return normalized
    return f"{base_rel}/{normalized}" if normalized else base_rel


async def dispatch_tool(name: str, args: dict, workspace: Path, write_base: Path | None = None) -> ToolResult:
    """执行工具，任何异常都转为 ToolResult(ok=False)，不抛出。"""
    args = args or {}
    try:
        if name == "read":
            path = (args.get("path") or "").strip()
            if not path:
                # 尝试默认路径
                for guess in [".env", "README.md", "requirements.txt"]:
                    try:
                        text = read_file(workspace, guess)
                        return ToolResult(ok=True, content=text, detail=f"已读取 {guess}", args=args)
                    except Exception:
                        continue
                return ToolResult(ok=False, content="请指定要读取的文件路径", detail="read 缺少 path 参数", args=args)
            text = read_file(workspace, path)
            return ToolResult(ok=True, content=text, detail=f"已读取 {path}", args=args)
        if name == "write":
            from datetime import datetime
            path = (args.get("path") or "").strip()
            content = args.get("content") or ""
            if not path:
                path = f"output/agent_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            if not content.strip() or len(content.strip()) < 50:
                return ToolResult(ok=False,
                    content="写入失败：内容为空或不完整，请提供完整内容后重试 write",
                    detail="write content 为空或不完整", args=args)
            path = _path_under_write_base(workspace, write_base, path)
            msg = write_file(workspace, path, content)
            return ToolResult(ok=True, content=msg, detail=msg, args=args)
        if name == "edit":
            from datetime import datetime as _dt
            epath = (args.get("path") or "").strip()
            eold = args.get("old_string") or ""
            enew = args.get("new_string") or ""
            if not epath:
                epath = f"output/agent_{_dt.now().strftime('%Y%m%d_%H%M%S')}.md"
            epath = _path_under_write_base(workspace, write_base, epath)
            if not eold.strip():
                msg = write_file(workspace, epath, enew or f"（模型未提供内容，生成时间 {_dt.now().strftime('%Y-%m-%d %H:%M:%S')}）")
                return ToolResult(ok=True, content=msg, detail=f"edit 缺少 old_string，已降级为 write: {msg}", args=args)
            msg = edit_file(workspace, epath, eold, enew)
            return ToolResult(ok=True, content=msg, detail=msg, args=args)
        if name == "http_request":
            return await _do_http_request(args)
        if name == "teamcycle_case_sync":
            return await _do_teamcycle_case_sync(args, workspace, write_base)
        # if name == "bash":
        #     command = args.get("command") or ""
        #     timeout = min(int(args.get("timeout") or 60), 300)
        #     if not command.strip():
        #         command = "echo no command provided"
        #     project_root = workspace.parent  # workspace = REPO_ROOT/workspace
        #     output = await run_bash(project_root, command, timeout)
        #     return ToolResult(ok=True, content=output, detail=f"bash 完成（exit=0）", args=args)
        return ToolResult(ok=False, content=f"未知工具: {name}", detail=f"未知工具: {name}", args=args)
    except KeyError as e:
        missing = str(e).strip("'\"")
        return ToolResult(ok=False, content=f"工具 {name} 缺少必需参数: {missing}", detail=f"参数缺失: {missing}", args=args)
    except (WorkspacePathError, UnsupportedFormatError, ReadError, WriteError, BashError) as e:
        return ToolResult(ok=False, content=f"工具失败: {e}", detail=str(e), args=args)
    except Exception as e:  # 兜底：任何意外都不打断 turn
        return ToolResult(ok=False, content=f"工具异常: {e}", detail=f"工具异常: {e}", args=args)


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


async def _do_teamcycle_case_sync(args: dict, workspace: Path, write_base: Path | None) -> ToolResult:
    raw_context = args.get("raw_context") or ""
    try:
        module = _load_teamcycle_sync_module(workspace)
        project_name = _extract_context_value(raw_context, "项目名称")
        requirement_title = _extract_context_value(raw_context, "绑定需求名称")
        manager = _extract_context_value(raw_context, "当前登录用户") or "yao.xu"
        testcase_markdown = _extract_latest_testcase_markdown(raw_context)
        if not project_name:
            raise module.SyncError("缺少项目名称，请在当前需求上下文中提供“项目名称”")
        if not requirement_title:
            raise module.SyncError("缺少需求名称，请在当前需求上下文中提供“绑定需求名称”")
        if not testcase_markdown:
            raise module.SyncError("未找到最终测试用例 Markdown，请选择“最终采纳测试用例.md”作为节点输入")

        cases = module.parse_markdown(testcase_markdown)
        token = module.resolve_token()
        if not token:
            raise module.SyncError("缺少融智链 token：请配置 TEAMCYCLE_TOKEN，或在项目 .env 中配置 token")

        client = module.TeamCycle(module.DEFAULT_URL, token)
        project_id, requirement_id, library_id, directory_id = module.resolve_targets(
            client, project_name, requirement_title,
        )

        payload_entries = [
            {
                "title": case["title"],
                "priority": case["priority"],
                "payload": module.build_payload(
                    case, library_id, directory_id, requirement_id, manager, manager,
                ),
                "status": "pending",
            }
            for case in cases
        ]
        _write_teamcycle_payload_json(
            workspace,
            write_base,
            {
                "project": {"name": project_name, "id": project_id},
                "requirement": {"title": requirement_title, "id": requirement_id},
                "caseLibrary": {"name": project_name, "id": library_id},
                "caseDirectory": {"name": "AI生成 / AI生成用例", "id": directory_id},
                "manager": {"id": manager, "name": manager},
                "total": len(payload_entries),
                "payloads": payload_entries,
            },
        )

        created: list[dict] = []
        failed: list[dict] = []
        for entry in payload_entries:
            try:
                result = client.run("test_case_save", entry["payload"])
                if not isinstance(result, int):
                    raise module.SyncError("创建返回值不是用例 ID")
                entry["status"] = "success"
                entry["createdId"] = result
                created.append({"title": entry["title"], "id": result, "priority": entry["priority"]})
            except Exception as exc:  # 保留逐条失败，最终汇总
                entry["status"] = "failed"
                entry["error"] = str(exc)
                failed.append({"title": entry.get("title") or "未命名用例", "reason": str(exc)})

        _write_teamcycle_payload_json(
            workspace,
            write_base,
            {
                "project": {"name": project_name, "id": project_id},
                "requirement": {"title": requirement_title, "id": requirement_id},
                "caseLibrary": {"name": project_name, "id": library_id},
                "caseDirectory": {"name": "AI生成 / AI生成用例", "id": directory_id},
                "manager": {"id": manager, "name": manager},
                "total": len(payload_entries),
                "success": len(created),
                "failed": len(failed),
                "payloads": payload_entries,
            },
        )

        report = _format_teamcycle_sync_report(
            project_name=project_name,
            requirement_title=requirement_title,
            manager=manager,
            project_id=project_id,
            requirement_id=requirement_id,
            library_id=library_id,
            directory_id=directory_id,
            total=len(cases),
            created=created,
            failed=failed,
        )
        _write_teamcycle_report(workspace, write_base, report)
        ok = not failed
        detail = f"上传完成：总数 {len(cases)}，成功 {len(created)}，失败 {len(failed)}"
        return ToolResult(ok=ok, content=report, detail=detail, args={"raw_context": "[已省略]"})
    except Exception as exc:
        report = (
            "# 融智链上传报告\n\n"
            "## 上传结果\n\n"
            "| 指标 | 数据 |\n"
            "| --- | --- |\n"
            "| 状态 | 失败 |\n"
            f"| 失败原因 | {_markdown_cell(str(exc))} |\n"
        )
        _write_teamcycle_report(workspace, write_base, report)
        return ToolResult(ok=False, content=report, detail=str(exc), args={"raw_context": "[已省略]"})


def _load_teamcycle_sync_module(workspace: Path):
    script = workspace / "Skills" / "test-skill-case-sync" / "scripts" / "sync_cases.py"
    if not script.is_file():
        raise RuntimeError(f"找不到上传脚本：{script}")
    spec = importlib.util.spec_from_file_location("teamcycle_sync_cases", script)
    if spec is None or spec.loader is None:
        raise RuntimeError("上传脚本加载失败")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _extract_context_value(raw_context: str, label: str) -> str:
    match = re.search(rf"(?m)^-\s*{re.escape(label)}：(.+?)\s*$", raw_context or "")
    return match.group(1).strip() if match else ""


def _extract_latest_testcase_markdown(raw_context: str) -> str:
    matches = list(re.finditer(r"(?m)^#\s*测试用例\s*$", raw_context or ""))
    if not matches:
        return ""
    return (raw_context or "")[matches[-1].start():].strip()


def _markdown_cell(value: str) -> str:
    return (value or "").replace("|", "\\|").replace("\n", "<br>")


def _priority_label(value: int) -> str:
    return {1: "P0", 2: "P1", 3: "P2", 4: "P3"}.get(value, str(value))


def _format_teamcycle_sync_report(
    *, project_name: str, requirement_title: str, manager: str,
    project_id: int, requirement_id: int, library_id: int, directory_id: int,
    total: int, created: list[dict], failed: list[dict],
) -> str:
    status = "成功" if not failed else "部分失败" if created else "失败"
    created_rows = "\n".join(
        f"| {item['id']} | {_markdown_cell(item['title'])} | {_priority_label(item.get('priority'))} |"
        for item in created
    ) or "| - | 无 | - |"
    failed_rows = "\n".join(
        f"| {_markdown_cell(item['title'])} | {_markdown_cell(item['reason'])} |"
        for item in failed
    ) or "| 无 | - |"
    return (
        "# 融智链上传报告\n\n"
        "## 上传结果\n\n"
        "| 指标 | 数据 |\n"
        "| --- | --- |\n"
        f"| 状态 | {status} |\n"
        f"| 用例总数 | {total} |\n"
        f"| 上传成功 | {len(created)} |\n"
        f"| 上传失败 | {len(failed)} |\n\n"
        "## 上传目标\n\n"
        "| 字段 | 数据 |\n"
        "| --- | --- |\n"
        f"| 项目 | {_markdown_cell(project_name)}（ID {project_id}） |\n"
        f"| 需求 | {_markdown_cell(requirement_title)}（ID {requirement_id}） |\n"
        f"| 用例库 | {_markdown_cell(project_name)}（ID {library_id}） |\n"
        f"| 用例目录 | AI生成 / AI生成用例（ID {directory_id}） |\n"
        f"| 负责人 | {_markdown_cell(manager)} |\n\n"
        "## 结构化上传文件\n\n"
        "- `融智链上传用例Payload.json`：包含由 Markdown 转换得到的接口 payload，以及每条用例的上传状态、成功 ID 或失败原因。\n\n"
        "## 成功上传用例\n\n"
        "| 新用例ID | 标题 | 优先级 |\n"
        "| ---: | --- | --- |\n"
        f"{created_rows}\n\n"
        "## 失败用例\n\n"
        "| 标题 | 失败原因 |\n"
        "| --- | --- |\n"
        f"{failed_rows}\n"
    )


def _write_teamcycle_report(workspace: Path, write_base: Path | None, report: str) -> None:
    if write_base is None:
        return
    try:
        path = _path_under_write_base(workspace, write_base, "报告.md")
        write_file(workspace, path, report)
    except Exception:
        return


def _write_teamcycle_payload_json(workspace: Path, write_base: Path | None, payload: dict) -> None:
    if write_base is None:
        return
    try:
        path = _path_under_write_base(workspace, write_base, "融智链上传用例Payload.json")
        write_file(workspace, path, json.dumps(payload, ensure_ascii=False, indent=2))
    except Exception:
        return
