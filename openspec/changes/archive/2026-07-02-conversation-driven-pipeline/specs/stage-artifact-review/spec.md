# stage-artifact-review Specification

## Purpose
定义阶段产物审核能力：submit-review 时自动扫描 workspace 目录收集产物清单、产物展示与预览（Markdown/CSV/JSON）、用户审核确认（阶段完成/打回修改）。

## ADDED Requirements

### Requirement: Submit-review 产物扫描
系统 SHALL 在 `POST .../submit-review` 被调用时，扫描 `workspace/{run_id}/{stage_name}/` 目录下所有文件（递归），生成产物清单写入 `RunStage.artifacts`；产物清单 SHALL 包含每个文件的相对路径、文件名、大小（bytes）、MIME 类型；目录为空时 artifacts SHALL 包含 `{"files": [], "summary": "无产物"}`。

#### Scenario: 扫描含产物的阶段目录
- **WHEN** analyze 阶段 Agent 写入了 report.md 和 cases.csv
- **THEN** submit-review 后 stage.artifacts.files 包含两个文件条目，含 rel/name/size/mime

#### Scenario: 扫描空目录
- **WHEN** 阶段 workspace 目录为空（Agent 未写入任何文件）
- **THEN** stage.artifacts = {"files": [], "summary": "无产物"}

#### Scenario: 空产物提交审核
- **WHEN** 阶段 workspace 目录为空且对话中无有效产出
- **THEN** submit-review 返回 artifacts = {"files": [], "summary": "暂无可审核的产物"}，前端 StageReviewPanel 显示"暂无可审核的产物，请返回继续对话"提示

#### Scenario: 递归扫描子目录
- **WHEN** Agent 在 workspace/{rid}/{stage}/sub/report.md 写入文件
- **THEN** 产物清单包含 `sub/report.md`，保留相对路径

### Requirement: 产物预览展示
前端 StageReviewPanel SHALL 根据产物文件类型提供差异化预览：
- `.md` 文件：Markdown 渲染预览
- `.csv` 文件：表格预览（前 100 行）
- `.json` 文件：格式化代码块展示
- 其他类型：文件名 + 大小 + 下载链接

#### Scenario: Markdown 产物预览
- **WHEN** 产物列表包含 report.md
- **THEN** 点击该文件后展示渲染后的 Markdown 内容

#### Scenario: CSV 产物表格预览
- **WHEN** 产物列表包含 cases.csv（≤100 行）
- **THEN** 以 HTML 表格形式展示 CSV 内容

#### Scenario: 不支持预览的文件类型
- **WHEN** 产物列表包含 result.xlsx
- **THEN** 显示文件名、文件大小和下载链接

### Requirement: 审核操作（通过/打回）
StageReviewPanel SHALL 提供两个操作按钮：
- "阶段完成"：调用 `POST .../complete`，阶段状态变为 done
- "继续修改"：调用 `POST .../reject`，阶段状态变回 active，回到 StageChat 继续对话

打回 MUST 保留原有 Session 和消息历史，不得删除。

#### Scenario: 审核通过
- **WHEN** 用户确认产物无误后点击"阶段完成"
- **THEN** RunStage 状态变为 done，下一阶段 pending 解锁

#### Scenario: 审核打回
- **WHEN** 用户对产物不满意点击"继续修改"
- **THEN** RunStage 状态变回 active，StageChat 界面恢复，历史消息完整保留
