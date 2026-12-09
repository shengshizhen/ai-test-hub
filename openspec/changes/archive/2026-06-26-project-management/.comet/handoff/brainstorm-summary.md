# Brainstorm Summary

- Change: project-management
- Date: 2026-06-26
- 阶段: comet-design / brainstorming（方案已成形，待 Step 1c 用户确认）

## 探索发现（基于真实代码，非记忆）

1. **SkillMeta 表当前是 dead code**：`routers/skills.py` 的 `list_skills` / `get_skill` 直接调 `skill_engine.discover_skills(skills_dir)` 扫描文件系统（`workspace/skills/*/SKILL.md`），**不查 `SkillMeta` 表**。技能真实来源 = 全局文件系统，所有用户共享同一套技能定义。
2. **BYOK 问题根源确认**：`provider.py` 的 `_OpenAICompatClient._ensure` / `_AnthropicClient._ensure` 调 `resolve_key(self.config.key_env)`，从全局 `os.environ` 取 key。`ModelConfig.key_env` 只存环境变量名。多用户引用同一 `key_env` → 拿到 operator 配的同一把 key。
3. **掩码现状**：`ModelConfig.masked_key()` 也是从 `os.environ.get(self.key_env)` 取再 `mask_key()`。改成秘钥库后，掩码需从解密值算（但仍不落盘明文）。
4. **默认模型 partial unique index**：`ux_model_configs_default_per_owner` on `owner_id` where `is_default=1`。迁移到 per-project = 改 index 列为 `project_id`。
5. **init_db**：每次 startup `drop_all` + `create_all`（原型无迁移负担）。
6. **RBAC 现有口径**：`configs.py` / `sessions.py` 用 `repo.get_*(db, id, current_user.id)` 过滤 owner_id，找不到→`403 "禁止访问"`（不泄露存在性）。这套口径将泛化为 `require_project_member`。
7. **前端 api.js**：`/configs`、`/sessions`、`/skills` 用户级路径；401 自动跳 `/login`（cookie 由后端管理）。

## 9 个高层决策（open 阶段已锁定 D1-D9，见 design.md）

## 已确认的 Open Questions

### OQ1: SkillMeta per-project 语义 ✅ 撤回 per-project
技能是 workspace 级全局能力定义，**撤回** open 阶段的 per-project 化。`/api/skills` 保留全局路径；configs/sessions/secrets 才是 per-project 资源。详见 Spec Patch。

### OQ2: ModelConfig.key_ref 形式 ✅ FK secret_id
`ModelConfig.secret_id → ProjectSecret.id`（nullable，本地部署可无 key）；删除被引用秘钥 `ON DELETE RESTRICT` + 友好错误（"秘钥正被配置引用，请先解绑"）防静默失效；`name` 仍作项目内人类可读标识，`UNIQUE(project_id, name)`。

### OQ3: KEK env 名 + Fernet 细节 ✅ PROJECT_SECRET_KEY + Fernet
env 名 `PROJECT_SECRET_KEY`，沿用 `jwt_secret` 的 `Field(..., validation_alias)` fail-fast 模式（缺失启动报错）；`cryptography.fernet.Fernet` 对称认证加密；KEK 需 32 字节 url-safe base64；KEK 轮换/丢失=秘钥不可解（原型接受，文档标注）。

### OQ4: 注册后无项目的前端引导 ✅ 空状态引导页阻断
注册不自动建项目（D7）；首次进入应用若无项目，显示"创建首个项目"全屏引导页，阻断其余操作直到建项目；当前项目状态持久化（localStorage）跨刷新保留。

## 确认的技术方案

### 数据模型
```
Project(id, name, owner_id→users, created_at)
ProjectMember(project_id→projects, user_id→users, role, joined_at)  # role∈{owner,member}, PK(project_id,user_id)
ProjectSecret(id, project_id→projects, name, encrypted_value, created_at)  # UNIQUE(project_id,name)

ModelConfig: owner_id → project_id (FK→projects)
  + secret_id → project_secrets.id (nullable, ON DELETE RESTRICT)
  - key_env (移除)
  index: ux_model_configs_default_per_project on project_id where is_default=1
Session: owner_id → project_id (FK→projects)
Message: 不变（session_id→sessions, cascade）
SkillMeta: 保持全局（dead code，不 per-project）
```

### 加密服务（扩展 services/secrets.py 或新增 services/crypto.py）
- KEK ← `os.environ["PROJECT_SECRET_KEY"]`，启动 fail-fast（Settings Field 必填，缺即 raise）
- `Fernet(kek)`：`encrypt(plaintext)→token`、`decrypt(token)→plaintext`
- `mask_key` 不变（末 4 位）
- ProjectSecret.encrypted_value 存 Fernet token（密文落盘，非明文）

### RBAC 依赖（app/deps 或 app/rbac.py）
- `require_project_member(pid, min_role="member")`：查 ProjectMember(pid, current_user.id)；不存在成员关系→403 "禁止访问"（统一 403，项目不存在也不泄露）；返回 (project, membership)
- `require_project_owner(pid)`：成员关系 + role==owner，否则 403
- 沿用认证 change 抗枚举口径

### provider 改造
- `_ensure()`：若 `secret_id is None`→`ProviderError("未配置 api_key")`；否则加载 ProjectSecret（校验 project_id 一致），`api_key = decrypt(encrypted_value)`（仅内存），喂给 AsyncOpenAI/AsyncAnthropic；不持久化、不返回
- `masked_key()`：`secret_id` 存在则内存解密 + `mask_key`（不落盘）；否则 `"<unset>"`

### Routers
- `/api/projects`：POST（创建者 owner）/ GET（我的项目列表[owner 或 member]）
- `/api/projects/{pid}`：PATCH 重命名[owner] / DELETE 硬删级联[owner]
- `/api/projects/{pid}/members`：POST owner 按用户名加 / GET 列表 / DELETE 移除[owner]
- `/api/projects/{pid}/secrets`：POST 密文保存 / GET 掩码列表 / DELETE[member]
- `/api/projects/{pid}/configs`：CRUD + `/default` + `/test`（重归属）
- `/api/projects/{pid}/sessions`：CRUD + `/chat` + `/messages` + `/upload`（重归属）
- `/api/skills`：**全局不变**（OQ1 撤回，不重归属）
- 移除旧 `/api/configs`、`/api/sessions`（干净替换，无 shim）

### 前端
- ProjectContext（当前项目 id，localStorage 持久化）+ navbar 项目 switcher
- 项目管理页 `/projects`（CRUD + 成员 + 秘钥）
- 空状态引导（无项目阻断，创建首个项目）
- ConfigPage/ChatPage 按当前项目重归属；SkillsPage 不变（全局）

## 关键取舍与风险

- **KEK 单点**：缺失 fail-fast；轮换/丢失=秘钥不可解（原型接受，文档标注 KEK 不可丢）
- **FK secret_id RESTRICT**：删被引用秘钥报错（防静默失效）；UX 需"先解绑 config 再删秘钥"
- **硬删级联**：删项目级联删 sessions/configs/secrets/members（DB cascade + 应用层兜底）
- **BREAKING API**：前端同步改造；DB wipe 无数据兼容负担
- **技能保持全局**：撤回 per-project，需 Spec Patch（撤回 skill-management MODIFIED）

## 测试策略

- **RBAC**：非成员 403 / 跨项目 403 / member vs owner 边界 / 不存在项目 403（抗枚举，与存在但无权限不可区分）
- **秘钥库安全**：密文落盘 `grep` 无明文 / KEK 缺失 fail-fast / 掩码（末 4 位）/ 内存解密不持久化 / FK RESTRICT 删被引用秘钥报错
- **资源隔离**：per-project 列表只返回成员资格项目 / 跨项目 403 / 默认模型 per-project 独立 / 创建资源 project_id 绑定路径项目
- **加密**：encrypt→decrypt 往返一致 / 不同项目秘钥互不可解 / 秘钥名项目内唯一
- **组合门禁**：`scripts/build.sh`（后端 pytest + 前端 npm run build）通过

## Spec Patch

- **撤回 `specs/skill-management/spec.md` 的 MODIFIED**：技能不 per-project，恢复全局共享。Capabilities 的 skill-management 从 Modified 移除（删该 delta spec 文件）。
- **tasks.md 4.3 调整**：原"SkillMeta 重归属到 `/api/projects/{pid}/skills`" → "技能不重归属，保持 `/api/skills` 全局"。
- **design.md D8 更新**："技能保持 workspace 级全局共享，不 per-project；configs/sessions/secrets 才是 per-project 资源"。
- **tasks.md 任务数变化**：4.3 简化（不重归属），可能并入 4.4 或保留为"确认 /api/skills 全局不变"轻量项；不影响其他任务。
