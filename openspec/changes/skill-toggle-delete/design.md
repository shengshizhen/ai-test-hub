# 技能切换/删除 — 设计

## 禁用/启用（toggle）

后端通过重命名 `SKILL.md` 控制可见性：
- 禁用：`skills/<name>/SKILL.md` → `skills/<name>/SKILL.md.disabled`
- 启用：`skills/<name>/SKILL.md.disabled` → `skills/<name>/SKILL.md`

`discover_skills()` 只扫描 `*/SKILL.md`，禁用的技能不会被发现。

## 删除（delete）

后端通过 `shutil.rmtree()` 移除整个技能目录。

## API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/skills/{name}/toggle` | 切换启用/禁用状态，返回新状态 |
| DELETE | `/api/skills/{name}` | 删除技能目录，返回 204 |
