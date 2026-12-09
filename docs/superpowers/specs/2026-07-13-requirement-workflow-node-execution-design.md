# 需求单工作流节点执行设计

## 1. 背景与目标

需求列表当前支持按五个固定阶段分别关联流水线，并存在前端模拟的节点执行视图。新方案将执行模型调整为：每个需求只绑定一条完整工作流，按工作流 DAG 的拓扑顺序逐节点执行、审核和传递报告，最终归档整次运行。

目标：

- 需求未绑定工作流时，点击执行弹出工作流选择弹窗。
- 需求已绑定工作流时，点击执行直接创建运行并进入工作流执行页。
- 需求已有工作流运行时，列表主按钮显示“查看”并进入最新运行，不重复创建运行。
- 执行页横向展示全部工作流节点，超长时可左右滚动。
- 执行页完整展示 Start、全部工作流节点和 End；用户点击 Start 后才使用原始需求材料启动首节点。
- 后续节点由用户手动启动，并可多选原始内容及所有已通过前序节点报告作为数据来源。
- 节点报告可编辑、保存和审核；通过后锁定并成为下游数据源。
- 全部节点通过后 End 节点显示归档操作，并由用户选择是否同步将需求标记为已完成。
- 节点结果通过右侧对话抽屉修订；每条助手候选结果必须显式采纳后才成为可编辑报告。

## 2. 范围与兼容策略

新执行入口只使用 `Requirement.pipeline_id` 作为唯一工作流绑定。现有 `stage_pipeline_ids` 及旧阶段运行数据保留读取能力，避免破坏历史报告，但需求列表的新绑定与执行操作不再写入五阶段关联。

本次不修改流程编排模板编辑器的 DAG 编辑能力。工作流模板仍从现有 Pipeline 列表选择，执行时保存图快照，模板后续修改不影响历史运行。

## 3. 方案选择

采用独立的工作流节点运行记录，而不是把节点状态存入 `PipelineRun.summary`，也不复用固定五阶段的 `RunStage`。

原因：节点报告需要独立编辑、审核、锁定和并发校验；任意 DAG 节点与固定五阶段语义不一致；结构化记录更适合历史查询、幂等更新和归档。

## 4. 数据模型

### 4.1 工作流运行

复用 `PipelineRun` 表示一次需求工作流运行，并补充：

- `graph_snapshot`：创建运行时的 Pipeline graph 快照。
- `workflow_status`：`running`、`ready_to_archive`、`archived`、`failed`。
- `archived_at`：归档时间。

新运行初始 `workflow_status` 为 `pending`。Start 和 End 是执行视图虚拟节点，由运行状态派生，不额外写入 `WorkflowNodeRun`；历史运行依据已有节点状态派生 Start 已开始和 End 可归档状态。

运行继续关联 `project_id`、`pipeline_id` 和 `requirement_id`。原始需求材料路径写入 `trigger_context`，文档正文由后端确定性抽取后提供给首节点。

### 4.2 节点运行

新增 `WorkflowNodeRun`：

- `id`、`run_id`、`node_id`、`node_name`、`node_type`、`position`。
- `status`：`locked`、`ready`、`running`、`review`、`pass`、`failed`。
- `source_refs`：本次执行选择的数据来源数组，值为 `original` 或前序 `node_id`。
- `raw_output`：AI 原始输出。
- `report_content`：用户可编辑的报告；首次生成时等于 `raw_output`。
- `started_at`、`finished_at`、`approved_at`、`updated_at`。

对 `(run_id, node_id)` 建唯一约束。节点通过后 `report_content` 锁定，禁止继续修改。

### 4.3 节点对话消息

新增 `WorkflowNodeMessage`：

- `id`、`node_run_id`、`role`（`user` / `assistant`）、`content`、`created_at`。
- 每次节点初始执行结果和每次对话修改结果均作为 `assistant` 消息保存。
- `accepted_message_id` 写入 `WorkflowNodeRun`，指向当前被采纳的助手消息；采纳后消息内容复制为 `report_content`，允许继续人工编辑。

已有历史运行没有消息记录时，接口将 `raw_output` 或 `report_content` 作为只读初始助手消息返回，确保既有执行内容可查看和下载。

## 5. 状态机与执行规则

创建运行时，后端校验 DAG 无环且至少包含一个有效业务节点，排除模板内 `start`、`end` 节点后按拓扑顺序创建节点记录。全部业务节点初始为 `locked`，运行处于 `pending`，执行页的虚拟 Start 为 `ready`。

点击 Start 后，首业务节点以 `original` 来源启动，运行改为 `running`：

`ready -> running -> review`

AI 执行成功时将候选内容保存为助手消息，节点进入 `review`；AI 执行失败时进入 `failed`，保留已产生的部分内容并允许重试。用户在当前选中业务节点打开机器人抽屉后，可发送修改请求；服务端将消息历史和当前节点上下文提供给模型，返回新的助手候选消息。只有采纳候选消息后，`report_content` 才可编辑和通过。点击通过执行条件更新：

`review -> pass`

通过后锁定最终 `report_content`。若存在下一节点，则下一节点由 `locked` 变为 `ready` 并显示“开始执行”。后续节点点击开始执行时，用户必须从以下来源至少选择一项：

- `original`：原始需求材料。
- 当前节点之前、状态为 `pass` 的任意节点最终报告。

所选来源按原始内容优先、前序节点拓扑顺序拼接，并带有明确来源标题。未通过节点、当前节点及后续节点不可作为来源。

最后一个节点通过后，运行变为 `ready_to_archive`，执行页虚拟 End 变为 `ready` 并显示“归档”按钮。归档接口将运行置为 `archived` 并冻结全部节点；参数 `complete_requirement=true` 时同步将需求状态改为“已完成”，否则保持原状态。删除重新生成按钮和悬浮归档栏。

## 6. API 设计

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs`
  - 前置：需求已绑定 `pipeline_id`。
- 行为：保存图快照、创建节点记录并返回待开始运行，不自动启动业务节点。
  - 返回：`run_id` 和运行状态。

- `GET /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}`
  - 返回：需求摘要、工作流快照、按拓扑排序的节点记录、每个待执行节点的可选来源。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/execute`
  - 入参：`source_refs: string[]`。
  - 校验节点为 `ready`、来源合法、运行未归档，并原子更新为 `running`。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/start`
  - 仅 `pending` 运行可调用；原子启动首业务节点并将运行置为 `running`。

- `GET /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages`
  - 返回节点对话历史；兼容历史运行的合成初始助手消息。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages`
  - 入参：`content`；仅 `review` 且未归档业务节点可对话修改，异步生成并持久化助手候选消息。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/messages/{message_id}/accept`
  - 仅助手消息可采纳；将消息内容设置为当前报告并允许人工编辑。

- `PATCH /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/report`
  - 入参：`content`。
  - 仅 `review` 状态可保存。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/approve`
  - 仅 `review` 状态可通过；锁定报告并解锁下一节点。重复请求返回当前成功状态。

- `POST /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/archive`
  - 入参：`complete_requirement: boolean`。
  - 仅全部节点 `pass` 时可归档；重复归档幂等。

- `GET /api/projects/{pid}/requirements/{rid}/workflow-runs/{run_id}/nodes/{node_id}/download?format=md|txt|docx`
  - 校验项目、需求、运行和节点归属；报告为空时拒绝下载。
  - `md` 与 `txt` 返回 UTF-8 文本附件，`docx` 使用现有 `python-docx` 在内存中生成并流式返回。

现有 `PUT /api/projects/{pid}/requirements/{rid}/pipeline` 继续用于绑定和更换唯一工作流。

## 7. 前端设计

### 7.1 需求列表

需求列表删除旧“查看报告”和“查看历史”按钮，只保留一个工作流主按钮：

- `pipeline_id` 为空：打开工作流选择弹窗，选择后绑定、创建运行并跳转执行页。
- `pipeline_id` 有值且从未执行：按钮显示“执行”，创建运行并跳转执行页。
- 已存在工作流运行：按钮显示“查看”，直接跳转最新运行，不创建新运行。

“编排”页面调整为单工作流绑定管理，复用项目现有弹窗、按钮、表格和状态样式。

需求列表顶部提供“返回项目管理”，工作流绑定页与执行页顶部提供“返回需求列表”。绑定页的工作流摘要展示真实 `node_count` 和全部 `node_names`，名称规则与流程编排画布一致。

### 7.2 工作流执行页

新增路由：

`/projects/:pid/requirements/:rid/workflow-runs/:runId`

页面由以下组件组成：

- `WorkflowNodeRail`：横向单行节点轨道；容器支持水平滚动，不换行。节点展示状态，当前可执行节点展示“开始执行”；节点卡片整体可点击并展示选中态。
- `DataSourceDialog`：点击开始执行后弹出，使用原生复选框多选合法来源。
- `NodeReportPanel`：节点轨道下方仅展示当前选中节点的报告或未生成状态，不同时展开多个节点报告。
- `EditableNodeReport`：`review` 状态提供编辑、保存和通过；`pass` 状态只读并显示锁定状态。
- `WorkflowStartEnd`：节点轨道始终展示 Start 和 End；Start 显示开始按钮，End 在全部业务节点通过后显示归档按钮。
- `NodeChatDrawer`：点击悬浮机器人打开右侧抽屉，展示当前选中业务节点的对话消息；每条助手候选消息有采纳按钮。
- `ReportDownloadMenu`：已生成报告提供格式菜单，支持 Markdown、纯文本和 Word；空报告禁用下载。文件名按“需求标题-节点名称-运行ID”生成并过滤非法字符。
- `ArchiveDialog`：全部节点通过后启用归档，弹窗选择是否同步完成需求。
- `RestartAction`：仅已归档运行显示“重新执行”，点击后创建新运行并跳转新运行页面。

页面首次加载默认选择 Start（待开始运行）、当前 `running` / `review` / `ready` / `failed` 业务节点，或 End（待归档运行）。用户可点击任意节点切换下方内容；Start/End 不提供机器人对话。页面通过后端状态轮询或现有请求刷新模式恢复执行结果，刷新页面不会丢失状态。

UI 严格复用项目现有 CSS 变量、按钮、表格容器、表单、弹窗和状态色。图标使用项目已启用的图标库；紧凑操作区避免营销式卡片布局。桌面端报告按全宽纵向展开，窄屏下操作按钮换行，节点轨道保持横向滚动。

浏览器 favicon 使用与侧边栏一致的“六边形 + 中心节点”项目标识，以静态 SVG 放入 `frontend/public/favicon.svg` 并由 `index.html` 引用。

执行页节点名称必须与流程编排画布一致。内置节点使用画布 `NODE_TYPES` 的同一类型名称映射（如 `requirement-analysis` 显示“需求分析”），自定义节点回退使用 `data.label`，最后回退 `node.id`。

## 8. 并发、错误与安全

- 所有资源按项目成员权限校验，并验证 run、requirement、pipeline 的归属关系。
- Start 启动、节点启动、候选消息采纳、报告通过和 End 归档均使用带当前状态条件的原子更新，阻止重复点击和多窗口竞态。
- 工作流图非法、无有效节点或存在环时不创建运行。
- 原始文档不存在或正文抽取失败时不启动首节点，返回可操作的错误信息。
- 模型执行失败时节点进入 `failed`，保留部分输出并允许使用原来源重试。
- 页面刷新或网络中断后从服务端恢复状态，不依赖浏览器临时数据。
- 已通过报告和已归档运行不可修改。

## 9. 测试策略

后端测试覆盖：

- 未绑定不能创建运行，绑定后成功创建。
- DAG 拓扑排序、图快照及节点初始化状态。
- Start 手动启动首节点并收到需求文档正文。
- 后续节点来源多选、非法来源拒绝及拼接顺序。
- 对话消息生成、消息采纳、报告编辑、通过锁定、下一节点解锁。
- 执行失败重试、并发状态保护、归档幂等。
- 归档时完成或不完成需求的两个分支。
- 历史运行不受模板修改影响。

前端测试覆盖：

- 需求执行的未绑定弹窗与已绑定直达分支。
- 已有运行时“查看”进入最新运行且不创建新运行；已归档页可重新执行。
- 执行页节点名称与流程编排画布内置类型名称一致。
- Start/End 节点展示、Start 手动启动、End 节点归档按钮和轨道横向滚动。
- 三个页面返回导航、绑定页真实节点数及完整节点名称展示。
- 数据来源弹窗仅展示合法来源并支持多选。
- 节点点击切换、单报告展示、机器人抽屉对话、助手结果采纳、编辑保存、通过后只读及状态推进自动选中下一节点。
- 全部节点通过前归档禁用，归档弹窗选项正确提交。

## 10. 验收标准

- 每个需求的新入口只绑定并执行一条完整工作流。
- Start 点击后才运行首节点，后续节点只能在前一节点通过后手动启动。
- 后续节点可多选原始内容和任意已通过前序报告。
- 工作流下方只展示当前选中节点报告；助手候选结果采纳后才可编辑，通过后锁定，历史通过节点可点击查看。
- 超长节点轨道可水平滚动且不挤压页面其他内容。
- 全部业务节点通过后 End 节点可归档，并由用户决定是否完成需求。
- 刷新、重试和历史查看均保持服务端真实状态。
