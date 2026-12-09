# Comet Design Handoff

- Change: skill-toggle-delete
- Phase: design
- Mode: compact
- Context hash: 90323f2441aafd798d2ec191953f2ab36a7d69837b45a30dcabc911d02c85640

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/skill-toggle-delete/proposal.md

- Source: openspec/changes/skill-toggle-delete/proposal.md
- Lines: 1-28
- SHA256: aac400c4a9edf6a5b061abfdfcb0c3faddc679b732f2fefa5910d07e76216fb5

```md
# 技能启用/禁用切换 + 删除功能

## 问题背景

技能管理模块的"禁用/启用"按钮目前只是本地状态翻转，未调用后端持久化，刷新后失效。同时缺少删除技能功能，无法从文件系统清理技能。

## 目标

- 禁用/启用按钮真实调用后端，通过重命名 SKILL.md ↔ SKILL.md.disabled 实现持久化切换
- 新增删除功能，移除技能目录及所有文件
- 删除前弹出确认对话框

## 范围

- 后端：新增 `POST /api/skills/{name}/toggle` 和 `DELETE /api/skills/{name}`
- 前端：SkillsPage.jsx 更新 toggle 逻辑 + 新增删除按钮和确认弹窗

## 非目标

- 不修改数据库
- 不影响其他模块

## 验收场景

1. 点击"禁用"→ 技能状态变为"已禁用"，刷新后保持
2. 点击"启用"→ 技能状态变为"已启用"，刷新后保持
3. 点击"删除"→ 弹出确认 → 确认后技能被移除
4. 删除后刷新，技能不再出现在列表中
```

## openspec/changes/skill-toggle-delete/design.md

- Source: openspec/changes/skill-toggle-delete/design.md
- Lines: 1-20
- SHA256: 1c79b30ab0fcbe8c814adde3ef5194ceaf8aede41eb7994170efbde1cd76e03d

```md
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
```

## openspec/changes/skill-toggle-delete/tasks.md

- Source: openspec/changes/skill-toggle-delete/tasks.md
- Lines: 1-5
- SHA256: 848f6cc73909a6344406899ec7389dc33a0ab0d852e1a3eae03b6d2f4ee1ba0d

```md
# 技能切换/删除 — 任务清单

- [ ] **T1: 后端 toggle + delete 端点**
- [ ] **T2: 后端单元测试**
- [ ] **T3: 前端对接 toggle + 添加删除功能**
```

