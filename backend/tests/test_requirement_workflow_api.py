import asyncio
from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from docx import Document
from sqlalchemy import select
from app.services.teamcycle_client import TeamCycleRequirementPage

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def isolated_requirement_workflow_workspace(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")


class _WorkflowTeamCycleClient:
    async def list_projects(self):
        return [{
            "id": 68,
            "projectName": "Workflow Project",
            "projectKey": "WF",
            "manager": "王经理",
            "managerId": 88,
            "createName": "创建人",
            "createLoginName": "creator",
            "description": "TeamCycle workflow project",
            "business": "质量平台",
            "department": "研发部",
            "templateId": 12,
            "isQa": True,
            "createTime": "2026-07-01 09:30:00",
        }]

    async def list_requirements(self, project_id, *, page, page_size=10):
        assert project_id == 68
        assert (page, page_size) == (1, 10)
        return TeamCycleRequirementPage(records=[{
            "id": 25743,
            "projectId": 68,
            "versionId": 7001,
            "requirementTitle": "外部工作流需求",
            "requirementState": "communicating",
            "projectName": "Workflow Project",
            "manager": "李需求",
            "statusName": "需求沟通中",
        }], total=1)


async def test_teamcycle_requirement_keeps_local_id_through_workflow_execution_and_report(
    client, monkeypatch, tmp_path,
):
    captured = {}
    tool_content = "# TeamCycle 工具产物\n\n节点目录必须稳定。"

    async def fake_execute_workflow(**kwargs):
        captured["content"] = kwargs["content"]
        captured["attachments"] = kwargs["attachments"]
        captured["write_base"] = kwargs["write_base"]
        tool_file = kwargs["write_base"] / "TeamCycle工具产物.md"
        tool_file.parent.mkdir(parents=True, exist_ok=True)
        tool_file.write_text(tool_content, encoding="utf-8")
        yield {
            "kind": "tool",
            "tool_name": "write",
            "tool_status": "ok",
            "detail": f"已写入 TeamCycle工具产物.md（{len(tool_content)} 字符）",
        }
        yield {
            "kind": "node_end",
            "node_id": "analyze",
            "output": "TeamCycle 外部需求分析报告",
        }
        yield {"kind": "done", "full_output": "TeamCycle 外部需求分析报告"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.config import settings
    from app.db import session as dbs
    from app.db.models import ModelConfig, PipelineRun

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    await _login(client)
    from app.main import app
    from app.routers.projects import get_teamcycle_client

    app.dependency_overrides[get_teamcycle_client] = (
        lambda: _WorkflowTeamCycleClient()
    )
    projects = await client.get("/api/projects")
    assert projects.status_code == 200, projects.text
    assert len(projects.json()) == 1
    pid = projects.json()[0]["id"]
    requirements = await client.get(f"/api/projects/{pid}/requirements")
    assert requirements.status_code == 200, requirements.text
    assert len(requirements.json()["records"]) == 1
    requirement = requirements.json()["records"][0]
    upload = await client.post(
        f"/api/projects/{pid}/requirements/{requirement['id']}/material/upload",
        files={
            "file": (
                "external-requirement.md",
                b"# TeamCycle document\nPrimary requirement details",
                "text/markdown",
            )
        },
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["path"] == (
        "68-Workflow-Project/tasks/25743-外部工作流需求/"
        "input/external-requirement.md"
    )

    pipeline = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={
            "name": "外部需求内部工作流",
            "pipeline_type": "设计流程",
            "graph": {
                "nodes": [{
                    "id": "analyze",
                    "type": "requirement-analysis",
                    "data": {"label": "需求分析", "skill": "requirement-analysis"},
                }],
                "edges": [],
            },
        },
    )
    assert pipeline.status_code == 201, pipeline.text

    bound = await client.put(
        f"/api/projects/{pid}/requirements/{requirement['id']}/pipeline",
        json={"pipeline_id": pipeline.json()["id"]},
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["id"] == requirement["id"]
    assert bound.json()["teamcycle_requirement_id"] == 25743
    assert bound.json()["pipeline_id"] == pipeline.json()["id"]
    node_directory = (
        workspace
        / "68-Workflow-Project/tasks/25743-外部工作流需求/output/1-需求分析"
    )
    assert node_directory.is_dir()
    assert (
        workspace
        / "68-Workflow-Project/tasks/25743-外部工作流需求/input"
    ).is_dir()

    detail = await client.get(
        f"/api/projects/{pid}/requirements/{requirement['id']}"
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["teamcycle_requirement_id"] == 25743

    async with dbs.SessionLocal() as db:
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai",
                model="test",
                secret_id=None,
                is_default=True,
            )
        )
        await db.commit()

    node_directory.rmdir()
    created = await client.post(
        f"/api/projects/{pid}/requirements/{requirement['id']}/workflow-runs"
    )
    assert created.status_code == 201, created.text
    assert node_directory.is_dir()
    run_id = created.json()["run_id"]
    detail_url = (
        f"/api/projects/{pid}/requirements/{requirement['id']}"
        f"/workflow-runs/{run_id}"
    )

    started = await client.post(detail_url + "/start")
    assert started.status_code == 200, started.text
    body = {}
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    assert body["nodes"][1]["status"] == "review"

    expected_snapshot = (
        "TeamCycle 需求快照\n"
        "标题: 外部工作流需求\n"
        "负责人: 李需求\n"
        "状态: 需求沟通中\n"
        f"本地项目 ID: {pid}\n"
        "TeamCycle 项目 ID: 68\n"
        f"本地需求 ID: {requirement['id']}\n"
        "TeamCycle 需求 ID: 25743"
    )
    assert captured["attachments"] == [
        "tasks/25743-外部工作流需求/input/external-requirement.md"
    ]
    assert captured["write_base"] == node_directory
    assert expected_snapshot in captured["content"]
    assert "# TeamCycle document\nPrimary requirement details" in captured["content"]
    assert (node_directory / "TeamCycle工具产物.md").read_text(
        encoding="utf-8",
    ) == tool_content

    history = await client.get(
        f"/api/projects/{pid}/requirements/{requirement['id']}/runs"
    )
    assert history.status_code == 200, history.text
    persisted = next(item for item in history.json() if item["id"] == run_id)
    assert persisted["workflow_status"] == "running"

    messages = (
        await client.get(detail_url + "/nodes/analyze/messages")
    ).json()
    accepted = await client.post(
        detail_url + f"/messages/{messages[-1]['id']}/accept"
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["nodes"][1]["report_content"] == (
        "TeamCycle 外部需求分析报告"
    )
    assert (node_directory / "报告.md").read_text(encoding="utf-8") == (
        "TeamCycle 外部需求分析报告"
    )

    documents = (
        await client.get(detail_url + "/nodes/analyze/documents")
    ).json()
    assert {document["path"] for document in documents} == {
        "68-Workflow-Project/tasks/25743-外部工作流需求/output/1-需求分析/TeamCycle工具产物.md",
        "68-Workflow-Project/tasks/25743-外部工作流需求/output/1-需求分析/报告.md",
    }

    async with dbs.SessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        assert run is not None
        assert run.requirement_id == requirement["id"]
        assert run.trigger_context["material_type"] == "prd"
        assert run.trigger_context["material_value"] == upload.json()["path"]
        assert expected_snapshot in run.trigger_context["material_content"]
        assert (
            "# TeamCycle document\nPrimary requirement details"
            in run.trigger_context["material_content"]
        )


async def _login(client):
    await client.post("/api/auth/register", json={"username": "workflow_owner", "password": "secret123"})
    response = await client.post("/api/auth/login", json={"username": "workflow_owner", "password": "secret123"})
    assert response.status_code == 200


async def _setup(client):
    await _login(client)
    pid = (await client.post("/api/projects", json={"name": "Workflow Project"})).json()["id"]
    req = (await client.post(
        f"/api/projects/{pid}/requirements",
        json={"title": "邮件触发器", "type": "功能需求", "prd_filename": "mail.docx"},
    )).json()
    document = Document()
    document.add_paragraph("收到主题匹配的邮件后启动任务流")
    payload = BytesIO()
    document.save(payload)
    upload = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/material/upload",
        files={"file": ("mail.docx", payload.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload.status_code == 201
    pipeline = (await client.post(
        f"/api/projects/{pid}/pipelines",
        json={
            "name": "完整需求工作流",
            "pipeline_type": "设计流程",
            "graph": {
                "nodes": [
                    {"id": "analyze", "type": "requirement-analysis", "data": {"label": "需求分析", "skill": "requirement-analysis"}},
                    {"id": "design", "type": "plan-design", "data": {"label": "方案设计", "skill": "plan-design"}},
                ],
                "edges": [{"id": "e1", "source": "analyze", "target": "design"}],
            },
        },
    )).json()
    return pid, req, pipeline


async def _setup_ready_teamcycle_archive(
    client,
    *,
    configure_repository=True,
    configure_token=True,
    configure_model=True,
):
    from app.db import session as dbs
    from app.db.models import (
        ModelConfig,
        PipelineRun,
        Project,
        Requirement,
        User,
    )
    from app.services import user_git_credentials

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    created = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["run_id"]

    async with dbs.SessionLocal() as db:
        project = await db.get(Project, pid)
        requirement = await db.get(Requirement, req["id"])
        run = await db.get(PipelineRun, run_id)
        user = await db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        project.source = "teamcycle"
        project.external_project_id = "68"
        project.git_repository_url = (
            "https://git.example.test/team/workflow.git"
            if configure_repository
            else None
        )
        project.git_base_branch = "main"
        requirement.source = "teamcycle"
        requirement.external_project_id = "68"
        requirement.external_requirement_id = "25743"
        run.workflow_status = "ready_to_archive"
        run.status = "done"
        if configure_model:
            db.add(
                ModelConfig(
                    project_id=pid,
                    provider="openai",
                    model="archive-model",
                    secret_id=None,
                    is_default=True,
                )
            )
        await db.commit()
        if configure_token:
            await user_git_credentials.save_for_user(
                db, user.id, "current-member-token"
            )

    return pid, req, run_id


async def _archive_status(run_id):
    from app.db import session as dbs
    from app.db.models import PipelineRun

    async with dbs.SessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        return (
            run.workflow_status,
            getattr(run, "archive_git_branch", None),
            getattr(run, "archive_git_commit_sha", None),
        )


@pytest.mark.parametrize(
    ("missing", "expected_detail"),
    [
        ("repository", "请先去项目 Git 配置仓库地址"),
        ("token", "请先在个人中心配置 Git Token"),
        ("model", "请先去模型管理配置模型"),
    ],
)
async def test_archive_requires_git_prerequisites_without_changing_run(
    client, monkeypatch, missing, expected_detail,
):
    from app.services import requirement_workflow_service as workflow_service

    archive_mock = AsyncMock()
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(
        client,
        configure_repository=missing != "repository",
        configure_token=missing != "token",
        configure_model=missing != "model",
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": True},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == expected_detail
    assert await _archive_status(run_id) == ("ready_to_archive", None, None)
    archive_mock.assert_not_awaited()


async def test_archive_push_failure_keeps_run_ready_and_returns_safe_error(
    client, monkeypatch,
):
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveError

    token = "current-member-token"
    archive_mock = AsyncMock(
        side_effect=GitArchiveError("Git 推送失败，请检查仓库权限")
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": True},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Git 推送失败，请检查仓库权限"
    assert token not in response.text
    assert await _archive_status(run_id) == ("ready_to_archive", None, None)
    archive_mock.assert_awaited_once()


async def test_archive_success_persists_git_result_and_serializes_it(
    client, monkeypatch,
):
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    commit_sha = "0123456789abcdef0123456789abcdef01234567"
    archive_mock = AsyncMock(
        return_value=GitArchiveResult(
            branch="archive/68-25743-email-trigger",
            commit_sha=commit_sha,
        )
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    detail_url = (
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}"
    )

    response = await client.post(
        detail_url + "/archive",
        json={"complete_requirement": True},
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "archived"
    assert response.json()["git_branch"] == "archive/68-25743-email-trigger"
    assert response.json()["git_commit_sha"] == commit_sha
    assert await _archive_status(run_id) == (
        "archived",
        "archive/68-25743-email-trigger",
        commit_sha,
    )
    from app.db import session as dbs
    from app.db.models import PipelineRun

    async with dbs.SessionLocal() as db:
        stored_run = await db.get(PipelineRun, run_id)
        assert stored_run.archive_git_repository_url == (
            "https://git.example.test/team/workflow.git"
        )
        assert stored_run.archive_git_base_branch == "main"
    reloaded = await client.get(detail_url)
    assert reloaded.json()["git_branch"] == "archive/68-25743-email-trigger"
    assert reloaded.json()["git_commit_sha"] == commit_sha
    requirement = await client.get(
        f"/api/projects/{pid}/requirements/{req['id']}"
    )
    assert requirement.json()["status"] == "已完成"
    kwargs = archive_mock.await_args.kwargs
    assert kwargs["external_project_id"] == "68"
    assert kwargs["requirement_id"] == "25743"
    assert kwargs["token"] == "current-member-token"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("project.source", "local"),
        ("project.external_project_id", None),
        ("requirement.source", "local"),
        ("requirement.external_project_id", None),
        ("requirement.external_requirement_id", None),
    ],
)
async def test_archive_rejects_non_teamcycle_or_missing_external_identity(
    client, monkeypatch, field, value,
):
    from app.db import session as dbs
    from app.db.models import Project, Requirement
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    archive_mock = AsyncMock(
        return_value=GitArchiveResult(branch="archive/unreachable", commit_sha="0" * 40)
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    model_name, attribute = field.split(".", 1)
    async with dbs.SessionLocal() as db:
        model = (
            await db.get(Project, pid)
            if model_name == "project"
            else await db.get(Requirement, req["id"])
        )
        setattr(model, attribute, value)
        await db.commit()

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": False},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "仅 TeamCycle 项目需求支持 Git 归档"
    assert await _archive_status(run_id) == ("ready_to_archive", None, None)
    archive_mock.assert_not_awaited()


async def test_archive_uses_current_member_token_not_project_owner_token(
    client, monkeypatch,
):
    from app.db import session as dbs
    from app.db.models import Project, User
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    captured_user_ids = []

    async def fake_get_token(_db, user_id):
        captured_user_ids.append(user_id)
        return "member-token"

    archive_mock = AsyncMock(
        return_value=GitArchiveResult(branch="archive/current-member", commit_sha="1" * 40)
    )
    monkeypatch.setattr(
        workflow_service.user_git_credentials,
        "get_plaintext_for_user",
        fake_get_token,
        raising=False,
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    async with dbs.SessionLocal() as db:
        current_user = await db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        other_owner = User(
            username="archive_project_owner",
            password_hash="not-used",
        )
        db.add(other_owner)
        await db.flush()
        project = await db.get(Project, pid)
        project.owner_id = other_owner.id
        await db.commit()
        current_user_id = current_user.id
        other_owner_id = other_owner.id

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": False},
    )

    assert response.status_code == 200, response.text
    assert captured_user_ids == [current_user_id]
    assert current_user_id != other_owner_id
    assert archive_mock.await_args.kwargs["token"] == "member-token"


async def test_archive_passes_most_recent_complete_project_archive_as_base(
    client, monkeypatch,
):
    from app.db import session as dbs
    from app.db.models import PipelineRun
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    archive_mock = AsyncMock(
        return_value=GitArchiveResult(branch="archive/current", commit_sha="c" * 40)
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    async with dbs.SessionLocal() as db:
        current = await db.get(PipelineRun, run_id)
        db.add_all([
            PipelineRun(
                project_id=pid,
                pipeline_id=current.pipeline_id,
                status="done",
                suite_id=current.suite_id,
                model_config_ids=[],
                requirement_id=current.requirement_id,
                workflow_status="archived",
                archived_at=datetime.now() - timedelta(days=2),
                archive_git_branch="archive/old",
                archive_git_commit_sha="a" * 40,
                archive_git_repository_url=(
                    "https://git.example.test/team/workflow.git"
                ),
                archive_git_base_branch="main",
            ),
            PipelineRun(
                project_id=pid,
                pipeline_id=current.pipeline_id,
                status="done",
                suite_id=current.suite_id,
                model_config_ids=[],
                requirement_id=current.requirement_id,
                workflow_status="archived",
                archived_at=datetime.now() - timedelta(days=1),
                archive_git_branch="archive/latest",
                archive_git_commit_sha="b" * 40,
                archive_git_repository_url=(
                    "https://git.example.test/team/workflow.git"
                ),
                archive_git_base_branch="main",
            ),
            PipelineRun(
                project_id=pid,
                pipeline_id=current.pipeline_id,
                status="done",
                suite_id=current.suite_id,
                model_config_ids=[],
                requirement_id=current.requirement_id,
                workflow_status="archived",
                archived_at=datetime.now(),
                archive_git_branch=None,
                archive_git_commit_sha=None,
                archive_git_repository_url=None,
                archive_git_base_branch=None,
            ),
        ])
        await db.commit()

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": False},
    )

    assert response.status_code == 200, response.text
    assert archive_mock.await_args.kwargs["previous_archive"] == (
        "archive/latest",
        "b" * 40,
    )


@pytest.mark.parametrize(
    ("repository_url", "base_branch"),
    [
        ("https://git.example.test/team/old-workflow.git", "main"),
        ("https://git.example.test/team/workflow.git", "release"),
    ],
)
async def test_archive_does_not_reuse_previous_base_from_other_git_lineage(
    client, monkeypatch, repository_url, base_branch,
):
    from app.db import session as dbs
    from app.db.models import PipelineRun
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    archive_mock = AsyncMock(
        return_value=GitArchiveResult(
            branch="archive/current-lineage",
            commit_sha="c" * 40,
        )
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    async with dbs.SessionLocal() as db:
        current = await db.get(PipelineRun, run_id)
        db.add(
            PipelineRun(
                project_id=pid,
                pipeline_id=current.pipeline_id,
                status="done",
                suite_id=current.suite_id,
                model_config_ids=[],
                requirement_id=current.requirement_id,
                workflow_status="archived",
                archived_at=datetime.now() - timedelta(days=1),
                archive_git_branch="archive/former-lineage",
                archive_git_commit_sha="b" * 40,
                archive_git_repository_url=repository_url,
                archive_git_base_branch=base_branch,
            )
        )
        await db.commit()

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive",
        json={"complete_requirement": False},
    )

    assert response.status_code == 200, response.text
    assert archive_mock.await_args.kwargs["previous_archive"] is None


async def test_concurrent_project_archive_fails_fast_with_conflict(
    client, monkeypatch,
):
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    entered = asyncio.Event()
    release = asyncio.Event()

    async def blocking_archive(**_kwargs):
        entered.set()
        await release.wait()
        return GitArchiveResult(branch="archive/concurrent", commit_sha="d" * 40)

    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        blocking_archive,
        raising=False,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    second_run_response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )
    assert second_run_response.status_code == 201, second_run_response.text
    second_run_id = second_run_response.json()["run_id"]
    from app.db import session as dbs
    from app.db.models import PipelineRun

    async with dbs.SessionLocal() as db:
        second_run = await db.get(PipelineRun, second_run_id)
        second_run.workflow_status = "ready_to_archive"
        second_run.status = "done"
        await db.commit()

    first_url = (
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive"
    )
    second_url = (
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{second_run_id}/archive"
    )
    first = asyncio.create_task(
        client.post(first_url, json={"complete_requirement": False})
    )
    await asyncio.wait_for(entered.wait(), timeout=1)

    second = await asyncio.wait_for(
        client.post(second_url, json={"complete_requirement": False}),
        timeout=1,
    )

    assert second.status_code == 409
    assert second.json()["detail"] == "项目正在归档"
    release.set()
    first_response = await asyncio.wait_for(first, timeout=1)
    assert first_response.status_code == 200, first_response.text


async def test_concurrent_requests_for_same_run_push_only_once(
    client, monkeypatch,
):
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    entered = asyncio.Event()
    release = asyncio.Event()

    async def blocking_archive(**_kwargs):
        entered.set()
        await release.wait()
        return GitArchiveResult(
            branch="archive/one-push",
            commit_sha="d" * 40,
        )

    archive_mock = AsyncMock(side_effect=blocking_archive)
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    url = (
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{run_id}/archive"
    )
    first = asyncio.create_task(
        client.post(url, json={"complete_requirement": False})
    )
    await asyncio.wait_for(entered.wait(), timeout=1)

    second = await client.post(
        url, json={"complete_requirement": False}
    )

    assert second.status_code == 409
    assert second.json()["detail"] == "项目正在归档"
    release.set()
    assert (await first).status_code == 200
    assert archive_mock.await_count == 1


async def test_archive_waits_for_state_commit_when_request_is_cancelled(
    client, monkeypatch,
):
    from app.db import session as dbs
    from app.db.models import PipelineRun, Project, Requirement, User
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        AsyncMock(
            return_value=GitArchiveResult(
                branch="archive/cancel-safe",
                commit_sha="9" * 40,
            )
        ),
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)
    commit_started = asyncio.Event()
    allow_commit = asyncio.Event()

    async with dbs.SessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        project = await db.get(Project, pid)
        requirement = await db.get(Requirement, req["id"])
        user = await db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        original_commit = db.commit

        async def controlled_commit():
            commit_started.set()
            await allow_commit.wait()
            await original_commit()

        monkeypatch.setattr(db, "commit", controlled_commit)
        task = asyncio.create_task(
            workflow_service.archive_run(
                db,
                run=run,
                requirement=requirement,
                project=project,
                user=user,
                complete_requirement=False,
            )
        )
        await asyncio.wait_for(commit_started.wait(), timeout=1)
        task.cancel()
        await asyncio.sleep(0)
        try:
            assert not task.done()
        finally:
            allow_commit.set()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert await _archive_status(run_id) == (
        "archived",
        "archive/cancel-safe",
        "9" * 40,
    )


async def test_archive_commit_failure_rolls_back_and_reports_safe_state_error(
    client, monkeypatch,
):
    from app.db import session as dbs
    from app.db.models import PipelineRun, Project, Requirement, User
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        AsyncMock(
            return_value=GitArchiveResult(
                branch="archive/unpersisted",
                commit_sha="8" * 40,
            )
        ),
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)

    async with dbs.SessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        project = await db.get(Project, pid)
        requirement = await db.get(Requirement, req["id"])
        user = await db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        original_rollback = db.rollback
        rollback_count = 0

        async def failing_commit():
            raise RuntimeError("database unavailable")

        async def recording_rollback():
            nonlocal rollback_count
            rollback_count += 1
            await original_rollback()

        monkeypatch.setattr(db, "commit", failing_commit)
        monkeypatch.setattr(db, "rollback", recording_rollback)
        with pytest.raises(
            workflow_service.WorkflowStateError,
            match="Git 已推送，但归档状态保存失败",
        ):
            await workflow_service.archive_run(
                db,
                run=run,
                requirement=requirement,
                project=project,
                user=user,
                complete_requirement=False,
            )
        # One rollback ends the request snapshot before the locked reload;
        # the second proves the failed post-push commit is explicitly rolled back.
        assert rollback_count >= 2

    assert await _archive_status(run_id) == ("ready_to_archive", None, None)


async def test_archive_rechecks_stale_run_after_acquiring_project_lock(
    client, monkeypatch,
):
    from app.db import session as dbs
    from app.db.models import PipelineRun, Project, Requirement, User
    from app.services import requirement_workflow_service as workflow_service
    from app.services.project_git_archive import GitArchiveResult

    archive_mock = AsyncMock(
        return_value=GitArchiveResult(
            branch="archive/duplicate",
            commit_sha="f" * 40,
        )
    )
    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        archive_mock,
    )
    pid, req, run_id = await _setup_ready_teamcycle_archive(client)

    async with dbs.SessionLocal() as stale_db:
        stale_run = await stale_db.get(PipelineRun, run_id)
        stale_project = await stale_db.get(Project, pid)
        stale_requirement = await stale_db.get(Requirement, req["id"])
        stale_user = await stale_db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        original_rollback = stale_db.rollback
        rollback_called = False

        async def recording_rollback():
            nonlocal rollback_called
            rollback_called = True
            await original_rollback()

        monkeypatch.setattr(stale_db, "rollback", recording_rollback)

        async with dbs.SessionLocal() as writer_db:
            persisted = await writer_db.get(PipelineRun, run_id)
            persisted.workflow_status = "archived"
            persisted.archive_git_branch = "archive/first"
            persisted.archive_git_commit_sha = "a" * 40
            persisted.archived_at = datetime.now()
            await writer_db.commit()

        await workflow_service.archive_run(
            stale_db,
            run=stale_run,
            requirement=stale_requirement,
            project=stale_project,
            user=stale_user,
            complete_requirement=False,
        )
        assert rollback_called

    archive_mock.assert_not_awaited()
    assert await _archive_status(run_id) == (
        "archived",
        "archive/first",
        "a" * 40,
    )


async def test_create_workflow_run_requires_bound_pipeline(client):
    pid, req, _pipeline = await _setup(client)

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )

    assert response.status_code == 400
    assert "绑定" in response.json()["detail"]


async def test_create_workflow_run_creates_all_mapped_node_directories(
    client, tmp_path, monkeypatch,
):
    from app.config import settings

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )

    assert response.status_code == 201, response.text
    requirement_dir = (
        workspace / f"{pid}-Workflow-Project" / "tasks"
        / f"{req['id']}-邮件触发器" / "output"
    )
    assert (requirement_dir / "1-需求分析").is_dir()
    assert (requirement_dir / "2-方案设计").is_dir()


async def test_create_and_get_workflow_run(client, monkeypatch):
    async def fake_execute_workflow(**_kwargs):
        yield {"kind": "token", "node_id": "analyze", "delta": "分析"}
        yield {"kind": "token", "node_id": "analyze", "delta": "报告"}
        yield {"kind": "node_end", "node_id": "analyze", "output": "分析报告"}
        yield {"kind": "done", "full_output": "分析报告"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    response = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )
    assert response.status_code == 201, response.text
    run_id = response.json()["run_id"]

    requirement_detail = await client.get(
        f"/api/projects/{pid}/requirements/{req['id']}"
    )
    assert requirement_detail.json()["latest_workflow_run_id"] == run_id
    assert requirement_detail.json()["latest_workflow_status"] == "pending"
    assert requirement_detail.json()["latest_workflow_pipeline_id"] == pipeline["id"]

    history = await client.get(
        f"/api/projects/{pid}/requirements/{req['id']}/runs"
    )
    assert history.status_code == 200, history.text
    persisted_run = next(item for item in history.json() if item["id"] == run_id)
    assert persisted_run["workflow_status"] == "pending"

    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    body = (await client.get(detail_url)).json()
    assert [node["node_id"] for node in body["nodes"]] == ["__start__", "analyze", "design", "__end__"]
    assert body["nodes"][0]["status"] == "ready"
    assert body["nodes"][1]["status"] == "locked"

    started = await client.post(detail_url + "/start")
    assert started.status_code == 200, started.text
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    assert body["nodes"][1]["report_content"] == ""
    messages = await client.get(detail_url + "/nodes/analyze/messages")
    assert [message["content"] for message in messages.json()] == [
        "发起调用 Skill：requirement-analysis",
        "Skill 开始执行：requirement-analysis",
        "Skill 返回结果：requirement-analysis",
        "分析报告",
    ]
    assert messages.json()[-1]["role"] == "assistant"

    chat = await client.post(
        detail_url + "/nodes/analyze/messages/stream",
        json={"content": "请补充邮件匹配的异常处理。"},
    )
    assert chat.status_code == 200, chat.text
    assert "event: token" in chat.text
    assert "event: done" in chat.text
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    conversation = [message for message in messages if message["role"] != "system"]
    assert [message["role"] for message in conversation] == ["assistant", "user", "assistant"]
    accepted = await client.post(
        detail_url + f"/messages/{messages[-1]['id']}/accept"
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["nodes"][1]["report_content"] == "分析报告"
    assert accepted.json()["nodes"][1]["accepted_message_id"] == messages[-1]["id"]


async def test_workflow_node_dialog_keeps_raw_skill_return_when_report_is_normalized(client, monkeypatch):
    raw_skill_return = (
        '[调用 write] {"path":"报告.md","content":"# 节点报告\\n\\n这是主报告内容"}'
    )

    async def fake_execute_workflow(**_kwargs):
        yield {"kind": "node_end", "node_id": "analyze", "output": raw_skill_return}
        yield {"kind": "done", "full_output": raw_skill_return}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    assert body["nodes"][1]["raw_output"] == "# 节点报告\n\n这是主报告内容"
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    assert messages[-1]["role"] == "assistant"
    assert messages[-1]["content"] == raw_skill_return


async def test_workflow_node_marks_command_echo_as_failed(client, tmp_path, monkeypatch):
    from app.config import settings

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)

    async def fake_execute_workflow(**_kwargs):
        yield {
            "kind": "node_end",
            "node_id": "analyze",
            "output": "/ generate-functional-test-cases 任务流agent新增邮件触发器",
        }

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "failed":
            break
        await asyncio.sleep(0.02)

    node = body["nodes"][1]
    assert node["status"] == "failed"
    assert "未返回有效内容" in node["raw_output"]
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    assert any("Skill 执行报错：requirement-analysis" in item["content"] for item in messages)
    assert not any(item["content"] == "Skill 返回结果：requirement-analysis" for item in messages)


async def test_workflow_start_refreshes_latest_uploaded_requirement_document(client, monkeypatch):
    captured = {}

    async def fake_execute_workflow(**kwargs):
        captured["content"] = kwargs["content"]
        yield {"kind": "node_end", "node_id": "analyze", "output": "分析报告"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]

    updated_document = Document()
    updated_document.add_paragraph("这是替换后的当前需求文档内容")
    payload = BytesIO()
    updated_document.save(payload)
    upload = await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/material/upload",
        files={"file": ("mail-v2.docx", payload.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload.status_code == 201

    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    assert "这是替换后的当前需求文档内容" in captured["content"]
    assert "收到主题匹配的邮件后启动任务流" not in captured["content"]
    assert "mail-v2.docx" in captured["content"]


async def test_workflow_node_writes_artifacts_inside_current_node_directory(
    client, tmp_path, monkeypatch,
):
    from app.config import settings
    from app.db import session as dbs
    from app.db.models import ModelConfig

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    captured = {}
    report_content = (
        "# 测试用例\n\n"
        "## 触发器创建入口\n\n"
        "### tc-p1:创建邮件触发器-正常流程\n"
        "##### 步骤1:创建触发器\n"
        "###### 结果1:创建成功\n"
    )

    async def fake_execute_workflow(**kwargs):
        captured["workspace"] = kwargs.get("workspace")
        captured["write_base"] = kwargs.get("write_base")
        captured["content"] = kwargs.get("content")
        target = kwargs["write_base"] / "功能测试用例.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report_content, encoding="utf-8")
        yield {
            "kind": "tool",
            "tool_name": "write",
            "tool_status": "ok",
            "detail": f"已写入 功能测试用例.md（{len(report_content)} 字符）",
        }
        yield {"kind": "node_end", "node_id": "analyze", "output": ""}
        yield {"kind": "done", "full_output": ""}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    node_dir = (
        workspace / f"{pid}-Workflow-Project" / "tasks"
        / f"{req['id']}-邮件触发器" / "output" / "1-需求分析"
    )
    assert captured["workspace"] == workspace / f"{pid}-Workflow-Project"
    assert captured["write_base"] == node_dir
    assert (node_dir / "功能测试用例.md").read_text(encoding="utf-8") == report_content
    node_input = (
        workspace / f"{pid}-Workflow-Project" / "tasks"
        / f"{req['id']}-邮件触发器" / "input" / "1-需求分析"
        / "节点输入.md"
    )
    assert node_input.is_file()
    assert node_input.read_text(encoding="utf-8") == captured["content"]
    documents = (await client.get(detail_url + "/nodes/analyze/documents")).json()
    assert documents[0]["path"].endswith(
        "output/1-需求分析/功能测试用例.md"
    )


async def test_workflow_node_recovers_written_report_when_skill_errors(
    client, tmp_path, monkeypatch,
):
    from app.config import settings

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    report_rel = "output/recovered-scope.md"
    report_content = (
        "# 测试范围分析报告\n\n"
        "## 1. 变更概述\n\n"
        "已根据 PRD 生成测试范围分析，包含影响分析、测试范围和风险评估。\n\n"
        "## 2. 影响分析\n\n"
        "| 模块 | 影响类型 | 风险等级 |\n"
        "| --- | --- | --- |\n"
        "| 邮件触发 | 新增功能 | 中 |\n"
    )

    report_content += (
        "\n## 3. 测试范围\n\n"
        "P0 覆盖核心主流程、权限校验、资产登记、设备流转、状态同步和关键审批链路。\n\n"
        "P1 覆盖列表查询、筛选导出、异常提示、批量操作、消息通知和跨角色协同。\n\n"
        "P2 覆盖兼容性、性能、安全审计、日志追踪、边界数据和历史数据迁移验证。\n\n"
        "## 4. 风险评估\n\n"
        "| 风险项 | 等级 | 应对策略 |\n"
        "| --- | --- | --- |\n"
        "| 流转状态不一致 | 高 | 增加端到端链路校验和状态回滚验证 |\n"
        "| 权限绕过 | 高 | 覆盖不同角色和越权访问场景 |\n"
        "| 数据导出缺失 | 中 | 校验导出字段、分页数据和筛选条件一致性 |\n\n"
        "## 5. 资源与排期\n\n"
        "建议先完成 P0 自动化冒烟，再开展 P1 全量回归，最后补充 P2 专项验证。\n\n"
        "## 6. 验收标准\n\n"
        "所有核心流转链路必须覆盖创建、编辑、提交、审批、驳回、重新提交、归档等关键动作，"
        "并验证不同角色在相同数据上的可见范围和操作权限。异常场景需要覆盖必填项缺失、"
        "状态重复提交、并发修改、网络中断、接口返回异常、历史数据兼容和审计日志缺失等情况。"
        "测试完成后需要输出缺陷清单、风险结论和上线建议，确保报告内容可直接进入后续用例设计阶段。"
    )

    async def fake_execute_workflow(**_kwargs):
        target = workspace / report_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report_content, encoding="utf-8")
        yield {
            "kind": "tool",
            "tool_name": "write",
            "tool_status": "ok",
            "detail": f"已写入 {report_rel}（{len(report_content)} 字符）",
        }
        yield {"kind": "error", "detail": "工具调用次数超限"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "failed":
            break
        await asyncio.sleep(0.02)

    node = body["nodes"][1]
    assert node["status"] == "failed"
    assert node["report_content"] == ""
    assert node["accepted_message_id"] is None
    assert "工具调用次数超限" in node["raw_output"]
    assert "Run#" in node["raw_output"]
    assert "需求分析异常分析" in node["raw_output"]
    assert "## 工具调用序列" in node["raw_output"]
    assert "output/recovered-scope.md" in node["raw_output"]
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    assert messages[-1]["role"] == "assistant"
    assert messages[-1]["content"] == node["raw_output"]
    assert "## 失败原因" in messages[-1]["content"]
    documents = (await client.get(detail_url + "/nodes/analyze/documents")).json()
    assert documents == []


async def test_empty_second_node_output_does_not_recover_prior_node_report(
    client, monkeypatch,
):
    first_report = (
        "# 需求分析报告\n\n"
        + "## 1. 背景\n\n"
        + "第一节点分析结果，不应该展示到第二节点。" * 30
        + "\n\n## 2. 范围\n\n"
        + "这里包含足够长的内容，满足历史报告恢复的长度和标题条件。" * 30
        + "\n\n## 3. 结论\n\n"
        + "用于证明跨节点恢复会串数据。" * 30
    )

    async def fake_execute_workflow(**kwargs):
        node_id = kwargs["nodes"][0]["id"]
        if node_id == "analyze":
            yield {"kind": "node_end", "node_id": "analyze", "output": first_report}
        else:
            yield {"kind": "node_end", "node_id": "design", "output": ""}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    accepted = await client.post(detail_url + f"/messages/{messages[-1]['id']}/accept")
    assert accepted.status_code == 200
    approved = await client.post(detail_url + "/nodes/analyze/approve")
    assert approved.status_code == 200

    execute = await client.post(detail_url + "/nodes/design/execute", json={"source_refs": ["analyze"]})
    assert execute.status_code == 200, execute.text
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][2]["status"] == "failed":
            break
        await asyncio.sleep(0.02)

    design_node = body["nodes"][2]
    assert design_node["status"] == "failed"
    assert "未返回有效内容" in design_node["raw_output"]
    assert "第一节点分析结果" not in design_node["raw_output"]
    design_messages = (await client.get(detail_url + "/nodes/design/messages")).json()
    assert all("第一节点分析结果" not in message["content"] for message in design_messages)


async def test_workflow_node_creates_failure_analysis_when_skill_errors_without_report(
    client, tmp_path, monkeypatch,
):
    from app.config import settings

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)

    async def fake_execute_workflow(**_kwargs):
        yield {"kind": "error", "detail": "工具执行失败次数过多，已停止"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "failed":
            break
        await asyncio.sleep(0.02)

    node = body["nodes"][1]
    assert node["status"] == "failed"
    assert node["report_content"] == ""
    assert node["accepted_message_id"] is None
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    assert messages[-1]["role"] == "assistant"
    assert "需求分析异常分析" in messages[-1]["content"]
    assert "工具执行失败次数过多" in messages[-1]["content"]
    assert "## 失败原因" in messages[-1]["content"]
    assert "## 处理建议" in messages[-1]["content"]
    documents = (await client.get(detail_url + "/nodes/analyze/documents")).json()
    assert documents == []


async def test_regenerate_message_appends_candidate_and_rejects_invalid_messages(
    client, monkeypatch,
):
    async def fake_execute_workflow(**kwargs):
        output = (
            "重新生成的分析报告"
            if "请基于指定的助手回复重新生成一份完整候选报告" in kwargs["content"]
            else "原始分析报告"
        )
        yield {"kind": "node_end", "node_id": "analyze", "output": output}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig, WorkflowNodeMessage, WorkflowNodeRun

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(
            project_id=pid, provider="openai", model="test",
            secret_id=None, is_default=True,
        ))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        detail = (await client.get(detail_url)).json()
        if detail["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    initial_messages = (
        await client.get(detail_url + "/nodes/analyze/messages")
    ).json()
    assistant_id = initial_messages[-1]["id"]
    async with dbs.SessionLocal() as db:
        node = await db.scalar(select(WorkflowNodeRun).where(
            WorkflowNodeRun.run_id == run_id,
            WorkflowNodeRun.node_id == "analyze",
        ))
        user_message = WorkflowNodeMessage(
            node_run_id=node.id, role="user", content="补充异常处理",
        )
        db.add(user_message)
        await db.commit()
        await db.refresh(user_message)
        user_message_id = user_message.id

    before = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    response = await client.post(
        detail_url + f"/messages/{assistant_id}/regenerate"
    )
    assert response.status_code == 200, response.text
    for _ in range(30):
        detail = (await client.get(detail_url)).json()
        if detail["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    after = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    assert len(after) == len(before) + 5
    assert any(message["id"] == assistant_id for message in after)
    assert [message["content"] for message in after[-5:-1]] == [
        "重新生成当前报告",
        "发起调用 Skill：requirement-analysis",
        "Skill 开始执行：requirement-analysis",
        "Skill 返回结果：requirement-analysis",
    ]
    assert all(message["created_at"] for message in after[-4:-1])
    assert after[-1]["role"] == "assistant"
    assert after[-1]["content"] == "重新生成的分析报告"

    user_response = await client.post(
        detail_url + f"/messages/{user_message_id}/regenerate"
    )
    assert user_response.status_code == 409

    foreign_run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    foreign_url = (
        f"/api/projects/{pid}/requirements/{req['id']}"
        f"/workflow-runs/{foreign_run_id}"
    )
    foreign_response = await client.post(
        foreign_url + f"/messages/{assistant_id}/regenerate"
    )
    assert foreign_response.status_code == 403

    accepted = await client.post(
        detail_url + f"/messages/{after[-1]['id']}/accept"
    )
    assert accepted.status_code == 200, accepted.text
    approved = await client.post(detail_url + "/nodes/analyze/approve")
    assert approved.status_code == 200, approved.text
    passed_response = await client.post(
        detail_url + f"/messages/{assistant_id}/regenerate"
    )
    assert passed_response.status_code == 409


async def test_legacy_node_output_is_exposed_as_read_only_message(client):
    from app.db import session as dbs
    from app.db.models import WorkflowNodeRun

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    async with dbs.SessionLocal() as db:
        node = await db.scalar(
            select(WorkflowNodeRun).where(
                WorkflowNodeRun.run_id == run_id,
                WorkflowNodeRun.node_id == "analyze",
            )
        )
        node.status = "review"
        node.raw_output = "历史分析报告"
        await db.commit()

    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    messages = await client.get(detail_url + "/nodes/analyze/messages")
    assert messages.status_code == 200, messages.text
    assert messages.json() == [{
        "id": None,
        "role": "assistant",
        "content": "历史分析报告",
        "created_at": None,
        "read_only": True,
    }]
    read_only_response = await client.post(detail_url + "/messages/0/regenerate")
    assert read_only_response.status_code == 403


async def test_report_approval_next_node_and_archive(client, monkeypatch):
    async def fake_execute_workflow(**kwargs):
        yield {"kind": "node_end", "node_id": "node", "output": "生成报告:" + kwargs["content"][:8]}
        yield {"kind": "done", "full_output": "done"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow",
        fake_execute_workflow,
    )
    from app.db import session as dbs
    from app.db.models import ModelConfig

    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    started = await client.post(detail_url + "/start")
    assert started.status_code == 200, started.text
    body = {}
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)

    blocked_update = await client.patch(
        detail_url + "/nodes/analyze/report", json={"content": "尚未采纳"}
    )
    assert blocked_update.status_code == 409
    assert blocked_update.json()["detail"] == "请先采纳一条节点回复"
    blocked_detail = (await client.get(detail_url)).json()
    assert blocked_detail["nodes"][1]["report_content"] == ""
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    accepted = await client.post(
        detail_url + f"/messages/{messages[-1]['id']}/accept"
    )
    assert accepted.status_code == 200, accepted.text

    update = await client.patch(
        detail_url + "/nodes/analyze/report", json={"content": "人工确认后的分析报告"}
    )
    assert update.status_code == 200, update.text

    markdown = await client.get(detail_url + "/nodes/analyze/download?format=md")
    assert markdown.status_code == 200, markdown.text
    assert markdown.content.decode("utf-8") == "人工确认后的分析报告"
    assert markdown.headers["content-type"].startswith("text/markdown")

    text_report = await client.get(detail_url + "/nodes/analyze/download?format=txt")
    assert text_report.status_code == 200, text_report.text
    assert text_report.content.decode("utf-8") == "人工确认后的分析报告"

    word = await client.get(detail_url + "/nodes/analyze/download?format=docx")
    assert word.status_code == 200, word.text
    assert word.content.startswith(b"PK")
    assert "filename*=UTF-8''" in word.headers["content-disposition"]

    approved = await client.post(detail_url + "/nodes/analyze/approve")
    assert approved.status_code == 200, approved.text
    assert approved.json()["nodes"][1]["status"] == "pass"
    assert approved.json()["nodes"][2]["status"] == "ready"

    locked_edit = await client.patch(
        detail_url + "/nodes/analyze/report", json={"content": "不能再改"}
    )
    assert locked_edit.status_code == 409

    execute = await client.post(
        detail_url + "/nodes/design/execute",
        json={"source_refs": ["original", "analyze"]},
    )
    assert execute.status_code == 200, execute.text
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][2]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    assert body["nodes"][2]["status"] == "review"

    messages = (await client.get(detail_url + "/nodes/design/messages")).json()
    accepted = await client.post(
        detail_url + f"/messages/{messages[-1]['id']}/accept"
    )
    assert accepted.status_code == 200, accepted.text

    completed = await client.post(detail_url + "/nodes/design/approve")
    assert completed.status_code == 200, completed.text
    assert completed.json()["nodes"][-1]["node_id"] == "__end__"
    assert completed.json()["nodes"][-1]["status"] == "ready"

    from app.db.models import Project, Requirement, User
    from app.services import requirement_workflow_service as workflow_service
    from app.services import user_git_credentials
    from app.services.project_git_archive import GitArchiveResult

    monkeypatch.setattr(
        workflow_service,
        "archive_project_workspace",
        AsyncMock(
            return_value=GitArchiveResult(
                branch="archive/68-25743-workflow",
                commit_sha="e" * 40,
            )
        ),
    )
    async with dbs.SessionLocal() as db:
        project = await db.get(Project, pid)
        requirement_row = await db.get(Requirement, req["id"])
        user = await db.scalar(
            select(User).where(User.username == "workflow_owner")
        )
        project.source = "teamcycle"
        project.external_project_id = "68"
        project.git_repository_url = (
            "https://git.example.test/team/workflow.git"
        )
        requirement_row.source = "teamcycle"
        requirement_row.external_project_id = "68"
        requirement_row.external_requirement_id = "25743"
        await db.commit()
        await user_git_credentials.save_for_user(
            db, user.id, "workflow-archive-token"
        )

    archived = await client.post(
        detail_url + "/archive", json={"complete_requirement": True}
    )
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "archived"
    assert archived.json()["git_branch"] == "archive/68-25743-workflow"
    assert archived.json()["git_commit_sha"] == "e" * 40
    requirement = await client.get(f"/api/projects/{pid}/requirements/{req['id']}")
    assert requirement.json()["status"] == "已完成"


async def test_node_documents_only_exposes_current_node_outputs(client, monkeypatch, tmp_path):
    async def fake_execute_workflow(**_kwargs):
        yield {"kind": "node_end", "node_id": "analyze", "output": "# 分析报告\n\n正文"}

    monkeypatch.setattr(
        "app.services.requirement_workflow_service.execute_workflow", fake_execute_workflow,
    )
    from app.config import settings
    from app.db import session as dbs
    from app.db.models import ModelConfig

    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    pid, req, pipeline = await _setup(client)
    await client.put(
        f"/api/projects/{pid}/requirements/{req['id']}/pipeline",
        json={"pipeline_id": pipeline["id"]},
    )
    async with dbs.SessionLocal() as db:
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", secret_id=None, is_default=True))
        await db.commit()

    run_id = (await client.post(
        f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs"
    )).json()["run_id"]
    detail_url = f"/api/projects/{pid}/requirements/{req['id']}/workflow-runs/{run_id}"
    await client.post(detail_url + "/start")
    for _ in range(30):
        body = (await client.get(detail_url)).json()
        if body["nodes"][1]["status"] == "review":
            break
        await asyncio.sleep(0.02)
    messages = (await client.get(detail_url + "/nodes/analyze/messages")).json()
    accepted = await client.post(detail_url + f"/messages/{messages[-1]['id']}/accept")
    assert accepted.status_code == 200, accepted.text

    documents_url = detail_url + "/nodes/analyze/documents"
    documents = await client.get(documents_url)
    assert documents.status_code == 200, documents.text
    (report,) = documents.json()
    assert report["category"] == "report"
    assert report["filename"] == "报告.md"
    assert report["path"].startswith(f"{pid}-Workflow-Project/tasks/")
    assert "/output/1-需求分析/" in report["path"]
    assert (workspace / report["path"]).read_text() == "# 分析报告\n\n正文"

    preview = await client.get(documents_url + f"/{report['id']}/preview")
    assert preview.status_code == 200, preview.text
    assert preview.json()["content"] == "# 分析报告\n\n正文"
    download = await client.get(documents_url + f"/{report['id']}/download")
    assert download.status_code == 200, download.text
    assert download.content.decode() == "# 分析报告\n\n正文"

    upload = await client.post(
        documents_url,
        files={"file": ("补充资料.md", "# 附件".encode(), "text/markdown")},
    )
    assert upload.status_code == 405


async def test_execute_requirement_workflow_records_skill_usage(client, monkeypatch):
    from sqlalchemy import select

    from app.db import session as dbs
    from app.db.models import ModelConfig, PipelineRun, SkillInvocation, TestSuite

    await _login(client)
    pid = (await client.post("/api/projects", json={"name": "Workflow Project"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="Suite")
        db.add(suite)
        await db.flush()
        run = PipelineRun(
            project_id=pid,
            suite_id=suite.id,
            model_config_ids=[],
            status="pending",
        )
        db.add(run)
        db.add(
            ModelConfig(
                project_id=pid,
                provider="openai",
                model="test",
                secret_id=None,
                is_default=True,
            )
        )
        await db.commit()
        rid = run.id

    graph = {
        "nodes": [{
            "id": "analyze",
            "type": "requirement-analysis",
            "data": {"label": "需求分析", "skill": "requirement-analysis"},
        }],
        "edges": [],
    }

    async def fake_execute_workflow(**kwargs):
        yield {"kind": "node_start", "node_id": "analyze", "node_name": "需求分析"}
        yield {"kind": "node_end", "node_id": "analyze", "output": "分析输出"}
        yield {"kind": "done", "full_output": "分析输出"}

    monkeypatch.setattr(
        "app.routers.requirements.execute_workflow",
        fake_execute_workflow,
    )
    # 后台任务使用模块级静态导入的 SessionLocal；替换为临时库会话工厂。
    monkeypatch.setattr("app.routers.requirements.SessionLocal", dbs.SessionLocal)

    from app.routers.requirements import _execute_requirement_workflow

    await _execute_requirement_workflow(
        run_id=rid,
        project_id=pid,
        graph=graph,
        content="材料",
        user_id=None,
    )
    await _execute_requirement_workflow(
        run_id=rid,
        project_id=pid,
        graph=graph,
        content="再次执行",
        user_id=None,
    )

    async with dbs.SessionLocal() as db:
        invocations = (
            await db.execute(
                select(SkillInvocation).order_by(SkillInvocation.attempt_no)
            )
        ).scalars().all()
        invocation = invocations[0]
    assert invocation.project_id == pid
    assert invocation.skill_name == "requirement-analysis"
    assert invocation.skill_source == "project"
    assert invocation.caller_type == "user"
    assert invocation.invocation_kind == "workflow"
    assert invocation.source_module == "requirement_workflow"
    assert invocation.pipeline_run_id == rid
    assert invocation.business_key == f"workflow:{rid}:node:analyze"
    assert invocation.status == "succeeded"
    assert [row.attempt_no for row in invocations] == [1, 2]


async def test_execute_requirement_workflow_marks_active_skill_cancelled(client, monkeypatch):
    from sqlalchemy import select
    from app.db import session as dbs
    from app.db.models import ModelConfig, PipelineRun, SkillInvocation, TestSuite

    await _login(client)
    pid = (await client.post("/api/projects", json={"name": "Cancelled Workflow"})).json()["id"]
    async with dbs.SessionLocal() as db:
        suite = TestSuite(project_id=pid, name="Suite")
        db.add(suite)
        await db.flush()
        run = PipelineRun(project_id=pid, suite_id=suite.id, model_config_ids=[], status="pending")
        db.add(run)
        db.add(ModelConfig(project_id=pid, provider="openai", model="test", is_default=True))
        await db.commit()
        rid = run.id

    async def cancelled_workflow(**_kwargs):
        yield {"kind": "node_start", "node_id": "analyze", "node_name": "需求分析"}
        raise asyncio.CancelledError("background task cancelled")

    monkeypatch.setattr("app.routers.requirements.execute_workflow", cancelled_workflow)
    monkeypatch.setattr("app.routers.requirements.SessionLocal", dbs.SessionLocal)
    from app.routers.requirements import _execute_requirement_workflow

    with pytest.raises(asyncio.CancelledError):
        await _execute_requirement_workflow(
            run_id=rid,
            project_id=pid,
            graph={"nodes": [{"id": "analyze", "data": {"skill": "requirement-analysis"}}], "edges": []},
            content="材料",
        )

    async with dbs.SessionLocal() as db:
        invocation = (await db.execute(select(SkillInvocation))).scalar_one()
    assert invocation.status == "cancelled"
    assert invocation.error_message == "background task cancelled"
