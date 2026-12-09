"""TeamCycle project and requirement shadow synchronization tests."""

import asyncio
import importlib.util

import pytest
from sqlalchemy import func, select
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import OperationalError

from app.db import session as dbs
from app.db.models import Project, ProjectMember, Requirement, User
from app.services import teamcycle_sync

pytestmark = pytest.mark.asyncio


PROJECT_ROW = {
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

REAL_PROJECT_ROW = {
    "id": 596,
    "projectName": "百语",
    "projectKey": "AIOT",
    "createName": "张战举",
    "createLoginName": "zhanju.zhang",
    "manager": "张战举,王奎鹃",
    "managerId": "zhanju.zhang,kuijuan.wang",
    "projectDesc": "",
    "processTemplateId": 68,
    "createTime": "2026-05-09 14:14:00",
    "projectType": 0,
    "departmented": 0,
    "business": "AaaS",
    "department": "",
    "qaStatistics": 0,
}

REQUIREMENT_ROW = {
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


async def test_teamcycle_sync_module_is_available():
    assert importlib.util.find_spec("app.services.teamcycle_sync") is not None


async def test_teamcycle_sync_exposes_project_and_requirement_upserts():
    assert callable(getattr(teamcycle_sync, "sync_projects", None))
    assert callable(getattr(teamcycle_sync, "sync_requirements", None))


async def _user(db, username: str) -> User:
    user = User(username=username, password_hash="not-used")
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def test_sync_projects_creates_shadow_and_membership():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "first-reader")

        projects = await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW])

        assert len(projects) == 1
        project = projects[0]
        assert project.source == "teamcycle"
        assert project.external_project_id == "596"
        assert project.external_project_key == "ATP"
        assert project.name == "自动化测试平台"
        assert project.owner_id == user.id
        assert project.external_visible is True
        assert project.external_metadata == {
            "manager": "王经理",
            "manager_id": "88",
            "create_name": "创建人",
            "create_login_name": "creator",
            "description": "TeamCycle 项目",
            "business": "质量平台",
            "department": "研发部",
            "template_id": 12,
            "is_qa": True,
            "create_time": "2026-07-01 09:30:00",
        }
        membership = await db.get(ProjectMember, (project.id, user.id))
        assert membership is not None
        assert membership.role == "owner"


async def test_sync_projects_accepts_real_project_list_fields():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "real-project-reader")

        project = (
            await teamcycle_sync.sync_projects(db, user, [REAL_PROJECT_ROW])
        )[0]

        assert project.name == "百语"
        assert project.external_project_key == "AIOT"
        assert project.external_metadata == {
            "manager": "张战举,王奎鹃",
            "manager_id": "zhanju.zhang,kuijuan.wang",
            "create_name": "张战举",
            "create_login_name": "zhanju.zhang",
            "description": None,
            "business": "AaaS",
            "department": None,
            "template_id": 68,
            "is_qa": False,
            "create_time": "2026-05-09 14:14:00",
        }


async def test_sync_projects_is_idempotent_updates_metadata_and_preserves_owner():
    async with dbs.SessionLocal() as db:
        owner = await _user(db, "shadow-owner")
        first = (await teamcycle_sync.sync_projects(db, owner, [PROJECT_ROW]))[0]
        second_user = await _user(db, "second-reader")
        changed = {**PROJECT_ROW, "projectName": "自动化质量平台", "manager": "新经理"}

        second = (await teamcycle_sync.sync_projects(db, second_user, [changed]))[0]

        assert second.id == first.id
        assert second.owner_id == owner.id
        assert second.name == "自动化质量平台"
        assert second.external_metadata["manager"] == "新经理"
        assert await db.scalar(
            select(func.count()).select_from(Project).where(Project.source == "teamcycle")
        ) == 1
        membership = await db.get(ProjectMember, (first.id, second_user.id))
        assert membership is not None
        assert membership.role == "member"


async def test_sync_projects_hides_missing_rows_and_restores_same_shadow():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "visibility-reader")
        original = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]

        assert await teamcycle_sync.sync_projects(db, user, []) == []
        await db.refresh(original)
        assert original.external_visible is False

        restored = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        assert restored.id == original.id
        assert restored.external_visible is True


async def test_sync_requirements_is_idempotent_and_does_not_hide_other_pages():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "requirement-reader")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]

        first_sync = await teamcycle_sync.sync_requirements(
            db, project, [REQUIREMENT_ROW]
        )
        assert len(first_sync) == 1
        first = first_sync[0]
        first.prd_filename = "projects/596/requirements/26606/primary.md"
        await db.commit()
        changed = {
            **REQUIREMENT_ROW,
            "requirementTitle": "更新后的需求",
            "statusName": "方案设计中",
        }
        second = (await teamcycle_sync.sync_requirements(db, project, [changed]))[0]

        assert second.id == first.id
        assert second.source == "teamcycle"
        assert second.project_id == project.id
        assert second.external_project_id == "596"
        assert second.external_requirement_id == "26606"
        assert second.external_version_id == "7001"
        assert second.external_state == "communicating"
        assert second.external_status_name == "方案设计中"
        assert second.title == "更新后的需求"
        assert second.manager == "郑鑫鑫"
        assert second.external_test_manager == "徐垚"
        assert second.prd_filename == "projects/596/requirements/26606/primary.md"
        assert await db.scalar(
            select(func.count())
            .select_from(Requirement)
            .where(Requirement.source == "teamcycle")
        ) == 1

        other_page = {
            **REQUIREMENT_ROW,
            "id": 26607,
            "requirementTitle": "第二页需求",
        }
        other = (await teamcycle_sync.sync_requirements(db, project, [other_page]))[0]
        assert await teamcycle_sync.sync_requirements(db, project, []) == []
        await db.refresh(second)
        await db.refresh(other)
        assert second.external_visible is True
        assert other.external_visible is True

        restored = (
            await teamcycle_sync.sync_requirements(db, project, [REQUIREMENT_ROW])
        )[0]
        assert restored.id == first.id
        assert restored.external_visible is True


async def test_sync_requirement_maps_unassigned_version_sentinel_to_none():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "unassigned-version-reader")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        unassigned = {**REQUIREMENT_ROW, "versionId": -1}

        requirement = (
            await teamcycle_sync.sync_requirements(db, project, [unassigned])
        )[0]

        assert requirement.external_version_id is None


@pytest.mark.parametrize("version_id", [0, -2])
async def test_sync_requirement_rejects_other_nonpositive_version_ids(version_id):
    async with dbs.SessionLocal() as db:
        user = await _user(db, f"invalid-version-{version_id}")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        invalid = {**REQUIREMENT_ROW, "versionId": version_id}

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_requirements(db, project, [invalid])


async def test_requirement_manager_prefers_custom_owner_and_falls_back_to_creator():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "paginated-manager-reader")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        custom = {
            **REQUIREMENT_ROW,
            "manager": None,
            "requirementState": 35010,
            "createPersionName": "创建人",
            "customCols": {"负责人": "自定义负责人", "测试负责人": "徐垚"},
        }
        fallback = {
            **REQUIREMENT_ROW,
            "id": 26607,
            "manager": None,
            "createPersionName": "创建人",
            "customCols": {},
        }

        first, second = await teamcycle_sync.sync_requirements(
            db, project, [custom, fallback]
        )

        assert first.manager == "自定义负责人"
        assert first.external_test_manager == "徐垚"
        assert first.external_state == "35010"
        assert second.manager == "创建人"


async def test_identical_requirement_ids_in_different_external_projects_are_distinct():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "multi-project-reader")
        second_project_row = {
            **PROJECT_ROW,
            "id": 597,
            "projectName": "另一个项目",
            "projectKey": "OTHER",
        }
        first_project, second_project = await teamcycle_sync.sync_projects(
            db, user, [PROJECT_ROW, second_project_row]
        )
        first_sync = await teamcycle_sync.sync_requirements(
            db, first_project, [REQUIREMENT_ROW]
        )
        assert len(first_sync) == 1
        first_req = first_sync[0]
        second_req_row = {
            **REQUIREMENT_ROW,
            "projectId": 597,
            "projectName": "另一个项目",
        }
        second_req = (
            await teamcycle_sync.sync_requirements(
                db, second_project, [second_req_row]
            )
        )[0]

        assert first_req.id != second_req.id
        assert first_req.external_requirement_id == second_req.external_requirement_id
        assert first_req.external_project_id == "596"
        assert second_req.external_project_id == "597"


async def test_invalid_project_rows_do_not_hide_previous_sync():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "validation-reader")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_projects(db, user, [{"id": 999}])

        await db.refresh(project)
        assert project.external_visible is True


async def test_invalid_requirement_rows_do_not_hide_previous_sync():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "requirement_validation")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        requirement = (
            await teamcycle_sync.sync_requirements(db, project, [REQUIREMENT_ROW])
        )[0]

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_requirements(db, project, [{"id": 9000}])

        await db.refresh(requirement)
        assert requirement.external_visible is True


async def test_non_id_field_validation_precedes_project_mutation():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "typed_validation")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        invalid = {**PROJECT_ROW, "managerId": "not an identifier"}

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_projects(db, user, [invalid])

        await db.refresh(project)
        assert project.external_visible is True
        assert project.external_metadata["manager_id"] == "88"


@pytest.mark.parametrize("manager_id", [0, -1])
async def test_numeric_manager_id_must_remain_positive(manager_id):
    async with dbs.SessionLocal() as db:
        user = await _user(db, f"invalid-manager-{manager_id}")
        invalid = {**PROJECT_ROW, "managerId": manager_id}

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_projects(db, user, [invalid])


async def test_requirement_length_validation_precedes_mutation():
    async with dbs.SessionLocal() as db:
        user = await _user(db, "length_validation")
        project = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        requirement = (
            await teamcycle_sync.sync_requirements(db, project, [REQUIREMENT_ROW])
        )[0]
        invalid = {**REQUIREMENT_ROW, "requirementTitle": "x" * 201}

        with pytest.raises(ValueError):
            await teamcycle_sync.sync_requirements(db, project, [invalid])

        await db.refresh(requirement)
        assert requirement.title == REQUIREMENT_ROW["requirementTitle"]
        assert requirement.external_visible is True


async def test_concurrent_first_project_sync_is_conflict_safe():
    async with dbs.SessionLocal() as setup_db:
        first_user = User(username="concurrent_first", password_hash="not-used")
        second_user = User(username="concurrent_second", password_hash="not-used")
        setup_db.add_all([first_user, second_user])
        await setup_db.commit()
        first_user_id = first_user.id
        second_user_id = second_user.id

    async with dbs.SessionLocal() as first_db, dbs.SessionLocal() as second_db:
        first = await first_db.get(User, first_user_id)
        second = await second_db.get(User, second_user_id)
        results = await asyncio.gather(
            teamcycle_sync.sync_projects(first_db, first, [PROJECT_ROW]),
            teamcycle_sync.sync_projects(second_db, second, [PROJECT_ROW]),
            return_exceptions=True,
        )

    failures = [result for result in results if isinstance(result, Exception)]
    assert failures == []
    async with dbs.SessionLocal() as db:
        projects = (
            await db.execute(
                select(Project).where(Project.source == "teamcycle")
            )
        ).scalars().all()
        assert len(projects) == 1
        assert await db.get(ProjectMember, (projects[0].id, first_user_id)) is not None
        assert await db.get(ProjectMember, (projects[0].id, second_user_id)) is not None


@pytest.mark.parametrize(
    "invalid_id",
    [
        596.0,
        596.25,
        True,
        float("inf"),
        float("-inf"),
        float("nan"),
        "+596",
        "-596",
        " 596",
        "596 ",
        "٠١٢",
        "0",
        0,
        -1,
        "1" * 129,
        int("1" * 129),
    ],
)
async def test_project_ids_reject_noncanonical_or_overlong_values_before_mutation(
    invalid_id,
):
    async with dbs.SessionLocal() as db:
        user = await _user(db, f"invalid_id_{abs(hash(repr(invalid_id)))}")
        original = (await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW]))[0]
        invalid = {**PROJECT_ROW, "id": invalid_id}
        caught = None

        try:
            await teamcycle_sync.sync_projects(db, user, [invalid])
        except Exception as exc:  # assertion below verifies the normalized error contract
            caught = exc

        assert isinstance(caught, ValueError)
        await db.refresh(original)
        assert original.external_visible is True
        assert original.external_project_id == "596"


async def test_digit_string_ids_are_normalized_and_rows_are_canonically_sorted():
    second_project = {
        **PROJECT_ROW,
        "id": "00597",
        "projectName": "第二项目",
        "projectKey": "SECOND",
    }
    normalized_projects = teamcycle_sync._normalize_project_rows(
        [second_project, {**PROJECT_ROW, "id": "00596"}]
    )

    assert [row["external_id"] for row in normalized_projects] == ["596", "597"]
    lock_order_projects = teamcycle_sync._normalize_project_rows(
        [
            {**PROJECT_ROW, "id": "2", "projectKey": "TWO"},
            {**PROJECT_ROW, "id": "10", "projectKey": "TEN"},
        ]
    )
    assert [row["external_id"] for row in lock_order_projects] == ["10", "2"]

    shadow = Project(
        id=10,
        name="影子项目",
        owner_id=1,
        source="teamcycle",
        external_project_id="596",
    )
    second_requirement = {
        **REQUIREMENT_ROW,
        "id": "26607",
        "requirementTitle": "第二需求",
    }
    normalized_requirements = teamcycle_sync._normalize_requirement_rows(
        shadow, [second_requirement, {**REQUIREMENT_ROW, "id": "26606"}]
    )

    assert [row["external_id"] for row in normalized_requirements] == [
        "26606",
        "26607",
    ]


async def test_snapshot_transaction_retry_helper_is_available():
    assert callable(
        getattr(teamcycle_sync, "_run_snapshot_transaction", None)
    )


class _MySQLRetrySession:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def get_bind(self):
        return type(
            "Bind",
            (),
            {"dialect": type("Dialect", (), {"name": "mysql"})()},
        )()

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1


@pytest.mark.parametrize("retry_code", [1213, 1205, "40001"])
async def test_mysql_snapshot_transaction_retries_with_rollback(retry_code):
    session = _MySQLRetrySession()
    attempts = 0

    async def operation():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise OperationalError(
                "snapshot",
                {},
                Exception(retry_code, "retryable transaction failure"),
            )
        return "committed"

    caught = None
    result = None
    try:
        result = await teamcycle_sync._run_snapshot_transaction(
            session, operation, max_attempts=3
        )
    except Exception as exc:  # assertion below verifies retry containment
        caught = exc

    assert caught is None
    assert result == "committed"
    assert attempts == 3
    assert session.rollbacks == 2
    assert session.commits == 1


async def test_mysql_serialization_sqlstate_attribute_is_retryable():
    session = _MySQLRetrySession()
    original = Exception("serialization failure")
    original.sqlstate = "40001"
    error = OperationalError("snapshot", {}, original)

    assert teamcycle_sync._is_retryable_mysql_transaction_error(
        session, error
    )


async def test_mysql_snapshot_transaction_stops_after_bounded_retries():
    session = _MySQLRetrySession()
    attempts = 0
    conflict_type = getattr(teamcycle_sync, "TeamCycleSyncConflict", None)
    assert conflict_type is not None

    async def operation():
        nonlocal attempts
        attempts += 1
        raise OperationalError(
            "snapshot", {}, Exception(1213, "deadlock")
        )

    caught = None
    try:
        await teamcycle_sync._run_snapshot_transaction(
            session, operation, max_attempts=3
        )
    except Exception as exc:
        caught = exc

    assert isinstance(caught, conflict_type)
    assert str(caught) == "TeamCycle 同步事务冲突，请稍后重试"
    assert attempts == 3
    assert session.rollbacks == 3
    assert session.commits == 0


async def test_mysql_snapshot_transaction_does_not_retry_other_failures():
    session = _MySQLRetrySession()
    attempts = 0

    async def operation():
        nonlocal attempts
        attempts += 1
        raise OperationalError(
            "snapshot", {}, Exception(1062, "duplicate key")
        )

    caught = None
    try:
        await teamcycle_sync._run_snapshot_transaction(
            session, operation, max_attempts=3
        )
    except Exception as exc:
        caught = exc

    assert isinstance(caught, OperationalError)
    assert attempts == 1
    assert session.rollbacks == 1
    assert session.commits == 0


async def test_mysql_snapshot_locks_compile_in_canonical_identity_order():
    project_lock_factory = getattr(
        teamcycle_sync, "_project_snapshot_lock", None
    )
    requirement_lock_factory = getattr(
        teamcycle_sync, "_requirement_snapshot_lock", None
    )
    assert callable(project_lock_factory)
    assert callable(requirement_lock_factory)

    project_sql = str(
        project_lock_factory().compile(dialect=mysql.dialect())
    )
    requirement_sql = str(
        requirement_lock_factory("596").compile(dialect=mysql.dialect())
    )

    assert "ORDER BY projects.external_project_id" in project_sql
    assert "FOR UPDATE" in project_sql
    assert (
        "ORDER BY requirements.external_requirement_id" in requirement_sql
    )
    assert "FOR UPDATE" in requirement_sql


async def test_sync_functions_use_complete_snapshot_retry_boundary(monkeypatch):
    calls = []
    original = teamcycle_sync._run_snapshot_transaction

    async def tracking_runner(db, operation, *, max_attempts=3):
        calls.append("snapshot")
        return await original(db, operation, max_attempts=max_attempts)

    monkeypatch.setattr(
        teamcycle_sync, "_run_snapshot_transaction", tracking_runner
    )
    async with dbs.SessionLocal() as db:
        user = await _user(db, "retry_boundary")
        project = (
            await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW])
        )[0]
        await teamcycle_sync.sync_requirements(
            db, project, [REQUIREMENT_ROW]
        )

    assert calls == ["snapshot", "snapshot"]


class _MySQLCompileSession:
    def __init__(self):
        self.statements = []

    def get_bind(self):
        return type("Bind", (), {"dialect": mysql.dialect()})()

    async def execute(self, statement):
        self.statements.append(statement)

    async def flush(self):
        return None


async def test_mysql_conflict_safe_upserts_compile_for_all_shadow_identities():
    session = _MySQLCompileSession()
    await teamcycle_sync._insert_ignore(
        session,
        Project,
        {
            "name": "项目",
            "owner_id": 1,
            "source": "teamcycle",
            "external_project_id": "596",
        },
        conflict_columns=["source", "external_project_id"],
    )
    await teamcycle_sync._insert_ignore(
        session,
        ProjectMember,
        {"project_id": 1, "user_id": 1, "role": "owner"},
        conflict_columns=["project_id", "user_id"],
    )
    await teamcycle_sync._insert_ignore(
        session,
        Requirement,
        {
            "project_id": 1,
            "title": "需求",
            "manager": "",
            "source": "teamcycle",
            "external_project_id": "596",
            "external_requirement_id": "26606",
        },
        conflict_columns=[
            "source",
            "external_project_id",
            "external_requirement_id",
        ],
    )

    compiled = [
        str(statement.compile(dialect=mysql.dialect()))
        for statement in session.statements
    ]
    assert len(compiled) == 3
    assert all("ON DUPLICATE KEY UPDATE" in sql for sql in compiled)


async def test_exhausted_snapshot_retries_rollback_visibility_changes(
    monkeypatch,
):
    async with dbs.SessionLocal() as db:
        user = await _user(db, "rollback_snapshot")
        second_project = {
            **PROJECT_ROW,
            "id": 597,
            "projectName": "第二项目",
            "projectKey": "SECOND",
        }
        await teamcycle_sync.sync_projects(
            db, user, [PROJECT_ROW, second_project]
        )
        commit_attempts = 0

        async def failing_commit():
            nonlocal commit_attempts
            commit_attempts += 1
            raise OperationalError(
                "commit", {}, Exception(1213, "deadlock")
            )

        monkeypatch.setattr(db, "commit", failing_commit)
        monkeypatch.setattr(
            teamcycle_sync,
            "_is_retryable_mysql_transaction_error",
            lambda _db, _exc: True,
        )
        caught = None
        try:
            await teamcycle_sync.sync_projects(db, user, [PROJECT_ROW])
        except Exception as exc:
            caught = exc

        assert isinstance(caught, teamcycle_sync.TeamCycleSyncConflict)
        assert str(caught) == "TeamCycle 同步事务冲突，请稍后重试"
        assert commit_attempts == 3
        visible_ids = (
            await db.execute(
                select(Project.external_project_id)
                .where(
                    Project.source == "teamcycle",
                    Project.external_visible.is_(True),
                )
                .order_by(Project.external_project_id)
            )
        ).scalars().all()
        assert list(visible_ids) == ["596", "597"]
