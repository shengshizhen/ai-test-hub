"""AgentCore：agent turn 编排（OpenClaw agent-core 范式）。

职责：
- 构造 system prompt（base + skills 目录，渐进披露）
- 解析 /skill-name 手动激活 → 注入 <skill> 正文进 user turn（正文绝不进 system）
- turn 循环：流式 token → 遇 tool_call 执行工具(read/write/edit) → 回填结果 → 继续
- provider 错误包装为 error 事件，工具异常不打断 turn
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator

from app.agent.tools.registry import TOOL_SCHEMAS, dispatch_tool
from app.agent.tools.skill_prompt import (
    build_skills_directory,
    detect_version_changes,
    format_skill_invocation,
    parse_skill_command,
)
from app.services.provider import ProviderError


@dataclass
class AgentEvent:
    kind: str                       # token | tool | error | done
    delta: str = ""
    tool_name: str = ""
    tool_args: dict = field(default_factory=dict)
    tool_status: str = ""           # ok | error
    detail: str = ""
    retryable: bool = True
    prompt_version_changed: bool = False
    assistant_text: str = ""


_MAX_TOOL_ITERS = 20  # 防止工具无限循环
_WRITE_RETRY_CONTEXT_CHARS = 6000


class AgentCore:
    def __init__(self, workspace: Path, client, skills=None, tools=None,
                 provider: str = "openai",
                 write_base: Path | None = None,
                 base_system: str = "你是 AI 测试平台的助手。可调用 read/write/edit 工具"
                                   "（仅限 workspace 内读写）。"):
        self.workspace = workspace
        self.write_base = write_base
        self.client = client
        self.skills = skills or []
        self.tools = tools if tools is not None else TOOL_SCHEMAS
        self.provider = provider
        self.base_system = base_system

    def _find_skill(self, name: str):
        return next((s for s in self.skills if s.name == name), None)

    def build_system_prompt(self) -> str:
        return f"{self.base_system}\n\n{build_skills_directory(self.skills)}"

    def _build_user_turn(self, user_content: str, attachments=None):
        parsed = parse_skill_command(user_content)
        parts = []
        if parsed:
            name, args = parsed
            skill = self._find_skill(name)
            if skill and skill.valid:
                parts.append(format_skill_invocation(skill))
                if args:
                    parts.append(f"用户输入: {args}")
            else:
                parts.append(f"（请求的 skill '{name}' 不可用或不存在，已按普通对话处理。）")
                parts.append(user_content)
        else:
            parts.append(user_content)
        text = "\n\n".join(parts)

        image_blocks = self._image_blocks(attachments)
        # 非图片附件路径追加到消息中，让 AI 知道可读取的文件
        non_image_paths = []
        if attachments:
            for rel in attachments:
                is_image = any(rel.lower().endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"])
                if not is_image:
                    non_image_paths.append(rel)
        if non_image_paths:
            parts.append("\n上传的文件:")
            for p in non_image_paths:
                parts.append(f"  - {p}")
            text = "\n".join(parts)
        if image_blocks:
            return [{"type": "text", "text": text}] + image_blocks
        return text

    def _image_blocks(self, attachments):
        from app.agent.tools.paths import WorkspacePathError
        from app.agent.tools.vision import UnsupportedImageError, load_image_block

        blocks = []
        for rel in attachments or []:
            try:
                blocks.append(load_image_block(self.workspace, rel, self.provider))
            except (UnsupportedImageError, WorkspacePathError, OSError):
                continue  # 非图片/不可读附件跳过（read 工具可另行处理）
        return blocks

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

        normalized_raw_args = self._normalize_command_raw_args(raw_args)

        # 解析 raw_args "k=v k2=v2"
        kv: dict[str, str] = {}
        positional: list[str] = []
        for token in normalized_raw_args.split():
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
                if key in ("raw_args", "args"):
                    return normalized_raw_args or ""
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

    def _normalize_command_raw_args(self, raw_args: str) -> str:
        """Strip common conversational filler that should not reach command dispatch."""
        filler_tokens = {"执行", "执行一下", "同步", "同步一下"}
        kept: list[str] = []
        for token in (raw_args or "").split():
            if token in filler_tokens or set(token) == {"?"}:
                continue
            kept.append(token)
        return " ".join(kept)

    def _message_text(self, content) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text") or ""))
            return "\n".join(parts)
        return str(content or "")

    def _write_retry_prompt(self, messages, tool_args: dict) -> str:
        user_messages = [
            self._message_text(message.get("content"))
            for message in messages
            if message.get("role") == "user"
        ]
        context = user_messages[-1] if user_messages else ""
        if len(context) > _WRITE_RETRY_CONTEXT_CHARS:
            context = context[:_WRITE_RETRY_CONTEXT_CHARS] + "\n\n[上下文过长，已截取前半部分用于补全]"
        path = (tool_args or {}).get("path") or "output/report.md"
        return (
            "write 调用失败：content 为空或不完整。\n\n"
            "请不要再次用空 content 调用 write。请基于下面的执行上下文、所选文档信息、"
            "已读取材料和 skill 要求，先生成一份可直接交付的完整 Markdown 正文，"
            f"然后再次调用 write，path 使用 `{path}`，content 必须填入完整正文。\n\n"
            "## 可用于补全 content 的执行上下文\n\n"
            f"{context}"
        )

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
            result = await dispatch_tool(tool_name, resolved, self.workspace, self.write_base)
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

    async def _turn_loop(self, messages) -> AsyncIterator[AgentEvent]:
        for iteration in range(_MAX_TOOL_ITERS):
            tool_calls = []
            assistant_text: list[str] = []
            async for pev in self.client.chat_stream(messages, tools=self.tools):
                if pev.kind == "token":
                    assistant_text.append(pev.text)
                    yield AgentEvent(kind="token", delta=pev.text)
                elif pev.kind == "tool_call":
                    tool_calls.append(pev)
            if not tool_calls:
                return

            messages.append({
                "role": "assistant",
                "content": "".join(assistant_text),
                "tool_calls": [
                    {"id": tc.tool_id, "type": "function",
                     "function": {"name": tc.tool_name,
                                  "arguments": json.dumps(tc.tool_args, ensure_ascii=False)}}
                    for tc in tool_calls
                ],
            })
            all_ok = True
            full_assistant = "".join(assistant_text)
            for tc in tool_calls:
                # deepseek 偶发 write 调用缺少 content 参数——从模型文本中补全
                if tc.tool_name == "write" and full_assistant:
                    wargs = tc.tool_args or {}
                    wcontent = (wargs.get("content") or "").strip()
                    if len(wcontent) < 50:
                        wargs["content"] = full_assistant
                        tc.tool_args = wargs
                result = await dispatch_tool(tc.tool_name, tc.tool_args, self.workspace, self.write_base)
                if (
                    tc.tool_name == "write"
                    and not result.ok
                    and result.detail == "write content 为空或不完整"
                ):
                    result.content = self._write_retry_prompt(messages, tc.tool_args)
                yield AgentEvent(
                    kind="tool", tool_name=tc.tool_name, tool_args=tc.tool_args,
                    tool_status="ok" if result.ok else "error", detail=result.detail,
                )
                messages.append({"role": "tool", "tool_call_id": tc.tool_id, "content": result.content})
                if not result.ok:
                    all_ok = False

            # 前 8 轮全部成功才允许继续；超过 8 轮且有工具失败 → 提前终止
            if iteration >= 8 and not all_ok:
                yield AgentEvent(kind="error", detail="工具执行失败次数过多，已停止", retryable=False)
                return

        yield AgentEvent(kind="error", detail="agent 工具调用次数超限，已停止", retryable=False)
