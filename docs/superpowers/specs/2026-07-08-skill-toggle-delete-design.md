---
comet_change: skill-toggle-delete
role: technical-design
canonical_spec: openspec
---

# 技能切换/删除 — Design Doc

## 概述

为技能管理添加真实的启用/禁用切换和删除功能。

## 切换机制

- 禁用：`skills/<name>/SKILL.md` → `skills/<name>/SKILL.md.disabled`
- 启用：反向重命名
- `discover_skills` 只扫描 `*/*SKILL.md`，禁用的技能自动被排除

## API

```
POST /api/skills/{name}/toggle → {name, valid: true/false}
DELETE /api/skills/{name} → 204
```

## 前端

- toggleSkill: 调用 API 后刷新列表
- deleteSkill: 弹出确认对话框 → 调用 DELETE API → 刷新列表
