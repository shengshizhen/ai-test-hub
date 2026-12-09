## ADDED Requirements

### Requirement: SKILL.md 自动发现
系统 SHALL 自动扫描 workspace 下 `skills/<skill>/SKILL.md`，发现并以列表形式呈现所有可用 skill。

#### Scenario: 发现已有 skill
- **WHEN** workspace 的 skills/ 下存在含 SKILL.md 的目录
- **THEN** 该 skill 出现在列表中，含 name、description、版本指纹

#### Scenario: 新增 skill 自动识别
- **WHEN** 用户在 skills/ 下新建 `<my-skill>/SKILL.md`（含合规 frontmatter）
- **THEN** 无需重启，该 skill 被自动识别并出现在列表中

### Requirement: SKILL.md frontmatter 校验
系统 SHALL 解析 SKILL.md 的 frontmatter，要求 `name` 符合正则 `^[a-z0-9-]+$`（禁首尾/连续连字符）且 `description` 非空；不合规的 skill 标记为不可用并给出原因。

#### Scenario: 合规 skill 可用
- **WHEN** SKILL.md frontmatter 的 name 为 `generate-test-cases`、description 非空
- **THEN** 该 skill 被判定可用

#### Scenario: name 不合规被拒
- **WHEN** frontmatter 的 name 含大写字母、中文或首尾连字符
- **THEN** 该 skill 被标记不可用并提示 name 规则

### Requirement: skill 详情可读
系统 SHALL 提供读取单个 skill 的 SKILL.md 原文内容的能力。

#### Scenario: 查看 skill 详情
- **WHEN** 用户在列表中查看某 skill
- **THEN** 系统返回该 skill 的 frontmatter 与正文原文
