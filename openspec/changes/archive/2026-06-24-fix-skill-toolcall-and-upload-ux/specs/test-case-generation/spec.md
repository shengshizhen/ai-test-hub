## ADDED Requirements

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
