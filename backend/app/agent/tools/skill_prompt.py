"""skill prompt 构造层（OpenClaw 范式）。

- format_skill_invocation：把 SKILL.md 正文包成 <skill name location>，
  作为激活 turn 的 user 消息（正文绝不进 system prompt）。
- build_skills_directory：所有可见 skill 的目录（name/description/location/version）
  进 system prompt 动态后缀（渐进披露，省 token）。
- detect_version_changes：轮间比对 promptVersion，变了提示重读。
"""
from __future__ import annotations

import re
from pathlib import Path

from app.services.skill_engine import ParsedSkill

_COMMAND_RE = re.compile(r"^\s*/([a-z0-9]+(?:-[a-z0-9]+)*)(?:\s+(.*))?$", re.DOTALL)


def _location(skill: ParsedSkill) -> str:
    """skill 目录相对 workspace 的位置（read 按此解析相对引用）。"""
    source = Path(getattr(skill, "source_path", f"skills/{skill.name}/SKILL.md"))
    root_name = source.parent.parent.name or "skills"
    return f"{root_name}/{skill.name}"


def format_skill_invocation(skill: ParsedSkill) -> str:
    """激活 skill 时构造的 user-turn 文本：<skill> XML 包裹正文。"""
    return (
        f'<skill name="{skill.name}" location="{_location(skill)}">\n'
        f"References are relative to the skill directory ({_location(skill)}).\n"
        f"{skill.body}\n"
        f"</skill>"
    )


def build_skills_directory(skills: list[ParsedSkill]) -> str:
    """构造 <available_skills> 目录块（仅合法 skill），用于 system prompt 后缀。"""
    lines = ["<available_skills>"]
    valid = [s for s in skills if s.valid and getattr(s, "visible", True)]
    for s in valid:
        short = (s.prompt_version or "")[:8]
        lines.append(f"- name: {s.name}")
        lines.append(f"  description: {s.description}")
        lines.append(f"  location: {_location(s)}")
        lines.append(f"  version: {short}")
        lines.append("  （version 与上一轮不同则需重读正文）")
    if not valid:
        lines.append("（暂无可用 skill）")
    lines.append("</available_skills>")
    lines.append("手动激活方式：在消息开头输入 /<skill-name> [参数]。")
    return "\n".join(lines)


def detect_version_changes(
    previous: dict[str, str], current: dict[str, str]
) -> list[str]:
    """返回正文发生变更（两轮都存在但 hash 不同）的 skill 名。"""
    changed = []
    for name, cur_ver in current.items():
        prev_ver = previous.get(name)
        if prev_ver is not None and prev_ver != cur_ver:
            changed.append(name)
    return changed


def parse_skill_command(content: str) -> tuple[str, str] | None:
    """解析手动激活命令 `/skill-name [args]`，返回 (name, args) 或 None。

    仅当以单个 `/` 开头、紧随合法 skill name 时才算激活；否则视为普通文本。
    """
    if not content or not content.lstrip().startswith("/"):
        return None
    m = _COMMAND_RE.match(content)
    if not m:
        return None
    return m.group(1), (m.group(2) or "").strip()
