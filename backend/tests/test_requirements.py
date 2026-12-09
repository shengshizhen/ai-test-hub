"""Task 6：需求 CRUD API 端到端测试。

覆盖端点：
  - POST   /api/projects/{pid}/requirements              创建
  - GET    /api/projects/{pid}/requirements              列表
  - GET    /api/projects/{pid}/requirements/stats        统计
  - GET    /api/projects/{pid}/requirements/{rid}        详情
  - PATCH  /api/projects/{pid}/requirements/{rid}        部分更新
  - DELETE /api/projects/{pid}/requirements/{rid}        删除
  - GET    /api/projects/stats                           全局统计

鉴权模型：所有 requirement 端点统一 ``require_project_member()``；
         非成员 / 跨项目 / 项目不存在 → 403「禁止访问」。
"""
import re

import pytest

from app.config import settings
from app.services.teamcycle_client import (
    TeamCycleBadGateway,
    TeamCycleRequirementPage,
    TeamCycleUnavailable,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def isolated_requirement_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")


_FORBIDDEN = "禁止访问"

_TEAMCYCLE_PROJECT = {
    "id": 596,
    "projectName": "自动化测试平台",
    "projectKey": "ATP",
    "manager": "王经理",
    "managerId": 88,
    "createName": "创建人",
    "createLoginName": "creator",
    "description": "TeamCycle 项目",
    "business": "质量平台",
    "department": "研发部",
    "templateId": 12,
    "isQa": True,
    "createTime": "2026-07-01 09:30:00",
}
_TEAMCYCLE_REQUIREMENT = {
    "id": 26606,
    "projectId": 596,
    "versionId": 7001,
    "requirementTitle": "支持 TeamCycle 需求同步",
    "requirementState": "communicating",
    "projectName": "自动化测试平台",
    "manager": "李需求",
    "customCols": {"负责人": "郑鑫鑫", "测试负责人": "徐垚"},
    "statusName": "需求沟通中",
}


class _FakeTeamCycle:
    def __init__(self, requirements=None, requirement_error=None):
        self.requirements = list(requirements or [])
        self.requirement_error = requirement_error
        self.requirement_call_project_id = None
        self.requirement_call_page = None

    async def list_projects(self):
        return [_TEAMCYCLE_PROJECT]

    async def list_requirements(self, project_id, *, page, page_size=10):
        self.requirement_call_project_id = project_id
        self.requirement_call_page = (page, page_size)
        if self.requirement_error is not None:
            raise self.requirement_error
        return TeamCycleRequirementPage(
            records=self.requirements,
            total=708 if self.requirements else 0,
        )


def _override_teamcycle(fake):
    from app.main import app
    from app.routers.projects import get_teamcycle_client

    app.dependency_overrides[get_teamcycle_client] = lambda: fake

# ── helpers ──────────────────────────────────────────────────────────


async def _login(client, username="owner", password="secret123"):
    """注册 + 登录；cookie 保留在 client.cookies。"""
    r = await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert r.status_code == 200, r.text
    return client


async def _create_project(client, name="测试项目"):
    """以当前登录用户创建项目，返回 pid。"""
    r = await client.post("/api/projects", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _add_member_via_api(client, pid: int, username: str, password="secret123"):
    """注册用户并以 owner 身份将其加为成员（通过 POST members 端点）。"""
    # 注册目标用户
    r = await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )
    assert r.status_code in (200, 201, 409), r.text
    # owner 加成员（当前 client 为 owner）
    r = await client.post(
        f"/api/projects/{pid}/members", json={"username": username}
    )
    assert r.status_code == 201, r.text


async def _login_as(client, username: str, password="secret123"):
    """切换登录用户。"""
    r = await client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert r.status_code == 200, r.text
    return client


async def _create_req(client, pid: int, title="测试需求", **kwargs):
    """快捷创建需求，返回 response。"""
    payload = {"title": title, **kwargs}
    r = await client.post(
        f"/api/projects/{pid}/requirements", json=payload
    )
    return r


async def _sync_teamcycle_project(client, fake) -> int:
    _override_teamcycle(fake)
    response = await client.get("/api/projects")
    assert response.status_code == 200, response.text
    assert len(response.json()) == 1
    return response.json()[0]["id"]


async def test_teamcycle_requirement_list_uses_external_project_id(client):
    await _login(client, "tc_req_reader")
    fake = _FakeTeamCycle([_TEAMCYCLE_REQUIREMENT])
    pid = await _sync_teamcycle_project(client, fake)

    response = await client.get(f"/api/projects/{pid}/requirements")

    assert response.status_code == 200, response.text
    assert fake.requirement_call_project_id == 596
    assert fake.requirement_call_page == (1, 10)
    assert response.json()["total"] == 708
    assert response.json()["page"] == 1
    assert response.json()["page_size"] == 10
    assert response.json()["total_pages"] == 71
    assert len(response.json()["records"]) == 1
    body = response.json()["records"][0]
    assert body.get("source") == "teamcycle"
    assert body["teamcycle_requirement_id"] == 26606
    assert body["teamcycle_project_id"] == 596
    assert body["version_id"] == 7001
    assert body["requirement_state"] == "communicating"
    assert body["status_name"] == "需求沟通中"
    assert body["project_name"] == "自动化测试平台"
    assert body["manager"] == "郑鑫鑫"
    assert body["test_manager"] == "徐垚"

    stats = await client.get(f"/api/projects/{pid}/requirements/stats")
    assert stats.status_code == 200, stats.text
    assert stats.json() == {"total": 1, "by_status": {"需求沟通中": 1}}
    project_stats = await client.get("/api/projects/stats")
    assert project_stats.status_code == 200, project_stats.text
    assert project_stats.json()["total_projects"] == 1
    assert project_stats.json()["active_projects"] == 1
    assert project_stats.json()["total_testcases"] == 1


async def test_workflow_directories_use_external_ids_only_for_teamcycle_records(
    tmp_path, monkeypatch,
):
    from datetime import date

    from app.db.models import (
        Pipeline,
        PipelineRun,
        Project,
        Requirement,
        WorkflowNodeRun,
    )
    from app.services import requirement_workflow_service as workflow_service

    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")
    project = Project(
        id=7,
        name="自动化测试平台",
        source="teamcycle",
        external_project_id="68",
    )
    requirement = Requirement(
        id=9,
        project_id=project.id,
        title="支持 TeamCycle 需求同步",
        create_date=date(2026, 7, 24),
        source="teamcycle",
        external_project_id="68",
        external_requirement_id="26606",
    )

    assert workflow_service.project_directory_for(project) == "68-自动化测试平台"
    assert workflow_service.requirement_directory_for(project, requirement) == (
        "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步"
    )
    roots = workflow_service.ensure_requirement_flow_directories(
        project, requirement
    )
    assert roots == {
        "input": "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/input",
        "output": "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/output",
    }
    assert (settings.workspace_dir / roots["input"]).is_dir()
    assert (settings.workspace_dir / roots["output"]).is_dir()
    legacy_reports = [
        settings.workspace_dir
        / f"68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/output/{node_id}/历史报告.md"
        for node_id in ("n2", "n4")
    ]
    for legacy_report in legacy_reports:
        legacy_report.parent.mkdir(parents=True)
        legacy_report.write_text(
            f"保留历史产物：{legacy_report.parent.name}",
            encoding="utf-8",
        )
    pipeline = Pipeline(
        id=12,
        project_id=project.id,
        name="外部工作流",
        graph={
            "nodes": [
                {"id": "n4", "type": "plan-design"},
                {"id": "n2", "type": "requirement-analysis"},
            ],
            "edges": [{"source": "n2", "target": "n4"}],
        },
    )
    assert workflow_service.ensure_bound_pipeline_node_directories(
        project, requirement, pipeline
    ) == [
        "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/output/1-需求分析",
        "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/output/2-方案设计",
    ]
    for legacy_report in legacy_reports:
        assert legacy_report.read_text(encoding="utf-8") == (
            f"保留历史产物：{legacy_report.parent.name}"
        )
    empty_pipeline = Pipeline(
        id=13,
        project_id=project.id,
        name="空工作流",
        graph={"nodes": [], "edges": []},
    )
    assert workflow_service.ensure_bound_pipeline_node_directories(
        project,
        requirement,
        empty_pipeline,
    ) == []
    teamcycle_run = PipelineRun(id=21)
    teamcycle_node = WorkflowNodeRun(
        node_id="n4",
        node_name="方案设计",
        node_type="plan-design",
        position=1,
        status="locked",
        source_refs=[],
        raw_output="",
        report_content="",
    )
    assert workflow_service.workflow_node_directory_for(
        project,
        requirement,
        run=teamcycle_run,
        node=teamcycle_node,
    ) == "68-自动化测试平台/tasks/26606-支持-TeamCycle-需求同步/output/2-方案设计"

    local_project = Project(id=8, name="本地项目", source="local")
    local_requirement = Requirement(
        id=10,
        project_id=local_project.id,
        title="本地需求",
        create_date=date(2026, 7, 24),
        source="local",
    )
    assert workflow_service.requirement_directory_for(
        local_project, local_requirement
    ) == "8-本地项目/tasks/10-本地需求"
    assert workflow_service.ensure_bound_pipeline_node_directories(
        local_project,
        local_requirement,
        pipeline,
    ) == [
        "8-本地项目/tasks/10-本地需求/output/1-需求分析",
        "8-本地项目/tasks/10-本地需求/output/2-方案设计",
    ]
    local_run = PipelineRun(id=22)
    local_node = WorkflowNodeRun(
        node_id="analyze",
        node_name="需求分析",
        node_type="requirement-analysis",
        position=0,
        status="locked",
        source_refs=[],
        raw_output="",
        report_content="",
    )
    assert workflow_service.workflow_node_directory_for(
        local_project,
        local_requirement,
        run=local_run,
        node=local_node,
    ) == (
        "8-本地项目/tasks/10-本地需求/output/1-需求分析"
    )


async def test_teamcycle_pipeline_bind_rejects_cyclic_workflow(
    client,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")
    await _login(client, "tc_cycle_bind")
    pid = await _sync_teamcycle_project(
        client,
        _FakeTeamCycle([_TEAMCYCLE_REQUIREMENT]),
    )
    requirements = await client.get(f"/api/projects/{pid}/requirements")
    assert requirements.status_code == 200, requirements.text
    requirement_id = requirements.json()["records"][0]["id"]
    pipeline = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={
            "name": "环形工作流",
            "graph": {
                "nodes": [
                    {"id": "c1", "type": "requirement-analysis"},
                    {"id": "c2", "type": "plan-design"},
                ],
                "edges": [
                    {"id": "e1", "source": "c1", "target": "c2"},
                    {"id": "e2", "source": "c2", "target": "c1"},
                ],
            },
        },
    )
    assert pipeline.status_code == 201, pipeline.text

    response = await client.put(
        f"/api/projects/{pid}/requirements/{requirement_id}/pipeline",
        json={"pipeline_id": pipeline.json()["id"]},
    )

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "工作流节点存在环，无法执行"


async def test_teamcycle_requirement_list_returns_null_for_unassigned_version(client):
    await _login(client, "tc_unassigned_version")
    unassigned = {
        **_TEAMCYCLE_REQUIREMENT,
        "id": 26262,
        "versionId": -1,
        "requirementTitle": "未分配版本需求",
    }
    pid = await _sync_teamcycle_project(client, _FakeTeamCycle([unassigned]))

    response = await client.get(
        f"/api/projects/{pid}/requirements?page=1&page_size=10"
    )

    assert response.status_code == 200, response.text
    assert response.json()["records"][0]["version_id"] is None


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (TeamCycleUnavailable("unavailable"), 503),
        (TeamCycleBadGateway("invalid upstream"), 502),
    ],
)
async def test_teamcycle_requirement_errors_are_mapped(client, error, expected_status):
    await _login(client, f"tc_error_{expected_status}")
    fake = _FakeTeamCycle(requirement_error=error)
    pid = await _sync_teamcycle_project(client, fake)

    response = await client.get(f"/api/projects/{pid}/requirements")

    assert response.status_code == expected_status


async def test_invalid_teamcycle_requirement_rows_return_bad_gateway(client):
    await _login(client, "tc_invalid_rows")
    fake = _FakeTeamCycle([{"id": 26606}])
    pid = await _sync_teamcycle_project(client, fake)

    response = await client.get(f"/api/projects/{pid}/requirements")

    assert response.status_code == 502


async def test_requirement_sync_conflict_is_service_unavailable(monkeypatch):
    from types import SimpleNamespace

    from fastapi import HTTPException

    from app.routers import requirements
    from app.services.teamcycle_sync import TeamCycleSyncConflict

    async def raise_conflict(*_args):
        raise TeamCycleSyncConflict(
            "TeamCycle 同步事务冲突，请稍后重试"
        )

    monkeypatch.setattr(
        requirements.teamcycle_sync, "sync_requirements", raise_conflict
    )
    caught = None
    try:
        await requirements._refresh_teamcycle_requirements(
            object(),
            SimpleNamespace(external_project_id="596"),
            _FakeTeamCycle([_TEAMCYCLE_REQUIREMENT]),
        )
    except Exception as exc:
        caught = exc

    assert isinstance(caught, HTTPException)
    assert caught.status_code == 503
    assert caught.detail == "TeamCycle 同步事务冲突，请稍后重试"


async def test_teamcycle_requirement_business_mutations_are_read_only(
    client, monkeypatch, tmp_path
):
    from app.config import settings
    from app.agent.tools.paths import resolve_workspace_path
    from sqlalchemy.ext.asyncio import AsyncSession

    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")

    await _login(client, "tc_req_mutation")
    fake = _FakeTeamCycle([_TEAMCYCLE_REQUIREMENT])
    pid = await _sync_teamcycle_project(client, fake)
    listed = await client.get(f"/api/projects/{pid}/requirements")
    assert listed.status_code == 200, listed.text
    assert len(listed.json()["records"]) == 1
    rid = listed.json()["records"][0]["id"]

    assert (
        await client.post(
            f"/api/projects/{pid}/requirements", json={"title": "不可创建"}
        )
    ).status_code == 409
    assert (
        await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"title": "不可修改"},
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/projects/{pid}/requirements/{rid}")
    ).status_code == 409
    first_upload = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/material/upload",
        files={"file": ("requirement.md", b"# first", "text/markdown")},
    )
    assert first_upload.status_code == 201, first_upload.text
    first_path = first_upload.json()["path"]
    assert resolve_workspace_path(settings.workspace_dir, first_path).is_file()

    replacement = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/material/upload",
        files={"file": ("replacement.txt", b"second", "text/plain")},
    )
    assert replacement.status_code == 201, replacement.text
    assert replacement.json()["path"].endswith("/replacement.txt")
    assert not resolve_workspace_path(settings.workspace_dir, first_path).exists()

    detail = await client.get(f"/api/projects/{pid}/requirements/{rid}")
    assert detail.json()["prd_filename"] == replacement.json()["path"]

    unsupported = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/material/upload",
        files={"file": ("archive.zip", b"zip", "application/zip")},
    )
    assert unsupported.status_code == 400

    replacement_path = resolve_workspace_path(
        settings.workspace_dir, replacement.json()["path"]
    )

    async def fail_commit(_session):
        raise RuntimeError("commit failed")

    monkeypatch.setattr(AsyncSession, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="commit failed"):
        await client.post(
            f"/api/projects/{pid}/requirements/{rid}/material/upload",
            files={"file": ("replacement.txt", b"third", "text/plain")},
        )
    assert replacement_path.read_bytes() == b"second"


# ══════════════════════════════════════════════════════════════════════
# TestCreateRequirement
# ══════════════════════════════════════════════════════════════════════


class TestCreateRequirement:
    """POST /api/projects/{pid}/requirements"""

    async def test_create_ok(self, client):
        """正常创建：返回 201 + display_id 格式 RZ-XXXXX。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "登录页面重构"},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["title"] == "登录页面重构"
        assert body.get("source") == "local"
        assert body["project_id"] == pid
        assert body["priority"] == "中"
        assert body["status"] == "待处理"
        assert body["manager"] == ""
        assert re.match(r"^RZ-\d{5}$", body["display_id"]), (
            f"display_id 格式应为 RZ-XXXXX，实际: {body['display_id']}"
        )
        assert "create_date" in body

    async def test_create_mapped_workspace_directory(self, client, tmp_path, monkeypatch):
        workspace = tmp_path / "workspace"
        monkeypatch.setattr(settings, "workspace_dir", workspace)
        await _login(client, "workspace_owner")
        pid = await _create_project(client, "交付平台")

        response = await _create_req(client, pid, "邮件 / 触发器")

        assert response.status_code == 201, response.text
        body = response.json()
        expected = workspace / f"{pid}-交付平台" / "tasks" / f"{body['id']}-邮件-触发器"
        assert expected.is_dir()

    async def test_create_refreshes_database_defaults_before_directory_mapping(self, client, monkeypatch):
        from app.services import requirement_repository

        original_create = requirement_repository.create_requirement

        async def create_with_unloaded_date(db, *args, **kwargs):
            requirement = await original_create(db, *args, **kwargs)
            db.expire(requirement, ["create_date"])
            return requirement

        monkeypatch.setattr(requirement_repository, "create_requirement", create_with_unloaded_date)
        await _login(client, "mysql_defaults_owner")
        pid = await _create_project(client, "MySQL 默认值")

        response = await _create_req(client, pid, "刷新创建日期")

        assert response.status_code == 201, response.text
        assert response.json()["create_date"]

    async def test_create_rolls_back_when_workspace_directory_fails(self, client, monkeypatch):
        from app.db import session as dbs
        from app.db.models import Requirement
        from sqlalchemy import select

        await _login(client, "requirement_workspace_failure")
        pid = await _create_project(client, "交付平台")
        monkeypatch.setattr(
            "app.services.requirement_workflow_service.ensure_requirement_directory",
            lambda _project, _requirement: (_ for _ in ()).throw(OSError("disk unavailable")),
        )

        response = await _create_req(client, pid, "不应保留")

        assert response.status_code == 400
        async with dbs.SessionLocal() as db:
            requirement = await db.scalar(select(Requirement).where(
                Requirement.project_id == pid, Requirement.title == "不应保留"
            ))
            assert requirement is None

    async def test_create_with_all_fields(self, client):
        """创建时指定所有可选字段。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "完整字段需求",
                "priority": "高",
                "status": "测试中",
                "manager": "张三",
            },
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["priority"] == "高"
        assert body["status"] == "测试中"
        assert body["manager"] == "张三"
        assert body["type"] == "功能需求"
        assert body["prd_filename"] is None
        assert body["commit_id"] is None

    async def test_create_function_requirement_requires_prd_filename(self, client):
        """功能需求：必须携带 PRD 文档文件名。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "功能需求",
                "type": "功能需求",
                "prd_filename": "login-prd.docx",
            },
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["type"] == "功能需求"
        assert body["prd_filename"] == "login-prd.docx"
        assert body["commit_id"] is None

    async def test_upload_prd_stores_file_in_requirement_workspace(self, client):
        await _login(client, "prd_upload")
        pid = await _create_project(client)
        created = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "上传 PRD", "type": "功能需求", "prd_filename": "spec.docx"},
        )
        assert created.status_code == 201, created.text

        response = await client.post(
            f"/api/projects/{pid}/requirements/{created.json()['id']}/material/upload",
            files={"file": ("spec.docx", b"document bytes", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )

        assert response.status_code == 201, response.text
        assert response.json()["path"].endswith(
            "/tasks/%s-上传-PRD/input/spec.docx" % created.json()["id"]
        )
        detail = await client.get(
            f"/api/projects/{pid}/requirements/{created.json()['id']}"
        )
        assert detail.json()["prd_filename"] == response.json()["path"]

    async def test_resolve_requirement_prd_material_supports_legacy_filename(
        self, client
    ):
        """历史数据只存文件名时，执行材料仍解析到需求专属目录。"""
        from app.config import settings
        from app.routers.requirements import _resolve_requirement_prd_material

        await _login(client, "legacy_prd_material")
        pid = await _create_project(client)
        created = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "历史 PRD",
                "type": "功能需求",
                "prd_filename": "legacy-spec.docx",
            },
        )
        assert created.status_code == 201, created.text
        rid = created.json()["id"]

        rel_path = f"projects/{pid}/requirements/{rid}/legacy-spec.docx"
        full_path = settings.workspace_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(b"legacy document")

        resolved = _resolve_requirement_prd_material(
            project_id=pid,
            requirement_id=rid,
            prd_filename="legacy-spec.docx",
        )

        assert resolved == rel_path

    async def test_build_requirement_workflow_content_includes_docx_text(self):
        """需求流水线首节点输入必须包含已上传 DOCX 的实际正文。"""
        from docx import Document

        from app.config import settings
        from app.routers.requirements import _build_requirement_workflow_content

        rel_path = "projects/7/requirements/9/mail-trigger.docx"
        full_path = settings.workspace_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        document = Document()
        document.add_paragraph("邮件主题命中关键字后启动任务流 Agent")
        document.save(full_path)

        content = _build_requirement_workflow_content(
            material_type="prd",
            material_value=rel_path,
        )

        assert rel_path in content
        assert "邮件主题命中关键字后启动任务流 Agent" in content

    async def test_create_function_requirement_without_prd_rejected(self, client):
        """功能需求缺少 PRD 文档 → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "功能需求", "type": "功能需求"},
        )
        assert r.status_code == 422, r.text

    async def test_create_api_requirement_requires_commit_id(self, client):
        """接口需求：必须携带 commit ID 文本。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={
                "title": "接口需求",
                "type": "接口需求",
                "commit_id": "abc123def456",
                "prd_filename": "ignored.docx",
            },
        )
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["type"] == "接口需求"
        assert body["commit_id"] == "abc123def456"
        assert body["prd_filename"] is None

    async def test_create_api_requirement_without_commit_id_rejected(self, client):
        """接口需求缺少 commit ID → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "接口需求", "type": "接口需求"},
        )
        assert r.status_code == 422, r.text

    async def test_title_empty_400(self, client):
        """title 空字符串 → 400。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": ""},
        )
        assert r.status_code == 422, r.text  # pydantic min_length=1

    async def test_title_missing_400(self, client):
        """缺少 title → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={},
        )
        assert r.status_code == 422, r.text

    async def test_illegal_priority_400(self, client):
        """非法 priority → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "t", "priority": "紧急"},
        )
        assert r.status_code == 422, r.text

    async def test_illegal_status_400(self, client):
        """非法 status → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "t", "status": "已废弃"},
        )
        assert r.status_code == 422, r.text

    async def test_illegal_type_400(self, client):
        """非法 type → 422。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "t", "type": "其它需求"},
        )
        assert r.status_code == 422, r.text

    async def test_non_member_403(self, client):
        """非成员尝试创建 → 403「禁止访问」。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        # 注册 outsider 并登录
        r = await client.post(
            "/api/auth/register",
            json={"username": "outsider", "password": "secret123"},
        )
        await _login_as(client, "outsider")
        r = await client.post(
            f"/api/projects/{pid}/requirements",
            json={"title": "渗透测试"},
        )
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN

    async def test_project_not_exists_403(self, client):
        """不存在项目 → 403（抗枚举）。"""
        await _login(client, "owner")
        r = await client.post(
            "/api/projects/999999/requirements",
            json={"title": "探测"},
        )
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN


# ══════════════════════════════════════════════════════════════════════
# TestListRequirements
# ══════════════════════════════════════════════════════════════════════


class TestListRequirements:
    """GET /api/projects/{pid}/requirements"""

    async def test_local_requirements_return_paginated_envelope(self, client):
        await _login(client, "local_page_owner")
        pid = await _create_project(client)
        for index in range(12):
            created = await _create_req(client, pid, f"分页需求{index + 1}")
            assert created.status_code == 201

        first = await client.get(
            f"/api/projects/{pid}/requirements",
            params={"page": 1, "page_size": 10},
        )
        second = await client.get(
            f"/api/projects/{pid}/requirements",
            params={"page": 2, "page_size": 10},
        )

        assert first.status_code == 200, first.text
        assert len(first.json()["records"]) == 10
        assert first.json()["total"] == 12
        assert first.json()["total_pages"] == 2
        assert len(second.json()["records"]) == 2
        assert second.json()["page"] == 2

    async def test_page_size_is_fixed_to_ten(self, client):
        await _login(client, "fixed_page_size_owner")
        pid = await _create_project(client)

        response = await client.get(
            f"/api/projects/{pid}/requirements",
            params={"page": 1, "page_size": 20},
        )

        assert response.status_code == 422

    async def test_list_all(self, client):
        """全量列表：返回创建的全部需求。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r1 = await _create_req(client, pid, "需求A")
        r2 = await _create_req(client, pid, "需求B")
        assert r1.status_code == 201
        assert r2.status_code == 201

        r = await client.get(f"/api/projects/{pid}/requirements")
        assert r.status_code == 200, r.text
        lst = r.json()["records"]
        assert len(lst) == 2
        titles = {item["title"] for item in lst}
        assert titles == {"需求A", "需求B"}
        for item in lst:
            assert re.match(r"^RZ-\d{5}$", item["display_id"])

    async def test_filter_by_status(self, client):
        """status 筛选：只返回匹配状态的需求。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        await _create_req(client, pid, "待处理项", status="待处理")
        await _create_req(client, pid, "测试中项", status="测试中")
        await _create_req(client, pid, "已完成项", status="已完成")

        # 筛选「测试中」
        r = await client.get(
            f"/api/projects/{pid}/requirements", params={"status": "测试中"}
        )
        assert r.status_code == 200, r.text
        lst = r.json()["records"]
        assert len(lst) == 1
        assert lst[0]["title"] == "测试中项"

    async def test_search_by_title(self, client):
        """title 模糊搜索。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        await _create_req(client, pid, "用户登录改造")
        await _create_req(client, pid, "订单导出功能")
        await _create_req(client, pid, "登录日志审计")

        r = await client.get(
            f"/api/projects/{pid}/requirements", params={"q": "登录"}
        )
        assert r.status_code == 200, r.text
        lst = r.json()["records"]
        assert len(lst) == 2
        titles = {item["title"] for item in lst}
        assert titles == {"用户登录改造", "登录日志审计"}

    async def test_empty_result(self, client):
        """空结果：无匹配时返回 []。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        await _create_req(client, pid, "某项需求")

        r = await client.get(
            f"/api/projects/{pid}/requirements", params={"q": "不存在的关键词xyz"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["records"] == []
        assert r.json()["total"] == 0

    async def test_empty_project(self, client):
        """项目无需求时返回 []。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.get(f"/api/projects/{pid}/requirements")
        assert r.status_code == 200, r.text
        assert r.json()["records"] == []
        assert r.json()["total"] == 0

    async def test_non_member_403(self, client):
        """非成员 → 403「禁止访问」。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        # 注册 outsider 并登录
        await client.post(
            "/api/auth/register",
            json={"username": "outsider2", "password": "secret123"},
        )
        await _login_as(client, "outsider2")
        r = await client.get(f"/api/projects/{pid}/requirements")
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN


# ══════════════════════════════════════════════════════════════════════
# TestGetRequirement
# ══════════════════════════════════════════════════════════════════════


class TestGetRequirement:
    """GET /api/projects/{pid}/requirements/{rid}"""

    async def test_get_ok(self, client):
        """正常获取需求详情。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r_create = await _create_req(client, pid, "目标需求")
        rid = r_create.json()["id"]

        r = await client.get(f"/api/projects/{pid}/requirements/{rid}")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["id"] == rid
        assert body["title"] == "目标需求"
        assert body["project_id"] == pid
        assert re.match(r"^RZ-\d{5}$", body["display_id"])

    async def test_rid_not_found_404(self, client):
        """rid 不存在 → 404（已验证成员身份后）。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.get(f"/api/projects/{pid}/requirements/999999")
        assert r.status_code == 404, r.text
        assert r.json()["detail"] == "需求不存在或已被删除"

    async def test_non_member_403(self, client):
        """非成员 → 403。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r_create = await _create_req(client, pid, "靶需求")
        rid = r_create.json()["id"]
        # 注册 outsider 并登录
        await client.post(
            "/api/auth/register",
            json={"username": "outsider3", "password": "secret123"},
        )
        await _login_as(client, "outsider3")
        r = await client.get(f"/api/projects/{pid}/requirements/{rid}")
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN

    async def test_wrong_project_rid_404(self, client):
        """跨项目用正确的 rid（但 rid 在另一项目）→ 404（双重校验 project_id+rid）。"""
        await _login(client, "owner")
        pid1 = await _create_project(client, "项目1")
        r_create = await _create_req(client, pid1, "P1需求")
        rid1 = r_create.json()["id"]

        # 建项目 2（同一 owner）
        pid2 = await _create_project(client, "项目2")

        # 用 pid2 的 URL 访问 rid1（属于 pid1）→ 404
        r = await client.get(f"/api/projects/{pid2}/requirements/{rid1}")
        assert r.status_code == 404, r.text


# ══════════════════════════════════════════════════════════════════════
# TestUpdateRequirement
# ══════════════════════════════════════════════════════════════════════


class TestUpdateRequirement:
    """PATCH /api/projects/{pid}/requirements/{rid}"""

    async def _setup(self, client):
        """创建 owner + 项目 + 需求，返回 (pid, rid)。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await _create_req(client, pid, "原始标题")
        return pid, r.json()["id"]

    async def test_partial_update_title(self, client):
        """只更新 title。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"title": "新标题"},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["title"] == "新标题"
        # 其他字段不变
        assert body["priority"] == "中"
        assert body["status"] == "待处理"

    async def test_partial_update_priority(self, client):
        """只更新 priority。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"priority": "低"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["priority"] == "低"

    async def test_partial_update_status(self, client):
        """只更新 status。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"status": "已完成"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "已完成"

    async def test_partial_update_manager(self, client):
        """只更新 manager。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"manager": "李四"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["manager"] == "李四"

    async def test_update_all_fields(self, client):
        """一次更新全部字段。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={
                "title": "全面改版",
                "priority": "高",
                "status": "测试中",
                "manager": "王五",
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["title"] == "全面改版"
        assert body["priority"] == "高"
        assert body["status"] == "测试中"
        assert body["manager"] == "王五"

    async def test_update_type_material_clears_irrelevant_field(self, client):
        """编辑类型材料：接口需求保存 commit ID，并清空 PRD 文件名。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        created = await _create_req(
            client,
            pid,
            "功能到接口",
            type="功能需求",
            prd_filename="old-prd.docx",
        )
        assert created.status_code == 201, created.text
        rid = created.json()["id"]

        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={
                "type": "接口需求",
                "commit_id": "ff00aa11",
                "prd_filename": "ignored.docx",
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["type"] == "接口需求"
        assert body["commit_id"] == "ff00aa11"
        assert body["prd_filename"] is None

    async def test_display_id_unchanged_after_update(self, client):
        """更新不改变 display_id（PK 不变）。"""
        pid, rid = await self._setup(client)
        r1 = await client.get(f"/api/projects/{pid}/requirements/{rid}")
        orig_display_id = r1.json()["display_id"]
        assert re.match(r"^RZ-\d{5}$", orig_display_id)

        # 更新
        await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"title": "改名后"},
        )
        r2 = await client.get(f"/api/projects/{pid}/requirements/{rid}")
        assert r2.json()["display_id"] == orig_display_id

    async def test_illegal_priority_400(self, client):
        """非法 priority → 422。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"priority": "urgent"},
        )
        assert r.status_code == 422, r.text

    async def test_illegal_status_400(self, client):
        """非法 status → 422。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"status": "in_progress"},
        )
        assert r.status_code == 422, r.text

    async def test_empty_title_400(self, client):
        """空 title → 422。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"title": ""},
        )
        assert r.status_code == 422, r.text

    async def test_nonexistent_rid_404(self, client):
        """不存在的 rid → 404。"""
        pid, rid = await self._setup(client)
        r = await client.patch(
            f"/api/projects/{pid}/requirements/999999",
            json={"title": "x"},
        )
        assert r.status_code == 404, r.text

    async def test_non_member_403(self, client):
        """非成员 → 403。"""
        pid, rid = await self._setup(client)
        await client.post(
            "/api/auth/register",
            json={"username": "outsider4", "password": "secret123"},
        )
        await _login_as(client, "outsider4")
        r = await client.patch(
            f"/api/projects/{pid}/requirements/{rid}",
            json={"title": "篡改"},
        )
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN


# ══════════════════════════════════════════════════════════════════════
# TestDeleteRequirement
# ══════════════════════════════════════════════════════════════════════


class TestDeleteRequirement:
    """DELETE /api/projects/{pid}/requirements/{rid}"""

    async def _setup(self, client):
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await _create_req(client, pid, "待删除需求")
        return pid, r.json()["id"]

    async def test_delete_ok(self, client):
        """正常删除：204 + 再次 GET 返回 404。"""
        pid, rid = await self._setup(client)
        r = await client.delete(f"/api/projects/{pid}/requirements/{rid}")
        assert r.status_code == 204, r.text

        # 再次获取验证已删除
        r2 = await client.get(f"/api/projects/{pid}/requirements/{rid}")
        assert r2.status_code == 404, r2.text

    async def test_delete_nonexistent_idempotent(self, client):
        """删除不存在的 rid → 204（幂等，不暴露存在性）。"""
        pid, rid = await self._setup(client)
        # 先删一次
        await client.delete(f"/api/projects/{pid}/requirements/{rid}")
        # 再删一次
        r = await client.delete(f"/api/projects/{pid}/requirements/{rid}")
        assert r.status_code == 204, r.text

    async def test_non_member_403(self, client):
        """非成员 → 403。"""
        pid, rid = await self._setup(client)
        await client.post(
            "/api/auth/register",
            json={"username": "outsider5", "password": "secret123"},
        )
        await _login_as(client, "outsider5")
        r = await client.delete(f"/api/projects/{pid}/requirements/{rid}")
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN


# ══════════════════════════════════════════════════════════════════════
# TestRequirementStats
# ══════════════════════════════════════════════════════════════════════


class TestRequirementStats:
    """GET /api/projects/{pid}/requirements/stats"""

    async def test_stats_accuracy(self, client):
        """各状态计数准确性。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        # 2 待处理 + 3 测试中 + 1 已完成 = 6 total
        await _create_req(client, pid, "A", status="待处理")
        await _create_req(client, pid, "B", status="待处理")
        await _create_req(client, pid, "C", status="测试中")
        await _create_req(client, pid, "D", status="测试中")
        await _create_req(client, pid, "E", status="测试中")
        await _create_req(client, pid, "F", status="已完成")

        r = await client.get(f"/api/projects/{pid}/requirements/stats")
        assert r.status_code == 200, r.text
        stats = r.json()
        assert stats["total"] == 6
        assert stats["pending"] == 2
        assert stats["testing"] == 3
        assert stats["completed"] == 1

    async def test_empty_project_stats(self, client):
        """空项目统计：全 0。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        r = await client.get(f"/api/projects/{pid}/requirements/stats")
        assert r.status_code == 200, r.text
        stats = r.json()
        assert stats == {"total": 0, "pending": 0, "testing": 0, "completed": 0}

    async def test_non_member_403(self, client):
        """非成员 → 403。"""
        await _login(client, "owner")
        pid = await _create_project(client)
        await client.post(
            "/api/auth/register",
            json={"username": "outsider6", "password": "secret123"},
        )
        await _login_as(client, "outsider6")
        r = await client.get(f"/api/projects/{pid}/requirements/stats")
        assert r.status_code == 403, r.text
        assert r.json()["detail"] == _FORBIDDEN


# ══════════════════════════════════════════════════════════════════════
# TestProjectStats
# ══════════════════════════════════════════════════════════════════════


class TestProjectStats:
    """GET /api/projects/stats（全局统计）"""

    async def test_global_stats(self, client):
        """Legacy local rows are excluded from TeamCycle business statistics."""
        await _login(client, "owner")
        pid1 = await _create_project(client, "项目A")
        pid2 = await _create_project(client, "项目B")
        # 在不同项目中创建需求
        await _create_req(client, pid1, "R1")
        await _create_req(client, pid1, "R2")
        await _create_req(client, pid2, "R3")

        r = await client.get("/api/projects/stats")
        assert r.status_code == 200, r.text
        stats = r.json()
        assert stats["total_projects"] == 0
        assert stats["active_projects"] == 0
        assert stats["total_testcases"] == 0
        assert stats["pending_defects"] == 0  # 预留字段

    async def test_global_stats_empty(self, client):
        """无项目时全局统计全 0。"""
        await _login(client, "owner")
        r = await client.get("/api/projects/stats")
        assert r.status_code == 200, r.text
        stats = r.json()
        assert stats == {
            "total_projects": 0,
            "active_projects": 0,
            "total_testcases": 0,
            "pending_defects": 0,
        }

    async def test_project_stats_requires_auth(self, client):
        """未登录 → 401。"""
        r = await client.get("/api/projects/stats")
        assert r.status_code == 401, r.text

    async def test_project_out_fields(self, client):
        """验证 ProjectOut 包含新字段 status/color/progress。"""
        await _login(client, "owner")
        r = await client.post("/api/projects", json={"name": "测字段"})
        assert r.status_code == 201, r.text
        project = r.json()
        assert "status" in project
        assert "color" in project
        assert "progress" in project
        assert project["status"] == "active"
        assert project["color"] == "#7c3aed"
        assert project["progress"] == 0


# ══════════════════════════════════════════════════════════════════════
# TestCascadeDelete
# ══════════════════════════════════════════════════════════════════════


class TestCascadeDelete:
    """删除项目 → requirements 级联清除。"""

    async def test_cascade_delete_requirements(self, client):
        """删除项目后，该项目的 requirements 也被级联清除。"""
        await _login(client, "owner")
        pid = await _create_project(client, "待删除项目")
        # 先创建几个需求
        r1 = await _create_req(client, pid, "需求1")
        r2 = await _create_req(client, pid, "需求2")
        assert r1.status_code == 201
        assert r2.status_code == 201
        rid1, rid2 = r1.json()["id"], r2.json()["id"]

        # 确认需求存在
        r = await client.get(f"/api/projects/{pid}/requirements")
        assert len(r.json()["records"]) == 2

        # 删除项目
        r_del = await client.delete(f"/api/projects/{pid}")
        assert r_del.status_code == 204, r_del.text

        # owner 重新登录（项目删除后 owner 不再是 member，访问原 pid 端点为 403）
        # 换用直接 DB 查询验证级联（绕过 403 鉴权）
        from app.db import session as dbs
        from app.db.models import Requirement
        from sqlalchemy import select

        async with dbs.SessionLocal() as db:
            result = await db.execute(
                select(Requirement).where(Requirement.id.in_([rid1, rid2]))
            )
            remaining = result.scalars().all()
        assert remaining == [], f"级联删除失败：仍残留 requirement ids={[r.id for r in remaining]}"

    async def test_cascade_other_project_unaffected(self, client):
        """删除项目 A 不影响项目 B 的 requirements。"""
        await _login(client, "owner")
        pid_a = await _create_project(client, "项目A")
        pid_b = await _create_project(client, "项目B")
        r_a = await _create_req(client, pid_a, "A的需求")
        r_b = await _create_req(client, pid_b, "B的需求")
        rid_a = r_a.json()["id"]
        rid_b = r_b.json()["id"]

        # 删除项目 A
        r = await client.delete(f"/api/projects/{pid_a}")
        assert r.status_code == 204, r.text

        # 验证：项目 B 的 requirement 仍在
        await _login_as(client, "owner")  # 重新登录（cookie 可能失效）
        r = await client.get(f"/api/projects/{pid_b}/requirements")
        assert r.status_code == 200, r.text
        lst = r.json()["records"]
        assert len(lst) == 1
        assert lst[0]["id"] == rid_b

        # 验证：项目 A 的 requirement 级联清除
        from app.db import session as dbs
        from app.db.models import Requirement
        from sqlalchemy import select

        async with dbs.SessionLocal() as db:
            result = await db.execute(
                select(Requirement).where(Requirement.id == rid_a)
            )
            remaining = result.scalars().all()
        assert remaining == []
