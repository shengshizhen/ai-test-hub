# Tasks

> 实现顺序按依赖：后端模型/基础设施 → 评测器与用例集 → 横评 run → 画布编排 → 前端 → 测试与门禁。
> 设计决策见 `design.md`（D1-D7）；规格见 `specs/test-evaluation` 与 `specs/pipeline-canvas`。
> 全部资源 per-project，复用 `require_project_member` RBAC + 抗枚举 403；api_key 复用加密秘钥库（内存解密、用毕即弃）。

## 1. 后端数据模型与基础设施

- [x] 1.1 新增数据模型 TestCase / TestSuite / Pipeline / PipelineRun / RunResult（per-project FK + 级联；Pipeline 存画布图 JSON `{nodes,edges}` + 节点 config；RunResult 每格 status/output/expected/matcher/duration_ms/error）；复用 `enable_sqlite_fk`
- [x] 1.2 provider 新增非流式完整输出口（`complete`/等价），复用 `_ensure` 的内存解密 + `try/finally del api_key`，不走 token 流（D5）

## 2. 评测器与用例集（test-evaluation）

- [x] 2.1 matcher 评测器引擎：`exact`/`contains`/`regex`/`json_field`/`numeric_range`/`length` 六类判定；matcher_params 非法（如非法正则）→ 判定异常返回 error，不抛中断（D2）
- [x] 2.2 TestSuite/TestCase repository + router：逐条 CRUD + 批量粘贴（JSON/CSV，格式非法整体拒绝）；per-project RBAC + 抗枚举；删除用例集级联删除用例

## 3. 横评 run 执行（test-evaluation）

- [x] 3.1 run 执行器：异步矩阵扇出（用例集 × N 模型），v1 低并发/串行；逐格独立 try/except，provider 报错或判定异常 → 该格 error，run 不中断（D4）
- [x] 3.2 PipelineRun/RunResult repository + router：触发 run / 状态轮询（pending/running/done）/ 结果矩阵 / 各模型通过率；受测模型引用项目内 ModelConfig；per-project RBAC + 抗枚举

## 4. 画布编排（pipeline-canvas）

- [x] 4.1 Pipeline repository + router：画布图 CRUD / 列表 / 重打开还原；节点（dataset/model/rule/run）引用项目内 TestSuite/ModelConfig，跨项目引用被拒；per-project RBAC + 抗枚举
- [x] 4.2 画布结构校验（dataset→model→run 连通 + 各 ≥1，断图/缺节点拒绝并提示）+ 从画布一键触发 run（解析节点 → 横评 run，rule 节点默认 matcher 回退，用例显式 matcher 优先）（D7）

## 5. 前端

- [x] 5.1 引入 React Flow + 画布编辑器页：节点面板（dataset/model/rule/run）、连线、多 model 扇出、保存/重打开还原；不支持分支/循环/自定义节点
- [x] 5.2 用例集管理页：用例逐条 CRUD + 批量粘贴（JSON/CSV）；接入项目上下文与鉴权
- [x] 5.3 run 结果矩阵 + 通过率对比页：轮询 run 进度、逐格回填（pass/fail/error 区分）、各模型通过率汇总
- [x] 5.4 全局接入：导航/路由、ProjectContext 一致性、EmptyProjectGuide 阻断空项目、与既有 Config/Chat 页协同

## 6. 测试与门禁

- [x] 6.1 RBAC 与隔离测试：非成员/跨项目/不存在访问评测资源均 403 抗枚举不可区分；run 资源按项目隔离
- [x] 6.2 matcher 单元测试：六类 matcher 的 pass/fail + 参数非法 → error
- [x] 6.3 run 执行测试：多模型横评产出矩阵 + provider 报错逐格隔离（error 不影响其他格）+ 通过率汇总正确
- [x] 6.4 组合门禁 `bash scripts/build.sh`（后端 pytest + 前端 npm build）全绿；确认无新增必需环境变量（复用 PROJECT_SECRET_KEY）
