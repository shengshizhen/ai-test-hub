# TeamCycle Node Output Directory Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 TeamCycle 工作流节点绑定目录与执行产物目录统一使用连续自然数 `node_flow/1..N`。

**Architecture:** 在需求工作流服务中新增记录感知的节点目录解析函数。TeamCycle 需求按拓扑执行位置映射到稳定数字目录；本地需求继续委托旧版运行目录函数，所有创建、执行、文档和恢复逻辑通过同一入口解析。

**Tech Stack:** FastAPI、SQLAlchemy Async、pytest、现有工作流服务与安全路径解析器。

## Global Constraints

- TeamCycle 节点目录必须是 `workspace/projects/{externalProjectId}/{externalRequirementId}/node_flow/{position+1}`。
- 编号按 `ordered_workflow_nodes` 的拓扑执行顺序，从 `1` 连续递增。
- 内部 node ID、数据库记录、边和接口参数保持不变。
- 非 TeamCycle 本地需求继续使用旧目录。
- 不移动或删除任何历史产物或空目录。

---

### Task 1: 统一节点目录解析和绑定目录

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/tests/test_requirements.py`

**Interfaces:**
- Produces: `workflow_node_directory_for(project, requirement, *, run, node) -> str`
- Changes: `ensure_bound_pipeline_node_directories(...) -> list[str]`

- [ ] 更新失败测试：含乱序节点数组但有明确边顺序的 TeamCycle pipeline 应返回 `node_flow/1`、`node_flow/2`，不返回原始 ID。
- [ ] 增加本地记录断言，目录仍包含日期、`运行-{run.id}` 和节点名/ID。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_requirements.py -q` 并确认失败。
- [ ] 在绑定函数中调用 `ordered_workflow_nodes`，用 `enumerate(..., start=1)` 创建数字目录。
- [ ] 实现记录感知解析器：TeamCycle 返回数字目录，本地调用原 `workflow_node_directory`。
- [ ] 重跑测试并提交 `fix: number TeamCycle workflow node directories`。

### Task 2: 执行和产物统一使用稳定目录

**Files:**
- Modify: `backend/app/services/requirement_workflow_service.py`
- Modify: `backend/tests/test_requirement_workflow_api.py`

**Interfaces:**
- Consumes: `workflow_node_directory_for(...)`
- Affects: run initialization, `_node_document_directory`, model `write_base`, report/document paths and recovery scan root.

- [ ] 新增失败集成测试：TeamCycle 需求创建运行后，节点目录是 `projects/68/25743/node_flow/1`；执行节点写出的报告/工具文件及文档 path 都位于该目录。
- [ ] 保留本地工作流测试，继续断言旧 `运行-{run_id}/{node_name}-{node_id}` 路径。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_requirement_workflow_api.py -q` 并确认 TeamCycle 场景失败。
- [ ] 将创建运行中的目录创建和 `_node_document_directory` 改为统一解析器；TeamCycle 使用 `node.position + 1`。
- [ ] 确认 `_execute_node_task` 的 `write_base`、恢复扫描、报告持久化和文档序列化均从 `_node_document_directory` 获取路径。
- [ ] 重跑测试并提交 `fix: write TeamCycle node outputs to stable folders`。

### Task 3: 回归验证和最终审查

**Files:**
- Modify only files implicated by a regression.

**Interfaces:**
- Consumes Task 1/2 outputs.

- [ ] 运行 `backend/.venv/bin/pytest backend/tests/test_requirements.py backend/tests/test_requirement_workflow_api.py -q`。
- [ ] 运行 `backend/.venv/bin/pytest backend/tests -q`。
- [ ] 运行 `git diff --check` 并确认所有 runtime 脏路径未修改、未暂存。
- [ ] 独立审查拓扑编号、TeamCycle/本地分支、工具写入限制、报告文档路径和历史数据保护。
- [ ] 如无回归，不创建空提交。
