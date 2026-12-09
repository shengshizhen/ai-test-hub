from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.modules.regression.workers import task_lease


class _ScalarResult:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return self

    def all(self):
        return self._rows


class _UpdateResult:
    rowcount = 0


class _RaceSession:
    def __init__(self, candidate):
        self.candidate = candidate
        self.execute_calls = 0
        self.rollback_calls = 0

    async def execute(self, statement):
        self.execute_calls += 1
        if self.execute_calls == 1:
            return _ScalarResult([self.candidate])
        return _UpdateResult()

    async def rollback(self):
        self.rollback_calls += 1


@pytest.mark.asyncio
async def test_claim_task_returns_none_when_atomic_claim_loses_race():
    candidate = SimpleNamespace(
        id=1,
        project_id=10,
        status="pending",
        worker_id="",
        started_at=None,
        heartbeat_at=None,
        lease_expires_at=None,
    )
    db = _RaceSession(candidate)

    result = await task_lease.claim_task(
        db,
        worker_id="worker-a",
        now=datetime.now(UTC),
        lease_seconds=60,
    )

    assert result is None
    assert db.rollback_calls == 1
