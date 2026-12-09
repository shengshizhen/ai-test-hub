# Implementation Tasks

## 1. 数据模型与加密基础

- [x] 1.1 新增 `Project` / `ProjectMember` / `ProjectSecret` 模型；`ModelConfig`/`Session` 从 `owner_id` 改为 `project_id`（FK→projects）；`SkillMeta` 保持不动（全局 dead code）
- [x] 1.2 新增 Fernet 加密服务（`services/crypto` 或扩展 `secrets`），KEK 从 `PROJECT_SECRET_KEY` 读取，缺失 fail-fast
- [x] 1.3 更新 `init_db` schema；默认模型 partial unique index 从 `owner_id` 迁移到 `project_id`

## 2. 项目级 RBAC 与项目 CRUD

- [x] 2.1 实现 RBAC 依赖 `require_project_member(min_role)` / `require_project_owner`
- [x] 2.2 项目 CRUD router（POST 创建/创建者自动 owner、GET 列表[owner 或 member]、PATCH 重命名、DELETE 硬删级联）
- [x] 2.3 成员管理 router（owner 按用户名加成员、GET 成员列表、DELETE 移除成员、不存在用户名友好错误）

## 3. 项目秘钥库

- [x] 3.1 `ProjectSecret` CRUD router（POST 密文保存、GET 掩码列表、DELETE）
- [x] 3.2 `provider.py` 改为从 `ProjectSecret` 内存解密取 key（替换 `resolve_key` 全局 env 路径）

## 4. 资源重归属到项目路径

- [x] 4.1 `ModelConfig` 重归属：router 迁到 `/api/projects/{pid}/configs`；`key_env` 改为引用 `ProjectSecret`；默认模型 per-project
- [x] 4.2 `Session`/`Message` 重归属：router 迁到 `/api/projects/{pid}/sessions`
- [x] 4.3 技能不重归属：`/api/skills` 保持全局共享（OQ1 决议撤回 per-project，`SkillMeta` 表为 dead code 不动）
- [x] 4.4 移除旧用户级路径 `/api/configs`、`/api/sessions`（干净替换，无 shim）

## 5. 前端

- [x] 5.1 项目 switcher 与项目 context（当前项目状态持久化）
- [x] 5.2 项目管理页（创建/重命名/删除 + 成员管理 UI）
- [x] 5.3 项目秘钥管理 UI（设置秘钥/掩码列表/删除）
- [x] 5.4 `ConfigPage`/`ChatPage`/`SkillsPage` 按当前项目重归属
- [x] 5.5 空项目引导（无项目时引导用户创建首个项目）

## 6. 测试与安全验收

- [x] 6.1 RBAC 测试（非成员 403 / 跨项目 403 / member vs owner 权限边界）
- [x] 6.2 秘钥库安全测试（密文落盘 grep 无明文 / KEK fail-fast / 掩码 / 内存解密不持久化）
- [x] 6.3 资源隔离测试（per-project 列表 / 跨项目 403 / 默认模型 per-project 独立）
- [x] 6.4 组合门禁 `scripts/build.sh`（后端 pytest + 前端 npm run build）通过
