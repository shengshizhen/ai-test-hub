"""会话 API（Task 4.2：重归属到 /api/projects/{pid}/sessions）。

chat 流程：校验 session（project 作用域）→ 取项目默认模型配置（无则 400）→
持久化 user 消息 → 构造 AgentCore（provider client + 已发现 skill）→
流式 SSE → 持久化 assistant 消息。流前的致命错误（session 不存在/未配置模型）
走 HTTP 4xx；生成中的 provider 错误走 SSE error 事件。

设计要点（对齐 Design Doc §7 sessions、§2）：
  - **prefix 迁移**：``/api/projects/{pid}/sessions``，所有路由首参 ``pid: int``，
    鉴权用 ``require_project_member()``（抗枚举：非成员/跨项目/项目不存在统一 403）。
  - **create/list/get 改 project_id**：``create_session(db, pid, title)`` /
    ``list_sessions(db, pid)`` / ``_own_session(db, sid, pid)`` 用
    ``get_session(db, sid, pid)``，None→403「禁止访问」。
  - **chat 取项目默认**：``config = await mrepo.get_default(db, pid)``（per-project
    默认，原 ``current_user.id`` 改 ``pid``）；无默认→400。
  - **upload project 隔离**：``rel_dir = f"projects/{pid}/sessions/{sid}"``（加
    project 层，每项目独立子目录）；仍经 ``resolve_workspace_path`` 沙箱化（路径
    穿越 ``../`` / 绝对路径防御保持）；filename 清洗（去目录组件、拒 dotonly/empty）保持。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.core import AgentCore
from app.agent.tools.paths import WorkspacePathError, resolve_workspace_path
from app.agent.tools.skill_prompt import parse_skill_command
from app.config import settings
from app.db import session as db_session
from app.db.models import Project, ProjectMember
from app.db.session import get_session
from app.deps import require_project_member
from app.services import model_repository as mrepo
from app.services import session_repository as srepo
from app.services.provider import ProviderError, get_client
from app.services.skill_engine import discover_skills
from app.services.skill_usage_service import SkillInvocationContext, finish_failure, finish_success, start_invocation

router = APIRouter(prefix="/api/projects/{pid}/sessions", tags=["sessions"])

_IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


class SessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime


class ChatIn(BaseModel):
    content: str
    attachments: list[str] | None = None


def _sse(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("", response_model=SessionOut, status_code=201)
async def create_session(pid: int, payload: dict | None = None,
                         db: AsyncSession = Depends(get_session),
                         _: tuple[Project, ProjectMember] = Depends(require_project_member())):
    title = (payload or {}).get("title", "新对话")
    s = await srepo.create_session(db, pid, title)
    await db.commit()
    await db.refresh(s)
    return SessionOut(id=s.id, title=s.title, created_at=s.created_at)


@router.get("", response_model=list[SessionOut])
async def list_sessions(pid: int, db: AsyncSession = Depends(get_session),
                        _: tuple[Project, ProjectMember] = Depends(require_project_member())):
    sessions = await srepo.list_sessions(db, pid)
    return [SessionOut(id=s.id, title=s.title, created_at=s.created_at) for s in sessions]


async def _own_session(db, session_id, project_id):
    """按 id+project 校验 session 归属；不存在或属他项目均 403（不泄露存在与否）。"""
    s = await srepo.get_session(db, session_id, project_id)
    if s is None:
        raise HTTPException(403, "禁止访问")
    return s


@router.get("/{session_id}/messages", response_model=list[MessageOut])
async def list_messages(pid: int, session_id: int, db: AsyncSession = Depends(get_session),
                        _: tuple[Project, ProjectMember] = Depends(require_project_member())):
    await _own_session(db, session_id, pid)
    msgs = await srepo.list_messages(db, session_id)
    return [MessageOut(id=m.id, role=m.role, content=m.content, created_at=m.created_at) for m in msgs]


def _serialize_event(ev) -> dict:
    if ev.kind == "token":
        return {"delta": ev.delta}
    if ev.kind == "tool":
        return {"name": ev.tool_name, "args": ev.tool_args,
                "status": ev.tool_status, "detail": ev.detail}
    if ev.kind == "error":
        return {"detail": ev.detail, "retryable": ev.retryable}
    # done
    return {
        "prompt_version_changed": ev.prompt_version_changed,
        "detail": ev.detail,
        "assistant_text": ev.assistant_text,
    }


@router.post("/{session_id}/chat")
async def chat(pid: int, session_id: int, payload: ChatIn,
               db: AsyncSession = Depends(get_session),
               member_info: tuple[Project, ProjectMember] = Depends(require_project_member())):
    await _own_session(db, session_id, pid)
    _, member = member_info

    config = await mrepo.get_default(db, pid)
    if config is None:
        raise HTTPException(400, "未配置模型，请先在配置页添加并设为默认")

    # 历史先取（不含当前），再持久化当前 user 消息
    prior = await srepo.list_messages(db, session_id)
    history = [{"role": m.role, "content": m.content} for m in prior]
    user_message = await srepo.add_message(db, session_id, "user", payload.content)
    await db.commit()

    client = get_client(config)
    skills = discover_skills(settings.skills_dir)
    core = AgentCore(workspace=settings.workspace_dir, client=client,
                     skills=skills, provider=config.provider)

    async def event_stream():
        full: list[str] = []
        invocation_id: str | None = None
        invocation_finished = False
        parsed = parse_skill_command(payload.content)
        selected = next(
            (skill for skill in skills if parsed and skill.name == parsed[0] and skill.valid and skill.visible),
            None,
        )
        try:
            if selected is not None:
                invocation_id = await start_invocation(
                    SkillInvocationContext(
                        project_id=pid,
                        skill_name=selected.name,
                        skill_version=selected.prompt_version,
                        skill_source="global",
                        caller_type="user",
                        invocation_kind="explicit",
                        source_module="chat",
                        user_id=member.user_id,
                        session_id=session_id,
                        business_key=f"chat:{session_id}:{user_message.id}",
                    )
                )
            async for ev in core.run(history, payload.content, attachments=payload.attachments):
                if ev.kind == "token":
                    full.append(ev.delta)
                elif ev.kind == "done":
                    # 持久化 assistant 文本并把 message_id 透出到 done 事件（契约 §4.1）。
                    # 放在此处而非循环后：provider 报错时 done 不触发，避免持久化空/残缺消息（I1）。
                    assistant_text = ev.assistant_text if ev.assistant_text else "".join(full)
                    async with db_session.SessionLocal() as sdb:
                        msg = await srepo.add_message(sdb, session_id, "assistant", assistant_text)
                        await sdb.commit()
                    data = _serialize_event(ev)
                    data["assistant_text"] = assistant_text
                    data["message_id"] = msg.id
                    if invocation_id is not None and not invocation_finished:
                        await finish_success(invocation_id)
                        invocation_finished = True
                    yield _sse("done", data)
                    continue
                if ev.kind == "error" and invocation_id is not None and not invocation_finished:
                    await finish_failure(invocation_id, ProviderError(ev.detail))
                    invocation_finished = True
                yield _sse(ev.kind, _serialize_event(ev))
        except Exception as e:
            if invocation_id is not None and not invocation_finished:
                await finish_failure(invocation_id, e)
                invocation_finished = True
            # 兜底：任何意外转 SSE error，不破坏流
            yield _sse("error", {"detail": f"对话生成失败，请重试", "retryable": False})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/{session_id}/upload", status_code=201)
async def upload(pid: int, session_id: int, file: UploadFile,
                 db: AsyncSession = Depends(get_session),
                 _: tuple[Project, ProjectMember] = Depends(require_project_member())):
    await _own_session(db, session_id, pid)

    # 安全：filename 来自客户端，可含 ../ 或绝对路径。取 basename 剥离目录分隔符，
    # 再经 resolve_workspace_path 沙箱化（defense in depth），禁止写到 workspace 之外。
    safe_name = Path(file.filename or "").name
    if not safe_name or safe_name in (".", "..") or "/" in safe_name or "\\" in safe_name:
        raise HTTPException(400, "文件名不合法，请重新上传")

    # project 隔离层：每项目独立子目录（projects/{pid}/sessions/{sid}/）。
    rel_dir = f"projects/{pid}/sessions/{session_id}"
    rel_path = f"{rel_dir}/{safe_name}"
    try:
        dest = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError as e:
        raise HTTPException(400, str(e))
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = await file.read()
    dest.write_bytes(data)

    ext = dest.suffix.lower()
    kind = "image" if ext in _IMAGE_EXT else "document"
    return {"name": safe_name, "path": rel_path, "kind": kind}
