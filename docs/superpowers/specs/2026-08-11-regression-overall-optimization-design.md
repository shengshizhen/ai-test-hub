# 回归测试模块整体优化设计

> 日期：2026-08-11  
> 目标分支：`codex/regression-testing-phase1`  
> 优化策略：稳定性优先 → 后端架构重构 → 前端架构与体验优化

## 1. 背景

当前回归测试模块已经实现环境、回归数据、Excel 导入、单条调试、任务、Worker、定时任务、报告、AI 失败分析和运维能力。现有实现可以完成业务流程，但部分文件职责过重、Runner 重复逻辑较多、任务状态和数据库事务需要进一步加固，前端页面和轮询逻辑也需要统一。

本次优化必须保持现有数据库数据、API 地址和主要页面操作兼容，不要求用户重新录入数据，不改变接口测试、智能 UI、项目管理和流程编排的现有行为。

## 2. 优化目标

1. 任务执行可恢复、可取消、不会重复认领或永久停留在执行中。
2. 数据库异常不会导致 Session 持续处于回滚状态。
3. Runner 的结果、错误、重试、超时和日志格式统一。
4. Router、Service、Repository、Worker 和 Runner 职责清晰。
5. 前端页面拆分合理，轮询不会重复、泄漏或覆盖新项目数据。
6. 所有页面保持当前工作台视觉风格和用户操作习惯。
7. 建立覆盖任务状态机、项目隔离、Worker 恢复和前端轮询的测试保护。

## 3. 范围与约束

### 3.1 本次范围

- Worker、任务状态机、任务计数、租约、恢复、取消、超时和重试。
- 数据库事务边界和异常恢复。
- Router、Schema、Service、Repository 和 Runner 重构。
- 文件产物、配置、日志、状态和错误码统一。
- 回归概览、环境、数据、任务、报告和运维页面重构。
- 前后端自动化测试和真实链路验证。

### 3.2 不在本次范围

- 不改变现有 API URL。
- 不删除现有数据库字段。
- 不要求用户重新录入数据。
- 不替换现有模型供应商或公共 Skills 引擎。
- 不修改接口测试和智能 UI 的业务流程。
- 不在本阶段引入 Redis 或 Celery；Worker 仍以数据库持久化任务为核心。

## 4. 方案选择

采用分阶段方案：

```text
阶段一：稳定性和测试保护
→ 阶段二：后端架构重构
→ 阶段三：前端架构与体验优化
→ 全链路验证和灰度上线
```

不采用一次性大重构，原因是现有回归功能已经投入使用，一次性调整 Worker、Runner、数据库和前端会导致故障定位和回滚困难。

## 5. 第一阶段：稳定性优化

### 5.1 任务创建事务

创建任务、生成任务明细和初始化计数必须位于同一事务。任一步骤失败，整个任务创建回滚，禁止产生没有明细的空任务。

任务重试创建新任务，通过 `source_task_id` 关联原任务。原任务、明细和报告不得被覆盖或清除。

### 5.2 Worker 数据库租约

Worker 认领任务时使用数据库事务和条件更新，确保同一任务只能被一个 Worker 认领。

统一字段：

```text
worker_id
heartbeat_at
lease_expires_at
```

认领条件：

```text
status = pending
或者
status = running 且 lease_expires_at 已过期
```

Worker 定期更新心跳。后端启动或运维扫描时，将租约过期的执行中任务标记为 `interrupted`，再按照配置恢复为 `pending` 或等待人工重试。

### 5.3 统一状态机

任务状态：

```text
pending
running
passed
failed
cancelling
cancelled
interrupted
```

明细状态：

```text
pending
running
passed
failed
skipped
cancelled
```

状态只能通过状态服务变更，Router、Runner 和 Worker 不得分别维护任务计数。

明细状态变化后统一重新聚合：

```text
total_count
pending_count
running_count
passed_count
failed_count
skipped_count
progress
```

### 5.4 数据库事务安全

- 网络请求期间不持有长事务。
- 每个任务明细使用独立 Session。
- 数据库 flush 或 commit 失败后必须 rollback。
- rollback 后使用新事务保存失败状态。
- AI 分析和报告生成使用独立 Session。
- 对 MySQL 连接重置、超时等瞬时异常执行有限重试。
- 不对业务校验失败执行数据库重试。

### 5.5 超时与重试

默认超时：

```text
WebSocket 连接：10 秒
单次问答：60 秒
普通明细：240 秒
文件上传明细：360 秒
文件解析轮询：60 秒
```

允许自动重试：

- 网络连接重置。
- WebSocket 瞬时断开。
- HTTP 502、503、504。
- 数据库瞬时连接异常。

禁止自动重试：

- Token 无效。
- 参数错误。
- Workflow 不存在。
- 业务响应失败。
- 断言失败。

### 5.6 取消机制

用户取消任务后设置 `cancel_requested=true`。执行器在明细开始、问题开始、轮询和重试前检查取消标记。

状态流程：

```text
running → cancelling → cancelled
```

取消后未开始的明细标记为 `cancelled`；已经发出的远程请求不强制撤回，但其后续结果不能将任务重新标记为通过或失败。

### 5.7 统一 Runner 结果

所有 Runner 返回统一领域结果：

```json
{
  "status": "passed",
  "steps": [],
  "request": {},
  "response": {},
  "assertions": [],
  "duration_ms": 0,
  "error_type": "",
  "error_code": "",
  "error_message": "",
  "retryable": false
}
```

公共处理包括脱敏、错误分类、超时、重试、取消检查、步骤日志和执行耗时。

### 5.8 AI 和报告兜底

执行顺序：

```text
真实执行
→ 保存结构化原始结果
→ 提交事务
→ AI 失败分析
→ 报告生成
```

AI 或 Skill 失败不得改变任务状态。报告生成失败时仍保留任务、明细、结构化结果和基础兜底报告。

### 5.9 稳定性测试

- 同一任务并发认领。
- Worker 租约过期恢复。
- 任务取消竞态。
- 数据库断连 rollback。
- 超时和重试分类。
- AI 分析失败兜底。
- 任务计数和进度一致性。
- 多项目数据隔离。

## 6. 第二阶段：后端架构优化

### 6.1 Router 拆分

将大型 `api_router.py` 拆为：

```text
backend/app/modules/regression/
├── router.py
├── routers/
│   ├── overview.py
│   ├── environments.py
│   ├── regression_data.py
│   ├── imports.py
│   ├── tasks.py
│   ├── reports.py
│   └── operations.py
└── schemas/
    ├── common.py
    ├── environment.py
    ├── regression_data.py
    ├── import_record.py
    ├── task.py
    ├── report.py
    └── operation.py
```

主 Router 聚合子 Router，现有 URL 保持不变。

### 6.2 分层职责

```text
Router → Service → Repository → Database
                 ↓
              Runner/Worker
```

约束：

- Router 只处理请求、权限和响应。
- Service 处理业务规则和事务。
- Repository 处理 SQLAlchemy 查询。
- Repository 不抛出 FastAPI HTTPException。
- Runner 不直接维护任务聚合状态。
- 序列化由 Schema 或 Presenter 统一完成。

### 6.3 Repository 设计

```text
repositories/
├── environment_repository.py
├── data_repository.py
├── task_repository.py
├── report_repository.py
└── operation_repository.py
```

Repository 提供项目级查询，所有按 ID 查询必须同时包含 `project_id` 条件，禁止先按主键获取后再人工判断所属项目。

### 6.4 Runner 拆分

将大型内部上传 Runner 拆为：

```text
runners/internal_upload/
├── runner.py
├── upload_client.py
├── file_parser.py
├── websocket_session.py
├── response_collector.py
└── result_builder.py
```

公共模块：

```text
runners/common/
├── http_client.py
├── websocket_client.py
├── polling.py
├── retry.py
├── timeout.py
├── cancellation.py
├── logging.py
└── result.py
```

### 6.5 领域对象

新增：

```text
RegressionExecutionContext
RegressionExecutionResult
RegressionStepResult
RegressionAssertionResult
RegressionError
```

Worker、报告和前端响应只消费统一结果，不依赖具体 Runner 私有字段。

### 6.6 异常体系

```text
RegressionError
├── RegressionValidationError
├── RegressionAuthenticationError
├── RegressionConnectionError
├── RegressionTimeoutError
├── RegressionBusinessError
├── RegressionAssertionError
├── RegressionCancelledError
└── RegressionPersistenceError
```

异常字段：

```text
error_code
error_type
message
retryable
detail
```

### 6.7 状态和显示映射

状态枚举集中在 `enums.py`。API 同时返回稳定状态值和中文显示：

```json
{
  "status": "running",
  "status_display": "执行中"
}
```

前端不再维护多套不一致的状态映射。

### 6.8 配置管理

统一配置项：

```text
regression_task_concurrency
regression_project_max_tasks
regression_global_concurrency
regression_ws_connect_timeout
regression_query_timeout
regression_item_timeout
regression_upload_timeout
regression_max_retries
regression_worker_lease_seconds
regression_worker_heartbeat_seconds
```

Runner 禁止硬编码超时和重试值。

### 6.9 文件产物

新增 `artifact_service.py` 统一管理：

- Excel 导入源文件。
- 完整执行日志。
- 任务 JSON。
- 报告 Markdown。
- 报告 JSON。
- 临时文件清理。

路径使用 `pathlib.Path`，数据库保存相对路径，兼容 Windows 和 Linux。

### 6.10 结构化日志和指标

统一日志字段：

```text
project_id
task_id
item_id
regression_data_id
worker_id
runner_type
attempt_no
duration_ms
error_code
```

运维指标：

- 等待和运行任务数。
- 租约过期任务数。
- 平均执行时长。
- 超时率和重试率。
- Worker 在线状态。
- Skill 调用失败率。

### 6.11 兼容迁移

- 不删除现有字段。
- 新字段设置默认值。
- 数据库迁移可重复执行。
- 老任务、明细和报告仍可查询。
- 必要时增加兼容 Presenter，保证原 API 响应字段继续存在。

## 7. 第三阶段：前端架构与体验优化

### 7.1 页面拆分

```text
frontend/src/pages/workspace/regression/
├── overview/
├── environments/
├── data/
├── tasks/
├── reports/
├── operations/
└── shared/
```

每个页面只管理本页面查询条件、选择状态和弹窗，不在一个文件中集中维护全部业务。

### 7.2 API 分组

`frontend/src/api/regression.js` 按领域组织：

```text
regressionApi.overview
regressionApi.environments
regressionApi.data
regressionApi.imports
regressionApi.tasks
regressionApi.reports
regressionApi.operations
```

统一项目 ID、错误处理、文件上传下载、请求取消和响应兼容。

### 7.3 通用 Hooks

```text
useRegressionList
useRegressionPolling
useRegressionMutation
useRegressionTaskProgress
```

项目切换时取消旧请求、清空旧数据、重置分页，避免旧项目响应覆盖新项目页面。

### 7.4 轮询策略

```text
任务列表有运行任务：5 秒
任务详情运行中：2 秒
页面失焦：10 秒
任务结束：停止轮询
组件卸载：取消计时器和请求
```

不允许同一页面并行启动多个轮询请求。

### 7.5 统一页面布局

```text
页面标题和说明
→ 统计卡片
→ 搜索与操作工具栏
→ 主列表
→ 分页
```

要求：

- 搜索和列表在同一主体容器。
- 左右间距与现有工作台保持一致。
- 操作列固定在右侧。
- 超长字段省略并支持悬浮查看。
- 状态列保持横向展示。
- 删除使用统一确认弹窗，不使用 `window.confirm()`。

### 7.6 环境管理

- Token 只显示已配置或未配置。
- Token 留空表示保持不变。
- 提供明确的清除 Token 操作。
- 测试连接时按钮置灰。
- 分别展示 HTTP 和 WebSocket 检查状态。
- 被引用时打开引用抽屉。

### 7.7 回归数据

动态表单规则：

- Agent 类型隐藏 Workflow 字段。
- Workflow 类型显示 Workflow UUID。
- 文本问答显示问题列表。
- 文件上传显示文件格式和来源。
- 问题支持增加、删除和排序。
- Secret 不回显明文。
- 表单错误定位到具体字段。

列表操作保持：调试、编辑、克隆、启用/停用和删除。

### 7.8 单条调试

调试结果展示：

- 总体状态。
- 执行耗时。
- 步骤时间线。
- 问题和回答。
- 请求与响应摘要。
- 断言结果。
- 错误详情。

失败时默认展开错误详情，请求和响应中的敏感信息必须脱敏。

### 7.9 回归任务

列表字段：

```text
任务名称
执行编号
环境
版本
状态
进度
通过/失败数
开始时间
耗时
操作
```

执行中禁用执行和重试，显示取消。任务详情保持独立页面，运行日志和 AI 分析默认折叠。

### 7.10 回归报告

报告详情分区：

```text
执行摘要
明细结果
失败分析
完整日志
Markdown 报告
```

使用现有 `MarkdownReport` 渲染，支持 Markdown 和 JSON 下载，失败明细可以定位到任务明细。

### 7.11 错误和空状态

统一：

- 首次加载。
- 加载失败。
- 无数据。
- 筛选无结果。
- 未选择项目。
- 权限不足。
- Worker 离线。
- 后端服务异常。

### 7.12 前端测试

新增页面和 Hook 独立测试，重点覆盖：

- 项目切换不串数据。
- 删除确认。
- 执行中按钮状态。
- 轮询启动和停止。
- 旧响应不覆盖新状态。
- 动态表单字段。
- Secret 不回显。
- Markdown 报告渲染。
- 搜索、分页和超长字段。

## 8. 实施与验证顺序

### 阶段一

1. 补充稳定性测试。
2. 建立统一状态服务。
3. 修复事务和 Session 生命周期。
4. 加固 Worker 租约、心跳和恢复。
5. 统一取消、超时和重试。
6. 验证真实任务执行。

### 阶段二

1. 拆 Router 和 Schema。
2. 引入 Repository。
3. 引入领域结果和异常体系。
4. 拆分 Runner 公共能力。
5. 统一配置和文件产物。
6. 验证 API 兼容性。

### 阶段三

1. 拆分页面和组件。
2. 重构 API 请求层和 Hooks。
3. 优化轮询和项目切换。
4. 统一页面布局和交互。
5. 增加前端测试。
6. 进行全链路浏览器验证。

## 9. 验收标准

- 现有数据库数据无需重新录入。
- 现有 API 地址全部可用。
- 回归任务不会被两个 Worker 同时执行。
- 服务重启后任务不会永久卡在执行中。
- 数据库异常后 Session 可以恢复并保存失败状态。
- 取消任务最终进入已取消状态。
- 所有 Runner 返回统一结构。
- AI 或报告失败不影响原始执行结果。
- 前端轮询不会重复或跨项目串数据。
- 页面布局与当前工作台一致。
- 后端稳定性测试、前端页面测试和真实链路验证全部通过。

## 10. 上线与回滚

按阶段分别上线，每阶段保留独立功能开关和回滚点。

上线前：

- 备份数据库。
- 检查运行中任务。
- 执行兼容迁移。
- 在测试项目验证真实任务。

回滚时：

- 停止 Worker。
- 将运行任务标记为 `interrupted`。
- 回退应用代码。
- 保留新增兼容字段和历史数据。
- 不删除任务、明细和报告。

## 11. 最终结论

本次采用风险优先、分阶段兼容重构。首先确保任务、事务和 Worker 可靠；随后在测试保护下拆分后端大文件和统一 Runner；最后优化前端架构、轮询和交互。整个过程保持已有数据、API 和用户操作兼容。
