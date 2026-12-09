# test-evaluation Specification

## Purpose
TBD - created by archiving change workflow-orchestration. Update Purpose after archive.
## Requirements
### Requirement: 测试用例与用例集管理
系统 SHALL 允许项目成员在项目内创建测试用例（TestCase），每条用例 SHALL 包含 `name`、`prompt`、`expected`（期望输出）、`matcher`（判定方式）、`matcher_params`（判定参数）；用例 SHALL 归组为用例集（TestSuite，一个项目内 1:N）；系统 SHALL 支持表单逐条新建与批量粘贴（JSON/CSV）两种录入方式；用例与用例集 SHALL 归属单一项目，删除用例集 SHALL 级联删除其用例。

#### Scenario: 逐条创建用例
- **WHEN** 项目成员在用例集内提交 name/prompt/expected/matcher 创建用例
- **THEN** 系统创建用例并归属该用例集与项目

#### Scenario: 批量粘贴导入
- **WHEN** 项目成员粘贴一段合法 JSON/CSV（含多条用例字段）导入用例集
- **THEN** 系统解析并批量创建对应用例；格式非法时整体拒绝并返回友好错误，不创建部分用例

#### Scenario: 列出与编辑用例
- **WHEN** 项目成员请求用例集的用例列表或修改某条用例
- **THEN** 系统返回或更新该用例集内用例，均限定在该项目内

#### Scenario: 删除用例集级联
- **WHEN** 项目成员删除一个用例集
- **THEN** 系统删除该用例集及其全部用例

### Requirement: 规则判定 matcher
系统 SHALL 提供确定性 matcher 对模型输出与期望进行判定，matcher 类型 SHALL 包含：`exact`（与期望完全相等）、`contains`（输出包含期望子串）、`regex`（输出匹配期望给出的正则）、`json_field`（输出为 JSON 且指定字段存在或等于期望值）、`numeric_range`（输出数值落在期望区间）、`length`（输出长度落在期望区间）；判定 SHALL 不依赖任何 LLM 主观打分；matcher 与 matcher_params 随用例存储。

#### Scenario: exact 精确匹配通过
- **WHEN** 用例 matcher 为 exact、期望为 "ok"，模型输出恰为 "ok"
- **THEN** 该格判定为 pass

#### Scenario: contains 包含判定
- **WHEN** 用例 matcher 为 contains、期望为 "退款"，模型输出包含 "退款"
- **THEN** 该格判定为 pass；输出不含该子串则 fail

#### Scenario: regex 正则判定
- **WHEN** 用例 matcher 为 regex、期望给出合法正则，模型输出匹配该正则
- **THEN** 该格判定为 pass；不匹配则 fail

#### Scenario: json_field 结构判定
- **WHEN** 用例 matcher 为 json_field、matcher_params 指定字段路径与期望值，模型输出为合法 JSON 且该字段满足期望
- **THEN** 该格判定为 pass；输出非合法 JSON 或字段不满足则 fail

#### Scenario: matcher 参数非法
- **WHEN** 用例 matcher 为 regex 但 expected 不是合法正则
- **THEN** 该格在判定时标记为 error（判定异常），不抛出中断 run

### Requirement: 横评 run 执行
系统 SHALL 支持横评 run：一次 run SHALL 对一个用例集与一组受测模型（≥1，引用项目内 ModelConfig）的笛卡尔积逐格执行——对每个 (用例, 模型) 单元格，系统 SHALL 以该用例 prompt 调用对应模型的 provider 取完整输出，再按该用例自带 matcher 判定；run SHALL 异步执行，前端 SHALL 能轮询其进度；任一单元格 provider 调用或判定异常 SHALL 仅把该格标记为 error，SHALL NOT 导致整个 run 失败或中断其他单元格。

#### Scenario: 横评多模型
- **WHEN** 成员对一个含 M 条用例的用例集、N 个模型触发 run
- **THEN** 系统执行 M×N 个单元格，每格独立调用并判定

#### Scenario: 异步执行与进度
- **WHEN** run 被触发
- **THEN** 系统立即返回 run 标识与 pending/running 状态，后台执行，前端可轮询直到完成

#### Scenario: provider 报错逐格隔离
- **WHEN** 某模型在若干单元格上 provider 报错（key 错、超时、模型名错等）
- **THEN** 这些格标记为 error 并记录错误信息，其他模型/单元格继续执行，run 正常完成

#### Scenario: 受测模型引用项目配置
- **WHEN** run 的某受测模型引用一个 ModelConfig
- **THEN** 系统用该 ModelConfig 的 provider/base_url/model 与其加密秘钥库 api_key（内存解密、用毕即弃）发起调用

#### Scenario: 评测为裸单轮调用
- **WHEN** 系统对某单元格发起受测调用
- **THEN** 调用为单轮（无对话 history）、不携带 tools/skills、不带 system prompt，prompt 即用例 prompt；取模型完整输出后按用例 matcher 判定

#### Scenario: 原型 run 不跨重启持久
- **WHEN** 服务在 run 执行期间或之后重启
- **THEN** 原型环境下 run 与结果不保证跨重启存活（DB 启动重建），不实现僵尸 run 恢复（已知原型约束）

### Requirement: 结果矩阵与通过率
系统 SHALL 为每个 run 持久化每格 RunResult，至少包含 `status`（pass|fail|error）、模型实际 `output`、用例 `expected`、`matcher`、`duration_ms`、错误信息（error 时）；系统 SHALL 按模型汇总通过率并支持按用例×模型查看矩阵；run 完成后系统 SHALL 能返回完整矩阵与各模型通过率。

#### Scenario: 查看结果矩阵
- **WHEN** run 完成后成员请求其结果
- **THEN** 系统返回用例×模型矩阵，每格含 status/output/expected/matcher/duration_ms

#### Scenario: 通过率汇总
- **WHEN** 成员请求 run 的通过率
- **THEN** 系统按模型汇总并返回各模型通过率

#### Scenario: error 格记录错误信息
- **WHEN** 某格为 error
- **THEN** 该格 RunResult 记录错误信息，矩阵中可区分于 pass/fail

### Requirement: 评测资源的项目级访问控制
系统 SHALL 对所有测试评测资源（用例、用例集、pipeline、run、结果）强制项目成员资格校验，复用项目级 RBAC；非成员或跨项目请求 SHALL 被拒绝（403）且不泄露资源存在性（"项目不存在"与"无权限"不可区分）；member SHALL 可创建/运行/查看评测资源。

#### Scenario: 非成员访问被拒不泄露存在性
- **WHEN** 已认证但非该项目成员的用户请求该项目的任意评测资源
- **THEN** 系统返回 403，不返回任何评测数据，且与"项目不存在"的响应不可区分

#### Scenario: 跨项目引用被拒
- **WHEN** 项目 A 的 run 试图引用项目 B 的用例集或模型
- **THEN** 系统拒绝（403 / 不泄露存在性）

#### Scenario: member 可运行评测
- **WHEN** member 在其成员资格项目内创建用例集或触发 run
- **THEN** 系统允许操作，资源归属该项目

