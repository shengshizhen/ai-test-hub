# Project Git Archive Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为每个 TeamCycle 项目配置独立 Git 仓库，并在需求工作流归档时把当前项目 workspace 安全提交到最新基准分支派生的新远程分支。

**Architecture:** 项目表保存无凭证的 HTTPS URL 和基准分支；独立 Git 归档服务在临时 clone 中工作，通过 `GIT_ASKPASS` 环境使用当前用户 Token。模型仅生成结构化分支/提交元数据和必要的文本三方合并结果；Git 操作、路径限制、二进制冲突和状态事务由后端确定性控制。

**Tech Stack:** FastAPI、SQLAlchemy Async、Pydantic、asyncio subprocess、现有 Model Provider、React、Vitest、pytest。

## Global Constraints

- 所有项目成员都能查看和修改项目 Git 配置。
- 项目只保存 HTTPS 仓库 URL 和基准分支；Token 只从当前用户凭证读取。
- 归档范围仅为 `workspace/projects/{TeamCycleProjectId}`，目标仓库保留完整相对路径。
- 排除 `workspace/skills`、`workspace/temp`、其他项目和源码。
- Token 不得进入 subprocess 参数、remote URL、日志、响应或异常。
- 从最新 `origin/{baseBranch}` 创建唯一分支，不修改 ai-test-hub 当前 Git 状态。
- push 成功后才能将 run 标记 `archived`。
- 文本三方冲突由项目默认模型解决；二进制冲突失败。

---

### Task 1: 项目 Git 配置数据与 API

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/routers/projects.py`
- Modify: `backend/tests/test_projects_api.py`
- Modify: `backend/tests/test_runtime_requirements.py`

**Interfaces:**
- Adds `Project.git_repository_url: str | None`
- Adds `Project.git_base_branch: str` default/server default `"main"`
- Adds `GET /api/projects/{pid}/git-config`
- Adds `PUT /api/projects/{pid}/git-config`

- [ ] 编写失败测试：项目成员可 GET/PUT；非成员 403；HTTPS URL 保存；SSH/file/带 userinfo URL 拒绝；空基准分支拒绝；响应不含 Token。
- [ ] 增加 SQLite/MySQL schema 测试，确认两个增量列可幂等补齐。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_projects_api.py backend/tests/test_runtime_requirements.py -q`，确认失败。
- [ ] 添加模型列和 additive migration。
- [ ] 添加严格输入：

```python
class ProjectGitConfigIn(BaseModel):
    repository_url: str = Field(min_length=1, max_length=1024)
    base_branch: str = Field(default="main", min_length=1, max_length=255)
```

- [ ] 使用 `urlsplit` 只接受无 username/password 的 http/https URL；基准分支拒绝空白、控制字符、`..`、`~`、`^`、`:`、`?`、`*`、`[`、反斜杠和以 `/`/`.` 结尾。
- [ ] 两个端点使用 `require_project_member()`；PUT 提交并返回安全字段。
- [ ] 运行测试并提交 `feat: add project Git configuration`。

### Task 2: 项目卡片 Git 配置界面

**Files:**
- Modify: `frontend/src/api.js`
- Modify: `frontend/src/pages/ProjectsPage.jsx`
- Modify: `frontend/src/pages/ProjectsPage.test.jsx`
- Modify: `frontend/src/index.css`

**Interfaces:**
- Adds `api.getProjectGitConfig(pid)`
- Adds `api.updateProjectGitConfig(pid, { repository_url, base_branch })`

- [ ] 编写失败测试：每张卡片有 Git 配置按钮；打开后加载配置；所有成员可编辑；保存成功关闭/更新状态；错误保留输入；没有 Token 字段。
- [ ] 运行 `cd frontend && npm test -- --run src/pages/ProjectsPage.test.jsx`，确认失败。
- [ ] 新增配置弹窗，字段为“Git 仓库地址”“基准分支”，默认 `main`。
- [ ] 使用现有 toast/inline error 模式；加载和保存时禁用重复操作。
- [ ] 卡片显示“Git 已配置”或“Git 未配置”安全状态，不显示 Token。
- [ ] 运行聚焦、前端全量和 build，提交 `feat: configure Git repositories per project`。

### Task 3: 隔离 Git 归档服务

**Files:**
- Create: `backend/app/services/project_git_archive.py`
- Create: `backend/tests/test_project_git_archive.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class GitArchiveResult:
    branch: str
    commit_sha: str

async def archive_project_workspace(
    *,
    repository_url: str,
    base_branch: str,
    token: str,
    external_project_id: str,
    requirement_id: str,
    workspace_root: Path,
    model_client,
    model_context: dict,
    previous_archive: tuple[str, str] | None,
) -> GitArchiveResult
```

- [ ] 用 fake subprocess runner/临时本地 bare repo 编写失败测试：命令参数无 Token；clone/fetch 基准分支；从最新 origin 分支创建唯一分支；只复制当前项目相对路径；生成 commit/push；清理临时目录。
- [ ] 测试模型元数据 JSON 校验和确定性 fallback；分支名通过 `git check-ref-format --branch` 等价校验并去重。
- [ ] 测试目录不存在/无文件、基准分支不存在、认证/push 错误均返回安全中文异常且不包含 Token。
- [ ] 实现 `GIT_ASKPASS`：临时脚本只从 `GIT_ARCHIVE_USERNAME`/`GIT_ARCHIVE_TOKEN` 环境读取，命令参数和 remote 仍是无凭证 URL。
- [ ] 使用 `tempfile.TemporaryDirectory`、`asyncio.create_subprocess_exec` 参数数组及 `GIT_TERMINAL_PROMPT=0`。
- [ ] 复制时只遍历 `workspace/projects/{externalProjectId}`，目标固定为 clone 中相同相对路径；拒绝符号链接和越界路径。
- [ ] 获取变更清单后调用模型生成：

```json
{"branchName": "...", "commitMessage": "..."}
```

- [ ] 上次归档存在时，fetch 上次 branch/SHA，并以该 commit 文件作为 base。若 main 和 local 相对 base 双方修改：
  - UTF-8 文本调用模型三方合并；
  - 二进制或无法解码文件抛出冲突错误；
  - 合并结果拒绝 `<<<<<<<`、`=======`、`>>>>>>>`。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_project_git_archive.py -q`，提交 `feat: add isolated project Git archive service`。

### Task 4: 工作流归档接入 Git 推送

**Files:**
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/app/routers/requirements.py`
- Modify: `backend/tests/test_requirement_workflow_api.py`
- Modify: `backend/tests/test_runtime_requirements.py`
- Modify: `frontend/src/pages/RequirementWorkflowRunPage.jsx`
- Modify: `frontend/src/pages/RequirementWorkflowRunPage.test.jsx`

**Interfaces:**
- Adds `PipelineRun.archive_git_branch: str | None`
- Adds `PipelineRun.archive_git_commit_sha: str | None`
- Archive response exposes `git_branch`, `git_commit_sha`
- `archive_run` receives current `Project` and `User`, calls Git archive service before DB archive commit.

- [ ] 编写失败 API 测试：缺项目 Git 配置、Token、模型分别返回固定提示且 run 保持 `ready_to_archive`；push 失败也不归档；成功保存 branch/SHA 后归档。
- [ ] 测试只接受 TeamCycle project/external IDs；同项目并发归档第二个返回 409。
- [ ] 添加 run 字段及 SQLite/MySQL additive migration。
- [ ] 路由把 `project` 和当前 member 对应 `User` 传入服务；内部通过 `get_plaintext_for_user` 和 `model_repository.get_default` 获取秘密/模型。
- [ ] 查找同项目最近已归档且有 branch/SHA 的 run 作为三方 base。
- [ ] 使用项目级 `asyncio.Lock`；若 lock 已占用直接返回“项目正在归档”。
- [ ] Git push 成功后设置 branch/SHA、workflow status、archived_at 和可选需求完成状态，单次 commit。
- [ ] 更新序列化和前端归档结果，成功后展示远程分支和 commit 短 SHA；错误使用现有提示区域，Token 永不展示。
- [ ] 运行后端/前端聚焦测试，提交 `feat: push project workspace during workflow archive`。

### Task 5: 安全、回归和最终审查

**Files:**
- Modify only files implicated by regressions.

**Interfaces:**
- Consumes Task 1–4 outputs.

- [ ] 运行：

```bash
backend/.venv/bin/pytest backend/tests/test_projects_api.py backend/tests/test_project_git_archive.py backend/tests/test_requirement_workflow_api.py backend/tests/test_profile_api.py -q
```

- [ ] 运行 `backend/.venv/bin/pytest backend/tests -q`。
- [ ] 运行 `cd frontend && npm test -- --run`。
- [ ] 运行 `cd frontend && npm run build`。
- [ ] 扫描生产 diff，确认没有 Token、测试凭证、含凭证 URL、`.env` 内容或 shell 拼接。
- [ ] 比较测试前后 workspace 文件哈希/目录清单/git status，恢复任何测试污染且不改用户文件。
- [ ] 独立审查认证隔离、命令注入、路径穿越、并发归档、事务边界、模型不可信输出和冲突处理。
- [ ] 如无回归，不创建空提交。
