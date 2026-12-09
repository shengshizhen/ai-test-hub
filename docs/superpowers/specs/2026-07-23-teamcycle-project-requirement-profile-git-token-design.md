# TeamCycle 项目需求接入与个人 Git Token 设计

## 1. 目标与范围

登录用户的项目与需求列表改为从 TeamCycle MCP 接口实时获取。TeamCycle 是项目和需求业务字段的唯一数据源；本系统只维护不可编辑的影子记录，用于复用现有 Pipeline、Requirement、Run、工作流绑定、执行历史和报告能力。

本次同时增加右上角用户菜单和个人中心。每位用户可维护一个 Git Access Token。Token 在数据库中加密保存，当前版本不在工作流中使用，仅为后续归档节点按执行用户身份提交、合并流水线文档预留安全读取能力。

不在本次范围内：

- 在本系统创建、编辑或删除 TeamCycle 项目和需求。
- 将 Git Access Token 注入现有节点或实现 Git commit、push、merge。
- 修改 TeamCycle 数据。
- 支持一个用户配置多个 Git Token。

## 2. 外部接口

后端从项目根目录 `.env` 读取：

```dotenv
TEAMCYCLE_TOKEN=<由部署环境提供的服务端密钥>
```

配置字段使用无前缀环境变量别名 `TEAMCYCLE_TOKEN`。Token 只在后端使用，不通过 API、日志或前端构建产物暴露。

统一请求：

```text
POST https://teamcycle.100credit.cn/api/mcp/tools/run
Content-Type: application/json
token: ${TEAMCYCLE_TOKEN}
```

项目列表请求体：

```json
{
  "toolId": "project_list",
  "arguments": {
    "payload": {}
  }
}
```

需求列表请求体：

```json
{
  "toolId": "requirement_list",
  "arguments": {
    "payload": {
      "projectId": 68
    }
  }
}
```

后端新增独立 TeamCycle Client，负责请求构造、超时、状态码检查、JSON 解析和响应结构校验。业务 Router 不直接使用 `httpx`。

## 3. 数据模型

### 3.1 项目影子记录

现有 `projects` 表增加：

- `source`：数据来源，TeamCycle 影子记录固定为 `teamcycle`。
- `external_project_id`：TeamCycle `project_list.result[].id`。
- `external_project_key`：TeamCycle `projectKey`。
- `external_metadata`：只读展示字段快照，可包含创建人、负责人、描述、业务线、部门、模板 ID 和 QA 统计标记。
- `external_visible`：最近一次同步中是否仍可见。

对 `(source, external_project_id)` 建唯一约束。`projects.id` 继续作为本地路由、Pipeline 和 Run 外键使用，不将外部 ID 直接写入本地主键。

TeamCycle 项目首次同步时创建影子项目；后续同步只更新外部字段。影子项目需要满足现有非空 `owner_id` 约束，首次同步用户作为内部记录 owner。每次用户读取项目列表时，为当前用户幂等建立项目成员关系，使所有由全局 TeamCycle Token 返回的项目均可被该登录用户访问。影子项目不开放 owner 管理能力。

现有非 TeamCycle 本地项目保留在数据库中，但不出现在登录后的项目业务列表中，避免破坏历史数据。

### 3.2 需求影子记录

现有 `requirements` 表增加：

- `source`：TeamCycle 影子记录固定为 `teamcycle`。
- `external_project_id`：TeamCycle 项目 ID。
- `external_requirement_id`：TeamCycle 需求 ID。
- `external_version_id`：TeamCycle `versionId`。
- `external_state`：TeamCycle `requirementState`。
- `external_status_name`：TeamCycle `statusName`。
- `external_visible`：最近一次同步中是否仍可见。

对 `(source, external_project_id, external_requirement_id)` 建唯一约束。现有 `requirements.id` 继续作为工作流绑定、运行记录和报告外键。

外部字段映射：

- `requirementTitle` → `title`
- `manager` → `manager`
- `statusName` → 页面展示状态及 `external_status_name`
- `projectId` → `external_project_id`

现有本地 `priority`、`type`、`prd_filename`、`commit_id` 对 TeamCycle 影子需求不作为可编辑业务字段。当前工作流若需要材料，由后续独立需求补充；本次不从 TeamCycle 接口臆造材料。

### 3.3 用户 Git Token

新增一对一表 `user_git_credentials`：

- `user_id`：主键并外键关联 `users.id`，删除用户时级联删除。
- `encrypted_token`：Fernet 密文。
- `updated_at`：最后更新时间。

每位用户最多一条记录。加解密复用现有服务端密钥信封能力，但通过用户凭证服务封装，禁止 Router 或前端直接解密。明文仅在保存请求处理和未来归档节点实际调用期间短暂存在内存。

## 4. 后端数据流

### 4.1 项目列表

`GET /api/projects`：

1. 验证当前登录用户。
2. 调用 TeamCycle `project_list`。
3. 校验 `tool_id == "project_list"` 且 `result` 为数组。
4. 按外部项目 ID 幂等 upsert 影子项目。
5. 为当前用户幂等建立访问关系。
6. 将本次未返回的 TeamCycle 项目标记为 `external_visible=false`，不物理删除。
7. 返回本次 TeamCycle 列表对应的规范化项目对象。

项目响应保留本地 `id`，并增加：

- `teamcycle_project_id`
- `project_key`
- `create_name`
- `create_login_name`
- `manager`
- `manager_id`
- `description`
- `business`
- `department`
- `create_time`

`GET /api/projects/{pid}` 对 TeamCycle 影子项目返回同一规范化结构。现有 POST、PATCH、DELETE、成员及项目密钥写接口对 TeamCycle 影子项目返回 `409`，说明外部项目只读。

### 4.2 需求列表

`GET /api/projects/{pid}/requirements`：

1. 验证当前用户可访问本地影子项目。
2. 从影子项目读取 `external_project_id`。
3. 调用 TeamCycle `requirement_list`，请求中的 `projectId` 使用该外部 ID。
4. 校验 `tool_id == "requirement_list"` 且 `result` 为数组。
5. 按外部项目 ID 与外部需求 ID 幂等 upsert 需求影子记录。
6. 将该项目下本次未返回的 TeamCycle 需求标记为 `external_visible=false`，不物理删除。
7. 将 TeamCycle 字段与本地 Pipeline 绑定、运行状态合并后返回。

需求响应保留本地 `id`，并增加：

- `teamcycle_requirement_id`
- `teamcycle_project_id`
- `version_id`
- `requirement_state`
- `status_name`
- `project_name`

现有需求详情、绑定工作流、解绑、创建执行、继续执行、历史批次、报告和归档接口继续使用本地 `requirements.id`。需求 POST、PATCH、DELETE 及材料上传对 TeamCycle 影子需求返回 `409`。

统计数据根据当前 TeamCycle 列表计算；状态卡片按 `statusName` 聚合。现有固定“待处理/测试中/已完成”统计模型需要改为适配外部状态的总数与动态分组，页面不将 TeamCycle 状态强行映射成本地枚举。

### 4.3 Git Token API

新增：

- `GET /api/profile/git-token`
- `PUT /api/profile/git-token`

GET 响应：

```json
{
  "configured": true,
  "masked_token": "••••abcd",
  "updated_at": "2026-07-23T12:00:00"
}
```

未配置时 `configured=false`、`masked_token=null`、`updated_at=null`。接口永不返回明文或完整密文。

PUT 请求：

```json
{
  "token": "new-token"
}
```

Token 去除首尾空白后必须非空，并设置合理最大长度。保存采用 upsert，覆盖旧密文。成功响应与 GET 相同。当前版本不提供明文回显，也不提供多 Token、服务商或仓库字段。

新增内部 `UserGitCredentialService`：

- `save_for_user(user_id, token)`
- `get_masked_for_user(user_id)`
- `get_plaintext_for_user(user_id)`

最后一个方法不暴露为 HTTP API，仅供未来归档节点在已确认当前执行用户后调用。

## 5. 前端设计

### 5.1 项目页

项目页只展示 TeamCycle 项目，字段包括项目名称、Key、负责人、创建人、业务线和创建时间。保留：

- 设置当前项目。
- 进入需求列表。
- 进入该项目的 Pipeline 和工作流相关功能。

移除：

- 新建项目。
- 重命名和删除。
- 成员管理。
- 项目密钥管理。
- 本地状态筛选和依赖本地状态的编辑能力。

加载失败时保留上一次成功内容，并显示明确错误与“重试”入口；不能用空列表覆盖旧内容，从而避免用户误认为没有项目。

### 5.2 需求页

需求表格展示：

- TeamCycle 需求 ID。
- 标题。
- 项目名称。
- 负责人。
- `statusName` 状态。
- 工作流绑定状态。
- 最近执行状态。
- 操作。

移除需求的新建、编辑、删除和材料上传入口。保留现有绑定/调整工作流、执行、继续执行、查看历史、查看报告等操作。搜索和状态筛选在当前 TeamCycle 返回结果上工作。

### 5.3 用户菜单与个人中心

`TopBar` 用户名右侧增加向下箭头。点击后显示：

- 个人中心：导航至 `/profile`。
- 退出登录：调用现有 `/api/auth/logout`，成功后导航至 `/login`。

点击菜单外、按 Escape 或完成导航时关闭菜单。菜单按钮具备 `aria-expanded`、`aria-haspopup`，可通过键盘操作。

新增受保护路由 `/profile`。页面显示用户名和 Git Access Token 设置区：

- 未配置时显示“未配置”。
- 已配置时显示掩码和更新时间。
- 密码输入框不预填旧值。
- “保存”首次创建或覆盖 Token。
- 保存成功后立即清空输入框并刷新掩码。
- 提交期间禁用按钮，失败时保留本次输入以便重试。

## 6. 错误与安全

TeamCycle Client 错误映射：

- 未配置 `TEAMCYCLE_TOKEN`：`503`，提示服务端尚未配置 TeamCycle Token。
- 连接失败或超时：`503`，提示 TeamCycle 暂时不可用并可重试。
- TeamCycle 非 2xx：`502`，不透传可能包含敏感信息的完整响应。
- JSON 或响应结构不合法：`502`，提示上游响应格式异常。

日志可以记录 tool ID、HTTP 状态、耗时和请求追踪信息，不记录 token 请求头、Git Token 或完整上游响应。

Git Token：

- 只接受已认证的同源请求；生产环境必须使用 HTTPS，本地开发保持现有同源 HTTP 配置。
- 使用现有登录 Cookie 和 CSRF 约束；若项目当前尚无独立 CSRF 机制，本次不扩大跨域范围，并保持 `SameSite=Lax`。
- 数据库和 API 不保存或返回明文。
- 掩码最多暴露末四位。
- 跨用户读取和更新必须由 `get_current_user` 决定 user ID，禁止客户端提交目标 user ID。

## 7. 兼容性与迁移

数据库变更通过现有幂等初始化迁移机制支持 SQLite 和 MySQL。新增列必须允许旧记录存在，并为 `source`、`external_visible` 提供安全默认值。

首次访问项目列表时才同步 TeamCycle 影子数据。同步事务失败不返回半套新数据；已存在的工作流和历史运行不删除。外部项目或需求恢复出现时，将 `external_visible` 重新置为 `true`。

现有本地项目、需求和历史数据继续保留，但不在新的 TeamCycle 列表中展示。旧的直接详情链接仍按原权限工作，避免数据不可恢复；其编辑能力不因 TeamCycle 接入而改变。

## 8. 测试与验收

后端测试：

- TeamCycle Client 使用正确 URL、tool ID、payload 和 `token` 请求头。
- Token 缺失、超时、非 2xx、非法 JSON、错误 tool ID 和非数组 result 的错误映射。
- 项目与需求首次同步、重复同步、字段更新、消失与恢复均幂等。
- 外部需求复合标识不串项目。
- 当前用户能访问同步项目，其他用户首次读取后也能建立自己的访问关系。
- TeamCycle 影子项目和需求写接口返回只读错误。
- 工作流绑定、执行、历史记录和报告继续引用同一影子需求。
- Git Token 明文不落库，GET 只返回掩码，PUT 覆盖旧值，不可跨用户访问。

前端测试：

- 项目页渲染 TeamCycle 字段且无增删改、成员和密钥入口。
- 需求页渲染外部状态且保留工作流操作。
- 上游失败时保留旧内容并可重试。
- 用户菜单的打开、点击外部、Escape、个人中心跳转和退出登录。
- 个人中心未配置、已配置、保存成功、保存失败和重复覆盖状态。

验收标准：

1. 登录后项目列表来自 TeamCycle `project_list`。
2. 进入任一项目时，需求请求使用该项目的 TeamCycle ID。
3. 需求展示 TeamCycle 标题、负责人和状态。
4. 外部项目和需求无法在本系统增删改。
5. 外部需求可以完成现有工作流绑定、执行、历史与报告操作。
6. 右上角菜单包含个人中心和退出登录。
7. 每位用户只能配置一个 Git Access Token，数据库无明文，API 不回显明文。
8. TeamCycle 暂时不可用不会删除影子记录或破坏历史执行数据。
