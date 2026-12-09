"""Task 2.2：项目 CRUD API 测试（router 级，HTTP）。

覆盖 project-management spec 4 场景 + requires_auth：
  1. 创建者自动 owner，且出现在自己的列表里；
  2. 列表含 owner 项目（成员可见性在 2.3 members 端点落地后补，此处先用 DB
     直插 ProjectMember 验证 member 登录也能在列表看到该项目）；
  3. owner 重命名成功，member 403；
  4. owner 删除级联清理 sessions / configs；
  5. member 删除 403；
  6. 无 JWT → 401。

注：本任务（2.3 未完成）不实现 ``POST /api/projects/{pid}/members``，故成员
数据通过 DB 直插 ``ProjectMember`` 制造，避免对未实现端点的依赖。
"""
import pytest

from app.config import settings
from app.services.teamcycle_client import TeamCycleBadGateway, TeamCycleUnavailable

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def isolated_project_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_dir", tmp_path / "workspace")


TEAMCYCLE_PROJECT = {
    "id": 596,
    "projectName": "自动化测试平台",
    "projectKey": "ATP",
    "manager": "王经理",
    "managerId": "manager.wang",
    "createName": "创建人",
    "createLoginName": "creator",
    "projectDesc": "TeamCycle 项目",
    "business": "质量平台",
    "department": "研发部",
    "processTemplateId": 12,
    "qaStatistics": 1,
    "createTime": "2026-07-01 09:30:00",
}


class FakeTeamCycleClient:
    def __init__(self, projects=None, error=None):
        self.projects = list(projects or [])
        self.error = error
        self.project_calls = 0

    async def list_projects(self):
        self.project_calls += 1
        if self.error is not None:
            raise self.error
        return self.projects


def _override_teamcycle(fake):
    from app.main import app
    from app.routers.projects import get_teamcycle_client

    app.dependency_overrides[get_teamcycle_client] = lambda: fake


async def test_projects_router_exposes_teamcycle_client_dependency():
    from app.routers import projects

    assert callable(getattr(projects, "get_teamcycle_client", None))


async def test_list_projects_synchronizes_teamcycle_metadata(client, monkeypatch):
    from app.routers import projects

    await _login(client, "teamcycle_reader")
    fake = FakeTeamCycleClient([
        TEAMCYCLE_PROJECT,
        {
            **TEAMCYCLE_PROJECT,
            "id": 597,
            "projectName": "自动化测试平台二期",
            "projectKey": "ATP2",
        },
    ])
    _override_teamcycle(fake)
    synchronized_project_ids = []
    monkeypatch.setattr(
        projects.workflow_service,
        "ensure_project_directory",
        lambda project: synchronized_project_ids.append(project.id),
    )

    response = await client.get("/api/projects")

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body) == 2
    assert body[0].get("source") == "teamcycle"
    assert body[0]["teamcycle_project_id"] == 596
    assert body[0]["project_key"] == "ATP"
    assert body[0]["manager"] == "王经理"
    assert body[0]["manager_id"] == "manager.wang"
    assert body[0]["create_name"] == "创建人"
    assert body[0]["business"] == "质量平台"
    assert fake.project_calls == 1
    assert synchronized_project_ids == [project["id"] for project in body]

    detail = await client.get(f"/api/projects/{body[0]['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["teamcycle_project_id"] == 596


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (TeamCycleUnavailable("unavailable"), 503),
        (TeamCycleBadGateway("invalid upstream"), 502),
    ],
)
async def test_list_projects_maps_teamcycle_errors(client, error, expected_status):
    await _login(client, f"upstream_{expected_status}")
    _override_teamcycle(FakeTeamCycleClient(error=error))

    response = await client.get("/api/projects")

    assert response.status_code == expected_status


async def test_list_projects_maps_invalid_rows_to_bad_gateway(client):
    await _login(client, "invalid_rows")
    _override_teamcycle(FakeTeamCycleClient([{"id": 596}]))

    response = await client.get("/api/projects")

    assert response.status_code == 502


async def test_exhausted_sync_conflict_is_service_unavailable(monkeypatch):
    from fastapi import HTTPException

    from app.routers import projects
    from app.services.teamcycle_sync import TeamCycleSyncConflict

    async def raise_conflict(*_args):
        raise TeamCycleSyncConflict(
            "TeamCycle 同步事务冲突，请稍后重试"
        )

    monkeypatch.setattr(projects.teamcycle_sync, "sync_projects", raise_conflict)
    caught = None
    try:
        await projects.list_projects(
            db=object(),
            current_user=object(),
            teamcycle=FakeTeamCycleClient([TEAMCYCLE_PROJECT]),
        )
    except Exception as exc:
        caught = exc

    assert isinstance(caught, HTTPException)
    assert caught.status_code == 503
    assert caught.detail == "TeamCycle 同步事务冲突，请稍后重试"


async def test_teamcycle_project_mutations_are_read_only(client):
    await _login(client, "external_owner")
    _override_teamcycle(FakeTeamCycleClient([TEAMCYCLE_PROJECT]))
    listed = await client.get("/api/projects")
    assert listed.status_code == 200, listed.text
    assert len(listed.json()) == 1
    pid = listed.json()[0]["id"]

    assert (
        await client.patch(f"/api/projects/{pid}", json={"name": "不可修改"})
    ).status_code == 409
    assert (await client.delete(f"/api/projects/{pid}")).status_code == 409
    assert (
        await client.post(
            f"/api/projects/{pid}/members", json={"username": "nobody"}
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/projects/{pid}/members/999")
    ).status_code == 409
    from app.db import session as dbs
    from app.db.models import ProjectSecret

    async with dbs.SessionLocal() as db:
        db.add(
            ProjectSecret(
                project_id=pid,
                name="EXISTING",
                encrypted_value="not-read-during-delete",
            )
        )
        await db.commit()
    assert (
        await client.post(
            f"/api/projects/{pid}/secrets",
            json={"name": "TOKEN", "value": "secret"},
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/projects/{pid}/secrets/EXISTING")
    ).status_code == 409


async def test_create_project_creates_mapped_workspace_directory(client, tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    monkeypatch.setattr(settings, "workspace_dir", workspace)
    await _login(client, "workspace_owner")

    response = await client.post("/api/projects", json={"name": "客户门户 / 重构"})

    assert response.status_code == 201, response.text
    project_id = response.json()["id"]
    project_root = workspace / f"{project_id}-客户门户-重构"
    assert (project_root / "kb").is_dir()
    assert (project_root / "Skills").is_dir()
    assert (project_root / "tasks").is_dir()


async def test_create_project_rolls_back_when_workspace_directory_fails(client, monkeypatch):
    from app.db import session as dbs
    from app.db.models import Project
    from sqlalchemy import select

    await _login(client, "workspace_failure_owner")
    monkeypatch.setattr(
        "app.services.requirement_workflow_service.ensure_project_directory",
        lambda _project: (_ for _ in ()).throw(OSError("disk unavailable")),
    )

    response = await client.post("/api/projects", json={"name": "不应保留"})

    assert response.status_code == 400
    async with dbs.SessionLocal() as db:
        assert await db.scalar(select(Project).where(Project.name == "不应保留")) is None


async def _login(client, username="owner", password="secret123"):
    """注册 + 登录；cookie 由 client.cookies 保留。"""
    registered = await client.post(
        "/api/auth/register", json={"username": username, "password": password}
    )
    assert registered.status_code == 201, registered.text
    logged_in = await client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert logged_in.status_code == 200, logged_in.text


async def _db_insert_member(pid: int, username: str = "mem") -> None:
    """直插一个 ProjectMember 行（2.3 members 端点未实现，绕过 HTTP）。"""
    from app.auth import hash_password
    from app.db import session as dbs
    from app.db.models import ProjectMember, User

    async with dbs.SessionLocal() as db:
        u = User(username=username, password_hash=hash_password("secret123"))
        db.add(u)
        await db.flush()
        db.add(ProjectMember(project_id=pid, user_id=u.id, role="member"))
        await db.commit()


# ---------------------------------------------------------------- 1
async def test_create_project_creator_is_owner(client):
    from app.db import session as dbs
    from app.db.models import ProjectMember

    await _login(client, "owner")
    r = await client.post("/api/projects", json={"name": "我的项目"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "我的项目"
    assert body.get("source") == "local"
    assert body["owner_id"] is not None
    async with dbs.SessionLocal() as db:
        membership = await db.get(
            ProjectMember, (body["id"], body["owner_id"])
        )
    assert membership is not None
    assert membership.role == "owner"
    assert (await client.get(f"/api/projects/{body['id']}")).status_code == 200


# ---------------------------------------------------------------- 2
async def test_list_projects_includes_member_and_owner(client):
    """Legacy local project detail remains visible to its owner and members.

    2.3 members 端点未实现，故用 DB 直插制造成员关系，避免依赖未实现路由。
    """
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    assert (await client.get(f"/api/projects/{pid}")).status_code == 200

    await _db_insert_member(pid, "mem")
    await client.post("/api/auth/login", json={"username": "mem", "password": "secret123"})
    assert (await client.get(f"/api/projects/{pid}")).status_code == 200


# ---------------------------------------------------------------- 3
async def test_owner_rename_member_forbidden(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    # 造成员
    await _db_insert_member(pid, "mem")
    await client.post("/api/auth/login", json={"username": "mem", "password": "secret123"})
    r = await client.patch(f"/api/projects/{pid}", json={"name": "改名"})
    assert r.status_code == 403, r.text

    # owner 改成功
    await client.post("/api/auth/login", json={"username": "owner", "password": "secret123"})
    r2 = await client.patch(f"/api/projects/{pid}", json={"name": "改名"})
    assert r2.status_code == 200, r2.text
    assert r2.json()["name"] == "改名"


# ---------------------------------------------------------------- 4
async def test_delete_project_cascades(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]

    # 造 session + config 挂在项目下（config 不引用 secret，避免 RESTRICT 干扰）
    from app.db import session as dbs
    from app.db.models import ModelConfig, Project, Session
    from sqlalchemy import select

    async with dbs.SessionLocal() as db:
        db.add(Session(project_id=pid, title="s"))
        db.add(ModelConfig(project_id=pid, provider="openai", model="gpt", secret_id=None))
        await db.commit()

    r = await client.delete(f"/api/projects/{pid}")
    assert r.status_code == 204, r.text

    # 级联：sessions / configs 真的消失
    async with dbs.SessionLocal() as db:
        project = await db.get(Project, pid)
        sessions = (await db.execute(select(Session).where(Session.project_id == pid))).scalars().all()
        configs = (await db.execute(select(ModelConfig).where(ModelConfig.project_id == pid))).scalars().all()
    assert project is None
    assert sessions == []
    assert configs == []


# ---------------------------------------------------------------- 5
async def test_member_cannot_delete(client):
    await _login(client, "owner")
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await _db_insert_member(pid, "mem")
    await client.post("/api/auth/login", json={"username": "mem", "password": "secret123"})
    assert (await client.delete(f"/api/projects/{pid}")).status_code == 403


# ---------------------------------------------------------------- 6
async def test_project_api_requires_auth(client):
    assert (await client.get("/api/projects")).status_code == 401


async def test_project_members_can_read_and_update_git_config(client):
    await _login(client, "git_owner")
    pid = (await client.post("/api/projects", json={"name": "Git 项目"})).json()["id"]
    await _db_insert_member(pid, "git_member")

    await client.post(
        "/api/auth/login",
        json={"username": "git_member", "password": "secret123"},
    )
    initial = await client.get(f"/api/projects/{pid}/git-config")
    assert initial.status_code == 200, initial.text
    assert initial.json() == {
        "repository_url": None,
        "base_branch": "main",
    }

    saved = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": "https://git.example.com/team/repository.git",
            "base_branch": "release/v1",
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.json() == {
        "repository_url": "https://git.example.com/team/repository.git",
        "base_branch": "release/v1",
    }
    assert "token" not in saved.text.lower()

    reread = await client.get(f"/api/projects/{pid}/git-config")
    assert reread.status_code == 200, reread.text
    assert reread.json() == saved.json()


async def test_nonmember_cannot_read_or_update_project_git_config(client):
    await _login(client, "git_config_owner")
    pid = (await client.post("/api/projects", json={"name": "私有项目"})).json()["id"]

    await _login(client, "git_config_outsider")
    assert (await client.get(f"/api/projects/{pid}/git-config")).status_code == 403
    assert (
        await client.put(
            f"/api/projects/{pid}/git-config",
            json={
                "repository_url": "https://git.example.com/team/repository.git",
                "base_branch": "main",
            },
        )
    ).status_code == 403


@pytest.mark.parametrize(
    "repository_url",
    [
        "git@git.example.com:team/repository.git",
        "ssh://git@git.example.com/team/repository.git",
        "file:///tmp/repository",
        "ftp://git.example.com/team/repository.git",
        "https://user@git.example.com/team/repository.git",
        "https://user:password@git.example.com/team/repository.git",
        "https:///team/repository.git",
    ],
)
async def test_project_git_config_rejects_unsupported_or_credentialed_urls(
    client, repository_url
):
    await _login(client, "git_url_owner")
    pid = (await client.post("/api/projects", json={"name": "Git URL"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={"repository_url": repository_url, "base_branch": "main"},
    )

    assert response.status_code == 400, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}


async def test_project_git_config_rejects_query_without_echoing_access_token(client):
    await _login(client, "git_query_owner")
    pid = (await client.post("/api/projects", json={"name": "Git query"})).json()["id"]
    secret = "should-never-be-returned"

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": (
                "https://git.example.com/team/repository.git"
                f"?access_token={secret}"
            ),
            "base_branch": "main",
        },
    )

    assert response.status_code == 400, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}
    assert secret not in response.text


async def test_project_git_config_rejects_url_fragment(client):
    await _login(client, "git_fragment_owner")
    pid = (await client.post("/api/projects", json={"name": "Git fragment"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": (
                "https://git.example.com/team/repository.git#unexpected"
            ),
            "base_branch": "main",
        },
    )

    assert response.status_code == 400, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}


@pytest.mark.parametrize(
    "control_character", ["\r", "\n", "\t", "\x00", "\x1f", "\x7f"]
)
async def test_project_git_config_rejects_url_control_characters(
    client, control_character
):
    await _login(client, "git_control_owner")
    pid = (await client.post("/api/projects", json={"name": "Git control"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": (
                "https://git.example.com/team/"
                f"repo{control_character}sitory.git"
            ),
            "base_branch": "main",
        },
    )

    assert response.status_code == 400, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}


@pytest.mark.parametrize("port", ["not-a-port", "70000"])
async def test_project_git_config_rejects_invalid_port_with_safe_error(
    client, port
):
    await _login(client, "git_port_owner")
    pid = (await client.post("/api/projects", json={"name": "Git port"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": (
                f"https://git.example.com:{port}/team/repository.git"
            ),
            "base_branch": "main",
        },
    )

    assert response.status_code == 400, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}
    assert port not in response.text


@pytest.mark.parametrize(
    "repository_url",
    [
        None,
        123,
        ["https://git.example.com/team/repository.git"],
        {"url": "https://git.example.com/team/repository.git"},
    ],
)
async def test_project_git_config_rejects_non_string_repository_urls_safely(
    client, repository_url
):
    await _login(client, "git_type_owner")
    pid = (await client.post("/api/projects", json={"name": "Git type"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={"repository_url": repository_url, "base_branch": "main"},
    )

    assert 400 <= response.status_code < 500, response.text
    assert response.json() == {"detail": "仓库地址格式无效"}


@pytest.mark.parametrize(
    "base_branch",
    [
        "",
        "   ",
        "feature branch",
        "feature\nbranch",
        "feature..branch",
        "feature~branch",
        "feature^branch",
        "feature:branch",
        "feature?branch",
        "feature*branch",
        "feature[branch",
        "feature\\branch",
        "feature/",
        "feature.",
    ],
)
async def test_project_git_config_rejects_invalid_base_branches(
    client, base_branch
):
    await _login(client, "git_branch_owner")
    pid = (await client.post("/api/projects", json={"name": "Git branch"})).json()["id"]

    response = await client.put(
        f"/api/projects/{pid}/git-config",
        json={
            "repository_url": "https://git.example.com/team/repository.git",
            "base_branch": base_branch,
        },
    )

    assert response.status_code == 422, response.text
