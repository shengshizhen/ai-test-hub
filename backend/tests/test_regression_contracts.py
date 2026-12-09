"""Compatibility contracts for the implemented regression module."""

from app.main import app


REGRESSION_PREFIX = "/api/projects/{pid}/automation/regression"


EXPECTED_ROUTES = {
    ("GET", f"{REGRESSION_PREFIX}/overview"),
    ("GET", f"{REGRESSION_PREFIX}/environments"),
    ("POST", f"{REGRESSION_PREFIX}/environments"),
    ("GET", f"{REGRESSION_PREFIX}/environments/{{env_id:int}}"),
    ("PATCH", f"{REGRESSION_PREFIX}/environments/{{env_id:int}}"),
    ("DELETE", f"{REGRESSION_PREFIX}/environments/{{env_id:int}}"),
    ("POST", f"{REGRESSION_PREFIX}/environments/{{env_id:int}}/check"),
    ("GET", f"{REGRESSION_PREFIX}/environments/{{env_id:int}}/references"),
    ("GET", f"{REGRESSION_PREFIX}/data"),
    ("POST", f"{REGRESSION_PREFIX}/data"),
    ("GET", f"{REGRESSION_PREFIX}/data/{{data_id:int}}"),
    ("PATCH", f"{REGRESSION_PREFIX}/data/{{data_id:int}}"),
    ("DELETE", f"{REGRESSION_PREFIX}/data/{{data_id:int}}"),
    ("POST", f"{REGRESSION_PREFIX}/data/{{data_id:int}}/debug"),
    ("GET", f"{REGRESSION_PREFIX}/data/{{data_id:int}}/debug"),
    ("POST", f"{REGRESSION_PREFIX}/data/{{data_id:int}}/enable"),
    ("POST", f"{REGRESSION_PREFIX}/data/{{data_id:int}}/disable"),
    ("POST", f"{REGRESSION_PREFIX}/data/{{data_id:int}}/clone"),
    ("POST", f"{REGRESSION_PREFIX}/data/parse-share-link"),
    ("POST", f"{REGRESSION_PREFIX}/data/batch"),
    ("POST", f"{REGRESSION_PREFIX}/data/import"),
    ("GET", f"{REGRESSION_PREFIX}/data/import-template"),
    ("GET", f"{REGRESSION_PREFIX}/data/imports"),
    ("GET", f"{REGRESSION_PREFIX}/data/imports/{{import_id}}"),
    ("GET", f"{REGRESSION_PREFIX}/tasks"),
    ("POST", f"{REGRESSION_PREFIX}/tasks"),
    ("GET", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}"),
    ("DELETE", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}"),
    ("POST", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/cancel"),
    ("POST", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/retry"),
    ("POST", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/items/{{item_id:int}}/debug"),
    ("GET", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/items"),
    ("GET", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/items/{{item_id:int}}"),
    ("GET", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/progress"),
    ("POST", f"{REGRESSION_PREFIX}/tasks/{{task_id:int}}/generate-report"),
    ("GET", f"{REGRESSION_PREFIX}/reports"),
    ("GET", f"{REGRESSION_PREFIX}/reports/{{report_id:int}}"),
    ("GET", f"{REGRESSION_PREFIX}/reports/{{report_id:int}}/download"),
    ("DELETE", f"{REGRESSION_PREFIX}/reports/{{report_id:int}}"),
    ("GET", f"{REGRESSION_PREFIX}/worker/status"),
    ("GET", f"{REGRESSION_PREFIX}/schedules"),
    ("POST", f"{REGRESSION_PREFIX}/schedules"),
    ("PATCH", f"{REGRESSION_PREFIX}/schedules/{{schedule_id:int}}"),
    ("DELETE", f"{REGRESSION_PREFIX}/schedules/{{schedule_id:int}}"),
    ("GET", f"{REGRESSION_PREFIX}/alerts"),
    ("POST", f"{REGRESSION_PREFIX}/alerts/{{alert_id:int}}/read"),
}


def test_regression_route_contract_is_unchanged():
    actual = {
        (method, route.path)
        for route in app.routes
        if route.path.startswith(REGRESSION_PREFIX)
        for method in route.methods
    }

    assert actual == EXPECTED_ROUTES


def test_regression_list_indexes_cover_project_filters_and_ordering():
    from app.db.models import (
        AutomationRegressionData,
        AutomationRegressionReport,
        AutomationRegressionTask,
        AutomationRegressionTaskItem,
    )

    expected = {
        AutomationRegressionData.__table__: {
            "ix_regression_data_project_environment_id": ("project_id", "environment_id", "id"),
            "ix_regression_data_project_enabled_id": ("project_id", "is_enabled", "id"),
        },
        AutomationRegressionTask.__table__: {
            "ix_regression_tasks_project_status_id": ("project_id", "status", "id"),
            "ix_regression_tasks_project_environment_id": ("project_id", "environment_id", "id"),
        },
        AutomationRegressionTaskItem.__table__: {
            "ix_regression_task_items_task_status_id": ("task_id", "status", "id"),
        },
        AutomationRegressionReport.__table__: {
            "ix_regression_reports_project_status_id": ("project_id", "status", "id"),
            "ix_regression_reports_task_status_id": ("task_id", "status", "id"),
        },
    }

    for table, indexes in expected.items():
        actual = {index.name: tuple(column.name for column in index.columns) for index in table.indexes}
        for name, columns in indexes.items():
            assert actual.get(name) == columns


def test_regression_index_migration_creates_indexes_for_existing_tables(tmp_path):
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.models import AutomationRegressionData, AutomationRegressionReport, AutomationRegressionTask, AutomationRegressionTaskItem
    from app.db.session import _ensure_regression_indexes

    async def verify_indexes():
        engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'regression-indexes.db'}")
        try:
            async with engine.begin() as conn:
                for model in (
                    AutomationRegressionData,
                    AutomationRegressionTask,
                    AutomationRegressionTaskItem,
                    AutomationRegressionReport,
                ):
                    await conn.run_sync(model.__table__.create, checkfirst=True)
                for index in tuple(AutomationRegressionData.__table__.indexes) + tuple(AutomationRegressionTask.__table__.indexes) + tuple(AutomationRegressionTaskItem.__table__.indexes) + tuple(AutomationRegressionReport.__table__.indexes):
                    await conn.run_sync(index.drop, checkfirst=True)
                await _ensure_regression_indexes(conn)
                rows = (await conn.execute(text("SELECT name FROM sqlite_master WHERE type='index'"))).scalars().all()
                assert {
                    "ix_regression_data_project_environment_id",
                    "ix_regression_data_project_enabled_id",
                    "ix_regression_tasks_project_status_id",
                    "ix_regression_tasks_project_environment_id",
                    "ix_regression_task_items_task_status_id",
                    "ix_regression_reports_project_status_id",
                    "ix_regression_reports_task_status_id",
                }.issubset(set(rows))
        finally:
            await engine.dispose()

    asyncio.run(verify_indexes())
