"""工作流执行引擎 — 按拓扑顺序逐节点执行绑定的 skill。

供 /api/projects/{pid}/runs/{rid}/workflow-execute 端点使用。
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import re
from typing import Any, AsyncIterator

from app.agent.core import AgentCore
from app.agent.tools.registry import dispatch_tool
from app.agent.tools.skill_prompt import format_skill_invocation
from app.config import settings
from app.services.provider import get_client
from app.services.skill_engine import discover_skills


_SKILL_COMMAND_ECHO_RE = re.compile(
    r"^/\s*[a-z0-9][a-z0-9-]*(?:\s+.*)?$",
    re.IGNORECASE,
)


def _looks_like_skill_command_echo(value: str) -> bool:
    return bool(_SKILL_COMMAND_ECHO_RE.match((value or "").strip()))


def topological_sort(
    nodes: list[dict], edges: list[dict],
) -> list[dict]:
    """Kahn's algorithm 拓扑排序。排除 start/end 节点。"""
    filtered = [n for n in nodes if n.get("type") not in ("start", "end")]
    if not filtered:
        return filtered

    node_ids = {n["id"] for n in filtered}
    in_degree: dict[str, int] = {}
    adj: dict[str, list[str]] = {}
    for n in filtered:
        in_degree[n["id"]] = 0
        adj[n["id"]] = []

    for e in edges or []:
        src = e.get("source") or e[0] if isinstance(e, (list, tuple)) else e.get("source")
        tgt = e.get("target") or e[1] if isinstance(e, (list, tuple)) else e.get("target")
        if src in node_ids and tgt in node_ids:
            adj[src].append(tgt)
            in_degree[tgt] = in_degree.get(tgt, 0) + 1

    queue = deque(n["id"] for n in filtered if in_degree[n["id"]] == 0)
    result: list[dict] = []
    node_map = {n["id"]: n for n in filtered}

    while queue:
        cur_id = queue.popleft()
        cur = node_map.get(cur_id)
        if cur:
            result.append(cur)
        for nxt in adj.get(cur_id, []):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    # fallback: 有环时返回原顺序（跳过 start）
    return result if len(result) == len(filtered) else filtered


async def execute_workflow(
    content: str,
    nodes: list[dict],
    edges: list[dict],
    attachments: list[str] | None = None,
    model_config=None,
    workspace: Path | None = None,
    write_base: Path | None = None,
    skills_dir: Path | None = None,
) -> AsyncIterator[dict]:
    """按拓扑顺序执行工作流，yield 事件 dict.

    事件格式（与 AgentEvent 对齐）:
      {"kind": "node_start", "node_id": str, "node_name": str}
      {"kind": "token", "delta": str, "node_id": str}
      {"kind": "node_end", "node_id": str, "output": str}
      {"kind": "done", "full_output": str}
      {"kind": "error", "detail": str}
    """
    sorted_nodes = topological_sort(nodes, edges)
    if not sorted_nodes:
        yield {"kind": "done", "full_output": content}
        return

    client = get_client(model_config)
    execution_workspace = workspace or settings.workspace_dir
    skills = discover_skills(skills_dir or settings.skills_dir)
    skill_map = {s.name: s for s in skills}

    accumulated = content

    for node in sorted_nodes:
        node_data = node.get("data") or {}
        skill_name = node_data.get("skill")
        if not skill_name:
            continue  # 无 skill 的节点跳过

        skill = skill_map.get(skill_name)
        if not skill or not skill.valid:
            yield {"kind": "error", "detail": f"节点 {node.get('id')} 的 skill '{skill_name}' 不可用，执行终止"}
            return

        node_label = node_data.get("label") or node.get("id") or skill_name
        yield {"kind": "node_start", "node_id": node.get("id"), "node_name": node_label}

        if getattr(skill, "command_dispatch", None) == "tool" and getattr(skill, "command_tool", None):
            args = _fill_command_template(getattr(skill, "command_template", None) or {}, accumulated)
            result = await dispatch_tool(
                skill.command_tool,
                args,
                execution_workspace,
                write_base,
            )
            yield {
                "kind": "tool",
                "tool_name": skill.command_tool,
                "node_id": node.get("id"),
                "tool_status": "ok" if result.ok else "error",
                "detail": result.detail,
            }
            node_output = result.content
            yield {"kind": "node_end", "node_id": node.get("id"), "output": node_output}
            accumulated = f"{accumulated}\n\n--- {node_label} 输出 ---\n{node_output}"
            continue

        # 构造一个只含该 skill 的 AgentCore（仅让 LLM 聚焦当前任务）
        core = AgentCore(
            workspace=execution_workspace,
            write_base=write_base,
            client=client,
            skills=[skill],  # 只暴露当前 skill
            provider=getattr(model_config, "provider", "openai"),
        )

        # 工作流节点已在画布中绑定 skill，不依赖 slash command 让模型二次识别。
        # 直接注入 skill 正文，避免模型把 "/skill ..." 当普通文本回显。
        user_input = (
            f"{format_skill_invocation(skill)}\n\n"
            "## 工作流执行指令\n\n"
            f"- 当前节点已绑定 skill：`{skill_name}`，必须直接执行该 skill 的要求。\n"
            "- 禁止只返回、复述或解释 `/skill` 调用命令。\n"
            "- 读取所需文件和 references 后，必须输出当前节点最终交付内容；"
            "如果 skill 要求写入报告，也必须调用 write 写入当前节点产物。\n"
            "- 若用户输入或历史上下文包含旧的 `/skill ...` 命令回显，应忽略该回显，只按需求材料重新生成。\n\n"
            f"## 工作流输入\n\n{accumulated}"
        )

        full_output: list[str] = []
        done_output = ""
        node_error = False
        try:
            async for ev in core.run(
                history=[],
                user_content=user_input,
                attachments=attachments or [],
            ):
                if ev.kind == "token":
                    full_output.append(ev.delta)
                    yield {"kind": "token", "delta": ev.delta, "node_id": node.get("id")}
                elif ev.kind == "tool":
                    yield {"kind": "tool", "tool_name": ev.tool_name, "node_id": node.get("id"),
                           "tool_status": ev.tool_status, "detail": ev.detail}
                elif ev.kind == "error":
                    yield {"kind": "error", "detail": ev.detail}
                    node_error = True
                    break
                elif ev.kind == "done":
                    done_output = ev.assistant_text or ""
                # done 由外层处理
        except Exception as e:
            yield {"kind": "error", "detail": str(e)}
            node_error = True

        if node_error:
            return  # 节点执行失败，终止工作流

        node_output = done_output or "".join(full_output)
        if _looks_like_skill_command_echo(node_output):
            retry_input = (
                f"{format_skill_invocation(skill)}\n\n"
                "## Skill 执行纠错\n\n"
                "上一次仅返回了 Skill 调用命令，没有返回节点交付内容。"
                "请不要输出任何 `/skill` 命令，也不要解释调用方式。"
                "请重新读取必要材料，直接完成 Skill 要求并输出完整 Markdown 结果；"
                "如果 Skill 要求保存文件，同时调用 write 写入当前节点目录。\n\n"
                f"## 原始工作流输入\n\n{accumulated}"
            )
            retry_tokens: list[str] = []
            retry_done = ""
            try:
                async for ev in core.run(
                    history=[],
                    user_content=retry_input,
                    attachments=attachments or [],
                ):
                    if ev.kind == "token":
                        retry_tokens.append(ev.delta)
                        yield {
                            "kind": "token",
                            "delta": ev.delta,
                            "node_id": node.get("id"),
                        }
                    elif ev.kind == "tool":
                        yield {
                            "kind": "tool",
                            "tool_name": ev.tool_name,
                            "node_id": node.get("id"),
                            "tool_status": ev.tool_status,
                            "detail": ev.detail,
                        }
                    elif ev.kind == "error":
                        yield {"kind": "error", "detail": ev.detail}
                        node_error = True
                        break
                    elif ev.kind == "done":
                        retry_done = ev.assistant_text or ""
            except Exception as exc:
                yield {"kind": "error", "detail": str(exc)}
                node_error = True
            if node_error:
                return
            node_output = retry_done or "".join(retry_tokens)

        yield {"kind": "node_end", "node_id": node.get("id"), "output": node_output}
        # 累积输出作为下一个节点的输入
        accumulated = f"{accumulated}\n\n--- {node_label} 输出 ---\n{node_output}"

    yield {"kind": "done", "full_output": accumulated}


def _fill_command_template(value: Any, raw_args: str) -> Any:
    if isinstance(value, str):
        return value.replace("{raw_args}", raw_args).replace("{args}", raw_args)
    if isinstance(value, dict):
        return {key: _fill_command_template(item, raw_args) for key, item in value.items()}
    if isinstance(value, list):
        return [_fill_command_template(item, raw_args) for item in value]
    return value
