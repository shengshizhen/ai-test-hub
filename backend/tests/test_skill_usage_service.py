from __future__ import annotations

import asyncio
import json
from datetime import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import IntegrityError, OperationalError

from app.db import session as db_session
from app.db.models import (
    Project,
    SkillInvocation,
    SkillInvocationAttemptCounter,
    User,
)
from app.services import skill_usage_service as service


async def _seed_project() -> int:
    async with db_session.SessionLocal() as db:
        user = User(username="skill-owner", password_hash="x")
        db.add(user)
        await db.flush()
        project = Project(name="Skill Project", owner_id=user.id)
        db.add(project)
        await db.commit()
        return project.id


def _context(project_id: int, **overrides) -> service.SkillInvocationContext:
    values = {
        "project_id": project_id,
        "skill_name": "example-skill",
        "skill_version": "v1",
        "skill_source": "system",
        "caller_type": "user",
        "invocation_kind": "explicit",
        "source_module": "chat",
    }
    values.update(overrides)
    return service.SkillInvocationContext(**values)


async def _get_invocation(invocation_id: str) -> SkillInvocation:
    async with db_session.SessionLocal() as db:
        result = await db.execute(
            select(SkillInvocation).where(
                SkillInvocation.invocation_id == invocation_id
            )
        )
        return result.scalar_one()


@pytest.mark.asyncio
async def test_finish_success_records_duration_and_merges_metadata():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(project_id, metadata={"operation": "read", "input_count": 1})
    )

    await service.finish_success(
        invocation_id,
        {"result_count": 3},
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "succeeded"
    assert invocation.finished_at is not None
    assert invocation.duration_ms is not None
    assert invocation.duration_ms >= 0
    assert invocation.metadata_json == {
        "operation": "read",
        "input_count": 1,
        "result_count": 3,
    }


@pytest.mark.asyncio
async def test_finish_uses_database_clock_when_python_utc_differs(monkeypatch):
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))
    monkeypatch.setattr(service, "_utcnow", lambda: datetime(2000, 1, 1))

    await service.finish_success(invocation_id)

    invocation = await _get_invocation(invocation_id)
    assert invocation.finished_at >= invocation.started_at
    assert invocation.duration_ms >= 0


@pytest.mark.asyncio
async def test_finish_failure_records_error_type_and_truncates_message():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))

    error_message = "Authorization=Bearer top-secret; " + "x" * 2100
    await service.finish_failure(invocation_id, ValueError(error_message))

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "failed"
    assert invocation.error_type == "ValueError"
    assert invocation.error_message == (
        "Authorization=[REDACTED]; " + "x" * 2100
    )[:2000]
    assert invocation.finished_at is not None
    assert invocation.duration_ms is not None


@pytest.mark.asyncio
async def test_finish_failure_never_leaks_when_error_stringification_raises():
    class BrokenStringError(Exception):
        def __str__(self) -> str:
            raise RuntimeError("cannot stringify")

    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))

    await service.finish_failure(invocation_id, BrokenStringError())

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "failed"
    assert invocation.error_type == "BrokenStringError"
    assert invocation.error_message == "<error message unavailable>"


class StringificationBaseFailure(BaseException):
    pass


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "stringification_error_type",
    [KeyboardInterrupt, StringificationBaseFailure],
)
async def test_finish_failure_never_leaks_base_exception_from_stringification(
    stringification_error_type,
):
    class BrokenStringError(Exception):
        def __str__(self) -> str:
            raise stringification_error_type("cannot stringify")

    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))

    try:
        await service.finish_failure(invocation_id, BrokenStringError())
    except BaseException as error:
        pytest.fail(
            f"finish_failure leaked {type(error).__name__} from error stringification"
        )

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "failed"
    assert invocation.error_type == "BrokenStringError"
    assert invocation.error_message == "<error message unavailable>"


@pytest.mark.asyncio
async def test_second_finish_is_idempotent():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))

    await service.finish_success(invocation_id, {"status": "first"})
    await service.finish_failure(invocation_id, RuntimeError("second"))

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "succeeded"
    assert invocation.error_type is None
    assert invocation.error_message is None
    assert invocation.metadata_json == {"status": "first"}


@pytest.mark.asyncio
async def test_finish_cancelled_records_reason():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(_context(project_id))

    await service.finish_cancelled(invocation_id, "user stopped the run")

    invocation = await _get_invocation(invocation_id)
    assert invocation.status == "cancelled"
    assert invocation.error_type == "Cancelled"
    assert invocation.error_message == "user stopped the run"
    assert invocation.finished_at is not None


@pytest.mark.asyncio
async def test_run_tracked_internal_skill_marks_cancelled_and_reraises(monkeypatch):
    calls = []

    async def fake_start(_context):
        return "cancelled-invocation"

    async def fake_finish_cancelled(invocation_id, reason):
        calls.append((invocation_id, reason))

    async def unexpected_finish(*_args, **_kwargs):
        pytest.fail("cancelled execution must not be recorded as success or failure")

    def cancelled_operation():
        raise asyncio.CancelledError("user cancelled")

    monkeypatch.setattr(service, "start_invocation", fake_start)
    monkeypatch.setattr(service, "finish_cancelled", fake_finish_cancelled)
    monkeypatch.setattr(service, "finish_success", unexpected_finish)
    monkeypatch.setattr(service, "finish_failure", unexpected_finish)

    with pytest.raises(asyncio.CancelledError):
        await service.run_tracked_internal_skill(_context(1), cancelled_operation)

    assert calls == [("cancelled-invocation", "user cancelled")]


@pytest.mark.asyncio
async def test_next_attempt_no_uses_project_and_business_key():
    project_id = await _seed_project()
    business_key = "workflow:1:node:2"
    await service.start_invocation(
        _context(project_id, business_key=business_key, attempt_no=1)
    )
    await service.start_invocation(
        _context(project_id, business_key=business_key, attempt_no=2)
    )

    assert await service.next_attempt_no(project_id, business_key) == 3
    assert await service.next_attempt_no(project_id, "workflow:other") == 1


@pytest.mark.asyncio
async def test_next_attempt_no_allocates_unique_numbers_concurrently():
    project_id = await _seed_project()
    business_key = "workflow:concurrent"

    try:
        attempts = await asyncio.gather(
            *(service.next_attempt_no(project_id, business_key) for _ in range(8))
        )

        assert sorted(attempts) == list(range(1, 9))
    finally:
        await db_session.engine.dispose()


@pytest.mark.asyncio
async def test_metadata_contract_drops_payloads_and_limits_content():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={
                "operation": "generate",
                "summary": "s" * 1000,
                "file_names": [f"file-{index}.md" for index in range(30)],
                "request_body": {"content": "full request"},
                "response": "full response",
                "prompt": "full prompt",
                "payload": {"raw": "full payload"},
                "conversation_transcript": "non-denylisted full transcript",
                "unknown_blob": "z" * 1000,
            },
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "operation": "generate",
        "summary": "s" * 256,
        "file_names": [f"file-{index}.md" for index in range(20)],
    }
    assert len(json.dumps(invocation.metadata_json).encode("utf-8")) <= 4096


@pytest.mark.asyncio
async def test_metadata_string_redaction_preserves_quoted_json_shape():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={
                "details": {
                    "summary": '{"Authorization":"Bearer top-secret"}',
                    "reason": '{"access_token":"top-secret"}',
                }
            },
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "details": {
            "summary": '{"Authorization":"[REDACTED]"}',
            "reason": '{"access_token":"[REDACTED]"}',
        }
    }
    assert "top-secret" not in json.dumps(invocation.metadata_json)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw_value", "expected_value"),
    [
        (
            "{'Authorization':'Bearer top-secret','access_token':'token-secret'}",
            "{'Authorization':'[REDACTED]','access_token':'[REDACTED]'}",
        ),
        (
            r'{\"Authorization\":\"Bearer top-secret\",\"access_token\":\"token-secret\"}',
            r'{\"Authorization\":\"[REDACTED]\",\"access_token\":\"[REDACTED]\"}',
        ),
    ],
)
async def test_metadata_string_redaction_handles_quote_variants(
    raw_value,
    expected_value,
):
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={"details": {"summary": raw_value}},
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "details": {"summary": expected_value}
    }
    persisted = json.dumps(invocation.metadata_json)
    assert "top-secret" not in persisted
    assert "token-secret" not in persisted


@pytest.mark.asyncio
async def test_mixed_sensitive_metadata_and_errors_fail_closed():
    raw_value = (
        '{"Authorization":"Bearer ordinary-secret",'
        r'"authoriz\u0061tion":"Bearer unicode-secret",'
        '"Authorization" /*comment*/ : "Bearer comment-secret",'
        r'"details": {\\"access_token\\":\\"Bearer escaped-secret\\"}}'
    )
    project_id = await _seed_project()

    metadata_invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={"details": {"summary": raw_value}},
        )
    )
    metadata_invocation = await _get_invocation(metadata_invocation_id)
    assert metadata_invocation.metadata_json == {
        "details": {"summary": "[REDACTED]"}
    }

    failure_invocation_id = await service.start_invocation(_context(project_id))
    await service.finish_failure(failure_invocation_id, ValueError(raw_value))
    failure_invocation = await _get_invocation(failure_invocation_id)
    assert failure_invocation.error_message == "[REDACTED]"

    cancellation_invocation_id = await service.start_invocation(_context(project_id))
    await service.finish_cancelled(cancellation_invocation_id, raw_value)
    cancellation_invocation = await _get_invocation(cancellation_invocation_id)
    assert cancellation_invocation.error_message == "[REDACTED]"

    persisted = json.dumps({
        "metadata": metadata_invocation.metadata_json,
        "failure": failure_invocation.error_message,
        "cancellation": cancellation_invocation.error_message,
    })
    for secret in (
        "ordinary-secret",
        "unicode-secret",
        "comment-secret",
        "escaped-secret",
    ):
        assert secret not in persisted


@pytest.mark.asyncio
async def test_metadata_string_redaction_handles_escaped_quote_inside_value():
    project_id = await _seed_project()
    raw_value = r'{\"access_token\":\"prefix\\\"remaining-secret\"}'
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={"details": {"summary": raw_value}},
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "details": {
            "summary": r'{\"access_token\":\"[REDACTED]\"}'
        }
    }
    persisted = json.dumps(invocation.metadata_json)
    assert "remaining-secret" not in persisted
    assert "prefix" not in persisted


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_value",
    [
        r'{\\"Authorization\\":\\"Bearer top-secret\\"}',
        r'{"authoriz\u0061tion":"Bearer top-secret"}',
        '{"Authorization" /*comment*/ : "Bearer top-secret"}',
    ],
)
async def test_metadata_string_redaction_fails_closed_for_obfuscated_sensitive_keys(
    raw_value,
):
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={"details": {"summary": raw_value}},
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "details": {"summary": "[REDACTED]"}
    }
    assert "top-secret" not in json.dumps(invocation.metadata_json)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw_value", "expected_value"),
    [
        (
            '{"access_token":123456}',
            '{"access_token":"[REDACTED]"}',
        ),
        (
            '{"cookie":["top-secret"]}',
            '{"cookie":"[REDACTED]"}',
        ),
        (
            '{"access_token":"top-secret',
            '{"access_token":"[REDACTED]"',
        ),
        (
            "{'access_token':'top-secret",
            "{'access_token':'[REDACTED]'",
        ),
        (
            r'{\"access_token\":\"top-secret',
            r'{\"access_token\":\"[REDACTED]\"',
        ),
    ],
)
async def test_metadata_string_redaction_fails_closed_for_sensitive_values(
    raw_value,
    expected_value,
):
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={"details": {"summary": raw_value}},
        )
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "details": {"summary": expected_value}
    }
    persisted = json.dumps(invocation.metadata_json)
    assert "top-secret" not in persisted
    assert "123456" not in persisted


@pytest.mark.asyncio
async def test_metadata_redaction_is_recursive_and_case_insensitive():
    project_id = await _seed_project()
    invocation_id = await service.start_invocation(
        _context(
            project_id,
            metadata={
                "operation": "read",
                "details": {
                    "Authorization": "Bearer start-secret",
                    "api_key": "start-key",
                    "file_name": "requirements.md",
                    "payload": {"raw": "must not persist"},
                    "nested": {
                        "password": "start-password",
                        "credential": "start-credential",
                        "status": "kept",
                    },
                },
            },
        )
    )

    await service.finish_success(
        invocation_id,
        {
            "status": "done",
            "details": {
                "Cookie": "session=secret",
                "access_token": "finish-token",
                "client_secret": "finish-secret",
                "file_name": "result.md",
                "payload": {"raw": "must not persist"},
                "nested": {
                    "status": "kept",
                    "summary": "Authorization=Bearer nested-secret; completed",
                    "conversation_transcript": "must not persist",
                },
            },
        },
    )

    invocation = await _get_invocation(invocation_id)
    assert invocation.metadata_json == {
        "operation": "read",
        "details": {
            "Cookie": "[REDACTED]",
            "access_token": "[REDACTED]",
            "client_secret": "[REDACTED]",
            "file_name": "result.md",
            "nested": {
                "status": "kept",
                "summary": "Authorization=[REDACTED]; completed",
            },
        },
        "status": "done",
    }

class FakeScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class FakeMySqlSession:
    def __init__(
        self,
        *,
        counter=None,
        max_attempt=0,
        commit_error=None,
        execute_error=None,
    ):
        self.counter = counter
        self.max_attempt = max_attempt
        self.commit_error = commit_error
        self.execute_error = execute_error
        self.statements = []
        self.added = []
        self.commit_count = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="mysql"))

    async def execute(self, statement):
        self.statements.append(statement)
        if self.execute_error is not None:
            error = self.execute_error
            self.execute_error = None
            raise error
        if len(self.statements) % 2 == 1:
            return FakeScalarResult(self.counter)
        return FakeScalarResult(self.max_attempt)

    def add(self, value):
        self.added.append(value)

    async def commit(self):
        self.commit_count += 1
        if self.commit_error is not None:
            error = self.commit_error
            self.commit_error = None
            raise error


class FakeSessionSequence:
    def __init__(self, *sessions):
        self.sessions = list(sessions)

    def __call__(self):
        return self.sessions.pop(0)


def _compiled_mysql(statement) -> str:
    return str(statement.compile(dialect=mysql.dialect())).upper()


@pytest.mark.asyncio
async def test_mysql_attempt_allocation_locks_and_skips_stale_numbers():
    counter = SkillInvocationAttemptCounter(
        project_id=1,
        business_key="workflow:mysql",
        next_attempt_no=2,
    )
    db = FakeMySqlSession(counter=counter, max_attempt=5)

    first = await service._allocate_attempt(db, 1, "workflow:mysql")
    second = await service._allocate_attempt(db, 1, "workflow:mysql")

    assert [first, second] == [6, 7]
    assert counter.next_attempt_no == 8
    counter_queries = [db.statements[0], db.statements[2]]
    assert all("FOR UPDATE" in _compiled_mysql(query) for query in counter_queries)


@pytest.mark.asyncio
async def test_mysql_attempt_allocation_recovers_from_first_counter_race(
    monkeypatch,
):
    race_error = IntegrityError("INSERT", {}, Exception("duplicate counter"))
    losing_session = FakeMySqlSession(
        counter=None,
        max_attempt=0,
        commit_error=race_error,
    )
    winning_counter = SkillInvocationAttemptCounter(
        project_id=1,
        business_key="workflow:mysql-race",
        next_attempt_no=2,
    )
    recovery_session = FakeMySqlSession(
        counter=winning_counter,
        max_attempt=1,
    )

    async def no_sleep(_delay):
        return None

    monkeypatch.setattr(service.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        service.db_session,
        "SessionLocal",
        FakeSessionSequence(losing_session, recovery_session),
    )

    attempt = await service.next_attempt_no(1, "workflow:mysql-race")

    assert attempt == 2
    assert losing_session.added[0].next_attempt_no == 2
    assert winning_counter.next_attempt_no == 3
    assert "FOR UPDATE" in _compiled_mysql(losing_session.statements[0])
    assert "FOR UPDATE" in _compiled_mysql(recovery_session.statements[0])


@pytest.mark.asyncio
async def test_mysql_attempt_allocation_recovers_from_deadlock(monkeypatch):
    deadlock = OperationalError(
        "SELECT",
        {},
        Exception("Deadlock found when trying to get lock"),
    )
    deadlocked_session = FakeMySqlSession(execute_error=deadlock)
    counter = SkillInvocationAttemptCounter(
        project_id=1,
        business_key="workflow:mysql-deadlock",
        next_attempt_no=4,
    )
    recovery_session = FakeMySqlSession(counter=counter, max_attempt=3)

    async def no_sleep(_delay):
        return None

    monkeypatch.setattr(service.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        service.db_session,
        "SessionLocal",
        FakeSessionSequence(deadlocked_session, recovery_session),
    )

    attempt = await service.next_attempt_no(1, "workflow:mysql-deadlock")

    assert attempt == 4
    assert counter.next_attempt_no == 5
    assert "FOR UPDATE" in _compiled_mysql(deadlocked_session.statements[0])
    assert "FOR UPDATE" in _compiled_mysql(recovery_session.statements[0])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "original_error",
    [
        Exception(1205, "temporary database failure"),
        Exception(1213, "temporary database failure"),
        Exception("Lock wait timeout exceeded; try restarting transaction"),
    ],
)
async def test_mysql_attempt_allocation_recovers_from_lock_wait_timeout(
    monkeypatch,
    original_error,
):
    lock_timeout = OperationalError("SELECT", {}, original_error)
    timed_out_session = FakeMySqlSession(execute_error=lock_timeout)
    counter = SkillInvocationAttemptCounter(
        project_id=1,
        business_key="workflow:mysql-lock-timeout",
        next_attempt_no=4,
    )
    recovery_session = FakeMySqlSession(counter=counter, max_attempt=3)

    async def no_sleep(_delay):
        return None

    monkeypatch.setattr(service.asyncio, "sleep", no_sleep)
    monkeypatch.setattr(
        service.db_session,
        "SessionLocal",
        FakeSessionSequence(timed_out_session, recovery_session),
    )

    attempt = await service.next_attempt_no(1, "workflow:mysql-lock-timeout")

    assert attempt == 4
    assert counter.next_attempt_no == 5


@pytest.mark.asyncio
async def test_persistence_failures_never_escape(monkeypatch):
    class BrokenSessionLocal:
        def __call__(self):
            raise RuntimeError("database unavailable")

    monkeypatch.setattr(service.db_session, "SessionLocal", BrokenSessionLocal())
    context = _context(123)

    invocation_id = await service.start_invocation(context)
    assert len(invocation_id) == 32
    assert await service.finish_success(invocation_id, {"operation": "test"}) is None
    assert await service.finish_failure(invocation_id, RuntimeError("failed")) is None
    assert await service.finish_cancelled(invocation_id, "cancelled") is None
    assert await service.next_attempt_no(123, "business-key") == 1
