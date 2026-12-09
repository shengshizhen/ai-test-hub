# skill-management Specification

## Purpose
TBD - created by archiving change skill-driven-test-hub. Update Purpose after archive.
## Requirements
### Requirement: SKILL.md 自动发现
系统 SHALL 自动扫描 workspace 下 `skills/<skill>/SKILL.md`，发现并以列表形式呈现所有可用 skill；发现阶段 SHALL 对每个 skill 应用 gating（见「skill gating 按环境能力过滤可见性」requirement），仅满足环境约束的 skill 进入可见列表。解析 frontmatter 时 SHALL 识别 `command-dispatch`、`command-tool`、`metadata.requires` 字段，供执行阶段分流使用。

#### Scenario: 发现已有 skill
- **WHEN** workspace 的 skills/ 下存在含 SKILL.md 的目录
- **THEN** 满足 gating 的 skill 出现在列表中，含 name、description、版本指纹

#### Scenario: 新增 skill 自动识别
- **WHEN** 用户在 skills/ 下新建 `<my-skill>/SKILL.md`（含合规 frontmatter）
- **THEN** 无需重启，满足 gating 的该 skill 被自动识别并出现在列表中

#### Scenario: command-dispatch 字段被识别
- **WHEN** 某 skill 的 frontmatter 含 `command-dispatch: tool`
- **THEN** 发现阶段识别该字段，执行阶段据其走确定性派发路径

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

### Requirement: skill gating 按环境能力过滤可见性
系统 SHALL 在 skill 发现阶段解析每个 SKILL.md frontmatter 的 `metadata.requires`（支持 `bins`/`env`/`config`/`os` 四类约束），仅当当前部署环境满足其全部约束时该 skill 才可见；不满足约束的 skill 不进入可见 skill 列表（gating 失败语义为隐藏，具体可见性粒度在 design 阶段定稿）。`bins` 校验可执行文件是否存在于 PATH；`env` 校验环境变量是否已设置；`config` 校验指定配置项是否满足；`os` 校验当前操作系统是否匹配。无 `metadata.requires` 的 skill 视为无条件可见。

#### Scenario: 满足环境约束则可见
- **WHEN** 某 skill 的 `metadata.requires.env` 声明 `OPENAPI_SPEC` 且当前环境已设置该变量
- **THEN** 该 skill 出现在可见 skill 列表中

#### Scenario: 缺依赖则被隐藏
- **WHEN** 某 skill 的 `metadata.requires.bins` 声明 `playwright` 但当前部署环境 PATH 中无该可执行文件
- **THEN** 该 skill 不出现在可见 skill 列表中（gating 生效）

#### Scenario: 无 requires 声明则无条件可见
- **WHEN** 某 skill 的 frontmatter 无 `metadata.requires` 字段
- **THEN** 该 skill 无条件出现在可见 skill 列表（与现有 skill 一致，零回归）

#### Scenario: os 约束过滤
- **WHEN** 某 skill 的 `metadata.requires.os` 声明 `["darwin"]` 但当前部署环境为 linux
- **THEN** 该 skill 不出现在可见 skill 列表中

