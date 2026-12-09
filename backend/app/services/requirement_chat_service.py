"""需求级共享对话：持久化、受限 Skill 路由与模型回答。"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.registry import ToolResult, dispatch_tool
from app.agent.tools.paths import resolve_workspace_path
from app.agent.tools.read import read_file
from app.config import settings
from app.db.models import (
    Project,
    ProjectMember,
    Requirement,
    RequirementChatMessage,
    User,
)
from app.services import model_repository
from app.services.provider import get_client
from app.services.requirement_workflow_service import (
    ensure_requirement_directory,
    project_directory_for,
)
from app.services.skill_engine import ParsedSkill, discover_skills
from app.services.skill_usage_service import SkillInvocationContext, finish_failure, finish_success, start_invocation


NO_DEFAULT_MODEL_DETAIL = "请先去模型管理配置模型"


class RequirementChatModelNotConfigured(Exception):
    """项目没有默认模型。"""


async def list_messages(
    db: AsyncSession,
    project: Project,
    requirement: Requirement,
) -> list[RequirementChatMessage]:
    """按稳定时间顺序返回项目内该需求的共享消息。"""
    rows = await db.execute(
        select(RequirementChatMessage)
        .where(
            RequirementChatMessage.project_id == project.id,
            RequirementChatMessage.requirement_id == requirement.id,
        )
        .order_by(
            RequirementChatMessage.created_at,
            RequirementChatMessage.id,
        )
    )
    return list(rows.scalars().all())


async def _candidate_skills(
    db: AsyncSession, project: Project,
) -> dict[str, ParsedSkill]:
    project_root = settings.workspace_dir / project_directory_for(project)
    return {
        skill.name: skill
        for skill in discover_skills(project_root / "Skills")
        if skill.valid and skill.visible
    }


def _router_messages(
    requirement: Requirement,
    content: str,
    candidates: dict[str, ParsedSkill],
) -> list[dict]:
    catalog = [
        {"skillKey": skill.name, "description": skill.description}
        for skill in candidates.values()
    ]
    return [
        {
            "role": "system",
            "content": (
                "你是需求对话执行方式路由器。默认选择普通聊天（chat）；"
                "只有用户本轮明确要求执行某项动作，并且该动作与某个候选 Skill 的职责"
                "直接匹配时，才选择执行 Skill（skill）。咨询、讨论、解释、追问、评审意见"
                "等普通对话必须选择 chat，不能因为存在相近 Skill 就强行调用。"
                "仅返回严格 JSON：普通聊天返回 "
                '{"action":"chat","skillKey":null}；执行 Skill 返回 '
                '{"action":"skill","skillKey":"候选 key"}。'
                "不要返回 Markdown 或解释。\n"
                f"候选列表：{json.dumps(catalog, ensure_ascii=False)}"
            ),
        },
        {
            "role": "user",
            "content": f"需求标题：{requirement.title}\n用户消息：{content}",
        },
    ]


def _selected_skill(
    raw: str,
    candidates: dict[str, ParsedSkill],
) -> ParsedSkill | None:
    try:
        payload = json.loads(raw.strip())
    except (AttributeError, json.JSONDecodeError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("action") != "skill":
        return None
    key = payload.get("skillKey")
    if not isinstance(key, str):
        return None
    return candidates.get(key)


def _requirement_context(requirement: Requirement) -> str:
    return "\n".join(
        [
            f"标题：{requirement.title}",
            f"类型：{requirement.type}",
            f"优先级：{requirement.priority}",
            f"状态：{requirement.status}",
            f"负责人：{requirement.manager or '未指定'}",
        ]
    )


def _final_messages(
    requirement: Requirement,
    history: list[RequirementChatMessage],
    content: str,
    skill: ParsedSkill | None,
    output_directory: str,
    reference_context: str = "",
) -> list[dict]:
    history_text = "\n".join(
        f"{message.role}: {message.content}" for message in history
    ) or "（暂无历史消息）"
    skill_text = (
        f"\n\n选中的 Skill 指令：\n{skill.body.strip()}"
        if skill is not None
        else ""
    )
    system = (
        "你是项目需求共享对话助手。请结合需求上下文和所有项目成员共享的历史消息回答。"
        "不得执行 shell 命令或调用通用文件系统工具；输出目录只是受限应用服务可使用的"
        "上下文，不代表你可以直接访问文件系统。\n\n"
        f"需求上下文：\n{_requirement_context(requirement)}\n\n"
        f"共享历史：\n{history_text}{skill_text}\n\n"
        f"本次引用内容：\n{reference_context or '（无）'}\n\n"
        f"输出目录：{output_directory}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": content},
    ]


def _project_root(project: Project) -> Path:
    return settings.workspace_dir / project_directory_for(project)


def _allowed_reference_roots(
    project: Project,
    requirement: Requirement,
) -> tuple[str, ...]:
    requirement_root = _ensure_chat_directory(project, requirement)
    relative_root = (
        requirement_root.relative_to(_project_root(project)).as_posix()
    )
    skill_roots = tuple(
        f"{relative_root}/{path.name}"
        for path in requirement_root.iterdir()
        if path.is_dir() and path.name != "attachments"
    )
    return ("kb", f"{relative_root}/attachments", *skill_roots)


def _reference_context(
    project: Project,
    requirement: Requirement,
    references: list[str],
) -> str:
    roots = _allowed_reference_roots(project, requirement)
    project_root = _project_root(project)
    sections: list[str] = []
    for reference in dict.fromkeys(references):
        normalized = reference.replace("\\", "/").strip("/")
        if not any(
            normalized == root or normalized.startswith(f"{root}/")
            for root in roots
        ):
            raise ValueError("引用文件不属于当前项目或需求")
        source = resolve_workspace_path(project_root, normalized)
        if not source.is_file():
            raise ValueError(f"引用文件不存在：{normalized}")
        content = read_file(project_root, normalized)
        sections.append(f"### {normalized}\n\n{content[:100_000]}")
    return "\n\n".join(sections)


def _files_under(root: Path, project_root: Path) -> list[dict]:
    if not root.is_dir():
        return []
    return [
        {
            "name": path.name,
            "path": path.relative_to(project_root).as_posix(),
        }
        for path in sorted(root.rglob("*"))
        if path.is_file() and not any(part.startswith(".") for part in path.parts)
    ]


def list_reference_sources(
    project: Project,
    requirement: Requirement,
) -> dict[str, list[dict]]:
    project_root = _project_root(project)
    requirement_root = _ensure_chat_directory(project, requirement)
    artifact_roots = [
        path for path in requirement_root.iterdir()
        if path.is_dir() and path.name != "attachments"
    ]
    return {
        "knowledge": _files_under(project_root / "kb", project_root),
        "artifacts": [
            item
            for root in sorted(artifact_roots)
            for item in _files_under(root, project_root)
        ],
    }


def preview_reference_source(
    project: Project,
    requirement: Requirement,
    reference: str,
) -> dict[str, str]:
    normalized = reference.replace("\\", "/").strip("/")
    roots = _allowed_reference_roots(project, requirement)
    if not any(
        normalized == root or normalized.startswith(f"{root}/")
        for root in roots
    ):
        raise ValueError("引用文件不属于当前项目或需求")
    project_root = _project_root(project)
    source = resolve_workspace_path(project_root, normalized)
    if not source.is_file():
        raise ValueError(f"引用文件不存在：{normalized}")
    return {
        "name": source.name,
        "path": normalized,
        "content": read_file(project_root, normalized)[:100_000],
    }


def _move_directory_contents(source: Path, target: Path) -> None:
    if not source.is_dir():
        return
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        destination = target / item.name
        if item.is_dir() and destination.is_dir():
            _move_directory_contents(item, destination)
        else:
            if destination.exists():
                index = 1
                while True:
                    candidate = destination.with_name(
                        f"{destination.stem}-legacy-{index}{destination.suffix}"
                    )
                    if not candidate.exists():
                        destination = candidate
                        break
                    index += 1
            shutil.move(str(item), str(destination))
    if not any(source.iterdir()):
        source.rmdir()


def _ensure_chat_directory(project: Project, requirement: Requirement) -> Path:
    relative = ensure_requirement_directory(project, requirement)
    root = resolve_workspace_path(settings.workspace_dir, relative)
    attachments = root / "attachments"
    attachments.mkdir(exist_ok=True)
    _move_directory_contents(root / "input", attachments)
    legacy_output = root / "output"
    if legacy_output.is_dir():
        for skill_directory in list(legacy_output.iterdir()):
            if skill_directory.is_dir():
                _move_directory_contents(
                    skill_directory, root / skill_directory.name,
                )
        if legacy_output.is_dir() and any(
            path.is_file() for path in legacy_output.iterdir()
        ):
            _move_directory_contents(legacy_output, root / "legacy-output")
        if legacy_output.is_dir() and not any(legacy_output.iterdir()):
            legacy_output.rmdir()
    return root


def _save_skill_response(
    output_directory: str,
    assistant_message: RequirementChatMessage,
) -> str | None:
    if not assistant_message.skill_key:
        return None
    output = resolve_workspace_path(settings.workspace_dir, output_directory)
    output.mkdir(parents=True, exist_ok=True)
    response = output / f"response-{assistant_message.id}.md"
    response.write_text(
        assistant_message.content,
        encoding="utf-8",
    )
    return response.relative_to(settings.workspace_dir).as_posix()


def _append_execution_log(
    project: Project,
    requirement: Requirement,
    user_message: RequirementChatMessage,
    assistant_message: RequirementChatMessage,
    response_file: str | None,
    tool_result: ToolResult | None,
) -> None:
    root = _ensure_chat_directory(project, requirement)
    path = root / "execution-log.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, json.JSONDecodeError):
        payload = {}
    executions = payload.get("executions")
    if not isinstance(executions, list):
        executions = []
    executions.append({
        "message_id": assistant_message.id,
        "execution_type": "skill" if assistant_message.skill_key else "model",
        "skill_key": assistant_message.skill_key,
        "status": (
            "success" if tool_result is None or tool_result.ok else "failed"
        ),
        "request": user_message.content,
        "references": user_message.references or [],
        "response_file": response_file,
        "tool": (
            {
                "name": assistant_message.skill_key,
                "status": "success" if tool_result.ok else "failed",
                "detail": tool_result.detail,
            }
            if tool_result is not None else None
        ),
        "created_at": (
            assistant_message.created_at.isoformat()
            if assistant_message.created_at else datetime.now(timezone.utc).isoformat()
        ),
    })
    payload = {
        "version": 1,
        "requirement": {
            "id": requirement.id,
            "title": requirement.title,
            "execution_mode": "chat",
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "executions": executions,
    }
    staged = root / ".execution-log.json.tmp"
    staged.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    staged.replace(path)


def _fill_command_template(value, raw_args: str):
    if isinstance(value, str):
        return value.replace("{raw_args}", raw_args).replace("{args}", raw_args)
    if isinstance(value, dict):
        return {
            key: _fill_command_template(item, raw_args)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_fill_command_template(item, raw_args) for item in value]
    return value


async def _dispatch_deterministic_skill(
    db: AsyncSession,
    project: Project,
    requirement: Requirement,
    member: ProjectMember,
    content: str,
    reference_context: str,
    selected: ParsedSkill | None,
    output_directory: str,
) -> ToolResult | None:
    if (
        selected is None
        or selected.command_dispatch != "tool"
        or not selected.command_tool
    ):
        return None
    user = await db.get(User, member.user_id)
    execution_context = (
        "## 当前需求上下文\n\n"
        f"- 项目名称：{project.name}\n"
        f"- 绑定需求名称：{requirement.title}\n"
        f"- 当前登录用户：{user.username if user else ''}\n\n"
        "## 用户请求\n\n"
        f"{content}\n\n"
        "## 引用资料\n\n"
        f"{reference_context or '（无）'}"
    )
    project_root = _project_root(project)
    write_base = resolve_workspace_path(settings.workspace_dir, output_directory)
    args = _fill_command_template(
        selected.command_template or {},
        execution_context,
    )
    return await dispatch_tool(
        selected.command_tool,
        args,
        project_root,
        write_base,
    )


async def stream_message(
    db: AsyncSession,
    project: Project,
    requirement: Requirement,
    member: ProjectMember,
    content: str,
    references: list[str],
):
    """Stream one requirement turn and persist the completed exchange."""
    config = await model_repository.get_default(db, project.id)
    if config is None:
        raise RequirementChatModelNotConfigured(NO_DEFAULT_MODEL_DETAIL)
    history = await list_messages(db, project, requirement)
    candidates = await _candidate_skills(db, project)
    client = get_client(config)
    router_raw = await client.complete(
        _router_messages(requirement, content, candidates),
        max_tokens=256,
    )
    selected = _selected_skill(router_raw, candidates)
    chat_root = _ensure_chat_directory(project, requirement)
    output_directory = chat_root.relative_to(settings.workspace_dir).as_posix()
    if selected is not None:
        output_directory = f"{output_directory}/{selected.name}"
        resolve_workspace_path(settings.workspace_dir, output_directory).mkdir(
            parents=True, exist_ok=True,
        )
        yield "skill", {"skill_key": selected.name}

    invocation_id = None
    if selected is not None:
        await db.commit()
        invocation_id = await start_invocation(
            SkillInvocationContext(
                project_id=project.id,
                skill_name=selected.name,
                skill_version=selected.prompt_version,
                skill_source="project",
                caller_type="user",
                invocation_kind="automatic",
                source_module="requirement_chat",
                user_id=member.user_id,
                requirement_id=requirement.id,
            )
        )

    try:
        reference_context = _reference_context(
            project, requirement, references
        )
        tool_result = await _dispatch_deterministic_skill(
            db, project, requirement, member, content, reference_context,
            selected, output_directory,
        )
        if tool_result is not None:
            answer = tool_result.content
            yield "token", {"delta": answer}
        else:
            messages = _final_messages(
                requirement,
                history,
                content,
                selected,
                output_directory,
                reference_context,
            )
            chunks: list[str] = []
            async for event in client.chat_stream(messages):
                if event.kind == "token":
                    chunks.append(event.text)
                    yield "token", {"delta": event.text}
            answer = "".join(chunks)
        if invocation_id is not None:
            await finish_success(invocation_id)
    except Exception as error:
        if invocation_id is not None:
            await finish_failure(invocation_id, error)
        raise
    user_message = RequirementChatMessage(
        project_id=project.id,
        requirement_id=requirement.id,
        user_id=member.user_id,
        role="user",
        content=content,
        references=list(dict.fromkeys(references)),
    )
    assistant_message = RequirementChatMessage(
        project_id=project.id,
        requirement_id=requirement.id,
        user_id=None,
        role="assistant",
        content=answer,
        skill_key=selected.name if selected is not None else None,
        references=[],
    )
    requirement.execution_mode = "chat"
    db.add_all([user_message, assistant_message])
    await db.flush()
    await db.commit()
    await db.refresh(user_message)
    await db.refresh(assistant_message)
    response_file = _save_skill_response(output_directory, assistant_message)
    _append_execution_log(
        project, requirement, user_message, assistant_message,
        response_file, tool_result,
    )
    yield "done", {
        "user_message": {
            "id": user_message.id,
            "project_id": user_message.project_id,
            "requirement_id": user_message.requirement_id,
            "user_id": user_message.user_id,
            "role": user_message.role,
            "content": user_message.content,
            "skill_key": user_message.skill_key,
            "references": user_message.references or [],
            "created_at": user_message.created_at,
        },
        "assistant_message": {
            "id": assistant_message.id,
            "project_id": assistant_message.project_id,
            "requirement_id": assistant_message.requirement_id,
            "user_id": assistant_message.user_id,
            "role": assistant_message.role,
            "content": assistant_message.content,
            "skill_key": assistant_message.skill_key,
            "references": assistant_message.references or [],
            "created_at": assistant_message.created_at,
        },
    }


async def send_message(
    db: AsyncSession,
    project: Project,
    requirement: Requirement,
    member: ProjectMember,
    content: str,
) -> tuple[RequirementChatMessage, RequirementChatMessage]:
    """路由并回答，成功后将一问一答在同一事务中持久化。"""
    config = await model_repository.get_default(db, project.id)
    if config is None:
        raise RequirementChatModelNotConfigured(NO_DEFAULT_MODEL_DETAIL)

    history = await list_messages(db, project, requirement)
    candidates = await _candidate_skills(db, project)
    client = get_client(config)
    router_raw = await client.complete(
        _router_messages(requirement, content, candidates),
        max_tokens=256,
    )
    selected = _selected_skill(router_raw, candidates)

    chat_root = _ensure_chat_directory(project, requirement)
    output_directory = chat_root.relative_to(settings.workspace_dir).as_posix()
    if selected is not None:
        output_directory = f"{output_directory}/{selected.name}"
        resolve_workspace_path(settings.workspace_dir, output_directory).mkdir(
            parents=True,
            exist_ok=True,
        )

    invocation_id = None
    if selected is not None:
        await db.commit()
        invocation_id = await start_invocation(
            SkillInvocationContext(
                project_id=project.id,
                skill_name=selected.name,
                skill_version=selected.prompt_version,
                skill_source="project",
                caller_type="user",
                invocation_kind="automatic",
                source_module="requirement_chat",
                user_id=member.user_id,
                requirement_id=requirement.id,
            )
        )

    try:
        tool_result = await _dispatch_deterministic_skill(
            db, project, requirement, member, content, "", selected,
            output_directory,
        )
        answer = (
            tool_result.content
            if tool_result is not None
            else await client.complete(
                _final_messages(
                requirement,
                history,
                content,
                selected,
                output_directory,
                ),
                max_tokens=4096,
            )
        )
    except Exception as error:
        if invocation_id is not None:
            await finish_failure(invocation_id, error)
        raise
    if invocation_id is not None:
        await finish_success(invocation_id)
    user_message = RequirementChatMessage(
        project_id=project.id,
        requirement_id=requirement.id,
        user_id=member.user_id,
        role="user",
        content=content,
    )
    assistant_message = RequirementChatMessage(
        project_id=project.id,
        requirement_id=requirement.id,
        user_id=None,
        role="assistant",
        content=answer,
        skill_key=selected.name if selected is not None else None,
    )
    db.add_all([user_message, assistant_message])
    await db.flush()
    await db.commit()
    await db.refresh(user_message)
    await db.refresh(assistant_message)
    response_file = _save_skill_response(output_directory, assistant_message)
    _append_execution_log(
        project, requirement, user_message, assistant_message,
        response_file, tool_result,
    )
    return user_message, assistant_message
