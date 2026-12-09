"""skill 引擎：SKILL.md 解析、校验、内容哈希、发现。

skill 身份 = 目录名（与 OpenClaw workspace 同构）。合法性：目录名匹配
^[a-z0-9-]+$（禁首尾/连续连字符）+ frontmatter description 非空。
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import shutil
import yaml
from dataclasses import dataclass, field
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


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
    # 决策 B1：command-template 静态请求模板 + secret 绑定（占位符→ProjectSecret 名）
    command_template: dict | None = None        # frontmatter command-template
    secret_bindings: dict | None = None          # frontmatter secret-bindings（{占位符}: secret名）


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """返回 (frontmatter dict, body)。无 frontmatter 则空 dict + 全文。

    用 yaml.safe_load 解析，支持嵌套 metadata.requires；非法 YAML 返回空 dict
    （调用方按 description 缺失判 invalid），保持「解析永不崩」。
    """
    text = text.lstrip("\ufeff")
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
    # 决策 B1：读取 command-template + metadata.secret-bindings（模板占位符填充在 agent-core 层完成）
    skill.command_dispatch = fm.get("command-dispatch")
    skill.command_tool = fm.get("command-tool")
    skill.command_template = fm.get("command-template")
    metadata = fm.get("metadata") or {}
    if isinstance(metadata, dict):
        skill.requires = metadata.get("requires")
        skill.secret_bindings = metadata.get("secret-bindings")

    if not NAME_RE.match(name):
        skill.valid = False
        skill.error = f"非法 name '{name}'：需匹配 ^[a-z0-9-]+$（小写字母数字，禁首尾/连续连字符）"
    elif not skill.description:
        skill.valid = False
        skill.error = "缺少 description（frontmatter 必填）"
    return skill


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


def discover_skills(skills_dir: Path) -> list[ParsedSkill]:
    """扫描 skills_dir/*/SKILL.md，返回全部（含无效，带 error）。

    决策 D1：对每个 skill 应用 gating（metadata.requires），不满足设 visible=False
    （独立于 valid）；无 requires 视为无条件可见。日志层记录被隐藏的 skill。
    """
    if not skills_dir.is_dir():
        return []
    found: list[ParsedSkill] = []

    def _process(skill_md: Path) -> None:
        skill = parse_skill(skill_md)
        if skill.valid:
            skill.visible = _check_requires(skill.requires)
            if not skill.visible:
                import logging
                logging.getLogger(__name__).info(
                    "skill '%s' 被 gating 隐藏（requires 未满足）", skill.name
                )
        found.append(skill)

    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        _process(skill_md)
    # 也扫描禁用的技能（SKILL.md.disabled），标记为 valid=False
    for skill_md in sorted(skills_dir.glob("*/SKILL.md.disabled")):
        skill = parse_skill(skill_md)
        skill.valid = False
        skill.error = "已禁用"
        found.append(skill)
    return found
