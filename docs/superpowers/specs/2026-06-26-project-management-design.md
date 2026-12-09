---
comet_change: project-management
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-26-project-management
status: final
---

# 技术设计 — project-management

> 本文档是 HOW（实现方案）。WHAT（能力需求与验收场景）的权威源是 OpenSpec delta spec：
> - `openspec/changes/project-management/specs/project-management/spec.md`（ADDED）
> - `openspec/changes/project-management/specs/project-secrets/spec.md`（ADDED）
> - `openspec/changes/project-management/specs/model-configuration/spec.md`（MODIFIED）
> - `openspec/changes/project-management/specs/user-authentication/spec.md`（MODIFIED）
>
> 本文不重复需求，仅描述实现方案、数据流、加密与 RBAC 细节、错误处理、测试策略，以及对 delta spec 的补充。

## 1. 设计结论总览

在认证 change（user-authentication，已归档）建立的「用户 + 按 `owner_id` 扁平隔离」基础上，引入 `Project` 资源容器、两级 Owner/Member 团队成员模型、项目级 RBAC，以及**项目级加密秘钥库（Fernet 信封加密）**——彻底解决 `key_env` 多用户 BYOK 隔离遗留（所有用户引用同一 `key_env` 时从全局 `os.environ` 拿到 operator 的同一把 key）。资源（ModelConfig/Session）从 per-user 迁到 per-project。

brainstorming 阶段对 `design.md` 的 **D8 做了关键修订**，并逐一决议 4 个 Open Questions：

| 原决策 / 问题 | 决议 | 原因 |
|--------|------|------|
| D8：技能 per-project | **撤回，技能保持 workspace 级全局** | 探查确认 `SkillMeta` 表是 dead code——技能列表来自文件系统扫描 `workspace/skills/*/SKILL.md`（`skill_engine.discover_skills`），不经 DB。技能是全局能力定义，非项目数据。`/api/skills` 路径不变。**真正 per-project 的资源是 configs/sessions/secrets**。 |
| OQ2 `key_ref` 形式 | **FK `secret_id`→`ProjectSecret.id`** | nullable（本地无 key 部署可空）；`ON DELETE RESTRICT` + 友好错误防静默失效。`name` 仍作项目内人类可读标识，`UNIQUE(project_id, name)`。 |
| OQ3 KEK 与 Fernet | **`PROJECT_SECRET_KEY` env + Fernet** | 沿用 `jwt_secret` 的 `Field(..., validation_alias=...)` fail-fast 模式；KEK 需 32 字节 url-safe base64；轮换/丢失=秘钥不可解（原型接受，文档标注）。 |
| OQ4 注册后无项目引导 | **空状态引导页阻断** | 注册不自动建项目（D7）；首次进入若无项目，全屏「创建首个项目」引导阻断其余操作；当前项目 id 持久化到 localStorage。 |

> D8 修订已通过 Spec Patch 回写：删除 `skill-management` delta spec（该 capability 不再 Modified），同步更新 `design.md` D8、`proposal.md` Capabilities/Impact、`tasks.md` 1.1 与 4.3。`openspec validate project-management --strict` 通过。

## 2. 模块地图

```
backend/app/
├── db/models.py          # +Project +ProjectMember +ProjectSecret；ModelConfig/Session: owner_id→project_id
├── db/session.py         # init_db() 不变（drop_all+create_all，cascade 靠 FK ondelete）
├── config.py             # +project_secret_key: str = Field(..., validation_alias="PROJECT_SECRET_KEY")  fail-fast
├── deps.py               # +require_project_member / require_project_owner（泛化现有 owner 过滤）
├── services/
│   ├── crypto.py         # 新增：Fernet 信封加密（KEK ← settings.project_secret_key）
│   ├── secrets.py        # 保留 mask_key；resolve_key 仅保留给无 key 路径/废弃，不再用于 provider
│   └── provider.py       # _ensure() 改为：secret_id→内存解密→喂 SDK
├── routers/
│   ├── projects.py       # 新增：/api/projects, /api/projects/{pid}, .../members
│   ├── secrets.py        # 新增：/api/projects/{pid}/secrets
│   ├── configs.py        # 迁到 /api/projects/{pid}/configs（重归属 + secret 引用）
│   ├── sessions.py       # 迁到 /api/projects/{pid}/sessions（重归属）
│   └── skills.py         # 不变（全局）
└── main.py               # include 新 routers

frontend/src/
├── context/ProjectContext.jsx   # 新增：当前项目 id（localStorage 持久化）+ 项目 switcher 数据
├── components/ProjectSwitcher.jsx / EmptyProjectGuide.jsx / ProtectedRoute（扩展）
├── pages/ProjectsPage.jsx       # 新增：项目 CRUD + 成员管理 + 秘钥管理
├── pages/ConfigPage.jsx / ChatPage.jsx   # 按当前 project_id 重归属
├── pages/SkillsPage.jsx         # 不变（全局）
└── api.js                       # 端点迁到 /api/projects/{pid}/...；skills 不变
```

## 3. 数据模型

```python
class Project(Base):
    __tablename__ = "projects"
    id:            Mapped[int] = mapped_column(primary_key=True)
    name:          Mapped[str] = mapped_column(String(120), nullable=False)
    owner_id:      Mapped[int] = mapped_column(FK("users.id"), nullable=False)
    created_at:    Mapped[datetime] = mapped_column(server_default=func.now())

class ProjectMember(Base):
    __tablename__ = "project_members"
    project_id:    Mapped[int] = mapped_column(FK("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id:       Mapped[int] = mapped_column(FK("users.id", ondelete="CASCADE"), primary_key=True)
    role:          Mapped[str] = mapped_column(String(16), nullable=False)   # "owner" | "member"
    joined_at:     Mapped[datetime] = mapped_column(server_default=func.now())
    __table_args__ = (CheckConstraint("role IN ('owner','member')", "ck_member_role"),)

class ProjectSecret(Base):
    __tablename__ = "project_secrets"
    id:              Mapped[int] = mapped_column(primary_key=True)
    project_id:      Mapped[int] = mapped_column(FK("projects.id", ondelete="CASCADE"), nullable=False)
    name:            Mapped[str] = mapped_column(String(120), nullable=False)        # 项目内人类可读标识
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)               # Fernet token（密文）
    created_at:      Mapped[datetime] = mapped_column(server_default=func.now())
    __table_args__ = (UniqueConstraint("project_id", "name", "ux_secret_name_per_project"),)

# 既有表改造
class ModelConfig(Base):
    # owner_id  →  project_id: Mapped[int] = mapped_column(FK("projects.id", ondelete="CASCADE"), nullable=False)
    # key_env   →  移除
    # 新增 secret_id: Mapped[int|None] = mapped_column(FK("project_secrets.id", ondelete="RESTRICT"), nullable=True)
    # is_default/provider/base_url/model/created_at  不变
    __table_args__ = (
        # 默认模型 partial unique index 从 owner_id 迁到 project_id
        Index("ux_model_configs_default_per_project", "project_id",
              sqlite_where=text("is_default = 1")),
    )

class Session(Base):
    # owner_id → project_id: Mapped[int] = mapped_column(FK("projects.id", ondelete="CASCADE"), nullable=False)
    # title/created_at 不变

class Message(Base):   # 不变（session_id→sessions cascade）
    ...

class SkillMeta(Base): # 不变（dead code，保持全局；本次不动）
    ...
```

**关键约束**：
- 删除 `Project` 级联（`ondelete=CASCADE`）清理 `project_members` / `project_secrets` / `model_configs` / `sessions`（→`messages` 再级联）。AItesthub 用 aiosqlite，SQLite 需 `PRAGMA foreign_keys=ON` 才执行 ondelete；为稳妥，删项目时**应用层显式级联删除**兜底，不 solely 依赖 pragma。
- `ModelConfig.secret_id` 用 `ondelete=RESTRICT`：删被 config 引用的秘钥时 DB 阻止，应用层捕获 `IntegrityError` 返回友好错误「秘钥正被配置引用，请先解绑」，避免静默失效。
- 默认模型 per-project：partial unique index 保证每个项目至多一条 `is_default=1`。

## 4. 加密设计（Fernet 信封加密）

**KEK（Key Encryption Key）**：
```python
# config.py
project_secret_key: str = Field(..., validation_alias="PROJECT_SECRET_KEY")
```
沿用 `jwt_secret` 的 fail-fast 模式：缺 env 即 `ValidationError` 启动失败（与 `project-secrets` spec「KEK 缺失启动失败」场景对齐）。KEK 须是 32 字节 url-safe base64 字符串（`Fernet.generate_key()` 产物）。

**加密服务** `services/crypto.py`：
```python
from cryptography.fernet import Fernet
from app.config import settings

_fernet: Fernet | None = None
def _client() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(settings.project_secret_key.encode())   # settings 已在启动时校验存在
    return _fernet

def encrypt_secret(plaintext: str) -> str:   # → Fernet token 字符串（密文），落盘
    return _client().encrypt(plaintext.encode()).decode()

def decrypt_secret(token: str) -> str:       # → 明文，仅内存瞬时使用，不持久化
    return _client().decrypt(token.encode()).decode()
```

**不变量映射**：
- 「api_key 永不落盘明文」→ 落盘的是 Fernet **密文**（`ProjectSecret.encrypted_value`），密文≠明文，兼容认证 change 立下的基线。
- 「全程掩码」→ `mask_key()`（末 4 位）不变；`ModelConfig.masked_key()` 改为：有 `secret_id` 时**内存解密后** `mask_key`（不落盘），否则返回 `"<unset>"`。
- 「调用时内存解密不持久化」→ 见 §6 provider 路径，解密值只作 SDK 入参，绝不写回 DB/日志/响应。
- KEK 单点：缺失 fail-fast；轮换/丢失=历史密文不可解（原型阶段可接受，README/Design Doc 标注「KEK 不可丢，丢失则所有项目秘钥不可解」）。

## 5. RBAC 设计

泛化认证 change 现有的 owner 过滤口径（`repo.get_*(db, id, current_user.id)` 找不到→403「禁止访问」，不泄露存在性）为项目级依赖，放在 `app/deps.py`：

```python
async def require_project_member(
    pid: int, db: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    min_role: str = "member",
) -> tuple[Project, ProjectMember]:
    m = await repo.get_member(db, pid, current_user.id)
    if m is None or _role_rank(m.role) < _role_rank(min_role):
        raise HTTPException(403, "禁止访问")   # 统一 403：成员不存在 / 权限不足 / 项目不存在 均不可区分
    project = await repo.get_project(db, pid)
    return project, m   # project 可能 None（已被并发删除）→ 路由内再 403

async def require_project_owner(pid, db, current_user) -> tuple[Project, ProjectMember]:
    return await require_project_member(pid, db, current_user, min_role="owner")
```

**抗枚举**：非成员、跨项目、项目不存在一律 `403 "禁止访问"`，响应体不可区分——与 `user-authentication` spec「跨项目访问被拒 / 非成员访问被拒不泄露存在性」场景一致。

**权限矩阵**：

| 操作 | member | owner |
|------|:---:|:---:|
| 列出/查看项目资源（configs/sessions/secrets 掩码） | ✅ | ✅ |
| 建 session / 跑 / 改 config / 用 secret 调用 | ✅ | ✅ |
| 设置默认模型 | ✅ | ✅ |
| 创建/重命名/删除项目 | ❌ 403 | ✅ |
| 管理成员（加/删） | ❌ 403 | ✅ |
| 保存/删除项目秘钥 | ✅*（见下） | ✅ |

\* 秘钥写操作：member 可保存/删除（用资源范畴），但实际策略可收紧为 owner-only；本设计按 spec「项目成员为项目保存 api_key」允许 member 保存。删除被引用秘钥受 RESTRICT 约束。

## 6. Provider BYOK 解密路径

改造 `services/provider.py` 的 `_OpenAICompatClient._ensure` / `_AnthropicClient._ensure`（当前 `api_key=resolve_key(self.config.key_env)`）：

```python
def _ensure(self):
    if self._client is None:
        cfg = self.config
        if cfg.secret_id is None:
            raise ProviderError("未配置 api_key（请先在项目秘钥库设置秘钥）")
        secret = ...  # 加载 ProjectSecret，校验 secret.project_id == cfg.project_id（防跨项目引用）
        api_key = decrypt_secret(secret.encrypted_value)   # 仅内存
        try:
            self._client = AsyncOpenAI(api_key=api_key, base_url=cfg.base_url or None)
        finally:
            del api_key   # 尽早释放；不持久化、不返回
```

- `secret_id is None` → `ProviderError`（友好，引导用户去秘钥库配置），对应本地无 key 部署。
- 加载 `ProjectSecret` 时校验 `secret.project_id == cfg.project_id`，杜绝配置跨项目引用他人秘钥。
- 解密值只作 SDK 入参，函数结束即不可达；不入日志、不入响应、不写 DB。
- `ModelConfig.masked_key()`：`secret_id` 存在→`mask_key(decrypt_secret(...))`（内存）；否则 `"<unset>"`。掩码结果可安全返回前端/日志。

`resolve_key(key_env)` 全局 env 路径**从 provider 移除**；`secrets.py` 仅保留 `mask_key` 与 `SecretKeyError`。

## 7. API 设计（routers）

干净替换（DB wipe + 前端小，无 shim）。

**`/api/projects`**（projects.py）
- `POST /api/projects` — 创建项目，创建者自动 owner（同事务插 Project + ProjectMember role=owner）
- `GET /api/projects` — 我的项目列表（owner 或 member，`UNION`/`distinct join`）

**`/api/projects/{pid}`**
- `GET` — 项目详情（owner/member）
- `PATCH` — 重命名（owner，member→403）
- `DELETE` — 硬删级联（owner；member→403；应用层显式删 members/secrets/configs/sessions 兜底）

**`/api/projects/{pid}/members`**
- `POST {username}` — owner 按用户名加成员：解析 `User`（不存在→友好错误「用户不存在」，不创建）；已成员→幂等或友好提示；插入 role=member
- `GET` — 成员列表（含 role）
- `DELETE /{user_id}` — owner 移除成员；不可移除最后一个 owner（防项目无主，可选守卫）

**`/api/projects/{pid}/secrets`**（secrets.py）
- `POST {name, value}` — 加密保存：`encrypted_value = encrypt_secret(value)`；`UNIQUE(project_id,name)` 冲突→友好错误「秘钥名已存在」
- `GET` — 掩码列表：返回 `{id, name, masked}`，`masked = mask_key(decrypt_secret(encrypted_value))`
- `DELETE /{name|id}` — 删除；被 config 引用→捕获 RESTRICT `IntegrityError`→「秘钥正被配置引用，请先解绑」

**`/api/projects/{pid}/configs`**（configs.py 迁移）
- CRUD + `/default`（per-project partial unique）+ `/test`（用 §6 解密路径测连通）
- `POST/PATCH` 接收 `secret_id`（或 secret `name`→解析 id）而非 `key_env`

**`/api/projects/{pid}/sessions`**（sessions.py 迁移）
- CRUD + `/chat` + `/messages` + `/upload`，资源 `project_id` 绑定路径项目

**`/api/skills`** — **不变**（全局，OQ1 决议）

移除旧 `/api/configs`、`/api/sessions` 用户级路径（干净替换）。

## 8. 前端设计

- **ProjectContext**（`context/ProjectContext.jsx`）：当前 `projectId`，持久化 localStorage key `aitesthub.projectId`；提供 `useProject()`；应用启动时校验该 id 仍属于当前用户的成员资格项目，失效则回退到列表第一个或空状态。
- **ProjectSwitcher**（navbar）：下拉切换当前项目；选择后写 localStorage 并刷新依赖页面。
- **EmptyProjectGuide**：当用户无任何项目时，全屏引导「创建首个项目」阻断其余操作（OQ4）；创建后自动选中并进入。
- **ProjectsPage**（`/projects`）：项目列表 + 创建/重命名/删除；项目设置区含成员管理（按用户名加/删）与秘钥管理（设置/掩码列表/删除，删除被引用时显示友好错误）。
- **ConfigPage / ChatPage**：所有请求带当前 `projectId` 走 `/api/projects/{pid}/configs|sessions`；无项目时被 EmptyProjectGuide 阻断。
- **SkillsPage**：不变（`/api/skills` 全局）。
- **api.js**：`/configs`、`/sessions` 端点签名改为接收 `projectId` 拼 `/api/projects/${pid}/...`；`/skills` 不变；401→`/login` 跳转不变（cookie 由后端管理）。

## 9. 安全分析（不变量 → 实现）

| 不变量 | 实现 |
|--------|------|
| api_key 永不落盘明文 | 落盘 Fernet 密文（§4）；密文≠明文 |
| 全程掩码（末 4 位） | `mask_key`；`masked_key()` 内存解密后掩码（§6） |
| 调用时内存解密不持久化 | provider `_ensure` 仅内存，`finally` 释放，不入日志/响应/DB（§6） |
| KEK 缺失 fail-fast | `Field(..., validation_alias="PROJECT_SECRET_KEY")` 启动报错（§4） |
| 资源隔离 + 抗枚举 | `require_project_member/owner` 统一 403「禁止访问」，不区分存在性（§5） |
| 路径穿越 / 无 exec | 不变（沿用认证 change：写入沙箱校验 `../`、绝对路径；无 exec/shell） |
| 密码 bcrypt / JWT httpOnly cookie | 不变（认证 change 已建立） |

## 10. Spec Patch（已应用）

- **删除** `specs/skill-management/spec.md`（D8 撤回 per-project；该 capability 不再 Modified）。
- **`design.md` D8**：改为「技能保持 workspace 级全局，不 per-project」；Open Questions 标注 4 项已决议。
- **`proposal.md`**：Capabilities 移除 skill-management；What Changes / Impact 清理 per-project 技能表述。
- **`tasks.md`**：1.1 移除 SkillMeta 重归属；4.3 改为「技能不重归属，保持 `/api/skills` 全局」。
- `openspec validate project-management --strict` 通过。

## 11. 测试策略

- **RBAC**：非成员 403 / 跨项目 403 / member vs owner 边界 / 项目不存在 403（抗枚举：与存在但无权限不可区分）。
- **秘钥库安全**：密文落盘 `grep` 无明文 / KEK 缺失启动 fail-fast / 掩码末 4 位 / 内存解密不持久化（provider 调用后 DB 无明文）/ FK RESTRICT 删被引用秘钥报友好错误。
- **资源隔离**：per-project 列表只返回成员资格项目 / 跨项目 403 / 默认模型 per-project 独立 / 创建资源 `project_id` 绑定路径项目 / 删项目级联清理。
- **加密**：encrypt→decrypt 往返一致 / 不同项目秘钥互不可解（同 KEK 但密文独立）/ 秘钥名项目内唯一。
- **provider BYOK**：`secret_id=None`→ProviderError / 正常解密喂 SDK / 跨项目 secret 引用被拒。
- **组合门禁**：`bash scripts/build.sh`（后端 pytest + 前端 `npm run build`）通过。

## 12. 风险与取舍

- **KEK 单点**：缺失 fail-fast；轮换/丢失=秘钥不可解。原型接受，文档/README 标注「KEK 不可丢」。
- **FK secret_id RESTRICT**：删被引用秘钥报错（防静默失效）；UX 需「先解绑 config 再删秘钥」。
- **硬删级联**：删项目级联删 sessions/configs/secrets/members（FK cascade + 应用层兜底，因 SQLite `PRAGMA foreign_keys` 需显式开启）。
- **BREAKING API**：前端同步改造；DB wipe 无数据兼容负担。
- **技能保持全局**：撤回 per-project，避免对 dead-code `SkillMeta` 过度设计（YAGNI）。

## 13. 非目标

- 邀请令牌 / 申请审批子系统（owner 直接按用户名加成员）。
- Viewer / 自定义角色 / 细粒度逐权限 RBAC（两级够用）。
- 软删除 / 归档恢复 / 项目间资源迁移。
- KEK 轮换工具、每用户独立 key 库（团队「用谁的 key」语义复杂，YAGNI）。
- 工作流编排（第 3 change `workflow-orchestration`）、生产数据迁移。
