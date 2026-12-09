from pathlib import Path

import pytest
from sqlalchemy import select

from app.config import settings
from app.db import session as db_session
from app.db.models import PipelineRun, Project, RequirementChatMessage
from app.services import requirement_chat_service


pytestmark = pytest.mark.asyncio


async def _login(client, username: str = "mode_owner") -> None:
    await client.post(
        "/api/auth/register",
        json={"username": username, "password": "secret123"},
    )
    response = await client.post(
        "/api/auth/login",
        json={"username": username, "password": "secret123"},
    )
    assert response.status_code == 200


async def _project_and_requirement(client) -> tuple[int, int]:
    await _login(client)
    project = await client.post("/api/projects", json={"name": "百工"})
    assert project.status_code == 201, project.text
    pid = project.json()["id"]
    requirement = await client.post(
        f"/api/projects/{pid}/requirements",
        json={"title": "需求一"},
    )
    assert requirement.status_code == 201, requirement.text
    return pid, requirement.json()["id"]


async def test_project_and_requirement_use_isolated_workspace_tree(
    client, tmp_path, monkeypatch,
):
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)

    pid, rid = await _project_and_requirement(client)

    project_root = workspace / f"{pid}-百工"
    task_root = project_root / "tasks" / f"{rid}-需求一"
    assert (project_root / "kb").is_dir()
    assert (project_root / "Skills").is_dir()
    assert (task_root / "input").is_dir()
    assert (task_root / "output").is_dir()
    assert not (workspace / "projects").exists()


async def test_chat_discovers_only_the_current_projects_skills(
    tmp_path, monkeypatch,
):
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    first = Project(id=1, name="百工", source="local")
    second = Project(id=2, name="别的项目", source="local")
    for project, skill_name in (
        (first, "baigong-skill"),
        (second, "other-skill"),
    ):
        skill_dir = (
            workspace
            / f"{project.id}-{project.name}"
            / "Skills"
            / skill_name
        )
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(
            "---\n"
            f"name: {skill_name}\n"
            f"description: {skill_name}\n"
            "---\n\n"
            "# Skill\n",
            encoding="utf-8",
        )

    assert set(
        await requirement_chat_service._candidate_skills(None, first)
    ) == {"baigong-skill"}


async def test_switching_execution_mode_requires_confirmation_and_clears_old_data(
    client, tmp_path, monkeypatch,
):
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    pid, rid = await _project_and_requirement(client)

    first = await client.put(
        f"/api/projects/{pid}/requirements/{rid}/execution-mode",
        json={"mode": "chat", "confirm": False},
    )
    assert first.status_code == 200, first.text
    assert first.json()["execution_mode"] == "chat"

    async with db_session.SessionLocal() as db:
        db.add(
            RequirementChatMessage(
                project_id=pid,
                requirement_id=rid,
                user_id=None,
                role="assistant",
                content="旧对话内容",
            )
        )
        await db.commit()

    task_root = workspace / f"{pid}-百工" / "tasks" / f"{rid}-需求一"
    old_output = task_root / "output" / "old.md"
    old_output.write_text("旧产物", encoding="utf-8")

    conflict = await client.put(
        f"/api/projects/{pid}/requirements/{rid}/execution-mode",
        json={"mode": "workflow", "confirm": False},
    )
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == "切换执行方式将删除原执行方式产生的全部数据"
    assert old_output.is_file()

    switched = await client.put(
        f"/api/projects/{pid}/requirements/{rid}/execution-mode",
        json={"mode": "workflow", "confirm": True},
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["execution_mode"] == "workflow"
    assert not old_output.exists()
    assert (task_root / "input").is_dir()
    assert (task_root / "output").is_dir()

    pipeline = await client.post(
        f"/api/projects/{pid}/pipelines",
        json={
            "name": "需求编排",
            "pipeline_type": "设计流程",
            "graph": {
                "nodes": [
                    {
                        "id": "analyze",
                        "type": "requirement-analysis",
                        "data": {
                            "label": "需求分析",
                            "skill": "requirement-analysis",
                        },
                    }
                ],
                "edges": [],
            },
        },
    )
    assert pipeline.status_code == 201, pipeline.text
    bound = await client.put(
        f"/api/projects/{pid}/requirements/{rid}/pipeline",
        json={"pipeline_id": pipeline.json()["id"]},
    )
    assert bound.status_code == 200, bound.text
    material = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/material/upload",
        files={"file": ("requirement.md", b"# requirement", "text/markdown")},
    )
    assert material.status_code == 201, material.text
    run = await client.post(
        f"/api/projects/{pid}/requirements/{rid}/workflow-runs"
    )
    assert run.status_code == 201, run.text
    workflow_output = task_root / "output" / "1-需求分析" / "old.md"
    workflow_output.write_text("旧编排产物", encoding="utf-8")

    switched_back = await client.put(
        f"/api/projects/{pid}/requirements/{rid}/execution-mode",
        json={"mode": "chat", "confirm": True},
    )
    assert switched_back.status_code == 200, switched_back.text
    assert switched_back.json()["execution_mode"] == "chat"
    assert switched_back.json()["pipeline_id"] is None
    assert not workflow_output.exists()

    async with db_session.SessionLocal() as db:
        messages = (
            await db.execute(
                select(RequirementChatMessage).where(
                    RequirementChatMessage.requirement_id == rid
                )
            )
        ).scalars().all()
        runs = (
            await db.execute(
                select(PipelineRun).where(PipelineRun.requirement_id == rid)
            )
        ).scalars().all()
    assert messages == []
    assert runs == []
