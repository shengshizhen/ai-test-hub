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
