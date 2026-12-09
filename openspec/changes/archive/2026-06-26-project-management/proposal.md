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
