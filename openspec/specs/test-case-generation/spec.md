# test-case-generation Specification

## Purpose
TBD - created by archiving change skill-driven-test-hub. Update Purpose after archive.
## Requirements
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

### Requirement: 上传需求文档自动回填引用路径

系统 SHALL 在用户于会话中通过附件选择或拖拽上传非图片文档后，自动把该文档的 workspace 相对路径插入（追加）到输入框，使模型能通过 `read` 工具读取该文档并驱动用例生成。图片附件 SHALL 以附件形式直接作为 vision 输入，不回填路径。系统 SHALL 允许用户点击已上传文档的路径条再次把路径插入输入框。

#### Scenario: 上传非图片文档自动填路径

- **WHEN** 用户在会话中通过「+ 附件」上传一个 docx/pdf/md 等非图片文档
- **THEN** 该文档的 workspace 相对路径（如 `sessions/<id>/<name>`）自动追加到输入框

#### Scenario: 拖拽上传同样自动回填

- **WHEN** 用户把非图片文档拖入会话输入区
- **THEN** 上传成功后同样把 workspace 路径自动回填到输入框

#### Scenario: 图片附件不回填路径

- **WHEN** 用户上传图片（png/jpg/jpeg/gif/webp 等）
- **THEN** 图片以附件 chip 形式作为 vision 输入直接随消息发送，不把路径回填到输入框

#### Scenario: 路径条可点击再次插入

- **WHEN** 用户点击已上传文档的路径条（chip）
- **THEN** 该 workspace 路径再次插入到输入框，便于多次引用

