"""回归「分享页 + query输入」接口类型测试：数据校验、任务展开、Runner 业务+WS 断言。"""
import asyncio
import json
from contextlib import asynccontextmanager

import httpx
import pytest
import websockets

from app.modules.regression.context import RegressionDataContext
from app.modules.regression.runners import share_page_query_runner
from app.modules.regression.services import debug_service, redaction

pytestmark = pytest.mark.asyncio

BASE = "/api/projects"


async def _project(client, username="share_user"):
    await client.post("/api/auth/register", json={"username": username, "password": "secret123"})
    await client.post("/api/auth/login", json={"username": username, "password": "secret123"})
    response = await client.post("/api/projects", json={"name": "分享页项目"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def _env(client, project_id):
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/environments",
        json={"name": "分享环境", "http_address": "https://www.cybotstar.cn", "ws_address": "wss://www.cybotstar.cn"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _share_payload(env_id, **overrides):
    payload = {
        "environment_id": env_id, "name": "", "data_type": "share_page",
        "verification_method": "query_input", "file_format": "", "agent": "百融百工",
        "workflow_name": "", "username": "", "robot_id": "7609721078b784e2b5a1f105d40800c5",
        "robot_key": "share-key", "robot_token": "share-token",
        "questions": ["报告下载"], "flow_uuid": "", "tenant_name": "", "is_enabled": True,
    }
    payload.update(overrides)
    return payload


async def test_share_page_data_validation(client):
    project_id = await _project(client)
    env = await _env(client, project_id)

    # 缺 robot_id → 400
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json=_share_payload(env["id"], robot_id=""),
    )
    assert response.status_code == 400, response.text

    # 缺问题 → 400
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json=_share_payload(env["id"], questions=[]),
    )
    assert response.status_code == 400, response.text

    # 合法 → 201，且类型展示为分享页
    response = await client.post(
        f"{BASE}/{project_id}/automation/regression/data",
        json=_share_payload(env["id"]),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["data_type"] == "share_page"
    assert body["data_type_display"] == "分享页"


async def test_share_page_task_expands_to_share_page_item(client):
    project_id = await _project(client, "share_task")
    env = await _env(client, project_id)
    data = (
        await client.post(
            f"{BASE}/{project_id}/automation/regression/data",
            json=_share_payload(env["id"]),
        )
    ).json()

    task = (
        await client.post(
            f"{BASE}/{project_id}/automation/regression/tasks",
            json={"environment_id": env["id"], "name": "分享页任务"},
        )
    ).json()
    items = (
        await client.get(f"{BASE}/{project_id}/automation/regression/tasks/{task['id']}/items")
    ).json()
    assert items["count"] == 1
    assert items["results"][0]["api_type"] == "share_page"
    assert items["results"][0]["api_type_display"] == "分享页"
    assert data["id"] == items["results"][0]["regression_data_id"]


# ── Runner 单测：mock 业务 HTTP + WS ──────────────────────────────────────────


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)

    def json(self):
        return self._payload if not isinstance(self._payload, str) else {}


class _FakeClient:
    async def get(self, url, **kwargs):
        if "get_robot_by_secret_id" in url:
            return _FakeResponse(200, {"code": "000000", "data": {"id": 11835}})
        if "/botWeb" in url:
            return _FakeResponse(200, "<!DOCTYPE html><title>百融百工</title>")
        return _FakeResponse(404, {"code": "000001"})

    async def post(self, url, **kwargs):
        if "get_conversation_segment_code_share" in url:
            return _FakeResponse(200, {"code": "000000", "data": {"segment_code": "seg-share-1", "user_code": "user-share-1"}})
        if "get_conversation_segment_list_share" in url:
            return _FakeResponse(200, {"code": "000000", "data": []})
        return _FakeResponse(404, {"code": "000001"})


class _FakeWS:
    def __init__(self, frames):
        self.frames = list(frames)
        self.sent = []

    async def send(self, payload):
        self.sent.append(json.loads(payload))

    async def recv(self):
        if not self.frames:
            raise websockets.exceptions.ConnectionClosedOK(None, None)
        frame = self.frames.pop(0)
        return json.dumps(frame, ensure_ascii=False)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False


def _ws_frame(code, message="success", data=None, finish=None, index=None):
    frame = {"code": code, "message": message, "type": "json"}
    if index is not None:
        frame["index"] = index
    if finish is not None:
        frame["finish"] = finish
    if data is not None:
        frame["data"] = data
    return frame


def _hello_frames():
    return [
        _ws_frame("400000", "task send success", {"task_id": "t1"}),
        _ws_frame("400000", "send question success", {"dialog_id": "d1"}, index=-1),
        _ws_frame("000000", "success", "__wellcome__您好", finish="n", index=0),
        _ws_frame("000000", "success", {"answer": "__wellcome__您好"}, finish="y", index=1),
    ]


def _answer_frames(question):
    return [
        _ws_frame("400000", "task send success", {"task_id": "t2"}),
        _ws_frame("400000", "send question success", {"question": question, "dialog_id": "d1"}, index=-1),
        _ws_frame("000000", "success", {"answer": "```cybothtml\n<title>报告类型 / 公司名称</title>"}, finish="y", index=0),
    ]


def _flow_frames(question):
    return [
        _ws_frame("400000", "task send success", {"task_id": "t3"}),
        _ws_frame("400000", "send question success", {"question": question, "dialog_id": "d1"}, index=-1),
        _ws_frame(
            "000000",
            "success",
            {
                "flow": [
                    {"type": "text", "content": "报告生成中"},
                    {"type": "html", "content": "<html><body>近期舆情报告展示</body></html>"},
                ]
            },
            finish="y",
            index=1,
        ),
    ]


def _ws_connect(frames):
    """返回一个可 `async with` 的伪 WS 连接（websockets.connect 返回异步上下文管理器）。"""

    @asynccontextmanager
    async def _cm(*_args, **_kwargs):
        yield _FakeWS(frames)

    return _cm()


async def test_share_page_ws_payload_includes_headers():
    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="百融百工",
        robot_id="19294",
        robot_key="SCOO+JngRhNYW2msnFOfEcqI0yw=",
        robot_token="MTc4NzIwNDEyNDU0MQpuaU10UTJ2TVRpdlQ5M3d0ZHFHSStKZTAvS3c9",
        username="",
        questions=["百工迁移测试四，，取消入职，取消原因是线上验证测试，测完删除数据"],
    )

    hello_headers = share_page_query_runner._build_ws_headers(
        robot_id="19294",
        segment_code="IZUI3-B5mWDjoLSv0ka6Q",
        message_type="hello",
    )
    hello = share_page_query_runner.build_hello_payload(
        ctx,
        segment_code="IZUI3-B5mWDjoLSv0ka6Q",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=hello_headers,
    )
    assert hello["HTTP_AUTHORIZATION"].startswith("Bearer ")
    assert hello["headers"] == hello_headers
    assert "welcome" not in hello

    question_headers = share_page_query_runner._build_ws_headers(
        robot_id="19294",
        segment_code="IZUI3-B5mWDjoLSv0ka6Q",
        message_type="question",
        question="百工迁移测试四，，取消入职，取消原因是线上验证测试，测完删除数据",
    )
    question = share_page_query_runner.build_question_payload(
        ctx,
        "百工迁移测试四，，取消入职，取消原因是线上验证测试，测完删除数据",
        segment_code="IZUI3-B5mWDjoLSv0ka6Q",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=question_headers,
    )
    assert question["headers"] == question_headers
    assert question["question"] == "百工迁移测试四，，取消入职，取消原因是线上验证测试，测完删除数据"
    assert question["headers"]["baggage"].startswith(
        "ws.robot_id=19294,ws.segment_code=IZUI3-B5mWDjoLSv0ka6Q,ws.message_source=web_share,ws.message_type=question"
    )


def test_parse_share_link_decodes_params():
    link = (
        "https://www.cybotstar.cn/botWeb?id=7609721078b784e2b5a1f105d40800c5"
        "&token=MTc4MjEyNTgxNjUzMwpOb0FSSHBWQ0szU1B4RVNsQzR5MkFsaGZ5S1E9"
        "&key=B3d9Jh26%252FlH5VHo5BqGMryZvzIo%253D"
        "&docTitle=%E7%99%BE%E8%9E%8D%E7%99%BE%E5%B7%A5"
    )
    parsed = share_page_query_runner.parse_share_link(link)
    assert parsed["robot_id"] == "7609721078b784e2b5a1f105d40800c5"
    assert parsed["robot_token"] == "MTc4MjEyNTgxNjUzMwpOb0FSSHBWQ0szU1B4RVNsQzR5MkFsaGZ5S1E9"
    assert parsed["robot_key"] == "B3d9Jh26/lH5VHo5BqGMryZvzIo="
    assert parsed["doc_title"] == "百融百工"


async def test_resolve_share_link_uses_robot_name_as_agent(monkeypatch):
    """agent 名称来自 get_robot_by_secret_id 的 data.robot_name。"""
    class _NameClient:
        async def get(self, url, **kwargs):
            return _FakeResponse(200, {"code": "000000", "data": {"id": 11835, "robot_name": "港股IPO招股书解读"}})

    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _NameClient()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    link = "https://www.cybotstar.cn/botWeb?id=7609721078b784e2b5a1f105d40800c5&token=TK&key=K1%252Fl&docTitle=%E7%99%BE%E8%9E%8D"
    ok, reason, info = await share_page_query_runner.resolve_share_link(link)
    assert ok, reason
    assert info["robot_id"] == "7609721078b784e2b5a1f105d40800c5"
    assert info["agent"] == "港股IPO招股书解读"


async def test_share_page_runner_passes_with_business_and_ws(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        return _ws_connect([*_hello_frames(), *_answer_frames("报告下载")])

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="分享环境",
        data_type="share_page", verification_method="query_input",
        agent="百融百工", robot_id="7609721078b784e2b5a1f105d40800c5",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["报告下载"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )
    assert passed, reason
    assert result["share_page_url"].startswith("https://www.cybotstar.cn/botWeb?id=")
    assert result["business"]["owner_robot_id"] == 11835
    assert result["business"]["segment_source"] == "share_api"
    assert result["business"]["share_page"]["status"] == 200
    identity = result["business"]["identity"]
    assert [entry["name"] for entry in identity] == [
        "get_robot_by_secret_id",
        "get_conversation_segment_code_share",
        "get_conversation_segment_list_share",
    ]
    assert identity[0]["url"].startswith("https://www.cybotstar.cn/api/api-robot")
    assert len(result["questions"]) == 1
    assert result["questions"][0]["passed"] is True
    # 调试结果保留原始请求/响应（不做脱敏），接口 URL/请求体可见
    assert "get_robot_by_secret_id" in result["share_page_url"] or "botWeb" in result["share_page_url"]


async def test_share_page_runner_keeps_flow_terminal_response(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        return _ws_connect([*_hello_frames(), *_flow_frames("近期舆情报告展示")])

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="分享环境",
        data_type="share_page", verification_method="query_input",
        agent="百融百工", robot_id="7609721078b784e2b5a1f105d40800c5",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["近期舆情报告展示"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )
    assert passed, reason
    question_result = result["questions"][0]["result"]
    assert question_result["raw_messages"][-1]["data"]["flow"][0]["content"] == "报告生成中"
    assert question_result["final_response"]["data"]["flow"][1]["type"] == "html"


async def test_share_page_runner_fails_when_business_code_error(monkeypatch):
    """业务断言按业务状态码（code），HTTP 200 但 code!=000000 也应失败。"""
    class _BadRobotClient(_FakeClient):
        async def get(self, url, **kwargs):
            if "get_robot_by_secret_id" in url:
                return _FakeResponse(200, {"code": "500000", "message": "invalid secret"})
            return await super().get(url, **kwargs)

    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _BadRobotClient()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="分享环境",
        data_type="share_page", verification_method="query_input",
        agent="百融百工", robot_id="7609721078b784e2b5a1f105d40800c5",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["报告下载"],
    )
    passed, reason, _result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )
    assert passed is False
    assert "get_robot_by_secret_id 业务失败" in reason


async def test_share_page_runner_fails_when_third_business_code_error(monkeypatch):
    """第三个业务接口 get_conversation_segment_list_share 业务码失败也应失败。"""
    class _BadSegListClient(_FakeClient):
        async def post(self, url, **kwargs):
            if "get_conversation_segment_list_share" in url:
                return _FakeResponse(200, {"code": "400005", "message": "wrong method"})
            return await super().post(url, **kwargs)

    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _BadSegListClient()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="分享环境",
        data_type="share_page", verification_method="query_input",
        agent="百融百工", robot_id="7609721078b784e2b5a1f105d40800c5",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["报告下载"],
    )
    passed, reason, _result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )
    assert passed is False
    assert "get_conversation_segment_list_share 业务失败" in reason


async def test_share_page_runner_fails_when_ws_answer_missing(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        # 只有 hello，回答问题后无有效内容（finish=y 但 answer 为空）
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "send question success", {"question": "报告下载", "dialog_id": "d1"}, index=-1),
            _ws_frame("000000", "success", {"answer": ""}, finish="y", index=0),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="分享环境",
        data_type="share_page", verification_method="query_input",
        agent="百融百工", robot_id="7609721078b784e2b5a1f105d40800c5",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["报告下载"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )
    assert passed is False
    assert "完整业务结果" in reason
    assert result["questions"][0]["passed"] is False


async def test_share_page_runner_waits_for_business_payload_after_progress_terminal(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "progress-task"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "report", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "正在查询，请稍候"},
                finish="y",
                index=0,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "report body"},
                finish="y",
                index=1,
            ),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="share",
        data_type="share_page", verification_method="query_input",
        agent="agent", robot_id="robot",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["report"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    question_result = result["questions"][0]
    assert question_result["status"] == "completed"
    assert question_result["result"]["final_response"]["data"]["answer"] == "report body"


async def test_share_page_runner_waits_after_nested_progress_answer(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "nested-progress"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "report", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {
                    "answer": "好的，请稍等。",
                    "flow_stage": "flow_running",
                    "output": {"variables": {"intent": "report"}},
                },
                finish="y",
                index=0,
            ),
            _ws_frame(
                "000000",
                "success",
                {
                    "answer": "report body",
                    "flow_stage": "flow_running",
                    "output": {"variables": {"intent": "report"}},
                },
                finish="y",
                index=1,
            ),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="share",
        data_type="share_page", verification_method="query_input",
        agent="agent", robot_id="robot",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["report"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    question_result = result["questions"][0]
    assert question_result["result"]["final_response"]["data"]["answer"] == "report body"


async def test_share_page_runner_marks_progress_only_response_incomplete(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "progress-only"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "report", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "正在查询，请稍候"},
                finish="y",
                index=0,
            ),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="share",
        data_type="share_page", verification_method="query_input",
        agent="agent", robot_id="robot",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["report"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed is False
    assert "进度" in reason
    assert result["questions"][0]["status"] == "incomplete"


async def test_share_page_classifies_search_progress_as_incomplete():
    frames = [
        _ws_frame("400000", "task send success", {"task_id": "progress-only"}),
        _ws_frame(
            "400000",
            "send question success",
            {"question": "聆讯集", "dialog_id": "d2"},
            index=-1,
        ),
        _ws_frame(
            "000000",
            "success",
            {
                "answer": "✅️正在查找最新的信息，请稍等......",
                "flow_stage": "flow_running",
                "output": {},
            },
            finish="y",
            index=0,
        ),
    ]

    result = share_page_query_runner.classify_ws_question_result(frames, "聆讯集")

    assert result["passed"] is False
    assert result["result_status"] == "incomplete"
    assert result["result_available"] is False


async def test_share_page_runner_updates_dialog_id_between_questions(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "question-1"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q1", "dialog_id": "d1"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "answer-1"},
                finish="y",
                index=0,
            ),
            _ws_frame("400000", "task send success", {"task_id": "question-2"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q2", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "answer-2"},
                finish="y",
                index=0,
            ),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="share",
        data_type="share_page", verification_method="query_input",
        agent="agent", robot_id="robot",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["q1", "q2"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    assert "dialog_id" not in result["questions"][0]["result"]["request"]
    assert "dialog_id" not in result["questions"][1]["result"]["request"]


async def test_share_page_runner_ignores_previous_turn_terminal_frame(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "question-1"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q1", "dialog_id": "d1"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "answer-1"},
                finish="y",
                index=0,
            ),
            _ws_frame(
                "400000",
                "success",
                {
                    "code": "002005",
                    "answer": "current_communication_complete",
                    "dialog_id": "d1",
                },
                finish="y",
                index=0,
            ),
            _ws_frame("400000", "task send success", {"task_id": "question-2"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q2", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "answer-2"},
                finish="y",
                index=0,
            ),
        ]
        return _ws_connect(frames)

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1, environment_id=1, environment_name="share",
        data_type="share_page", verification_method="query_input",
        agent="agent", robot_id="robot",
        robot_key="share-key", robot_token="share-token",
        username="", questions=["q1", "q2"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    assert result["questions"][1]["passed"] is True
    assert any(
        frame.get("message") == "send question success"
        and (frame.get("data") or {}).get("question") == "q2"
        and (frame.get("data") or {}).get("dialog_id") == "d2"
        for frame in result["questions"][1]["result"]["raw_messages"]
    )


async def test_share_page_runner_auto_continues_after_flow_jump_completion(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    holder = {}

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "question-1"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q1", "dialog_id": "d1"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {
                    "code": "002007",
                    "answer": "",
                    "flow_stage": "flow_jump",
                    "node_answer_finish": "y",
                    "flow_jump": {"jump_type": "flow"},
                },
                finish="y",
                index=0,
            ),
            _ws_frame(
                "000000",
                "success",
                {
                    "code": "002005",
                    "answer": "current_communication_complete",
                    "node_answer_finish": "y",
                },
                finish="y",
                index=1,
            ),
            _ws_frame("400000", "task send success", {"task_id": "auto-continue"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "", "dialog_id": "d2"},
                index=-1,
            ),
            _ws_frame(
                "000000",
                "success",
                {"answer": "answer-after-auto-continue"},
                finish="y",
                index=0,
            ),
        ]
        ws = _FakeWS(frames)
        holder["ws"] = ws

        @asynccontextmanager
        async def _cm(*_args, **_kwargs):
            yield ws

        return _cm()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="agent",
        robot_id="robot",
        robot_key="share-key",
        robot_token="share-token",
        username="",
        questions=["q1"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    assert [payload["question"] for payload in holder["ws"].sent[1:]] == ["q1", ""]
    assert "dialog_id" not in holder["ws"].sent[2]
    assert result["questions"][0]["status"] == "completed"
    assert result["questions"][0]["result"]["auto_continue_requests"][0]["question"] == ""


async def test_share_page_runner_stops_after_explicit_session_close(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    holder = {}

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame(
                "400000",
                "success",
                {
                    "code": "002005",
                    "answer": "current_communication_complete",
                    "node_answer_finish": "y",
                },
                finish="y",
            ),
            *_answer_frames("q2"),
        ]
        ws = _FakeWS(frames)
        holder["ws"] = ws

        @asynccontextmanager
        async def _cm(*_args, **_kwargs):
            yield ws

        return _cm()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="agent",
        robot_id="robot",
        robot_key="share-key",
        robot_token="share-token",
        username="",
        questions=["q1", "q2"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed is False
    assert "会话已结束" in reason
    assert len(holder["ws"].sent) == 2
    assert len(result["questions"]) == 1
    assert result["questions"][0]["status"] == "session_closed"


async def test_share_page_runner_accepts_followup_completion_only(monkeypatch):
    @asynccontextmanager
    async def fake_http_client(*_a, **_kw):
        yield _FakeClient()

    holder = {}

    def fake_ws_connect(url, **kw):
        frames = [
            *_hello_frames(),
            _ws_frame("400000", "task send success", {"task_id": "question-1"}),
            _ws_frame(
                "400000",
                "send question success",
                {"question": "q1", "dialog_id": "d1"},
                index=-1,
            ),
            _ws_frame("000000", "success", {"answer": "need confirm"}, finish="y", index=0),
            _ws_frame(
                "400000",
                "success",
                {
                    "code": "002005",
                    "answer": "current_communication_complete",
                    "node_answer_finish": "y",
                },
                finish="y",
            ),
        ]
        ws = _FakeWS(frames)
        holder["ws"] = ws

        @asynccontextmanager
        async def _cm(*_args, **_kwargs):
            yield ws

        return _cm()

    monkeypatch.setattr(httpx, "AsyncClient", fake_http_client)
    monkeypatch.setattr(websockets, "connect", fake_ws_connect)

    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="agent",
        robot_id="share-robot-id",
        robot_key="share-key",
        robot_token="share-token",
        username="",
        questions=["q1", "q2"],
    )
    passed, reason, result = await debug_service._run_share_page_query_verification(
        ctx, "wss://www.cybotstar.cn", "https://www.cybotstar.cn", [], ""
    )

    assert passed, reason
    assert len(holder["ws"].sent) == 3
    assert result["questions"][1]["status"] == "completed"
    assert result["questions"][1]["result_available"] is True
    assert result["questions"][1]["result"]["final_response"]["data"]["code"] == "002005"


async def test_share_page_collector_keeps_waiting_after_flow_progress_timeout():
    class _DelayedFlowWS:
        def __init__(self):
            self.calls = 0

        async def recv(self):
            self.calls += 1
            if self.calls == 1:
                return json.dumps(
                    _ws_frame(
                        "000000",
                        "success",
                        {
                            "final": True,
                            "answer": "正在生成报告",
                            "flow_stage": "flow_running",
                            "node_answer_finish": "y",
                        },
                        finish="y",
                    ),
                    ensure_ascii=False,
                )
            await asyncio.sleep(0.01)
            return json.dumps(
                _ws_frame(
                    "000000",
                    "success",
                    {
                        "final": True,
                        "answer": "完整报告",
                        "flow_stage": "flow_running",
                        "node_answer_finish": "y",
                    },
                    finish="y",
                ),
                ensure_ascii=False,
            )

    frames = await share_page_query_runner._collect_until_finish(
        _DelayedFlowWS(),
        timeout=0.05,
        progress_timeout=0.15,
        recv_timeout=0.05,
    )

    assert len(frames) == 2
    assert frames[-1]["data"]["answer"] == "完整报告"


async def test_share_page_classifies_closed_conversation_response():
    frames = [
        _ws_frame(
            "400000",
            "success",
            {
                "code": "002005",
                "answer": "current_communication_complete",
                "node_answer_finish": "y",
            },
            finish="y",
        )
    ]

    result = share_page_query_runner.classify_ws_question_result(frames, "正确")

    assert result["passed"] is False
    assert result["request_status"] == "session_closed"
    assert result["result_status"] == "session_closed"
    assert "会话已结束" in result["reason"]


async def test_share_page_payload_uses_real_auth_token_when_provided():
    """配置了环境 auth_token 时，hello/question 的 HTTP_AUTHORIZATION 必须是该 token，
    而不是硬编码的 "Bearer null"（否则 Cybertron 服务端把会话路由到兜底对话流，回"请输入问题"）。"""
    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="百融百工",
        robot_id="19294",
        robot_key="SCOO+JngRhNYW2msnFOfEcqI0yw=",
        robot_token="MTc4NzIwNDEyNDU0MQpuaU10UTJ2TVRpdlQ5M3d0ZHFHSStKZTAvS3c9",
        username="",
        questions=["测试问题"],
    )
    real_token = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.abc.def"

    hello_headers = share_page_query_runner._build_ws_headers(
        robot_id="19294", segment_code="SEG-1", message_type="hello",
    )
    hello = share_page_query_runner.build_hello_payload(
        ctx,
        segment_code="SEG-1",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=hello_headers,
        auth_token=real_token,
    )
    assert hello["HTTP_AUTHORIZATION"] == real_token

    question_headers = share_page_query_runner._build_ws_headers(
        robot_id="19294", segment_code="SEG-1", message_type="question", question="测试问题",
    )
    question = share_page_query_runner.build_question_payload(
        ctx,
        "测试问题",
        segment_code="SEG-1",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=question_headers,
        auth_token=real_token,
    )
    assert question["HTTP_AUTHORIZATION"] == real_token


async def test_share_page_payload_falls_back_to_bearer_null_without_token():
    """未配置 auth_token 时保持原行为（Bearer null 兜底），不破坏既有兼容。"""
    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="百融百工",
        robot_id="19294",
        robot_key="SCOO+JngRhNYW2msnFOfEcqI0yw=",
        robot_token="MTc4NzIwNDEyNDU0MQpuaU10UTJ2TVRpdlQ5M3d0ZHFHSStKZTAvS3c9",
        username="",
        questions=["测试问题"],
    )
    hello = share_page_query_runner.build_hello_payload(
        ctx,
        segment_code="SEG-1",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=share_page_query_runner._build_ws_headers(
            robot_id="19294", segment_code="SEG-1", message_type="hello",
        ),
    )
    assert hello["HTTP_AUTHORIZATION"] == "Bearer null"


async def test_share_page_hello_omits_welcome_field():
    """hello 报文不应携带 welcome 字段（与 botWeb 浏览器一致）：
    携带 welcome 会让 Cybertron 服务端返回通用欢迎语并路由到兜底对话流，
    而非合规助手 persona，导致发问只回"请输入问题"。"""
    ctx = RegressionDataContext(
        id=1,
        environment_id=1,
        environment_name="share",
        data_type="share_page",
        verification_method="query_input",
        agent="百融百工",
        robot_id="19294",
        robot_key="SCOO+JngRhNYW2msnFOfEcqI0yw=",
        robot_token="MTc4NzIwNDEyNDU0MQpuaU10UTJ2TVRpdlQ5M3d0ZHFHSStKZTAvS3c9",
        username="",
        questions=["测试问题"],
    )
    hello = share_page_query_runner.build_hello_payload(
        ctx,
        segment_code="SEG-1",
        owner_robot_id=19294,
        username="-Aln6nIOTA3nEcSJAbD-JK",
        headers=share_page_query_runner._build_ws_headers(
            robot_id="19294", segment_code="SEG-1", message_type="hello",
        ),
    )
    assert "welcome" not in hello
