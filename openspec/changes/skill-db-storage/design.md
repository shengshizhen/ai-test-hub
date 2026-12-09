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
