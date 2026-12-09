# Subagent 调度检查点 — workflow-orchestration

> 协调者恢复用。每次派发/回报/审查/勾选后更新。只保存协调状态，不替代 plan/tasks checkbox。

- review_mode: standard（无 per-task reviewer；implementer 自测+提交+回报证据；协调者定向勾选验证；全部完成后一次 final whole-branch review，最多 1 轮修复）
- tdd_mode: direct（implementer 随实现写测试，不强制 Red-Green-Refactor）
- 当前审查-修复轮次：standard 上限 1 轮

## 当前 task
- 阶段: final whole-branch review（review_mode=standard，唯一一次，opus，最多 1 轮修复）
- review-package: .superpowers/sdd/review-c4ce374..e85cdda.diff（31 commits, 43 文件）
- 16/16 task 全部勾选；组合门禁 build.sh ALL PASSED（319 + npm build）
- 审查后: bulk-flip plan 104 个 `- [ ]`→`[x]` → guard build --apply → verify → archive

## 已完成
- Task 1.1 数据模型 — DONE (826c611)。
- Task 1.2 provider complete — DONE (7fcb312)。
- Task 2.1 matcher 引擎 — DONE (9027a08)。
- Task 2.2 用例集 router — DONE (8f7b1ec)。
- Task 3.1 run 执行器 — DONE (35f7c8e)。execute_run+Semaphore(4)+逐格隔离；SessionLocal 延迟导入；附 run_repository.py。
- Task 3.2 run router — DONE (bcf71cf, 277 passed)。inline 触发+轮询+矩阵+通过率；抗枚举；画布触发留给 4.2。
- Task 4.1 Pipeline 画布图 CRUD — DONE (0aa6ad0, 291 passed, 勾选 7a9b64c)。恢复派发：首个 implementer 卡死后半成品保留为草稿，重派审校无缺陷+补 14 测试；5 路由+节点引用项目隔离+抗枚举；4.2 范围未越界。
- Task 4.2 画布结构校验 + 触发 run — DONE (49fc44f, 313 passed, 勾选 ee47b7f)。canvas.py validate_graph/parse_graph + runs.py pipeline_id 形态+互斥校验；implementer 回报流式中断，独立验证。后端全部就绪。
- Task 5.1 React Flow 画布编辑器页 — DONE (1babbaa, npm run build 通过, 勾选 97bebcc)。CanvasPage.jsx 节点面板四类+连线+配置抽屉+保存/还原，React.lazy 懒加载；api.js 补 suites/pipelines/runs 函数；App.jsx /canvas 路由；reactflow ^11.11.4。concern: 前端未做客户端 ref 预校验（纯 UX，非阻塞）。
- Task 5.2 用例集管理页 — DONE (76247af, npm run build 通过, 勾选 799b157)。SuitesPage.jsx 列表+逐条行内 CRUD+批量粘贴 JSON/CSV 预校验+matcher_params 动态切换；App.jsx /suites 路由。无 concern。
- Task 5.3 run 结果矩阵页 — DONE (e52a944, npm run build 通过, 勾选 d07403d)。RunsPage.jsx 列表+?rid= 详情轮询+case×model 三色矩阵+格抽屉+按模型通过率柱状；App.jsx /runs 路由。concern：truncate 常量未在格内调用（非阻塞）；画布触发按钮留给 5.4。
- Task 5.4 全局接入 — DONE (4c30ba6 + fix eadcfe3, 勾选 34476a4)。画布触发 run 连线（save→triggerRun→navigate ?rid=）+ NavBar/RequireProject/useProject 一致性核验。定向验证修 CRITICAL bug：triggerRun 第一参数误用 pipeline id 当项目 id（fix eadcfe3 改 projectId）。前端全部完成。
