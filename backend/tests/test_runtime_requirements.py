from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateColumn
from sqlalchemy.ext.asyncio import create_async_engine


def test_sqlalchemy_async_runtime_declares_greenlet():
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    declared = {
        line.strip().split(">=", 1)[0].split("==", 1)[0]
        for line in requirements.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert "greenlet" in declared


def test_mysql_async_runtime_declares_aiomysql():
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    declared = {
        line.strip().split(">=", 1)[0].split("==", 1)[0]
        for line in requirements.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert "aiomysql" in declared


@pytest.mark.asyncio
async def test_project_git_columns_are_additively_migrated_for_sqlite(tmp_path):
    from app.db import session as dbs

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'legacy.db'}")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "CREATE TABLE projects ("
                "id INTEGER PRIMARY KEY, "
                "name VARCHAR(120) NOT NULL"
                ")"
            )
        )
        await conn.execute(text("INSERT INTO projects (id, name) VALUES (1, 'legacy')"))

        await dbs._ensure_project_git_columns(conn)
        await dbs._ensure_project_git_columns(conn)

        columns = {
            row[1]: row
            for row in (
                await conn.execute(text("PRAGMA table_info(projects)"))
            ).fetchall()
        }
        migrated = (
            await conn.execute(
                text(
                    "SELECT git_repository_url, git_base_branch "
                    "FROM projects WHERE id=1"
                )
            )
        ).one()

    assert columns["git_repository_url"][2].upper() == "VARCHAR(1024)"
    assert columns["git_base_branch"][3] == 1
    assert migrated == (None, "main")
    await engine.dispose()


@pytest.mark.asyncio
async def test_project_git_columns_are_additively_migrated_for_mysql():
    from app.db import session as dbs
    from app.db.models import Project

    columns = {"id", "name"}
    statements = []

    class Conn:
        dialect = mysql.dialect()

        async def execute(self, statement):
            sql = str(statement)
            statements.append(sql)
            if sql == "SHOW COLUMNS FROM projects":
                return SimpleNamespace(
                    fetchall=lambda: [(column,) for column in sorted(columns)]
                )
            if sql.startswith("ALTER TABLE projects ADD COLUMN"):
                columns.add(sql.split()[5])
            return SimpleNamespace(fetchall=lambda: [])

    conn = Conn()
    await dbs._ensure_project_git_columns(conn)
    await dbs._ensure_project_git_columns(conn)

    repository_column_ddl = str(
        CreateColumn(Project.__table__.c.git_repository_url).compile(
            dialect=conn.dialect
        )
    )
    branch_column_ddl = str(
        CreateColumn(Project.__table__.c.git_base_branch).compile(
            dialect=conn.dialect
        )
    )
    assert columns >= {"git_repository_url", "git_base_branch"}
    assert repository_column_ddl == "git_repository_url VARCHAR(1024)"
    assert branch_column_ddl == (
        "git_base_branch VARCHAR(255) NOT NULL DEFAULT 'main'"
    )
    assert statements.count(
        f"ALTER TABLE projects ADD COLUMN {repository_column_ddl}"
    ) == 1
    assert statements.count(
        f"ALTER TABLE projects ADD COLUMN {branch_column_ddl}"
    ) == 1


@pytest.mark.asyncio
async def test_pipeline_run_archive_columns_are_additively_migrated_for_sqlite(
    tmp_path,
):
    from app.db import session as dbs

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'legacy-runs.db'}"
    )
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "CREATE TABLE pipeline_runs ("
                "id INTEGER PRIMARY KEY, "
                "project_id INTEGER NOT NULL"
                ")"
            )
        )
        await conn.execute(
            text("INSERT INTO pipeline_runs (id, project_id) VALUES (1, 7)")
        )

        await dbs._ensure_pipeline_runs_requirement_id(conn)
        await dbs._ensure_pipeline_runs_requirement_id(conn)

        columns = {
            row[1]: row
            for row in (
                await conn.execute(text("PRAGMA table_info(pipeline_runs)"))
            ).fetchall()
        }
        migrated = (
            await conn.execute(
                text(
                    "SELECT archive_git_branch, archive_git_commit_sha, "
                    "archive_git_repository_url, archive_git_base_branch "
                    "FROM pipeline_runs WHERE id=1"
                )
            )
        ).one()

    assert columns["archive_git_branch"][2].upper() == "VARCHAR(255)"
    assert columns["archive_git_commit_sha"][2].upper() == "VARCHAR(64)"
    assert columns["archive_git_repository_url"][2].upper() == "VARCHAR(1024)"
    assert columns["archive_git_base_branch"][2].upper() == "VARCHAR(255)"
    assert migrated == (None, None, None, None)
    await engine.dispose()


@pytest.mark.asyncio
async def test_pipeline_run_archive_columns_are_additively_migrated_for_mysql():
    from app.db import session as dbs
    from app.db.models import PipelineRun

    columns = {"id", "project_id"}
    statements = []

    class Conn:
        dialect = mysql.dialect()

        async def execute(self, statement):
            sql = str(statement)
            statements.append(sql)
            if sql == "SHOW COLUMNS FROM pipeline_runs":
                return SimpleNamespace(
                    fetchall=lambda: [(column,) for column in sorted(columns)]
                )
            if sql.startswith("ALTER TABLE pipeline_runs ADD COLUMN"):
                columns.add(sql.split()[5])
            return SimpleNamespace(fetchall=lambda: [])

    conn = Conn()
    await dbs._ensure_pipeline_runs_requirement_id(conn)
    await dbs._ensure_pipeline_runs_requirement_id(conn)

    branch_column_ddl = str(
        CreateColumn(PipelineRun.__table__.c.archive_git_branch).compile(
            dialect=conn.dialect
        )
    )
    sha_column_ddl = str(
        CreateColumn(PipelineRun.__table__.c.archive_git_commit_sha).compile(
            dialect=conn.dialect
        )
    )
    repository_column_ddl = str(
        CreateColumn(PipelineRun.__table__.c.archive_git_repository_url).compile(
            dialect=conn.dialect
        )
    )
    base_branch_column_ddl = str(
        CreateColumn(PipelineRun.__table__.c.archive_git_base_branch).compile(
            dialect=conn.dialect
        )
    )
    assert columns >= {
        "archive_git_branch",
        "archive_git_commit_sha",
        "archive_git_repository_url",
        "archive_git_base_branch",
    }
    assert branch_column_ddl == "archive_git_branch VARCHAR(255)"
    assert sha_column_ddl == "archive_git_commit_sha VARCHAR(64)"
    assert repository_column_ddl == "archive_git_repository_url VARCHAR(1024)"
    assert base_branch_column_ddl == "archive_git_base_branch VARCHAR(255)"
    assert statements.count(
        f"ALTER TABLE pipeline_runs ADD COLUMN {branch_column_ddl}"
    ) == 1
    assert statements.count(
        f"ALTER TABLE pipeline_runs ADD COLUMN {sha_column_ddl}"
    ) == 1
    assert statements.count(
        f"ALTER TABLE pipeline_runs ADD COLUMN {repository_column_ddl}"
    ) == 1
    assert statements.count(
        f"ALTER TABLE pipeline_runs ADD COLUMN {base_branch_column_ddl}"
    ) == 1
