# Skill 调用统计设计

## 1. 目标

统一统计普通对话、需求对话、工作流、流水线、HAR 和 UI 自动化中的 Skill 调用，支持按项目查看调用次数、触发主体、成功率、耗时、失败原因和关联业务对象。

本功能采用旁路统计，不改变现有 Skill 发现、选择、参数生成、执行、重试和结果处理逻辑。统计记录失败不能影响原有业务执行。

## 2. 菜单位置

```text
系统设置
├─ 技能管理
├─ 模型管理
├─ 流程编排
├─ 对话
├─ 运行历史
└─ Skill 统计
```

- 菜单位于系统设置“运行历史”下方。
- 路由建议：`/settings/skill-usage`。
- 页面是系统级入口，按当前用户权限过滤可见项目。

## 3. 统计原则

1. 只在现有调用入口开始和结束位置增加旁路记录，不迁移执行代码。
2. 每次真实执行对应一条记录：开始时插入，结束时更新状态。
3. 成功、失败、超时、取消和每次真实重试均计为调用。
4. Skill 不存在、已禁用、执行前校验失败和普通对话不计数。
5. `成功率 = 成功次数 / 已结束调用次数`，执行中不参与计算。
6. 重试使用 `business_key`、`attempt_no`、`parent_invocation_id` 关联。

## 4. 调用分类

- 调用主体：`user`、`system`。
- 调用方式：`explicit`、`automatic`、`workflow`、`internal`。
- 来源模块：`chat`、`requirement_chat`、`requirement_workflow`、`pipeline`、`har`、`ui_automation`、`other`。
- Skill 来源：`project`、`global`、`automation`、`system`。

## 5. 数据模型

新增 `skill_invocations` 表，主要字段：

- 标识：`id`、`invocation_id`。
- Skill：`skill_name`、`skill_version`、`skill_source`。
- 项目和用户：`project_id`、`user_id`。
- 调用分类：`caller_type`、`invocation_kind`、`source_module`。
- 业务关联：`session_id`、`requirement_id`、`pipeline_run_id`、`node_run_id`。
- 重试关联：`business_key`、`attempt_no`、`parent_invocation_id`。
- 执行结果：`status`、`started_at`、`finished_at`、`duration_ms`。
- 错误与扩展：`error_type`、`error_message`、`metadata`。

索引覆盖 `invocation_id` 唯一约束、项目时间、项目 Skill 时间、项目状态时间、项目来源时间，以及业务标识和执行序号。

## 6. 旁路记录服务

新增轻量 `SkillInvocationService`：

```text
start_invocation(context) -> invocation_id
finish_success(invocation_id, metadata)
finish_failure(invocation_id, error)
finish_cancelled(invocation_id, reason)
```

所有方法采用尽力记录策略；数据库写入失败只写日志。结束更新使用 `invocation_id + status=started` 保证幂等。错误和扩展信息入库前脱敏、截断，不保存 Token、Cookie、密码和完整请求 Body。

## 7. 页面结构

```text
Skill 调用统计
├─ 筛选区
├─ 摘要指标
├─ 调用趋势
├─ Skill 调用排行
├─ 项目调用排行
└─ 调用明细
```

### 筛选区

支持项目、时间范围、Skill、调用主体、调用方式、来源模块、状态和调用用户。默认查询当前用户有权限的全部项目和最近 30 天。

### 摘要和趋势

摘要展示总调用次数、成功率、失败次数、平均耗时、活跃 Skill 数，并辅助展示用户调用、系统调用、逻辑任务数和重试次数。

趋势在 48 小时内按小时、90 天内按天、更长范围按周聚合，支持切换成功、失败、用户调用、系统调用和平均耗时。

### 排行和明细

Skill 排行展示调用次数、用户/系统调用、成功率、平均耗时和最近调用。项目排行展示项目调用次数、活跃 Skill 数、成功率和平均耗时。

明细展示调用时间、项目、Skill、调用主体、调用方式、来源、状态、耗时、用户和执行序号。默认按时间倒序并服务端分页；长文本固定宽度、单行省略，Tooltip 查看全文。

点击详情打开右侧抽屉，展示基本信息、关联对象、输入输出摘要、错误信息、扩展数据和重试记录，并提供关联业务跳转。

## 8. API

```http
GET /api/skill-usage/summary
GET /api/skill-usage/trend
GET /api/skill-usage/skill-ranking
GET /api/skill-usage/project-ranking
GET /api/skill-usage/invocations
GET /api/skill-usage/invocations/{invocation_id}
GET /api/skill-usage/export
```

所有接口复用项目、时间、Skill、调用主体、调用方式、来源、状态和用户筛选。服务端先计算当前用户可见项目，再与请求项目取交集。

## 9. 加载、权限和异常

- 首先加载摘要，并行加载趋势和排行，最后加载分页明细。
- 筛选变化时取消旧请求，摘要和趋势可短时缓存。
- 所有用户只查看自己作为项目成员可访问的项目；当前系统不引入新的全局管理员角色。
- 调用详情继续遵守关联业务对象权限。
- 开始或结束记录失败只写日志，不改变 Skill 执行结果。
- 长期停留在 `started` 的记录可由修复任务标记为 `failed/orphaned`。
- 不存在或无权访问的详情统一返回 404。
- 第一期查询原始调用表，达到百万级或出现稳定性能问题后再增加日聚合表。

## 10. 第一期范围与验收

第一期新增调用表、旁路服务、统计 API 和“Skill 统计”页面；接入普通对话、需求对话、需求工作流、流水线、HAR 和 UI 自动化调用入口。

验收标准：

1. 菜单准确出现在系统设置“运行历史”下方。
2. 页面可按项目和时间查看统计。
3. 用户调用与系统调用可分别筛选和展示。
4. 成功、失败、取消和重试符合统一口径。
5. 统计异常不改变现有 Skill 执行结果。
6. 普通用户不能查询无权限项目。
7. 明细可以关联到现有业务对象。
8. 页面默认近 30 天，使用分页和渐进加载。
9. 统计记录不包含敏感原始数据。

