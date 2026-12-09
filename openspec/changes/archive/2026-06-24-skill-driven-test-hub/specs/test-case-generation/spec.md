## ADDED Requirements

### Requirement: 内置示例技能 generate-test-cases
系统 SHALL 内置一个示例 skill `generate-test-cases`，其 SKILL.md 指令指导模型根据输入的需求文档生成结构化的测试用例（markdown）。

#### Scenario: 由需求文档生成测试用例
- **WHEN** 用户把需求文档放入 workspace 并发送 `/generate-test-cases 读 <文档路径>`
- **THEN** agent 读取文档内容，按 skill 指令生成结构化测试用例，并以 markdown 流式返回

#### Scenario: 支持常见需求文档格式
- **WHEN** 输入文档为 docx 或 pdf
- **THEN** read 工具抽取其文本后正常生成测试用例

#### Scenario: 示例技能默认手动激活
- **WHEN** 未显式开启自动路由时
- **THEN** generate-test-cases 仅由用户手动激活，不被模型自动调用
