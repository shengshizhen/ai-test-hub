---
comet_change: skill-db-storage
role: technical-design
canonical_spec: openspec
---

# Design Doc: 技能管理改用数据库存储

## 数据模型

`Skill` 表（`backend/app/db/models.py`）：

```python
class Skill(Base):
    __tablename__ = "skills"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    description: Mapped[str] = mapped_column(String(512), default="")
    type: Mapped[str] = mapped_column(String(32), default="custom")
    invoke_method: Mapped[str] = mapped_column(String(32), default="command")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())
```

## 修改点

### models.py
新增 `Skill` ORM 模型。

### skills.py
- 所有端点增加 `db: AsyncSession` 依赖
- 启动 seed：`lifespan` 事件中扫描文件系统同步 DB
- 列表：`SELECT * FROM skills WHERE deleted_at IS NULL`
- 创建：落盘文件 + INSERT DB
- 更新：覆写文件 + UPDATE DB
- 删除：`UPDATE SET deleted_at = now()`
- toggle：`UPDATE SET enabled = NOT enabled` + 同步重命名文件
