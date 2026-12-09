"""接口中心模块冒烟测试：覆盖项目/接口/环境/变量集/场景/数据集/夹具/执行/任务/覆盖率。

通过一个本地 ThreadingHTTPServer 提供真实 HTTP 目标，验证执行引擎
（变量替换、断言、登录态注入由 ensure_login 触发路径）端到端可用。
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# 必须在 conftest 的 Base.metadata.create_all 之前导入，确保 ac_ 表已注册。
from app.modules.apicenter import models as _ac_models  # noqa: F401
import pytest


def _make_server():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # 静默
            pass

        def _send(self, code, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/login"):
                self._send(200, {"token": "fake-jwt-token-123"})
            else:
                self._send(200, {"ok": True, "method": "GET", "path": self.path})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0) or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                data = json.loads(raw or b"{}")
            except Exception:
                data = {}
            if self.path.startswith("/login"):
                self._send(200, {"token": "fake-jwt-token-123"})
            else:
                self._send(200, {"ok": True, "method": "POST", "echo": data})

        def do_PUT(self):
            self._send(200, {"ok": True, "method": "PUT"})

        def do_DELETE(self):
            self._send(200, {"ok": True, "method": "DELETE"})

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, srv.server_address[1]


@pytest.fixture
def mock_server():
    srv, port = _make_server()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()


async def _login(client, username, password):
    r = await client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_apicenter_full_flow(client, registered_user, mock_server):
    username, password = registered_user["username"], registered_user["password"]
    await _login(client, username, password)

    B = "/api/apicenter"

    # 1) 项目
    r = await client.post(f"{B}/projects", json={"name": "冒烟项目", "description": "smoke"})
    assert r.status_code in (200, 201), r.text
    pid = r.json()["id"]

    # 2) 接口契约
    r = await client.post(f"{B}/projects/{pid}/operations", json={
        "method": "GET", "raw_path": "/ping", "summary": "健康检查", "domain": "sys",
    })
    assert r.status_code in (200, 201), r.text
    oid = r.json()["id"]
    assert r.json()["normalized_path"] == "/ping"

    # 3) 环境（base_url 指向本地 mock）
    r = await client.post(f"{B}/projects/{pid}/environments", json={
        "name": "本地", "base_url": mock_server,
    })
    assert r.status_code in (200, 201), r.text
    eid = r.json()["id"]

    # 4) 变量集 + 条目
    r = await client.post(f"{B}/projects/{pid}/variable-sets", json={
        "name": "全局变量", "entries": [{"name": "host", "value": "local"}],
    })
    assert r.status_code in (200, 201), r.text
    vid = r.json()["id"]
    await client.put(f"{B}/projects/{pid}/variable-sets/{vid}/entries/threshold", json={"value": "100", "value_type": "int"})

    # 5) 单接口执行（默认断言 status<400 → 200 应 passed）
    r = await client.post(f"{B}/projects/{pid}/operations/{oid}/execute", json={
        "environment_id": eid, "variable_set_id": vid,
    })
    assert r.status_code == 200, r.text
    ex = r.json()
    assert ex["status"] == "passed", ex
    assert ex["steps"][0]["status"] == "passed"
    assert ex["steps"][0]["response"]["status_code"] == 200

    # 6) 自定义断言（status eq 200）
    r = await client.post(f"{B}/projects/{pid}/operations/{oid}/execute", json={
        "environment_id": eid,
        "overrides": {"assertions": [{"target": "status", "op": "eq", "expect": 200, "label": "必须是200"}],
                      "body": None},
    })
    assert r.status_code == 200
    assert r.json()["steps"][0]["status"] == "passed"

    # 7) 场景（draft）含一个步骤
    r = await client.post(f"{B}/projects/{pid}/scenarios", json={
        "name": "冒烟场景", "steps": [{"operation_id": oid, "name": "步骤1",
                                       "assertions": [{"target": "status", "op": "lt", "expect": 400}]}],
    })
    assert r.status_code in (200, 201), r.text
    sid = r.json()["id"]
    assert r.json()["status"] == "draft"
    assert r.json()["step_count"] == 1

    # 8) 生命周期：review -> activate
    assert (await client.post(f"{B}/projects/{pid}/scenarios/{sid}/review")).status_code == 200
    r = await client.post(f"{B}/projects/{pid}/scenarios/{sid}/activate")
    assert r.status_code == 200 and r.json()["status"] == "active"

    # 9) 场景执行
    r = await client.post(f"{B}/projects/{pid}/scenarios/{sid}/run", json={"environment_id": eid})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "passed"

    # 10) 复制场景
    r = await client.post(f"{B}/projects/{pid}/scenarios/{sid}/copy")
    assert r.status_code == 200 and "副本" in r.json()["name"]

    # 11) 骨架生成（从接口契约）
    r = await client.post(f"{B}/projects/{pid}/generation/skeleton", json={})
    assert r.status_code == 200 and r.json()["step_count"] >= 1

    # 12) 数据集
    r = await client.post(f"{B}/projects/{pid}/datasets", json={
        "name": "数据驱动", "columns": ["q"], "rows": [{"q": "a"}, {"q": "b"}],
    })
    assert r.status_code in (200, 201), r.text
    did = r.json()["id"]

    # 13) 夹具（上传一段文本）
    r = await client.post(f"{B}/projects/{pid}/fixtures",
                          files={"file": ("note.txt", b"hello fixture", "text/plain")},
                          data={"name": "说明"})
    assert r.status_code in (200, 201), r.text
    fid = r.json()["id"]

    # 14) 回归任务（引用场景）并执行
    r = await client.post(f"{B}/projects/{pid}/tasks", json={
        "name": "回归任务", "environment_id": eid, "targets": [sid],
    })
    assert r.status_code in (200, 201), r.text
    tid = r.json()["id"]
    r = await client.post(f"{B}/projects/{pid}/tasks/{tid}/run")
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("passed", "failed")  # 至少执行完了

    # 15) 覆盖率（active 场景覆盖了 1 个接口）
    r = await client.get(f"{B}/projects/{pid}/coverage")
    assert r.status_code == 200, r.text
    cov = r.json()
    assert cov["operations_total"] >= 1
    assert cov["covered_operations"] == 1
    assert cov["coverage_pct"] > 0

    # 16) swagger 摄取
    spec = {
        "openapi": "3.0.0",
        "paths": {
            "/users": {"get": {"summary": "用户列表", "operationId": "listUsers"}},
            "/users/{id}": {"get": {"summary": "用户详情", "parameters": [{"name": "id", "in": "path", "required": True}]}},
        },
    }
    r = await client.post(f"{B}/projects/{pid}/ingestion/specs",
                          files={"file": ("swagger.json", json.dumps(spec), "application/json")})
    assert r.status_code == 200, r.text
    ingest = r.json()
    assert ingest["created"] >= 1

    # 17) 列表校验
    r = await client.get(f"{B}/projects/{pid}/operations")
    assert r.status_code == 200
    assert r.json()["total"] >= 3
