# skill-execution Specification (Delta)

## ADDED Requirements

### Requirement: 阶段对话 Skill 上下文注入
当阶段对话启动时，系统 SHALL 根据当前子步骤的 DAG 节点 data.skill 自动激活对应 skill；系统 SHALL 在 AgentCore 的 user turn 中注入阶段上下文（当前阶段名称、阶段目标、激活 skill）；用户 SHALL 可通过 `/other-skill args` 语法手动切换到其他 skill，切换仅影响当前 turn 后续行为，不改变节点预设。

#### Scenario: 节点预设 Skill 自动激活
- **WHEN** 用户在 design 阶段启动对话，当前子步骤节点预设 skill 为 plan-design
- **THEN** AgentCore 首条 user 消息注入 plan-design skill 上下文 + 阶段目标描述

#### Scenario: 手动切换 Skill
- **WHEN** 用户在对话中发送 `/case-gen 根据方案生成测试用例`
- **THEN** 当前 turn 使用 case-gen skill 的 system prompt 和工具调度，后续 turn 恢复节点预设 skill

#### Scenario: 无预设 Skill 的节点
- **WHEN** 当前子步骤节点 data.skill 为空
- **THEN** 对话以普通模式运行（无 skill 上下文），仅携带阶段目标描述作为 system prompt 补充

### Requirement: 阶段对话 System Prompt 叠加
系统 SHALL 在阶段对话的 system prompt 中叠加阶段级上下文信息，包含：当前阶段名称与标签、阶段目标（来自节点 data.description 或默认描述）、预设 skill 名称、产物输出目录约束（workspace/{run_id}/{stage_name}/）。

#### Scenario: System Prompt 包含阶段上下文
- **WHEN** analyze 阶段节点 description 为"请上传 PRD 或描述需求"
- **THEN** AgentCore 的 system prompt 追加"当前阶段: 分析阶段\n阶段目标: 请上传 PRD 或描述需求\n产物目录: workspace/{run_id}/analyze/"
