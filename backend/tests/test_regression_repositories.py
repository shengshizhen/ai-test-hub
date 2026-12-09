"""Project-isolation contracts for regression repositories."""

import pytest

from app.db import session as db_session
from app.db.models import (
    AutomationRegressionAlert,
    AutomationRegressionData,
    AutomationRegressionEnvironment,
    AutomationRegressionImport,
    AutomationRegressionReport,
    AutomationRegressionSchedule,
    AutomationRegressionTask,
)
from app.modules.regression.repositories import (
    data_repository,
    environment_repository,
    operation_repository,
    report_repository,
    task_repository,
)

pytestmark = pytest.mark.asyncio


async def _create_project(client, name: str) -> int:
    response = await client.post("/api/projects", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_repositories_never_return_another_projects_records(client):
    await client.post(
        "/api/auth/register",
        json={"username": "repository_user", "password": "secret123"},
    )
    await client.post(
        "/api/auth/login",
        json={"username": "repository_user", "password": "secret123"},
    )
    first_project_id = await _create_project(client, "仓储项目一")
    second_project_id = await _create_project(client, "仓储项目二")

    async with db_session.SessionLocal() as db:
        first_environment = AutomationRegressionEnvironment(
            project_id=first_project_id,
            name="项目一环境",
        )
        second_environment = AutomationRegressionEnvironment(
            project_id=second_project_id,
            name="项目二环境",
        )
        db.add_all([first_environment, second_environment])
        await db.flush()

        second_data = AutomationRegressionData(
            project_id=second_project_id,
            environment_id=second_environment.id,
            data_type="agent",
            verification_method="query_input",
            agent="仓储测试智能体",
        )
        second_task = AutomationRegressionTask(
            project_id=second_project_id,
            environment_id=second_environment.id,
            name="项目二任务",
        )
        second_import = AutomationRegressionImport(
            project_id=second_project_id,
            file_name="project-two.xlsx",
        )
        second_report = AutomationRegressionReport(
            project_id=second_project_id,
            title="项目二报告",
        )
        second_schedule = AutomationRegressionSchedule(
            project_id=second_project_id,
            environment_id=second_environment.id,
            name="项目二定时任务",
            cron="0 0 * * *",
        )
        second_alert = AutomationRegressionAlert(
            project_id=second_project_id,
            title="项目二告警",
        )
        db.add_all(
            [
                second_data,
                second_task,
                second_import,
                second_report,
                second_schedule,
                second_alert,
            ]
        )
        await db.commit()

        assert (
            await environment_repository.get_by_id(
                db, second_project_id, second_environment.id
            )
        ).id == second_environment.id
        assert await environment_repository.get_by_id(
            db, first_project_id, second_environment.id
        ) is None
        assert await data_repository.get_by_id(
            db, first_project_id, second_data.id
        ) is None
        assert await task_repository.get_by_id(
            db, first_project_id, second_task.id
        ) is None
        assert await report_repository.get_by_id(
            db, first_project_id, second_report.id
        ) is None
        assert await operation_repository.get_import_by_id(
            db, first_project_id, second_import.id
        ) is None
        assert await operation_repository.get_schedule_by_id(
            db, first_project_id, second_schedule.id
        ) is None
        assert await operation_repository.get_alert_by_id(
            db, first_project_id, second_alert.id
        ) is None
