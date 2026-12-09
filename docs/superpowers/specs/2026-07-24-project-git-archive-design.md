# 项目 Git 配置与工作流归档设计

## 目标

在项目卡片提供 Git 仓库配置。需求工作流最后一个节点通过后，用户点击归档时，将当前 TeamCycle 项目的 workspace 文件提交到该项目配置的远程仓库新分支。

归档使用：

- 当前项目配置的仓库地址和基准分支；
- 点击归档用户在个人中心配置的唯一 Git Access Token；
- 当前项目配置的默认模型，用于生成分支名、提交信息及必要时解决文本冲突。

## 项目 Git 配置

`Project` 增加：

- `git_repository_url`：可空 Git HTTPS 仓库地址；
- `git_base_branch`：非空，默认 `main`。

项目列表卡片新增“Git 配置”按钮和配置弹窗：

- 所有项目成员均可查看和修改；
- 暂不区分管理员权限；
- 暂不记录修改人和修改时间；
- Token 不属于项目配置，仍只保存在个人中心；
- 保存接口不得返回或记录任何用户 Token。

第一版只接受 `http://` 或 `https://` 仓库地址。SSH 地址无法使用个人 Git Token，保存时明确拒绝。

## 归档范围

每次只归档当前 TeamCycle 项目：

```text
workspace/projects/{externalProjectId}/
```

目标仓库中保留完整相对路径：

```text
workspace/projects/{externalProjectId}/...
```

排除：

```text
workspace/skills/
workspace/temp/
```

由于归档范围已限定到 `workspace/projects/{externalProjectId}`，上述全局目录不会进入复制集；服务仍保留显式排除校验，防止以后扩大范围时误提交。

不提交 ai-test-hub 源代码、`.env`、其他项目目录或 Git Token。

## 安全与隔离

- 归档在系统临时目录中的独立 clone/worktree 执行，不切换或修改 ai-test-hub 当前分支、index、remote 和工作区。
- Token 通过短生命周期的 `GIT_ASKPASS`/环境变量提供，不拼接到命令参数、remote URL、日志或异常信息。
- 所有 Git 子进程使用参数数组启动，不使用 shell 字符串。
- 日志和 API 响应只包含脱敏仓库地址、分支名、commit SHA 和安全错误摘要。
- 临时目录在成功或失败后清理。
- 同一项目同时只允许一个归档任务，第二个请求返回冲突状态。

## 正常归档流程

1. 校验工作流状态为 `ready_to_archive`。
2. 校验项目为 TeamCycle 项目且存在外部项目 ID。
3. 校验项目 Git URL、基准分支、当前用户 Git Token和项目默认模型。
4. 扫描 `workspace/projects/{externalProjectId}`；没有可归档文件时返回明确错误。
5. 使用 Token 获取远程基准分支最新代码。
6. 在临时仓库中从最新 `origin/{baseBranch}` 创建唯一新分支。
7. 模型根据项目、需求、节点摘要和文件变更清单生成结构化结果：

```json
{
  "branchName": "archive/68-25743-email-trigger-20260724",
  "commitMessage": "docs: archive requirement 25743 workflow outputs"
}
```

8. 后端校验并规范化分支名；与远程重名时追加时间戳/短随机后缀。
9. 将当前项目目录复制到临时仓库的相同相对路径。
10. 提交文件并推送新分支。
11. 推送成功后才将工作流标记为 `archived`；响应返回分支名和 commit SHA。

若模型返回格式非法，后端使用确定性回退：

- 分支：`archive/{projectId}-{requirementId}-{timestamp}`
- 提交：`docs: archive requirement {requirementId} workflow outputs`

## 冲突检测与模型三方合并

从最新基准分支创建新分支可以避免传统的“分支落后后再 merge main”冲突。

复制文件前，对目标仓库中同路径文件进行三方判断：

- base：本次 clone 的基准分支文件；
- remote/main：与 base 相同的最新远程版本；
- local：ai-test-hub workspace 当前文件。

第一版规则：

- 目标不存在：直接新增；
- 内容相同：跳过；
- 目标存在且本地文件应作为本次归档产物：正常覆盖并记录变更；
- 若归档重试基于先前归档分支，且远程和本地相对共同基线均修改同一文本文件，则交给模型三方合并；
- 二进制文件冲突（包括 `.docx`、PDF、图片、压缩包）不交给模型，归档失败并返回冲突路径；
- 模型只接收文本内容和相对路径，不接收 Token；
- 模型结果必须无 Git 冲突标记、可按原编码写入、路径仍位于当前项目目录，否则失败。

正常从最新 main 创建全新分支时不会触发三方冲突；冲突处理主要用于安全重试和未来扩展。

## 状态与错误

归档失败时不修改 `run.workflow_status`，用户可修正配置后重试。

明确错误包括：

- `请先去项目 Git 配置仓库地址`
- `请先在个人中心配置 Git Token`
- `请先去模型管理配置模型`
- 基准分支不存在或无权限；
- Token 无效或没有推送权限；
- 当前项目没有可归档文件；
- 二进制文件冲突及冲突路径；
- 模型文本合并失败；
- 分支或提交推送失败。

Token、认证 header、含凭证 URL 和完整模型密钥不得进入错误消息。

## 数据与接口

- `GET /api/projects/{pid}/git-config`
- `PUT /api/projects/{pid}/git-config`
- 现有归档接口成功响应增加：
  - `git_branch`
  - `git_commit_sha`
- `PipelineRun` 增加可空字段：
  - `archive_git_branch`
  - `archive_git_commit_sha`

Git 操作集中在独立服务中，工作流服务只负责校验、调用归档服务以及成功后的状态提交。

## 验证

- 项目 Git 配置的读取、保存、URL 校验和所有成员可修改。
- Token 缺失、项目配置缺失、默认模型缺失时不启动 Git。
- 只复制当前 TeamCycle 项目目录，其他项目、skills、temp 和源码不进入提交。
- Token 不出现在 subprocess 参数、remote、日志、响应和异常。
- 从最新基准分支创建唯一分支，模型元数据非法时使用回退值。
- 文本冲突可由模型三方合并；二进制冲突阻止归档。
- push 失败不标记 archived；push 成功后保存分支和 commit SHA。
- 并发归档被拒绝。
- 后端全量测试、前端项目卡片测试和生产构建通过。
