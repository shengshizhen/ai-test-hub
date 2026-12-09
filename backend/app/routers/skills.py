"""技能管理 API。

三类端点：
  - 全局列表/详情（``/api/skills``）：从数据库发现技能（filesystem 是内容源）；
  - 全局创建（``POST /api/skills``）：把对话产出的 SKILL.md 落盘到 skills_dir/<name>/，
    并写入数据库；
  - 项目作用域对话助手（``POST /api/projects/{pid}/skills/assist``）：跟该项目默认
    模型对话，帮用户把想法整理成一份 SKILL.md。模型觉得信息够了就在回复里输出一段
    被 SKILL_BLOCK 哨兵包裹的完整技能文件，前端据此点亮「创建」。

对话助手为何单独用项目作用域：技能本身是全局的，但模型配置按项目存
（``ModelConfig`` per-project），因此助手必须挂在 ``/api/projects/{pid}`` 下才能取到
项目默认模型；落盘创建则回到全局 ``/api/skills``（技能不属于任何项目）。
"""
from __future__ import annotations

import io
import logging
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from typing import List, Optional

log = logging.getLogger("aitesthub.skills")

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.config import settings
from app.db.models import Project, ProjectMember, Skill, User
from app.db.session import get_session
from app.deps import require_project_member
from app.services import model_repository as mrepo
from app.services.provider import ProviderError, get_client
from app.services.skill_engine import (
    NAME_RE,
    _parse_frontmatter,
    discover_skills,
    parse_skill,
)
from app.services.requirement_workflow_service import project_directory_for

router = APIRouter(prefix="/api/skills", tags=["skills"])
# 对话助手挂在项目作用域下（取项目默认模型）；创建/列表仍在全局 router。
assist_router = APIRouter(prefix="/api/projects/{pid}/skills", tags=["skills"])


class SkillSummary(BaseModel):
    name: str
    description: str
    prompt_version: str
    valid: bool
    error: str | None


class SkillDetail(SkillSummary):
    body: str
    source_path: str
    raw: str = ""   # SKILL.md 原文（frontmatter + 正文），供编辑器整体回填


async def _skills_directory(
    project_id: int | None,
    db: AsyncSession,
    current_user: User,
) -> Path:
    if project_id is None:
        return settings.skills_dir
    membership = await db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == current_user.id,
        )
    )
    if membership is None:
        raise HTTPException(404, "未找到该项目")
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(404, "未找到该项目")
    return settings.workspace_dir / project_directory_for(project) / "Skills"


@router.get("", response_model=list[SkillSummary])
async def list_skills(
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """列出所有未软删除的技能。从 DB 获取索引，从文件系统获取内容状态。"""
    skills_dir = await _skills_directory(project_id, db, current_user)
    if project_id is not None:
        return [
            SkillSummary(
                name=skill.name,
                description=skill.description,
                prompt_version=skill.prompt_version,
                valid=skill.valid,
                error=skill.error,
            )
            for skill in discover_skills(skills_dir)
        ]

    stmt = select(Skill).where(Skill.deleted_at.is_(None)).order_by(Skill.name)
    rows = await db.execute(stmt)
    db_skills = rows.scalars().all()

    result: list[SkillSummary] = []
    for skill in db_skills:
        skill_dir = settings.skills_dir / skill.name
        active = skill_dir / "SKILL.md"
        disabled = skill_dir / "SKILL.md.disabled"

        if active.is_file():
            s = parse_skill(active)
        elif disabled.is_file():
            s = parse_skill(disabled)
            s.valid = False
            s.error = "已禁用"
        else:
            result.append(SkillSummary(
                name=skill.name, description=skill.description,
                prompt_version="", valid=False, error="SKILL.md 文件不存在",
            ))
            continue

        result.append(SkillSummary(
            name=s.name, description=s.description,
            prompt_version=s.prompt_version, valid=s.valid, error=s.error,
        ))
    return result


def _read_raw(name: str, skills_dir: Path | None = None) -> str:
    """按 name 读 SKILL.md 原文；读不到返回空串（不抛，调用方已确认存在）。"""
    try:
        return ((skills_dir or settings.skills_dir) / name / "SKILL.md").read_text(encoding="utf-8")
    except OSError:
        return ""


@router.get("/{name}", response_model=SkillDetail)
async def get_skill(
    name: str,
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """获取技能详情。先校验 DB 中存在且未软删除，再从文件系统读取内容。"""
    if not NAME_RE.match(name):
        raise HTTPException(404, "未找到该技能")

    skills_dir = await _skills_directory(project_id, db, current_user)
    if project_id is None:
        stmt = select(Skill).where(Skill.name == name, Skill.deleted_at.is_(None))
        rows = await db.execute(stmt)
        skill = rows.scalar_one_or_none()
        if skill is None:
            raise HTTPException(404, "未找到该技能")

    path = skills_dir / name / "SKILL.md"
    if not path.is_file():
        raise HTTPException(404, "未找到该技能")
    s = parse_skill(path)
    return SkillDetail(
        name=s.name, description=s.description, prompt_version=s.prompt_version,
        valid=s.valid, error=s.error, body=s.body, source_path=s.source_path,
        raw=_read_raw(name, skills_dir),
    )


# ---- 创建（对话产物落盘）----

class SkillCreateIn(BaseModel):
    name: str
    content: str = Field(..., min_length=1)


class SkillUpdateIn(BaseModel):
    content: str = Field(..., min_length=1)


@router.put("/{name}", response_model=SkillDetail)
async def update_skill(
    name: str, payload: SkillUpdateIn,
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """整体覆写既有技能的 SKILL.md（仅正文，name 即目录名不可改）。

    - name 必须合法且技能已存在（否则 404，与 get 语义一致）；
    - content 的 frontmatter 必须含非空 description（否则会被判 invalid，提前拦下）。
    """
    if not NAME_RE.match(name):
        raise HTTPException(404, "未找到该技能")
    skills_dir = await _skills_directory(project_id, db, current_user)
    path = skills_dir / name / "SKILL.md"
    if not path.is_file():
        raise HTTPException(404, "未找到该技能")

    fm, _body = _parse_frontmatter(payload.content)
    if not (isinstance(fm, dict) and (fm.get("description") or "").strip()):
        raise HTTPException(400, "技能内容缺少 description（frontmatter 必填）")

    path.write_text(payload.content, encoding="utf-8")
    s = parse_skill(path)

    # 旧版全局技能仍同步索引；项目技能以各自文件系统为准。
    if project_id is None:
        stmt = select(Skill).where(Skill.name == name, Skill.deleted_at.is_(None))
        rows = await db.execute(stmt)
        skill = rows.scalar_one_or_none()
        if skill:
            skill.description = s.description
            await db.commit()

    return SkillDetail(
        name=s.name, description=s.description, prompt_version=s.prompt_version,
        valid=s.valid, error=s.error, body=s.body, source_path=s.source_path,
        raw=_read_raw(name, skills_dir),
    )


@router.post("", status_code=201, response_model=SkillDetail)
async def create_skill(
    payload: SkillCreateIn,
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """把一份完整 SKILL.md 落盘到 ``skills_dir/<name>/SKILL.md``，并写入数据库。

    - name 必须匹配 ``NAME_RE``（防 ../ 越界 + 与发现规则一致）；
    - content 的 frontmatter 必须含非空 description（否则发现时会判 invalid，提前拦下）；
    - 目录已存在则 409（不覆盖既有技能）。
    """
    name = payload.name.strip()
    if not NAME_RE.match(name):
        raise HTTPException(400, "技能名不合法：需为小写字母数字，单词间用连字符（如 my-skill）")

    fm, _body = _parse_frontmatter(payload.content)
    if not (isinstance(fm, dict) and (fm.get("description") or "").strip()):
        raise HTTPException(400, "技能内容缺少 description（frontmatter 必填），请让助手补全后再创建")

    skills_dir = await _skills_directory(project_id, db, current_user)
    skill_dir = skills_dir / name
    if skill_dir.exists():
        raise HTTPException(409, f"技能「{name}」已存在，请换个名称")

    skill_dir.mkdir(parents=True, exist_ok=False)
    path = skill_dir / "SKILL.md"
    path.write_text(payload.content, encoding="utf-8")

    s = parse_skill(path)

    # 写入 DB
    if project_id is None:
        db.add(Skill(
            name=s.name,
            description=s.description,
            type='custom',
            invoke_method='command',
            enabled=True,
        ))
        await db.commit()

    return SkillDetail(
        name=s.name, description=s.description, prompt_version=s.prompt_version,
        valid=s.valid, error=s.error, body=s.body, source_path=s.source_path,
        raw=_read_raw(name, skills_dir),
    )


# ---- 启用/禁用 + 删除 ----

@router.post("/{name}/toggle")
async def toggle_skill(
    name: str,
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """切换技能启用/禁用状态。重命名 SKILL.md ↔ SKILL.md.disabled，并同步 DB。"""
    if not NAME_RE.match(name):
        raise HTTPException(404, "未找到该技能")

    skill = None
    if project_id is None:
        stmt = select(Skill).where(Skill.name == name, Skill.deleted_at.is_(None))
        rows = await db.execute(stmt)
        skill = rows.scalar_one_or_none()
        if skill is None:
            raise HTTPException(404, "未找到该技能")

    skills_dir = await _skills_directory(project_id, db, current_user)
    skill_dir = skills_dir / name
    active = skill_dir / "SKILL.md"
    disabled = skill_dir / "SKILL.md.disabled"

    if disabled.is_file():
        disabled.rename(active)
        if skill is not None:
            skill.enabled = True
            await db.commit()
        return {"name": name, "valid": True}
    elif active.is_file():
        active.rename(disabled)
        if skill is not None:
            skill.enabled = False
            await db.commit()
        return {"name": name, "valid": False}
    else:
        raise HTTPException(404, "未找到该技能")


@router.delete("/{name}", status_code=204)
async def delete_skill(
    name: str,
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """删除技能——DB 软删除并物理删除磁盘目录。"""
    if not NAME_RE.match(name):
        raise HTTPException(404, "未找到该技能")

    if project_id is None:
        stmt = select(Skill).where(Skill.name == name, Skill.deleted_at.is_(None))
        rows = await db.execute(stmt)
        skill = rows.scalar_one_or_none()
        if skill is None:
            raise HTTPException(404, "未找到该技能")
        skill.deleted_at = func.now()
        await db.commit()

    skills_dir = await _skills_directory(project_id, db, current_user)
    skill_dir = skills_dir / name
    if skill_dir.is_dir():
        shutil.rmtree(skill_dir, ignore_errors=True)
        log.info("skill dir removed: %s", skill_dir)
    return None


# ---- 对话助手（项目作用域）----

# 哨兵包裹模型产出的完整 SKILL.md。用不常见的括号降低与正文/代码块冲突的概率。
_SKILL_BLOCK_RE = re.compile(
    r"⟦SKILL:name=(?P<name>[^⟧]*)⟧\s*(?P<content>.*?)\s*⟦/SKILL⟧",
    re.DOTALL,
)

_ASSIST_SYSTEM = """\
你是「技能创作助手」。用户想为一个 AI 测试平台创建一个技能（skill），你的任务是通过\
自然对话帮他把需求梳理清楚，最终产出一份可直接落盘的 SKILL.md 文件。

技能的运行方式：技能是一段给 AI 测试助手的系统指令（Markdown 正文），文件头部带一段\
YAML frontmatter（至少含 description）。AI 测试助手在被调用该技能时，会把正文作为\
行为准则去执行测试任务。平台可用的工具包括 http_request（发 HTTP 请求做接口测试）、\
read/write/edit（在 workspace 内读写文件）等。

对话准则：
- 用简洁中文，一次只问一到两个关键问题，别一股脑抛清单。
- 需要弄清：这个技能做什么、什么场景/触发词下用、期望的行为步骤、用到哪些工具。
- 信息不足就继续追问；不要过早生成文件。

当你判断信息已经足够时，先用一两句话确认，然后在回复的最后附上完整技能文件，用如下\
格式（严格照抄哨兵，name 用小写英文+连字符，如 login-api-test）：

⟦SKILL:name=<英文技能名>⟧
---
description: <一句话描述，必填>
---

# <技能标题>

<给 AI 测试助手的完整行为指令：工作流、步骤、断言方式、用到的工具等>
⟦/SKILL⟧

只在真正准备好时输出这个块，且整段对话最多输出一次。输出后提示用户点击「创建」。
"""


class AssistMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class AssistIn(BaseModel):
    messages: list[AssistMessage] = Field(..., min_length=1)


class ParsedSkillDraft(BaseModel):
    name: str
    content: str


class AssistOut(BaseModel):
    reply: str                       # 去掉技能块后的对话文本
    skill: ParsedSkillDraft | None   # 解析出的技能草稿（未就绪则 None）


@assist_router.post("/assist", response_model=AssistOut)
async def assist(
    pid: int,
    payload: AssistIn,
    db: AsyncSession = Depends(get_session),
    _: tuple[Project, ProjectMember] = Depends(require_project_member()),
):
    """跟项目默认模型对话，帮用户把想法整理成 SKILL.md。

    无项目默认模型 → 400（提示先去配置页设默认）；provider 报错 → 400。
    模型回复里若含哨兵包裹的技能块，解析出 ``skill`` 草稿并从 ``reply`` 中剥离。
    """
    config = await mrepo.get_default(db, pid)
    if config is None:
        raise HTTPException(400, "该项目未配置默认模型，请先到配置页添加并设为默认")

    messages = [{"role": "system", "content": _ASSIST_SYSTEM}]
    for m in payload.messages:
        role = "assistant" if m.role == "assistant" else "user"
        messages.append({"role": role, "content": m.content})

    client = get_client(config)
    try:
        raw = await client.complete(messages, max_tokens=2048)
    except ProviderError as e:
        raise HTTPException(400, f"模型调用失败：{e}")

    skill: ParsedSkillDraft | None = None
    reply = raw
    match = _SKILL_BLOCK_RE.search(raw)
    if match:
        name = re.sub(r"[^a-z0-9-]", "", match.group("name").strip().lower())
        content = match.group("content").strip()
        if name and content:
            skill = ParsedSkillDraft(name=name, content=content)
        # 从对话文本里剥掉技能块，气泡只显示模型的自然语言部分
        reply = _SKILL_BLOCK_RE.sub("", raw).strip()

    if not reply:
        reply = "已整理好技能草稿，点击「创建」即可生成。" if skill else "（模型未返回内容，请重试）"

    return AssistOut(reply=reply, skill=skill)


# ---- 批量导入（ZIP + 文件夹）----


class ImportResult(BaseModel):
    name: str
    description: str = ""
    error: str | None = None


class ZipImportOut(BaseModel):
    succeeded: list[ImportResult] = []
    skipped: list[ImportResult] = []


def _safe_extract(zf: zipfile.ZipFile, target: Path) -> None:
    """防 Zip Slip 解压。"""
    for info in zf.infolist():
        if info.filename.endswith("/"):
            continue
        resolved = (target / info.filename).resolve()
        if not str(resolved).startswith(str(target.resolve())):
            raise HTTPException(400, f"ZIP 含非法路径: {info.filename}")
        resolved.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(resolved, "wb") as dst:
            shutil.copyfileobj(src, dst)


@router.post("/import")
async def import_skills_zip(
    file: UploadFile = File(...),
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """ZIP 批量导入技能。接收 ZIP 文件，解压后遍历子目录导入有效技能并写入 DB。"""
    skills_dir = await _skills_directory(project_id, db, current_user)
    log.info("ZIP upload: filename=%s, size=%d", file.filename, file.size or 0)
    if not file.filename or not file.filename.lower().endswith(".zip"):
        log.warning("ZIP upload rejected: not a .zip file (%s)", file.filename)
        raise HTTPException(400, "仅支持 .zip 文件")
    raw = await file.read()
    log.info("ZIP read: %d bytes", len(raw))
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        zf = zipfile.ZipFile(io.BytesIO(raw))
        _safe_extract(zf, tmp_path)
        files_in_zip = [str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()]
        log.info("ZIP extracted: %d files, entries=%s", len(files_in_zip), files_in_zip[:20])
        zf.close()

        result = ZipImportOut(succeeded=[], skipped=[])

        # 先检查根目录是否有 SKILL.md（单技能 ZIP）
        root_skill_md = tmp_path / "SKILL.md"
        if root_skill_md.is_file():
            skill = parse_skill(root_skill_md)
            log.info("ZIP root SKILL.md found, valid=%s, name=%s", skill.valid, skill.name)
            if skill.valid:
                zip_name = Path(file.filename).stem.lower() if file.filename else "skill"
                zip_name = re.sub(r"[^a-z0-9-]", "", zip_name) or "skill"
                target = skills_dir / zip_name
                if not target.exists():
                    shutil.copytree(tmp_path, target)
                    # 写入 DB
                    if project_id is None:
                        db.add(Skill(
                            name=skill.name or zip_name,
                            description=skill.description,
                            type='custom',
                            invoke_method='command',
                            enabled=True,
                        ))
                        await db.commit()
                    result.succeeded.append(ImportResult(
                        name=zip_name, description=skill.description))
                    log.info("ZIP single skill imported: %s", zip_name)
                else:
                    result.skipped.append(ImportResult(
                        name=zip_name, error="技能已存在"))
                    log.info("ZIP single skill skipped: %s already exists", zip_name)
            else:
                result.skipped.append(ImportResult(
                    name=skill.name or "unknown", error=skill.error or "技能校验失败"))
                log.warning("ZIP root SKILL.md invalid: %s", skill.error)
            return result

        # 递归搜索所有含 SKILL.md 的目录（支持任意层级嵌套）
        log.info("ZIP multi-skill mode: searching for SKILL.md recursively")
        seen = set()
        for skill_md in sorted(tmp_path.rglob("SKILL.md")):
            child = skill_md.parent
            if child == tmp_path:
                continue  # 已在上面处理过
            if child in seen:
                continue
            seen.add(child)
            skill = parse_skill(skill_md)
            if not skill.valid:
                result.skipped.append(ImportResult(
                    name=skill.name, error=skill.error or "技能校验失败"))
                log.info("ZIP '%s': SKILL.md invalid: %s", child.name, skill.error)
                continue
            target = skills_dir / skill.name
            if target.exists():
                result.skipped.append(ImportResult(
                    name=skill.name, error="技能已存在"))
                log.info("ZIP '%s': skill '%s' already exists, skipped", child.name, skill.name)
                continue
            shutil.copytree(child, target)
            # 写入 DB
            if project_id is None:
                db.add(Skill(
                    name=skill.name,
                    description=skill.description,
                    type='custom',
                    invoke_method='command',
                    enabled=True,
                ))
                await db.commit()
            result.succeeded.append(ImportResult(
                name=skill.name, description=skill.description))
            log.info("ZIP '%s': imported as skill '%s'", child.name, skill.name)
        log.info("ZIP import result: %d succeeded, %d skipped", len(result.succeeded), len(result.skipped))
        return result


@router.post("/import-folder")
async def import_skill_folder(
    folder_name: str = Form(""),
    files: list[UploadFile] = File(...),
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """文件夹导入技能。接收文件夹中所有文件（FormData），重建目录结构并写入 DB。"""
    skills_dir = await _skills_directory(project_id, db, current_user)
    folder_name = folder_name.strip()
    uploaded_files = files
    log.info("Folder import: folder_name='%s', file_count=%d", folder_name, len(uploaded_files))
    for f in uploaded_files:
        log.info("  Uploaded file: filename='%s', size=%d", f.filename, f.size or 0)

    if not uploaded_files:
        log.warning("Folder import: no files received")
        raise HTTPException(400, "未上传任何文件")

    # 找 SKILL.md
    skill_md_file = None
    other_files: list[tuple[str, UploadFile]] = []
    for f in uploaded_files:
        fname = (f.filename or "").replace("\\", "/")
        base = fname.rsplit("/", 1)[-1] if "/" in fname else fname
        if base == "SKILL.md":
            skill_md_file = f
        else:
            other_files.append((fname, f))

    if not skill_md_file:
        log.warning("Folder import: SKILL.md not found among %d files", len(uploaded_files))
        raise HTTPException(400, "所选文件夹不是有效的技能（未找到 SKILL.md）")
    log.info("Folder import: SKILL.md found, other_files=%d", len(other_files))

    raw = await skill_md_file.read()
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "文件编码错误，请上传 UTF-8 编码的 SKILL.md")

    fm, _body = _parse_frontmatter(content)
    desc = (fm.get("description") or "").strip() if isinstance(fm, dict) else ""
    if not desc:
        raise HTTPException(400, "所选文件夹不是有效的技能（请检查 SKILL.md 的 description）")

    # 技能名取 folder_name，去除后缀和非法字符
    name = folder_name.replace(".skill", "").replace(".zip", "")
    name = re.sub(r"[^a-z0-9-]", "", name.lower()) if name else ""
    if not name or not NAME_RE.match(name):
        # 回退：从 SKILL.md 文件名提取
        raw_name = (skill_md_file.filename or "").replace("\\", "/").rsplit("/", 1)[-1] if "/" in (skill_md_file.filename or "") else (skill_md_file.filename or "skill")
        raw_name = raw_name.replace(".md", "").replace(".skill", "")
        name = re.sub(r"[^a-z0-9-]", "", raw_name.lower()) or "imported-skill"

    target = skills_dir / name
    existing_skill = None
    if project_id is None:
        rows = await db.execute(select(Skill).where(Skill.name == name))
        existing_skill = rows.scalar_one_or_none()
    if existing_skill and existing_skill.deleted_at is None:
        raise HTTPException(409, f"技能「{name}」已存在，请使用更新功能")
    if target.exists():
        if existing_skill and existing_skill.deleted_at is not None:
            shutil.rmtree(target)
        else:
            raise HTTPException(409, f"技能「{name}」已存在")
    target.mkdir(parents=True)

    # 写入 SKILL.md
    (target / "SKILL.md").write_text(content, encoding="utf-8")

    # 写入其他文件
    for rel_path, f in other_files:
        clean_path = rel_path.replace("\\", "/")
        parts = clean_path.split("/")
        # Strip leading folder name if it matches the skill name
        if len(parts) > 1 and parts[0].lower().replace(".skill", "") == name:
            rel = "/".join(parts[1:])
        else:
            rel = clean_path
        if rel.rsplit("/", 1)[-1] == "SKILL.md" or rel == "SKILL.md":
            continue
        file_target = target / rel
        file_target.parent.mkdir(parents=True, exist_ok=True)
        file_data = await f.read()
        file_target.write_bytes(file_data)

    # 写入 DB：软删除记录复用，避免唯一索引阻止重新上传同名技能。
    if project_id is None:
        if existing_skill:
            existing_skill.description = desc
            existing_skill.type = 'custom'
            existing_skill.invoke_method = 'command'
            existing_skill.enabled = True
            existing_skill.deleted_at = None
        else:
            db.add(Skill(
                name=name,
                description=desc,
                type='custom',
                invoke_method='command',
                enabled=True,
            ))
        await db.commit()

    return {"name": name, "description": desc, "valid": True}


# ---- 更新技能文件（保留目录结构，同名校验） ----


@router.post("/{name}/update-files", response_model=SkillDetail)
async def update_skill_files(
    name: str,
    folder_name: str = Form(""),
    files: list[UploadFile] = File(...),
    project_id: int | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    """更新已有技能的文件（保留目录结构）。仅允许更新同名技能，名称不匹配则拒绝。"""
    if not NAME_RE.match(name):
        raise HTTPException(404, "未找到该技能")

    skill = None
    if project_id is None:
        stmt = select(Skill).where(Skill.name == name, Skill.deleted_at.is_(None))
        rows = await db.execute(stmt)
        skill = rows.scalar_one_or_none()
        if skill is None:
            raise HTTPException(404, "未找到该技能")

    skills_dir = await _skills_directory(project_id, db, current_user)
    skill_dir = skills_dir / name
    if skill_dir.exists() and not skill_dir.is_dir():
        raise HTTPException(409, "技能磁盘路径不是目录，无法更新")

    if not files:
        raise HTTPException(400, "未上传任何文件")

    expected_folder_name = re.sub(r"[^a-z0-9-]", "", (folder_name or "").strip().lower()) if folder_name else ""
    if expected_folder_name and expected_folder_name != name:
        raise HTTPException(400, f"技能名称不匹配：上传的文件夹是「{expected_folder_name}」，目标是「{name}」，不允许更新为不同名称的技能")

    # 找 SKILL.md
    skill_md_file = None
    other_files: list[tuple[str, UploadFile]] = []
    for f in files:
        fname = (f.filename or "").replace("\\", "/")
        base = fname.rsplit("/", 1)[-1] if "/" in fname else fname
        if base == "SKILL.md":
            skill_md_file = f
        else:
            other_files.append((fname, f))

    if not skill_md_file:
        raise HTTPException(400, "所选文件夹不是有效的技能（未找到 SKILL.md）")

    raw = await skill_md_file.read()
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "文件编码错误，请上传 UTF-8 编码的 SKILL.md")

    fm, _body = _parse_frontmatter(content)
    desc = (fm.get("description") or "").strip() if isinstance(fm, dict) else ""
    if not desc:
        raise HTTPException(400, "SKILL.md 的 description 不能为空")

    # 同名校验：从 frontmatter 读取 name，必须与 URL 中的 name 一致
    fm_name = (fm.get("name") or "").strip() if isinstance(fm, dict) else ""
    if fm_name and fm_name != name:
        raise HTTPException(400, f"技能名称不匹配：上传的是「{fm_name}」，目标是「{name}」，不允许更新为不同名称的技能")

    skill_dir.mkdir(parents=True, exist_ok=True)

    # 写入 SKILL.md
    (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")

    # 写入其他文件（保留目录结构）
    for rel_path, f in other_files:
        clean_path = rel_path.replace("\\", "/")
        parts = clean_path.split("/")
        # Strip leading folder name if it matches the skill name
        if len(parts) > 1 and parts[0].lower().replace(".skill", "") == name:
            rel = "/".join(parts[1:])
        else:
            rel = clean_path
        if rel.rsplit("/", 1)[-1] == "SKILL.md" or rel == "SKILL.md":
            continue
        file_target = skill_dir / rel
        file_target.parent.mkdir(parents=True, exist_ok=True)
        file_data = await f.read()
        file_target.write_bytes(file_data)

    # 旧版全局技能仍同步索引；项目技能以各自文件系统为准。
    if skill is not None:
        skill.description = desc
        await db.commit()

    updated = parse_skill(skill_dir / "SKILL.md")
    return SkillDetail(
        name=updated.name, description=updated.description,
        prompt_version=updated.prompt_version, valid=updated.valid,
        error=updated.error, body=updated.body, source_path=updated.source_path,
        raw=_read_raw(name, skills_dir),
    )


# ---- 启动时种子函数 ----

async def seed_skills_from_filesystem(db: AsyncSession) -> None:
    """扫描 ``workspace/skills/*/SKILL.md``（含 .disabled），
    将尚未在 DB 中的技能插入 ``skills`` 表。

    幂等：已存在的 name 不会重复插入。
    在应用启动时由 ``main.py`` 的 ``lifespan`` 调用。
    """
    skills_dir = settings.skills_dir
    if not skills_dir.is_dir():
        log.info("skills_dir %s 不存在，跳过 seed", skills_dir)
        return

    # 收集 DB 中已有的 name
    stmt = select(Skill.name)
    rows = await db.execute(stmt)
    existing: set[str] = {row[0] for row in rows}

    count = 0
    for skill_md in skills_dir.glob("*/SKILL.md"):
        name = skill_md.parent.name
        if name in existing:
            continue
        s = parse_skill(skill_md)
        db.add(Skill(
            name=s.name,
            description=s.description,
            type='custom',
            invoke_method='command',
            enabled=True,
        ))
        count += 1

    for skill_md in skills_dir.glob("*/SKILL.md.disabled"):
        name = skill_md.parent.name
        if name in existing:
            continue
        s = parse_skill(skill_md)
        db.add(Skill(
            name=s.name,
            description=s.description,
            type='custom',
            invoke_method='command',
            enabled=False,
        ))
        count += 1

    await db.commit()
    if count:
        log.info("seed_skills_from_filesystem: 插入了 %d 条新技能记录", count)
