"""TestSuite/TestCase CRUD + 批量导入 API 测试（Task 2.2）。

覆盖维度：
  - 逐条 CRUD：创建 suite/case、列表、PATCH/DELETE case、DELETE suite；
  - matcher 校验：非法 matcher → 422（逐条）；
  - 批量导入：JSON/CSV 合法 → created=N；
  - 批量格式非法整体拒绝（不创建部分）→ 400；
  - 级联删除：删 suite 自动清 cases；
  - RBAC 抗枚举：非成员 / 跨项目 / 项目不存在 → 同一 403「禁止访问」不可区分；
  - 鉴权：未登录 → 401。

断言风格对齐 test_isolation.py / test_configs_api.py：路径前缀
``/api/projects/{pid}/suites``，所有路由经 ``require_project_member``。
"""
import pytest

pytestmark = pytest.mark.asyncio


async def _proj(client, uname="owner"):
    """注册+登录+建项目，返回 pid。创建者自动成为 owner（member+）。"""
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})
    return (await client.post("/api/projects", json={"name": "P"})).json()["id"]


async def _login_other(client, uname):
    """切换登录到另一个用户（注册+登录，复用同一 client cookie jar）。"""
    await client.post("/api/auth/register", json={"username": uname, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": uname, "password": "secret123"})


# ============================ 逐条 CRUD ============================


async def test_create_suite_and_case(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S1"})).json()
    assert s["name"] == "S1" and s["project_id"] == pid
    c = (await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c1", "prompt": "hi", "expected": "ok", "matcher": "exact"})).json()
    assert c["matcher"] == "exact"
    assert c["suite_id"] == s["id"]
    lst = (await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()
    assert len(lst) == 1 and lst[0]["id"] == c["id"]


async def test_list_suites(client):
    pid = await _proj(client)
    await client.post(f"/api/projects/{pid}/suites", json={"name": "A"})
    await client.post(f"/api/projects/{pid}/suites", json={"name": "B"})
    items = (await client.get(f"/api/projects/{pid}/suites")).json()
    assert len(items) == 2
    assert {it["name"] for it in items} == {"A", "B"}


async def test_case_with_matcher_params(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    c = (await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "p", "expected": "e",
        "matcher": "contains", "matcher_params": {"substring": "ell"}})).json()
    assert c["matcher_params"] == {"substring": "ell"}


async def test_invalid_matcher_rejected(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "hi", "expected": "ok", "matcher": "llm"})
    assert r.status_code == 422


async def test_patch_and_delete_case(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    c = (await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "p", "expected": "e", "matcher": "exact"})).json()
    patched = (await client.patch(f"/api/projects/{pid}/cases/{c['id']}", json={
        "name": "c2"})).json()
    assert patched["name"] == "c2" and patched["matcher"] == "exact"
    d = await client.delete(f"/api/projects/{pid}/cases/{c['id']}")
    assert d.status_code == 204
    lst = (await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()
    assert len(lst) == 0


# ============================ 批量导入 ============================


async def test_bulk_json_import_success(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    payload = {
        "format": "json",
        "data": '[{"name":"a","prompt":"p","expected":"e","matcher":"exact"},'
                 '{"name":"b","prompt":"q","expected":"f","matcher":"contains"}]',
    }
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk", json=payload)
    assert r.status_code == 200 and r.json()["created"] == 2
    lst = (await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()
    assert {it["name"] for it in lst} == {"a", "b"}


async def test_bulk_json_invalid_no_partial(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    # 第二条 matcher 非法 → 整体拒绝，不创建部分
    payload = {
        "format": "json",
        "data": '[{"name":"a","prompt":"p","expected":"e","matcher":"exact"},'
                 '{"name":"b","prompt":"q","expected":"f","matcher":"bogus"}]',
    }
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk", json=payload)
    assert r.status_code == 400
    assert len((await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()) == 0


async def test_bulk_json_malformed_no_partial(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    # 非 list 顶层结构（缺字段）→ 整体拒绝
    payload = {"format": "json", "data": '{"name":"a"}'}
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk", json=payload)
    assert r.status_code == 400
    assert len((await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()) == 0


async def test_bulk_csv_import_success(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    csv_data = "name,prompt,expected,matcher\na,p,e,exact\nb,q,f,contains\n"
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk",
                          json={"format": "csv", "data": csv_data})
    assert r.status_code == 200 and r.json()["created"] == 2


async def test_bulk_csv_invalid_matcher_no_partial(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    csv_data = "name,prompt,expected,matcher\na,p,e,exact\nb,q,f,bogus\n"
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk",
                          json={"format": "csv", "data": csv_data})
    assert r.status_code == 400
    assert len((await client.get(f"/api/projects/{pid}/suites/{s['id']}/cases")).json()) == 0


async def test_bulk_unsupported_format(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    r = await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases/bulk",
                          json={"format": "xml", "data": "<x/>"})
    assert r.status_code == 422  # Pydantic Literal 校验失败


# ============================ 级联删除 ============================


async def test_delete_suite_cascades_cases(client):
    pid = await _proj(client)
    s = (await client.post(f"/api/projects/{pid}/suites", json={"name": "S"})).json()
    await client.post(f"/api/projects/{pid}/suites/{s['id']}/cases", json={
        "name": "c", "prompt": "p", "expected": "e", "matcher": "exact"})
    r = await client.delete(f"/api/projects/{pid}/suites/{s['id']}")
    assert r.status_code == 204
    assert all(su["id"] != s["id"] for su in (await client.get(f"/api/projects/{pid}/suites")).json())


# ============================ RBAC 抗枚举 ============================


async def test_suites_require_auth(client):
    # 未登录 → 401（get_current_user 拦截，不进入 require_project_member）
    assert (await client.get("/api/projects/1/suites")).status_code == 401


async def test_non_member_forbidden(client):
    pid = await _proj(client)
    # 切换到另一个非成员用户
    await _login_other(client, "out")
    assert (await client.get(f"/api/projects/{pid}/suites")).status_code == 403


async def test_cross_project_suite_access_403(client):
    """非成员跨项目访问他项目 suite → 403，与项目不存在不可区分。"""
    pidA = await _proj(client, "alice")
    s = (await client.post(f"/api/projects/{pidA}/suites", json={"name": "SA"})).json()
    # bob 自己的项目
    pidB = await _proj(client, "bob")

    # bob 用自己 B 项目的 pid 访问 alice 的 A 项目 suite id → 403
    r = await client.get(f"/api/projects/{pidB}/suites/{s['id']}/cases")
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_nonexistent_project_403(client):
    """已登录但访问不存在的 project → 403（与非成员不可区分，不泄露存在性）。"""
    await _proj(client)
    r = await client.get("/api/projects/999999/suites")
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"


async def test_suite_in_other_project_not_found(client):
    """suite 属他项目：通过 get_suite(sid, pid) project 作用域过滤 → None → 403。"""
    pidA = await _proj(client, "alice")
    s = (await client.post(f"/api/projects/{pidA}/suites", json={"name": "SA"})).json()
    pidB = await _proj(client, "bob")
    # bob 在 B 项目创建自己的 suite，但尝试访问 A 项目的 sid
    r = await client.post(f"/api/projects/{pidB}/suites/{s['id']}/cases", json={
        "name": "x", "prompt": "p", "expected": "e", "matcher": "exact"})
    assert r.status_code == 403
    assert r.json()["detail"] == "禁止访问"
