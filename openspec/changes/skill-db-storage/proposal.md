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
