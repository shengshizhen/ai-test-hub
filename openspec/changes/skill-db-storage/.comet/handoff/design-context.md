# Comet Design Handoff

- Change: skill-db-storage
- Phase: design
- Mode: compact
- Context hash: 35d875fe608bf049ebb47332e51823501c167427c6df413b2388e69a750a1c6a

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/skill-db-storage/proposal.md

- Source: openspec/changes/skill-db-storage/proposal.md
- Lines: 1-34
- SHA256: c23178340608860045a1f8ceca199ee10d7044b37dc58160de8eb640a5fbe442

```md
# proposal.md — skill-db-storage

## 问题背景

当前技能管理完全依赖文件系统：列表通过扫描 `workspace/skills/*/SKILL.md` 发现，删除直接删目录，启用/禁用通过重命名文件实现（SKILL.md ↔ SKILL.md.disabled）。这种方式缺乏灵活性——无法记录额外元数据（类型、调用方式）、不支持逻辑删除、列表查询效率低。

## 目标

将技能数据存储从纯文件系统改为数据库 + 文件双轨：
- 新建 `Skill` 数据库表，记录 name、description、type、invoke_method、enabled、deleted_at 等字段
- 列表接口改为读取数据库
- 删除改为逻辑删除（`deleted_at` 软删）
- 启用/禁用使用 `enabled` 字段
- 新增 `type`（自定义/系统/内置）和 `invoke_method`（command/tool）字段
- 已有 API 接口格式保持不变

## 范围

**包含：**
- 新增 Skill 数据库模型（SQLAlchemy）
- 新增数据库迁移
- 修改 `skills.py` 路由：列表读 DB + 逻辑删除 + enabled 字段
- 启动时自动同步文件系统中的技能到数据库（seed）
- 创建/更新技能同时落盘文件 + 写 DB

**不包含：**
- 不改变 SKILL.md 文件格式
- 不改变前端 UI（接口返回格式不变）
- 不改变 skill_engine 的发现/解析逻辑

## 非目标

- 不改变 workspace-git-sync 等已有技能的执行方式
- 不改变 AgentCore 调用技能的逻辑
```

## openspec/changes/skill-db-storage/design.md

- Source: openspec/changes/skill-db-storage/design.md
- Lines: 1-77
- SHA256: d572cecc95fffbb27ff1a03e74db91170f8c5fe6ea2e3aad97315857a2bbdc53

```md
# design.md — skill-db-storage

## 数据库模型

```python
class Skill(Base):
    """技能数据库表。SKILL.md 文件仍是事实源，DB 做索引和元数据。"""
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(512), default="")
    type: Mapped[str] = mapped_column(String(32), default="custom")   # custom / system / builtin
    invoke_method: Mapped[str] = mapped_column(String(32), default="command")  # command / tool
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())
```

## 数据流

### 启动同步（Seed）

应用启动时扫描 `workspace/skills/*/SKILL.md`：
- DB 已有的技能跳过（以 name 为键）
- 新增的写入 DB（name、description 从 SKILL.md 解析）
- 文件已删除但 DB 仍存在的 → 标记 enabled=false（不物理删除）

### 列表（GET /api/skills）

```python
skills = db.query(Skill).filter(Skill.deleted_at.is_(None)).all()
```

返回格式与原来一致：`[{name, description, prompt_version, valid, error}]`

### 创建（POST /api/skills）

```python
# 1. 落盘 SKILL.md 到 workspace/skills/<name>/
# 2. 写入 DB Skill 记录
```

### 更新（PUT /api/skills/{name}）

```python
# 1. 覆写 SKILL.md
# 2. 更新 DB 记录（description、prompt_version 等）
```

### 删除（DELETE /api/skills/{name}）

```python
# 逻辑删除：设置 deleted_at，不删文件
skill.deleted_at = func.now()
```

### 启用/禁用（POST /api/skills/{name}/toggle）

```python
# 翻转 enabled 字段，不再重命名文件
skill.enabled = not skill.enabled
# 同时重命名 SKILL.md ↔ SKILL.md.disabled（保持文件系统状态一致）
```

## 接口兼容

所有 API 返回值格式不变，保持 `SkillSummary` / `SkillDetail` 结构。`discover_skills()` 仍然扫描文件系统作为后备发现机制，但列表优先从 DB 读。

## 修改文件

| 文件 | 改动 |
|------|------|
| `backend/app/db/models.py` | 新增 Skill 模型 |
| `backend/app/routers/skills.py` | 列表读 DB、逻辑删除、enabled 字段、seed 启动同步 |
| `backend/app/services/skill_engine.py` | 可选：新增从 DB 发现的方法 |
```

## openspec/changes/skill-db-storage/tasks.md

- Source: openspec/changes/skill-db-storage/tasks.md
- Lines: 1-35
- SHA256: 6ef03fec4a4fd47d615f9c17deecc468660c2747c0026bf40beb7f9986362b02

```md
# tasks.md — skill-db-storage

## 任务列表

- [ ] **Task 1: 新增 Skill 数据库模型**
  - 在 `models.py` 新增 `Skill` 表（name/description/type/invoke_method/enabled/deleted_at/created_at/updated_at）
  - 执行数据库迁移

- [ ] **Task 2: 实现启动 Seed 同步**
  - 启动时扫描 `workspace/skills/*/SKILL.md`
  - 将文件系统中的技能同步到 DB
  - 不覆盖已存在的记录

- [ ] **Task 3: 修改列表/详情接口读 DB**
  - `GET /api/skills` → 从 DB 查询（排除 deleted_at 非空的）
  - `GET /api/skills/{name}` → 从 DB 查询 + 文件内容
  - 返回格式与原来一致

- [ ] **Task 4: 修改创建/更新接口写 DB**
  - `POST /api/skills` → 落盘文件 + 写入 DB
  - `PUT /api/skills/{name}` → 覆写文件 + 更新 DB

- [ ] **Task 5: 删除改为逻辑删除**
  - `DELETE /api/skills/{name}` → 设置 `deleted_at`，不删文件

- [ ] **Task 6: 启用/禁用改用 DB 字段**
  - `POST /api/skills/{name}/toggle` → 翻转 `enabled` 字段
  - 同时同步重命名 SKILL.md ↔ SKILL.md.disabled

- [ ] **Task 7: 验证全流程**
  - 列表返回 DB 数据
  - 创建后文件和 DB 一致
  - 逻辑删除后列表不显示，文件保留
  - 启用/禁用 toggle 可用
  - 已有前端和 Agent 调用不受影响
```

