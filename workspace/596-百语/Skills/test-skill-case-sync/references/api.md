# TeamCycle MCP API

所有请求均为 `POST https://teamcycle.100credit.cn/api/mcp/tools/run`，Header 使用环境变量中的 `token`，JSON 外层结构：

```json
{"toolId":"工具名","arguments":{"payload":{}}}
```

按以下顺序调用：

1. `project_list`：`{"projectName":"项目名称"}`，从 `result[]` 精确匹配 `projectName`，取 `id`。
2. `requirement_list`：`{"projectId":68,"requirementTitle":"需求名称"}`，精确匹配 `requirementTitle`，取 `id`。
3. `case_library_list`：`{"keyword":"项目名称"}`，同时匹配 `libraryName` 和 `projectId`，取 `id` 为 `libraryId`。
4. `case_directory_tree`：`{"libraryId":"11"}`，递归查找名称精确为“AI生成”或“AI生成用例”的唯一节点，取 `id` 为 `dirId`。
5. `test_case_save`：提交目标 payload；成功时 `result` 为新用例的整数 ID。

创建 payload：

```json
{
  "libraryId": 11,
  "dirId": 517503,
  "stepType": 1,
  "title": "登录失败提示校验",
  "precondition": "用户已打开登录页",
  "testStep": "步骤1：输入错误密码并点击登录",
  "expectedResult": "结果1：提示账号或密码错误",
  "managerId": "yao.xu",
  "managerName": "yao.xu",
  "priority": 2,
  "requirementIds": [22650],
  "labelNames": ["AI生成"]
}
```

字段枚举：

| 字段 | 值 | 含义 |
|---|---:|---|
| `priority` | `1` | `P0` / `p0`，紧急 |
| `priority` | `2` | `P1` / `p1`，高 |
| `priority` | `3` | `P2` / `p2`，中 |
| `priority` | `4` | `P3` / `p3`，低 |
| `caseType` | `1` | 功能测试 |
| `caseType` | `2` | 自动化测试 |
| `caseType` | `3` | 回归测试 |

`caseType` 为可选字段。本 skill 默认不传，避免在来源 Markdown 未声明用例类型时擅自归类。
