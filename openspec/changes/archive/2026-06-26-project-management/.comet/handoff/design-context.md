# Comet Design Handoff

- Change: project-management
- Phase: design
- Mode: compact
- Context hash: de43f219c84b9071666777a43fdf4827e621b1733ebc8717207dcf8bed605378

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/project-management/proposal.md

- Source: openspec/changes/project-management/proposal.md
- Lines: 1-41
- SHA256: 8ffac8fba8a03efcb1209d7dc85e1f6c8a2efa7f99653d6f7e747d4f8d140e7c

```md
## Why

认证 change 把资源按用户（`owner_id`）扁平隔离，但暴露两个问题：

1. **组织性**：资源无分组容器——一个用户就是一串 config + 一串 session，随用量增长（尤其为后续 workflow-orchestration 可视化编排铺路）扁平列表不可管。
2. **安全性**：`key_env` 只存环境变量名、真实 key 从全局 `os.environ` 取。多用户场景下所有人引用同一 `key_env` 时拿到的是 operator 在服务器配的**同一把 key**，用户无法安全自带各自的 key（BYOK），per-user 秘密隔离实际不存在。

本 change 引入 `Project` 容器解决组织问题，以两级成员模型支持团队协作，并以项目级加密秘钥库解决多用户秘钥隔离遗留。

## What Changes

- **新增** `Project` 容器：模型配置/会话从「按用户扁平」迁到「按项目」组织（技能保持 workspace 级全局共享）
- **新增** 团队成员模型：两级 Owner/Member，Owner 按用户名直接加成员（无邀请令牌子系统）
- **新增** 项目级 RBAC：每个项目资源访问先验「是否该项目成员」+ 角色权限（Owner 全权 / Member 用资源）
- **新增** 项目级加密秘钥库：Fernet 加密、KEK←env fail-fast、密文落盘、调用时内存解密、成员只见掩码——解决 `key_env` 多用户 BYOK 遗留
- **新增** 项目生命周期：手动创建、硬删除级联（sessions/configs/secrets/members 一并删）
- **BREAKING** 模型配置从 per-user(`owner_id`) 改为 per-project(`project_id`)；api_key 来源从全局 env 改为项目秘钥库引用
- **BREAKING** 会话/消息从 per-user 改为 per-project
- **BREAKING** 默认模型作用域从 per-user 改为 per-project
- 前端新增项目 switcher + 项目管理页（CRUD/成员/秘钥）；既有 ConfigPage/ChatPage/SkillsPage 重归属到当前项目

## Capabilities

### New Capabilities

- `project-management`: 项目容器、成员与角色（Owner/Member）、项目级 RBAC 访问控制、项目生命周期（创建/硬删级联/Owner 按用户名加成员）
- `project-secrets`: 项目级加密秘钥库——密文落盘、KEK 缺失 fail-fast、成员掩码可见、调用时内存解密

### Modified Capabilities

- `model-configuration`: `ModelConfig` 从 per-user(`owner_id`) 改 per-project(`project_id`)；api_key 来源从 `key_env`→全局 env 改为引用项目秘钥；默认模型从 per-user 改 per-project（**BREAKING**）
- `user-authentication`: 资源隔离模型从 per-user(`owner_id`) 改为 per-project-membership——项目成员可访问所属项目资源，非成员隔离（403 不泄露存在性）；受保护资源鉴权从「用户身份」扩展为「项目成员资格」（**BREAKING**）

## Impact

- **后端**：新增模型 `Project`/`ProjectMember`/`ProjectSecret`；重归属 `ModelConfig`/`Session`（`SkillMeta` 为 dead code 不动）；新增 RBAC 依赖（`require_project_member`/`require_project_owner`）；新增加密服务（`cryptography`/Fernet）；`provider.py` 改为从项目秘钥库解密取 key；新增 routers（projects/members/secrets）；configs/sessions routers 重归属到项目路径（skills 保持全局 `/api/skills` 不变）
- **前端**：项目 switcher + 项目 context；项目管理页（CRUD/成员/秘钥）；ConfigPage/ChatPage 按当前项目重归属（SkillsPage 保持全局不变）
- **依赖**：后端新增 `cryptography`（Fernet 对称加密）
- **API（BREAKING）**：`/api/configs`、`/api/sessions` 用户级 → `/api/projects/{pid}/...`；新增 `/api/projects`、`/api/projects/{pid}/members`、`/api/projects/{pid}/secrets`
- **安全**：新增 KEK 环境变量 fail-fast（沿用 `JWT_SECRET` 模式）；秘钥密文落盘（grep 验证无明文）；RBAC 每端点校验成员资格
- **DB**：schema 变更；startup `drop_all`+`create_all` 继续（原型阶段无生产数据迁移）
```

## openspec/changes/project-management/design.md

- Source: openspec/changes/project-management/design.md
- Lines: 1-58
- SHA256: e5add5247a552c4ee9d86e062289d6e0d8875e7babc99dd4206aa9818cfb3485

```md
## Context

认证 change 已建立用户体系：`User` + 资源（`ModelConfig`/`Session`/`SkillMeta`）按 `owner_id` 扁平隔离。`ModelConfig.key_env` 只存环境变量名，真实 key 由 `resolve_key()` 从全局 `os.environ` 取。

当前两个痛点：① 资源无分组容器，扁平不可管；② `os.environ` 是进程级全局环境，所有用户引用同一 `key_env` 拿到同一把 key，无 per-user/per-project 秘密隔离。

约束：前后端同源（dev vite proxy / prod nginx）；后端 FastAPI + SQLAlchemy 2.0 async + aiosqlite；前端 React；DB 每次 startup `drop_all`+`create_all`（原型无生产数据）；安全基线（bcrypt、JWT httpOnly cookie、api_key 永不落盘明文、路径穿越防御、无 exec/shell）必须保持。

## Goals / Non-Goals

**Goals:**
- 引入 `Project` 容器，资源（配置/会话/秘钥）按项目组织（技能保持 workspace 级全局共享）
- 两级 Owner/Member 成员模型支持团队协作，Owner 按用户名加成员
- 项目级 RBAC：每端点校验成员资格 + 角色
- 项目级加密秘钥库（Fernet + KEK←env），解决多用户 BYOK，密文落盘、调用时内存解密、成员掩码
- 保持既有安全基线（永不落盘明文 key → 落盘的是密文，兼容）

**Non-Goals:**
- 邀请令牌/申请审批子系统
- Viewer/自定义角色、细粒度逐权限 RBAC
- 软删除/归档恢复、项目间资源迁移
- 工作流编排（第 3 change）、生产数据迁移

## Decisions

- **D1 资源容器模型**：`Project(id, name, owner_id, created_at)`。`ModelConfig`/`Session`/`SkillMeta` 的 `owner_id` 改为 `project_id`（FK→projects）。资源通过所属项目归属，而非直接归属用户。*替代*：保留 owner_id 另加 project_id（双归属）——拒绝，双归属语义混乱且破坏隔离单一性。
- **D2 成员模型**：`ProjectMember(project_id, user_id, role, joined_at)`，`role ∈ {owner, member}`。项目创建者自动成为 owner。两级权限：owner 全权（CRUD 项目/管成员/管秘钥/改 config/跑）；member 用资源（建 session/跑/改 config）但不可管成员或删项目。*替代*：三级加 viewer——暂拒（YAGNI，原型阶段）。
- **D3 RBAC 执行**：FastAPI 依赖 `require_project_member(pid, min_role)` / `require_project_owner(pid)`，每个项目级端点先验成员资格再验角色。非成员→403 不泄露存在性（沿用认证 change 抗枚举口径）。
- **D4 成员加入**：owner 在项目设置按用户名直接加成员（POST member with username→解析 user_id）。无邀请令牌。*替代*：邀请链接令牌——暂拒（无令牌子系统的体量）。
- **D5 加密秘钥库**：`ProjectSecret(project_id, name, encrypted_value, created_at)`。`cryptography.fernet.Fernet` 对称认证加密；KEK 从 env（如 `PROJECT_SECRET_KEY`）读取，缺失 fail-fast（沿用 `JWT_SECRET` 模式）。落盘 ciphertext（非明文，兼容「永不落盘明文」）；调用时 `provider.py` 内存解密喂给 SDK，绝不持久化解密值。*替代*：每用户自带 key 库——拒（团队工作流「用谁的 key」语义复杂）。
- **D6 ModelConfig 引用秘钥**：`ModelConfig.key_env` 字段改为引用项目秘钥（`key_ref` 指向 `ProjectSecret`，形式待 design：FK 或项目内 name 查找）。默认模型作用域从 per-user 改 per-project（partial unique index 跟随迁移到 `project_id`）。
- **D7 项目生命周期**：手动创建（注册不自动建默认项目）；删除=硬删除级联（sessions/configs/secrets/members 一并删）。*替代*：软删除归档——暂拒（DB 本就 wipe，无恢复需求）。
- **D8 技能保持全局**：技能是 workspace 级全局能力定义（来源 = 文件系统扫描 `workspace/skills/*/SKILL.md`，不经 DB；`SkillMeta` 表为 dead code），**不 per-project**。`/api/skills` 保持全局路径不变；真正 per-project 的资源是 configs/sessions/secrets。*撤回* open 阶段初版的 per-project 设想（design 阶段 OQ1 决议）。
- **D9 API 布局**：项目级路径 `/api/projects/{pid}/configs`、`/api/projects/{pid}/sessions`、`/api/projects/{pid}/skills`；新增 `/api/projects`、`/api/projects/{pid}/members`、`/api/projects/{pid}/secrets`。旧用户级 `/api/configs`、`/api/sessions` 路径**干净替换**（DB wipe + 前端小，无 shim 负担）。

## Risks / Trade-offs

- [秘钥库 KEK 单点] → KEK 缺失 fail-fast；KEK 轮换/丢失=秘钥不可解（原型可接受，design 记录）。缓解：文档标注 KEK 不可丢。
- [Fernet 密文落盘扩大攻击面] → 密文≠明文，与基线兼容；解密值只在内存瞬时存在；成员只见掩码。design 阶段做加密审查。
- [RBAC 漏检端点] → 统一用 `require_project_member` 依赖，避免手写校验遗漏；测试覆盖非成员/跨项目 403。
- [技能作用域] → design 阶段决议：技能保持全局，不 per-project，避免对 dead-code `SkillMeta` 表过度设计。
- [API BREAKING] → 前端同步改造；DB wipe 无数据兼容负担。

## Migration Plan

- 后端先加新模型（Project/ProjectMember/ProjectSecret）+ 加密服务 + RBAC 依赖；改 provider 解密路径；重归属 configs/sessions（skills 保持全局）；加项目/成员/秘钥 routers。
- 前端加项目 switcher/context → 管理页 → 既有页面重归属。
- DB startup wipe 继续，无数据迁移脚本。回滚=回退提交（原型阶段）。
- 新增依赖 `cryptography`；新增 env `PROJECT_SECRET_KEY`（fail-fast）。

## Open Questions

> 以下问题已在 design 阶段 Design Doc（`docs/superpowers/specs/2026-06-26-project-management-design.md`）决议。

1. ~~SkillMeta per-project 语义~~ → 决议：技能保持 workspace 级全局，撤回 per-project（见 D8）。
2. `ModelConfig.key_ref` 形式 → FK `secret_id`→`ProjectSecret.id`（nullable，ON DELETE RESTRICT + 友好错误）。
3. KEK 环境变量名 → `PROJECT_SECRET_KEY` + Fernet；KEK 需 32 字节 url-safe base64；轮换/丢失不可解。
4. 注册后无项目引导 → 空状态引导页阻断，注册不自动建项目。
```

## openspec/changes/project-management/tasks.md

- Source: openspec/changes/project-management/tasks.md
- Lines: 1-40
- SHA256: d2601da0d4cd3f824cd296c5f477468cd0d97d9b62e57061adcb179ad1d5c5b8

```md
# Implementation Tasks

## 1. 数据模型与加密基础

- [ ] 1.1 新增 `Project` / `ProjectMember` / `ProjectSecret` 模型；`ModelConfig`/`Session` 从 `owner_id` 改为 `project_id`（FK→projects）；`SkillMeta` 保持不动（全局 dead code）
- [ ] 1.2 新增 Fernet 加密服务（`services/crypto` 或扩展 `secrets`），KEK 从 `PROJECT_SECRET_KEY` 读取，缺失 fail-fast
- [ ] 1.3 更新 `init_db` schema；默认模型 partial unique index 从 `owner_id` 迁移到 `project_id`

## 2. 项目级 RBAC 与项目 CRUD

- [ ] 2.1 实现 RBAC 依赖 `require_project_member(min_role)` / `require_project_owner`
- [ ] 2.2 项目 CRUD router（POST 创建/创建者自动 owner、GET 列表[owner 或 member]、PATCH 重命名、DELETE 硬删级联）
- [ ] 2.3 成员管理 router（owner 按用户名加成员、GET 成员列表、DELETE 移除成员、不存在用户名友好错误）

## 3. 项目秘钥库

- [ ] 3.1 `ProjectSecret` CRUD router（POST 密文保存、GET 掩码列表、DELETE）
- [ ] 3.2 `provider.py` 改为从 `ProjectSecret` 内存解密取 key（替换 `resolve_key` 全局 env 路径）

## 4. 资源重归属到项目路径

- [ ] 4.1 `ModelConfig` 重归属：router 迁到 `/api/projects/{pid}/configs`；`key_env` 改为引用 `ProjectSecret`；默认模型 per-project
- [ ] 4.2 `Session`/`Message` 重归属：router 迁到 `/api/projects/{pid}/sessions`
- [ ] 4.3 技能不重归属：`/api/skills` 保持全局共享（OQ1 决议撤回 per-project，`SkillMeta` 表为 dead code 不动）
- [ ] 4.4 移除旧用户级路径 `/api/configs`、`/api/sessions`（干净替换，无 shim）

## 5. 前端

- [ ] 5.1 项目 switcher 与项目 context（当前项目状态持久化）
- [ ] 5.2 项目管理页（创建/重命名/删除 + 成员管理 UI）
- [ ] 5.3 项目秘钥管理 UI（设置秘钥/掩码列表/删除）
- [ ] 5.4 `ConfigPage`/`ChatPage`/`SkillsPage` 按当前项目重归属
- [ ] 5.5 空项目引导（无项目时引导用户创建首个项目）

## 6. 测试与安全验收

- [ ] 6.1 RBAC 测试（非成员 403 / 跨项目 403 / member vs owner 权限边界）
- [ ] 6.2 秘钥库安全测试（密文落盘 grep 无明文 / KEK fail-fast / 掩码 / 内存解密不持久化）
- [ ] 6.3 资源隔离测试（per-project 列表 / 跨项目 403 / 默认模型 per-project 独立）
- [ ] 6.4 组合门禁 `scripts/build.sh`（后端 pytest + 前端 npm run build）通过
```

## openspec/changes/project-management/specs/model-configuration/spec.md

- Source: openspec/changes/project-management/specs/model-configuration/spec.md
- Lines: 1-35
- SHA256: 48f02bd4ce9d3d66534e54118f51094f6dba698b9f860b4151ee8ca11a00c62b

```md
## MODIFIED Requirements

### Requirement: 模型 Provider 配置管理
系统 SHALL 允许已认证用户在所属项目内配置 LLM provider（类型、base_url、模型名），持久化保存并重启后保留；每条配置 SHALL 归属一个项目（`project_id`），访问和管理遵循项目成员资格与角色（见 `project-management` 能力）；所有配置 API SHALL 强制 JWT 鉴权。默认配置 SHALL 以项目为作用域，不同项目的默认配置互相独立。

#### Scenario: 创建并保存配置（归属当前项目）
- **WHEN** 已登录的项目成员在配置页填写 provider 类型、base_url、模型名并保存
- **THEN** 系统持久化该配置（SQLite）且 `project_id` 绑定为当前项目，重启后配置仍在

#### Scenario: 设置默认配置（项目内独立）
- **WHEN** 某项目拥有多条配置时选择一条设为默认
- **THEN** 后续该项目的 skill 调用使用其默认配置对应的模型；另一项目的默认配置互不影响

#### Scenario: 未登录访问配置被拒
- **WHEN** 未携带有效 JWT 请求任意配置 API
- **THEN** 系统返回 401，不暴露任何配置数据

#### Scenario: 跨项目配置隔离
- **WHEN** 已认证用户请求查看或修改自己非成员资格项目的配置
- **THEN** 系统拒绝访问（403），不返回该项目配置数据

### Requirement: api_key 加密存储于项目秘钥库且全程掩码
系统 SHALL 将 api_key 以密文形式持久化在所属项目的加密秘钥库中（见 `project-secrets` 能力），运行时调用时在内存中解密，SHALL NOT 在任何持久化存储、日志或响应中以明文保存或返回 key；UI、API 响应、日志 SHALL 对 key 全程掩码（仅显末 4 位）。

#### Scenario: api_key 密文落盘
- **WHEN** 项目成员保存一个 provider 配置（含 api_key）
- **THEN** 持久化记录中只存密文（`ProjectSecret.encrypted_value`）与配置引用，不含明文 key

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key

#### Scenario: 调用时内存解密不持久化
- **WHEN** provider 发起调用需要 api_key
- **THEN** 系统在内存中从项目秘钥库解密喂给 SDK，解密值不写回任何持久存储
```

## openspec/changes/project-management/specs/project-management/spec.md

- Source: openspec/changes/project-management/specs/project-management/spec.md
- Lines: 1-62
- SHA256: 28ba291b5d312927167826127a10591946645fa2ff54b5c3cddc36dcec72b2f9

```md
## ADDED Requirements

### Requirement: 项目容器与生命周期
系统 SHALL 允许已认证用户手动创建项目（注册时不自动建默认项目），创建者 SHALL 自动成为该项目的 owner；系统 SHALL 提供项目列表（当前用户作为 owner 或 member 的所有项目）、重命名、删除；删除项目 SHALL 硬删除并级联删除其下所有会话、配置、秘钥与成员关系。

#### Scenario: 创建项目
- **WHEN** 已登录用户提交项目名称创建项目
- **THEN** 系统创建项目，创建者自动成为 owner，项目出现在其项目列表

#### Scenario: 列出我的项目
- **WHEN** 已登录用户请求项目列表
- **THEN** 系统返回其作为 owner 或 member 的所有项目

#### Scenario: 重命名项目
- **WHEN** 项目 owner 修改项目名称
- **THEN** 系统更新项目名称，member 无权重命名（403）

#### Scenario: 删除项目级联清理
- **WHEN** 项目 owner 删除项目
- **THEN** 系统硬删除项目及其所有会话、配置、秘钥、成员关系

#### Scenario: member 不可删除项目
- **WHEN** member 尝试删除项目
- **THEN** 系统拒绝（403）

### Requirement: 项目成员与角色
系统 SHALL 以两级角色管理项目成员：owner（全权）与 member（使用资源）；owner SHALL 能按用户名添加成员；非 owner SHALL 不可管理成员。

#### Scenario: 创建者自动为 owner
- **WHEN** 用户创建项目
- **THEN** 该用户在该项目中角色为 owner

#### Scenario: owner 按用户名加成员
- **WHEN** 项目 owner 提交一个已注册用户名添加为成员
- **THEN** 该用户成为该项目 member，可访问该项目资源

#### Scenario: 添加不存在用户名被拒
- **WHEN** owner 提交一个不存在的用户名添加成员
- **THEN** 系统返回友好错误，不创建成员关系

#### Scenario: owner 移除成员
- **WHEN** owner 移除某成员
- **THEN** 该用户不再是项目成员，失去访问权

### Requirement: 项目级访问控制
系统 SHALL 对每个项目级资源 API 强制校验请求者的项目成员资格与角色；非成员请求 SHALL 被拒绝（403）且不泄露资源存在性（不区分「项目不存在」与「无权限」）；member SHALL 可使用项目资源（建会话、跑、改配置）但不可执行 owner 专属操作。

#### Scenario: 非成员访问被拒不泄露存在性
- **WHEN** 已认证用户请求其非成员资格项目的任意资源
- **THEN** 系统返回 403，不返回该项目任何数据

#### Scenario: 跨项目访问被拒
- **WHEN** 项目 A 的成员请求访问项目 B（非成员）的资源
- **THEN** 系统拒绝（403）

#### Scenario: member 使用项目资源
- **WHEN** member 在其成员资格项目内创建会话或修改配置
- **THEN** 系统允许操作，资源归属该项目

#### Scenario: 无 JWT 访问项目 API 被拒
- **WHEN** 未携带有效 JWT 请求任意项目级 API
- **THEN** 系统返回 401
```

## openspec/changes/project-management/specs/project-secrets/spec.md

- Source: openspec/changes/project-management/specs/project-secrets/spec.md
- Lines: 1-31
- SHA256: ca688e7d89118105b7b6f5ed74d44dae1107c18b68604d820a058ec9a5518ccb

```md
## ADDED Requirements

### Requirement: 项目秘钥加密存储
系统 SHALL 为每个项目维护加密秘钥库，api_key SHALL 以 Fernet 对称认证加密后的密文持久化（`ProjectSecret.encrypted_value`），SHALL NOT 在任何持久化存储中保存明文 key；加密主密钥（KEK）SHALL 从环境变量读取，缺失时启动 SHALL fail-fast。

#### Scenario: 秘钥密文落盘
- **WHEN** 项目成员为项目保存一个 api_key
- **THEN** 持久化记录只存密文，不含明文 key

#### Scenario: KEK 缺失启动失败
- **WHEN** 服务启动时加密主密钥环境变量未配置
- **THEN** 启动 fail-fast 报错（与 JWT_SECRET 同模式），不进入运行态

#### Scenario: 永不落盘明文
- **WHEN** 任意时刻检查持久化存储
- **THEN** 不存在任何明文 api_key

### Requirement: 秘钥掩码可见与调用时内存解密
系统 SHALL 在 UI、API 响应、日志中对秘钥全程掩码（仅显末 4 位），成员 SHALL 只见掩码不可见明文；系统 SHALL 仅在 provider 调用时于内存中解密，SHALL NOT 将解密值持久化或返回给客户端。

#### Scenario: 成员只见掩码
- **WHEN** 项目成员查看项目秘钥列表
- **THEN** 系统仅返回掩码（如 ****1234），不返回明文

#### Scenario: 调用时内存解密
- **WHEN** provider 发起 LLM 调用需要 api_key
- **THEN** 系统在内存中解密对应 `ProjectSecret` 喂给 SDK，解密值不写回持久存储

#### Scenario: 解密值不外泄
- **WHEN** 任意 API 响应或日志涉及秘钥
- **THEN** 不出现明文 api_key，仅掩码或密文
```

## openspec/changes/project-management/specs/user-authentication/spec.md

- Source: openspec/changes/project-management/specs/user-authentication/spec.md
- Lines: 1-16
- SHA256: dd2fe1a80a851b4c8849472bcb6f94b33dea8998fb83764658cd86bbbf4fa16b

```md
## MODIFIED Requirements

### Requirement: 用户间数据隔离
系统 SHALL 将模型配置、会话、消息等资源归属到项目（`project_id`），访问与操作遵循项目成员资格与角色（见 `project-management` 能力）：项目成员可访问和操作所属项目的资源；非该项目成员的已认证用户 SHALL 被拒绝（403）且 SHALL NOT 泄露资源存在性。

#### Scenario: 列表仅返回成员资格项目的资源
- **WHEN** 已登录用户请求列表类资源（如 `GET /api/projects/{pid}/sessions`）
- **THEN** 仅当其为该项目成员时返回该项目资源；非成员返回 403

#### Scenario: 跨项目直接访问被拒
- **WHEN** 已认证用户请求访问或修改非自己成员资格项目的资源（如另一项目某会话的 id）
- **THEN** 系统拒绝访问（返回 403），不返回该项目资源数据

#### Scenario: 创建资源归属指定项目
- **WHEN** 已登录的项目成员创建会话或模型配置
- **THEN** 新资源的 `project_id` 绑定为路径中的当前项目
```

