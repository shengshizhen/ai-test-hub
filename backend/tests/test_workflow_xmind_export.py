from zipfile import ZipFile
from io import BytesIO
import json

from app.services.workflow_xmind_export import markdown_to_xmind


def test_markdown_to_xmind_converts_table_rows_to_topics():
    content = "\n".join([
        "| 用例编号 | 用例标题 | 操作步骤 | 预期结果 |",
        "| --- | --- | --- | --- |",
        "| TC-001 | 登录成功 | 输入账号密码 | 进入首页 |",
        "| TC-002 | 登录失败 | 输入错误密码 | 提示错误 |",
    ])

    body = markdown_to_xmind(content, title="用例生成")

    with ZipFile(BytesIO(body)) as archive:
        names = set(archive.namelist())
        assert {"content.json", "metadata.json", "manifest.json"} <= names
        sheets = json.loads(archive.read("content.json"))

    root = sheets[0]["rootTopic"]
    assert root["title"] == "用例生成"
    titles = [topic["title"] for topic in root["children"]["attached"]]
    assert titles == ["TC-001 登录成功", "TC-002 登录失败"]


def test_markdown_to_xmind_prefers_fenced_testcase_headings_over_summary_tables():
    content = "\n".join([
        "## 用例生成总结",
        "",
        "| 维度 | 数据 |",
        "| --- | --- |",
        "| 用例总数 | 94 条 |",
        "",
        "```markdown",
        "# 测试用例",
        "",
        "## 触发器创建入口",
        "",
        "### tc-p1:创建邮件触发器-正常流程",
        "##### pc:前置条件",
        "###### 已登录且具备Agent编辑权限",
        "##### 步骤1:点击新增",
        "###### 结果1:展示邮件触发配置页",
        "",
        "### tc-p2:创建邮件触发器-权限不足",
        "##### pc:前置条件",
        "###### 没有编辑权限",
        "```",
    ])

    body = markdown_to_xmind(content, title="用例生成")

    with ZipFile(BytesIO(body)) as archive:
        sheets = json.loads(archive.read("content.json"))

    root = sheets[0]["rootTopic"]
    assert root["title"] == "测试用例"
    group = root["children"]["attached"][0]
    assert group["title"] == "触发器创建入口"
    titles = [topic["title"] for topic in group["children"]["attached"]]
    assert titles == ["tc-p1:创建邮件触发器-正常流程", "tc-p2:创建邮件触发器-权限不足"]


def test_markdown_to_xmind_preserves_heading_hierarchy():
    content = "\n".join([
        "# 测试用例",
        "## 登录模块",
        "### 正常登录",
        "#### tc-p1:正确账号密码登录",
        "##### pc:前置条件",
        "###### 用户已注册且账号状态正常",
        "##### 步骤1:打开登录页面",
        "###### 结果1:显示用户名和密码输入框",
        "##### 步骤2:输入正确账号密码并点击登录",
        "###### 结果2:登录成功并进入首页",
    ])

    body = markdown_to_xmind(content, title="用例生成")

    with ZipFile(BytesIO(body)) as archive:
        sheets = json.loads(archive.read("content.json"))

    root = sheets[0]["rootTopic"]
    assert root["title"] == "测试用例"
    module = root["children"]["attached"][0]
    assert module["title"] == "登录模块"
    scene = module["children"]["attached"][0]
    assert scene["title"] == "正常登录"
    case = scene["children"]["attached"][0]
    assert case["title"] == "tc-p1:正确账号密码登录"
    precondition = case["children"]["attached"][0]
    assert precondition["title"] == "pc:前置条件"
    assert precondition["children"]["attached"][0]["title"] == "用户已注册且账号状态正常"
    step = case["children"]["attached"][1]
    assert step["title"] == "步骤1:打开登录页面"
    assert step["children"]["attached"][0]["title"] == "结果1:显示用户名和密码输入框"
