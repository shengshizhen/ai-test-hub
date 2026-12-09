---
name: test-skill-case-sync
description: 将指定 Markdown 测试用例上传到融智链 TeamCycle，并自动按项目名称、需求名称定位项目 ID、需求 ID、用例库 ID 和“AI生成”目录 ID。用于用户要求上传、同步或提交测试用例到融智链，尤其是输入包含 `### tc-p1:标题`、`##### pc:前置条件`、`##### 步骤N:`、`###### 结果N:` 的用例格式时。
command-dispatch: tool
command-tool: teamcycle_case_sync
command-template:
  raw_context: "{raw_args}"
---

# 融智链测试用例同步

上传用户选择的最终测试用例 Markdown 文件。不要重新生成 `cases.md`，不要把 token 写入 skill、配置、日志或命令行参数。

本 skill 是确定性上传 skill：被工作流节点触发时必须调用后端工具 `teamcycle_case_sync` 完成解析、目标定位和接口上传。最终回复必须是“融智链上传报告”，不得把测试用例列表原样返回。

流水线节点执行时，优先使用节点输入中用户手动选择的 `最终采纳测试用例.md` 或其他最终用例 Markdown 内容；不要再从需求文档重新生成用例。

## 工作流

1. 确认输入中包含项目名称、需求名称和最终 Markdown 用例文件或文本。
   - 在需求流水线中，项目名称和需求名称来自“当前需求上下文”。
   - 需求名称必须使用当前绑定需求的名称，不要用需求文档文件名或节点名称替代。
   - 如果输入中有当前登录用户名称，用它作为 `managerId` 和 `managerName`。
2. 读取 token。优先使用环境变量 `TEAMCYCLE_TOKEN`；兼容项目根目录 `.env` 中的 `token = xxx`。缺失或 401 时停止并提示配置/更新 token；不要要求用户在对话中再次粘贴 token。
3. 解析最终 Markdown 用例，校验标题、优先级、前置条件、步骤和结果。解析不完整时停止，不上传。
4. 按 `references/api.md` 顺序调用融智链接口：`project_list`、`requirement_list`、`case_library_list`、`case_directory_tree`、逐条 `test_case_save`。
5. 在当前节点目录写入 `融智链上传用例Payload.json`，内容为 Markdown 用例转换得到的接口 JSON payload，并在上传后补充每条用例的上传状态、成功 ID 或失败原因。
6. 最终只输出上传报告：总数、成功数、失败数、项目、需求、用例库、用例目录、成功用例 ID、失败原因和 payload 文件说明。

兼容历史 `.env` 写法：

```dotenv
# 融智链token
token = xxx
```

推荐后续统一改为：

```dotenv
TEAMCYCLE_TOKEN=xxx
```

## 流水线节点规则

- 不要调用模型重新生成测试用例。
- 不要把测试用例 Markdown 原样作为最终回复。
- 最终回复必须以 `# 融智链上传报告` 开头。
- 必须生成 `融智链上传用例Payload.json`，方便用户核对“MD 转接口 JSON”和实际上传结果。
- 不要写入新的 `cases.md` 作为上传来源；上传来源必须是用户选择的最终用例文件内容。
- 不要读取 `scripts/*.py`；当前流水线工具通常不支持读取 `.py`，需要时只读取本 skill 的 `references/api.md`。
- 如果必须写中间产物，只能写当前节点目录下的文件名，例如 `融智链上传用例Payload.md`、`报告.md`，禁止写 `projects/.../cases.md` 这类完整工作区路径。

## 解析与映射

- `### tc-p1:标题`：标题为冒号后的文本，`p0/p1/p2/p3` 映射为 `1/2/3/4`。
- `##### pc:前置条件` 后的六级标题正文：映射为 `precondition`。
- 每个 `##### 步骤N:` 与对应 `###### 结果N:`：按序分别合并为 `testStep` 与 `expectedResult`。
- 固定 `stepType=1`、`labelNames=["AI生成"]`。
- 默认不提交可选字段 `caseType`。平台枚举为 `1` 功能测试、`2` 自动化测试、`3` 回归测试；只有用户明确指定类型时才应扩展脚本并提交。
- `requirementIds` 只包含精确匹配需求的 ID。
- 默认负责人由当前登录用户提供；没有当前登录用户时才使用脚本默认值，流水线中不得猜测其他负责人。

## 安全规则

- 所有查找必须精确匹配名称。零条或多条精确匹配都停止，禁止猜测 ID。
- 用例库优先同时匹配 `libraryName == projectName` 和 `projectId`。
- 递归查找名称精确为“AI生成”或“AI生成用例”的目录；两个允许名称合计找不到或出现多个时停止。
- 任一查找失败时不得调用 `test_case_save`。
- 创建接口可能产生不可逆的重复用例；`--execute` 前必须完成 dry-run。
- 逐条报告成功 ID；部分失败时返回非零退出码，不自动重试创建请求。

详细接口和字段见 [references/api.md](references/api.md)。
