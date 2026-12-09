## ADDED Requirements

### Requirement: 手动激活 skill 经 `<skill>` 注入执行
系统 SHALL 支持用户以 `/skill-name` 手动激活 skill；激活时把该 skill 的 SKILL.md 正文包成 `<skill name="..." location="...">` 文本作为该轮 agent turn 的 user 消息，进入与普通对话相同的 turn 循环执行；激活不改变工具集。

#### Scenario: 手动激活并执行
- **WHEN** 用户发送 `/generate-test-cases 读 specs/req.md`
- **THEN** 系统定位该 skill，注入 `<skill>` 文本，执行 agent turn 并流式返回结果

#### Scenario: skill 不注册新工具
- **WHEN** 任意 skill 被激活
- **THEN** 该 turn 使用的工具集与普通对话一致（read/vision/write/edit），不因 skill 增减工具

### Requirement: 固定工具集与安全边界
系统 SHALL 向 agent 提供固定的工具集 `read`、`vision`、`write`、`edit`，且 `write`/`edit` 的目标路径 MUST 规范化并限定在 workspace 目录内，禁止路径穿越；MVP 不提供 exec/shell 工具。

#### Scenario: read 读取 workspace 文本文件
- **WHEN** agent 调用 read 读取 workspace 内的 txt/md 文件
- **THEN** 返回文件文本内容

#### Scenario: read 抽取 docx/pdf 文本
- **WHEN** agent 调用 read 读取 docx/pdf 文件
- **THEN** 系统用对应解析库（python-docx/pypdf）抽取并返回文本

#### Scenario: 路径穿越被拒
- **WHEN** agent 调用 write/edit 指向 workspace 之外的路径（如 `../../etc/...`）
- **THEN** 系统拒绝该操作并返回安全错误

#### Scenario: 不支持的文件格式
- **WHEN** agent 调用 read 读取扫描版 PDF 或加密文件
- **THEN** 系统返回"暂不支持"的友好提示，不崩溃

### Requirement: 渐进披露与内容哈希版本指纹
系统 SHALL 把所有可见 skill 的目录（name/description/location/version）注入 system prompt 的动态后缀，正文仅在激活时进 user turn；每个 skill 维护 `promptVersion = sha256(SKILL.md 正文)`，当本轮 version 与上一轮不同时提示重读以防使用旧版指令。

#### Scenario: 目录进 system prompt 省正文
- **WHEN** 一个会话开始且存在多个可见 skill
- **THEN** system prompt 仅含各 skill 的目录信息，不含正文

#### Scenario: 正文变更触发重读
- **WHEN** 某 skill 的 SKILL.md 被修改导致 promptVersion 变化
- **THEN** 后续轮次提示该 skill 版本已变，应重读正文后再使用

### Requirement: SSE 流式输出
系统 SHALL 以 SSE（Server-Sent Events）流式返回 agent turn 的生成内容。

#### Scenario: 流式返回生成内容
- **WHEN** agent turn 生成测试用例
- **THEN** 内容以增量片段流式推送到前端，边生成边渲染

### Requirement: 默认仅手动激活，自动路由预留
系统 SHALL 默认仅允许手动 `/skill` 激活（`disable-model-invocation: true`）；自动路由作为 per-skill 可选项预留，MVP 默认关闭。

#### Scenario: 默认不自动路由
- **WHEN** 一个未特别配置的 skill
- **THEN** 仅可被用户手动 `/skill-name` 激活，模型不自动选用
