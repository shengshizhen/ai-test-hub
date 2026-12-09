"""技能管理 API 测试。"""
from datetime import datetime
import pytest
import pytest_asyncio

from app.db import session as db_session
from app.db.models import Skill
from app.config import settings
from sqlalchemy import select

pytestmark = pytest.mark.asyncio

VALID = """---
name: generate-test-cases
description: 生成测试用例
---

# 生成测试用例
正文内容。
"""


@pytest_asyncio.fixture
async def skills_workspace(tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    sk = ws / "skills"
    (sk / "generate-test-cases").mkdir(parents=True)
    (sk / "generate-test-cases" / "SKILL.md").write_text(VALID, encoding="utf-8")
    (sk / "Bad").mkdir()
    (sk / "Bad" / "SKILL.md").write_text(VALID, encoding="utf-8")
    # skills_dir 是 property，需经可设的 workspace_dir 间接覆盖
    monkeypatch.setattr(settings, "workspace_dir", ws)
    from app.routers.skills import seed_skills_from_filesystem
    async with db_session.SessionLocal() as session:
        await seed_skills_from_filesystem(session)
    return sk


async def _login(client, username="alice", password="secret123"):
    await client.post("/api/auth/register", json={"username": username, "password": password})
    await client.post("/api/auth/login", json={"username": username, "password": password})


async def test_list_skills(client, skills_workspace):
    await _login(client)
    resp = await client.get("/api/skills")
    assert resp.status_code == 200
    items = resp.json()
    names = {i["name"] for i in items}
    assert "generate-test-cases" in names and "Bad" in names
    valid = {i["name"]: i["valid"] for i in items}
    assert valid["generate-test-cases"] is True
    assert valid["Bad"] is False
    assert all("prompt_version" in i for i in items)


async def test_list_skills_reads_selected_project_skills(client, skills_workspace):
    await _login(client)
    project = await client.post("/api/projects", json={"name": "独立技能项目"})
    assert project.status_code == 201, project.text
    pid = project.json()["id"]
    (skills_workspace / "generate-test-cases" / "SKILL.md").unlink()

    response = await client.get(f"/api/skills?project_id={pid}")

    assert response.status_code == 200
    item = next(row for row in response.json() if row["name"] == "generate-test-cases")
    assert item["valid"] is True
    assert item["error"] is None
    detail = await client.get(
        f"/api/skills/generate-test-cases?project_id={pid}"
    )
    assert detail.status_code == 200
    assert "生成测试用例" in detail.json()["body"]


async def test_get_skill_detail(client, skills_workspace):
    await _login(client)
    resp = await client.get("/api/skills/generate-test-cases")
    assert resp.status_code == 200
    body = resp.json()
    assert "生成测试用例" in body["body"]
    assert body["valid"] is True


async def test_get_skill_not_found(client, skills_workspace):
    await _login(client)
    resp = await client.get("/api/skills/nope")
    assert resp.status_code == 404


async def test_get_skill_rejects_traversal_name(client, skills_workspace):
    """M5：含路径分隔符的 name（../）不得越界读其他目录的 SKILL.md。"""
    await _login(client)
    for bad in ("../secret", "..%2Fsecret", "a/b"):
        resp = await client.get(f"/api/skills/{bad}")
        assert resp.status_code == 404, f"{bad} 应被拒"


async def test_skills_require_auth(client):
    assert (await client.get("/api/skills")).status_code == 401


# ---- 创建（对话产物落盘）----

GOOD_CONTENT = """---
description: 登录接口测试
---

# 登录接口测试

用 http_request 发起登录请求并断言 200。
"""


async def test_create_skill_writes_file(client, skills_workspace):
    await _login(client)
    resp = await client.post("/api/skills",
                             json={"name": "login-api-test", "content": GOOD_CONTENT})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "login-api-test"
    assert body["valid"] is True
    assert (skills_workspace / "login-api-test" / "SKILL.md").is_file()
    # 落盘后列表能发现
    names = {i["name"] for i in (await client.get("/api/skills")).json()}
    assert "login-api-test" in names


async def test_create_skill_rejects_bad_name(client, skills_workspace):
    await _login(client)
    for bad in ("../evil", "Bad Name", "UPPER", "a/b"):
        resp = await client.post("/api/skills",
                                 json={"name": bad, "content": GOOD_CONTENT})
        assert resp.status_code == 400, f"{bad} 应被拒: {resp.text}"


async def test_create_skill_requires_description(client, skills_workspace):
    await _login(client)
    resp = await client.post("/api/skills",
                             json={"name": "no-desc", "content": "# 无 frontmatter"})
    assert resp.status_code == 400
    assert not (skills_workspace / "no-desc").exists()


async def test_create_skill_conflict_on_existing(client, skills_workspace):
    await _login(client)
    # generate-test-cases 已由 fixture 创建
    resp = await client.post("/api/skills",
                             json={"name": "generate-test-cases", "content": GOOD_CONTENT})
    assert resp.status_code == 409


async def test_create_skill_requires_auth(client, skills_workspace):
    resp = await client.post("/api/skills",
                             json={"name": "x", "content": GOOD_CONTENT})
    assert resp.status_code == 401


# ---- 详情 raw + 更新 ----

async def test_get_skill_includes_raw(client, skills_workspace):
    await _login(client)
    body = (await client.get("/api/skills/generate-test-cases")).json()
    # raw 含 frontmatter 原文，body 是剥离后的正文
    assert body["raw"].startswith("---")
    assert "description: 生成测试用例" in body["raw"]


async def test_update_skill_overwrites(client, skills_workspace):
    await _login(client)
    new = "---\ndescription: 改后的描述\n---\n\n# 新标题\n\n新正文。\n"
    resp = await client.put("/api/skills/generate-test-cases", json={"content": new})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["description"] == "改后的描述"
    assert "新正文" in body["body"]
    assert body["raw"] == new
    # 落盘确实改了
    saved = (skills_workspace / "generate-test-cases" / "SKILL.md").read_text(encoding="utf-8")
    assert saved == new


async def test_update_skill_not_found(client, skills_workspace):
    await _login(client)
    resp = await client.put("/api/skills/nope", json={"content": GOOD_CONTENT})
    assert resp.status_code == 404


async def test_update_skill_rejects_traversal(client, skills_workspace):
    await _login(client)
    resp = await client.put("/api/skills/..%2Fsecret", json={"content": GOOD_CONTENT})
    assert resp.status_code == 404


# ---- ZIP 批量导入 ----

import io
import zipfile


def _make_zip(skill_dirs: dict[str, str]) -> bytes:
    """创建测试 ZIP。skill_dirs = {dir_name: SKILL.md_content}"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for dir_name, content in skill_dirs.items():
            zf.writestr(f"{dir_name}/SKILL.md", content)
    return buf.getvalue()


async def test_import_zip_success(client, skills_workspace):
    """ZIP 上传有效技能 → 成功导入。"""
    await _login(client)
    zip_data = _make_zip({"my-skill": GOOD_CONTENT})
    resp = await client.post("/api/skills/import",
                             files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["succeeded"]) == 1
    assert body["succeeded"][0]["name"] == "my-skill"
    assert len(body["skipped"]) == 0
    assert (skills_workspace / "my-skill" / "SKILL.md").is_file()


async def test_import_zip_skips_invalid(client, skills_workspace):
    """ZIP 含无效技能 → 跳过并提示。"""
    await _login(client)
    zip_data = _make_zip({
        "valid": GOOD_CONTENT,
        "no-frontmatter": "plain text without frontmatter",
    })
    resp = await client.post("/api/skills/import",
                             files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["succeeded"]) == 1
    assert body["succeeded"][0]["name"] == "valid"
    skipped_names = [s["name"] for s in body["skipped"]]
    assert "no-frontmatter" in skipped_names


async def test_import_zip_skips_duplicate(client, skills_workspace):
    """ZIP 含已存在技能 → 跳过不覆盖。"""
    await _login(client)
    zip_data = _make_zip({"generate-test-cases": GOOD_CONTENT})
    resp = await client.post("/api/skills/import",
                             files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["succeeded"]) == 0
    assert len(body["skipped"]) == 1
    assert "已存在" in body["skipped"][0]["error"]


async def test_import_zip_requires_auth(client, skills_workspace):
    """未登录 → 401。"""
    zip_data = _make_zip({"s": GOOD_CONTENT})
    resp = await client.post("/api/skills/import",
                             files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 401


async def test_import_folder_conflicts_when_db_skill_exists_without_files(client, skills_workspace):
    """文件夹导入遇到 DB 已有同名有效技能但磁盘目录缺失时，应返回 409 而不是 DB 唯一索引 500。"""
    await _login(client)
    async with db_session.SessionLocal() as session:
        session.add(Skill(
            name="orphan-skill",
            description="残留技能",
            type="custom",
            invoke_method="command",
            enabled=True,
        ))
        await session.commit()

    resp = await client.post(
        "/api/skills/import-folder",
        data={"folder_name": "orphan-skill"},
        files=[
            ("files", ("orphan-skill/SKILL.md", GOOD_CONTENT.encode("utf-8"), "text/markdown")),
        ],
    )

    assert resp.status_code == 409, resp.text
    assert "已存在" in resp.text
    assert not (skills_workspace / "orphan-skill" / "SKILL.md").exists()


async def test_import_folder_reuses_soft_deleted_skill_name(client, skills_workspace):
    """软删除后的同名技能可重新上传，避免唯一索引阻止重建。"""
    await _login(client)
    async with db_session.SessionLocal() as session:
        session.add(Skill(
            name="deleted-skill",
            description="旧描述",
            type="custom",
            invoke_method="command",
            enabled=False,
            deleted_at=datetime.utcnow(),
        ))
        await session.commit()

    resp = await client.post(
        "/api/skills/import-folder",
        data={"folder_name": "deleted-skill"},
        files=[
            ("files", ("deleted-skill/SKILL.md", GOOD_CONTENT.encode("utf-8"), "text/markdown")),
            ("files", ("deleted-skill/scripts/run.py", b"print('ok')", "text/x-python")),
        ],
    )

    assert resp.status_code == 200, resp.text
    assert (skills_workspace / "deleted-skill" / "SKILL.md").is_file()
    assert (skills_workspace / "deleted-skill" / "scripts" / "run.py").is_file()
    async with db_session.SessionLocal() as session:
        rows = await session.execute(select(Skill).where(Skill.name == "deleted-skill"))
        skill = rows.scalar_one()
        assert skill.deleted_at is None
        assert skill.enabled is True


async def test_update_skill_files_recreates_missing_skill_dir(client, skills_workspace):
    """更新文件接口对 DB 有效但磁盘缺失的技能可重建目录，并保留上传目录结构。"""
    await _login(client)
    async with db_session.SessionLocal() as session:
        session.add(Skill(
            name="missing-dir-skill",
            description="缺失目录",
            type="custom",
            invoke_method="command",
            enabled=True,
        ))
        await session.commit()

    resp = await client.post(
        "/api/skills/missing-dir-skill/update-files",
        data={"folder_name": "missing-dir-skill"},
        files=[
            ("files", ("missing-dir-skill/SKILL.md", GOOD_CONTENT.encode("utf-8"), "text/markdown")),
            ("files", ("missing-dir-skill/scripts/run.py", b"print('ok')", "text/x-python")),
        ],
    )

    assert resp.status_code == 200, resp.text
    assert (skills_workspace / "missing-dir-skill" / "SKILL.md").is_file()
    assert (skills_workspace / "missing-dir-skill" / "scripts" / "run.py").is_file()
    assert resp.json()["raw"].startswith("---")


async def test_update_skill_requires_description(client, skills_workspace):
    await _login(client)
    resp = await client.put("/api/skills/generate-test-cases",
                            json={"content": "# 没有 frontmatter"})
    assert resp.status_code == 400
    # 失败时原文件不应被破坏
    saved = (skills_workspace / "generate-test-cases" / "SKILL.md").read_text(encoding="utf-8")
    assert "生成测试用例" in saved


async def test_update_skill_requires_auth(client, skills_workspace):
    resp = await client.put("/api/skills/generate-test-cases", json={"content": GOOD_CONTENT})
    assert resp.status_code == 401


# ---- 对话助手（项目作用域）----

async def _project_with_default_config(client, uname="owner"):
    await _login(client, uname)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    await client.post(f"/api/projects/{pid}/secrets",
                      json={"name": "K", "value": "sk-1234567890"})
    cfg = (await client.post(f"/api/projects/{pid}/configs", json={
        "provider": "openai", "base_url": None, "model": "gpt-4o", "secret_name": "K"})).json()
    await client.post(f"/api/projects/{pid}/configs/{cfg['id']}/default")
    return pid


def _fake_complete_client(reply: str):
    """伪 provider client：complete() 恒返回给定文本。"""

    class FC:
        provider = "openai"

        async def complete(self, messages, max_tokens=1024):
            self.messages = messages
            return reply

    return FC()


async def test_assist_returns_reply_without_draft(client, skills_workspace, monkeypatch):
    """模型还在追问阶段（无技能块）→ reply 有内容，skill 为 None。"""
    pid = await _project_with_default_config(client)
    monkeypatch.setattr("app.routers.skills.get_client",
                        lambda config, client=None: _fake_complete_client("这个技能要做什么？"))
    resp = await client.post(f"/api/projects/{pid}/skills/assist",
                             json={"messages": [{"role": "user", "content": "我想做个 API 测试"}]})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skill"] is None
    assert "做什么" in body["reply"]


async def test_assist_parses_skill_block(client, skills_workspace, monkeypatch):
    """模型输出哨兵包裹的技能块 → 解析出 skill 草稿，reply 剥离该块。"""
    pid = await _project_with_default_config(client)
    model_out = (
        "信息够了，给你生成好了：\n\n"
        "⟦SKILL:name=login-api-test⟧\n"
        "---\ndescription: 登录接口测试\n---\n\n# 登录接口测试\n\n正文\n"
        "⟦/SKILL⟧\n\n点击创建即可。"
    )
    monkeypatch.setattr("app.routers.skills.get_client",
                        lambda config, client=None: _fake_complete_client(model_out))
    resp = await client.post(f"/api/projects/{pid}/skills/assist",
                             json={"messages": [{"role": "user", "content": "做个登录测试技能"}]})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skill"] is not None
    assert body["skill"]["name"] == "login-api-test"
    assert "description: 登录接口测试" in body["skill"]["content"]
    # 哨兵块已从对话文本剥离
    assert "⟦SKILL" not in body["reply"]
    assert "点击创建即可" in body["reply"]


async def test_assist_requires_default_model(client, skills_workspace):
    """项目无默认模型 → 400。"""
    await _login(client)
    pid = (await client.post("/api/projects", json={"name": "P"})).json()["id"]
    resp = await client.post(f"/api/projects/{pid}/skills/assist",
                             json={"messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 400


async def test_assist_forbidden_for_non_member(client, skills_workspace):
    """非成员访问他人项目的 assist → 403（抗枚举）。"""
    pid = await _project_with_default_config(client, uname="owner")
    await _login(client, "intruder")
    resp = await client.post(f"/api/projects/{pid}/skills/assist",
                             json={"messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 403
