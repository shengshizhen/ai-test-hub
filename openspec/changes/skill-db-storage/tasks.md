# tasks.md — skill-db-storage

## 任务列表

- [x] **Task 1: 新增 Skill 数据库模型**
  - 在 `models.py` 新增 `Skill` 表（name/description/type/invoke_method/enabled/deleted_at/created_at/updated_at）
  - 执行数据库迁移

- [x] **Task 2: 实现启动 Seed 同步**
  - 启动时扫描 `workspace/skills/*/SKILL.md`
  - 将文件系统中的技能同步到 DB
  - 不覆盖已存在的记录

- [x] **Task 3: 修改列表/详情接口读 DB**
  - `GET /api/skills` → 从 DB 查询（排除 deleted_at 非空的）
  - `GET /api/skills/{name}` → 从 DB 查询 + 文件内容
  - 返回格式与原来一致

- [x] **Task 4: 修改创建/更新接口写 DB**
  - `POST /api/skills` → 落盘文件 + 写入 DB
  - `PUT /api/skills/{name}` → 覆写文件 + 更新 DB

- [x] **Task 5: 删除改为逻辑删除**
  - `DELETE /api/skills/{name}` → 设置 `deleted_at`，不删文件

- [x] **Task 6: 启用/禁用改用 DB 字段**
  - `POST /api/skills/{name}/toggle` → 翻转 `enabled` 字段
  - 同时同步重命名 SKILL.md ↔ SKILL.md.disabled

- [x] **Task 7: 验证全流程**
  - 列表返回 DB 数据
  - 创建后文件和 DB 一致
  - 逻辑删除后列表不显示，文件保留
  - 启用/禁用 toggle 可用
  - 已有前端和 Agent 调用不受影响
