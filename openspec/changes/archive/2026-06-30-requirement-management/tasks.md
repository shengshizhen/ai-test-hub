# Tasks: requirement-management

## Task 1: Requirement 数据模型与迁移

- [x] 在 `backend/app/db/models.py` 新增 `Requirement` 类（id, title, priority, status, manager, create_date, project_id FK CASCADE）
- [x] 在 `backend/app/db/session.py` 的 `init_db` 中新增 `requirements` 表创建逻辑
- [x] 验证：启动后端，确认 `requirements` 表被创建

## Task 2: Project 模型增强

- [x] 在 `Project` 模型新增 `status`（默认 'active'）、`color`（默认 '#7c3aed'）、`progress`（默认 0）列
- [x] 更新 `backend/app/routers/projects.py` 的 `ProjectIn`（新增 status/color/progress 可选字段）和 `ProjectOut`（新增 status/color/progress 输出字段）
- [x] 添加 migration 逻辑：已有项目自动填充默认值
- [x] 验证：GET /api/projects 返回包含新字段的项目列表

## Task 3: Requirement Repository 服务层

- [x] 新建 `backend/app/services/requirement_repository.py`，实现：
  - `create_requirement(db, project_id, **fields)` — 创建需求
  - `list_requirements(db, project_id, status?, search?)` — 按项目+可选筛选列出
  - `get_requirement(db, project_id, req_id)` — 单条查询（含项目校验）
  - `update_requirement(db, project_id, req_id, **fields)` — 部分更新
  - `delete_requirement(db, project_id, req_id)` — 删除
  - `get_stats(db, project_id)` — 按 status 分组计数
- [x] 验证：导入路径正确，类型检查通过

## Task 4: Requirements API Router

- [x] 新建 `backend/app/routers/requirements.py`，注册到 `main.py`
- [x] 实现端点（全部使用 `require_project_member` 鉴权）：
  - `GET /api/projects/{pid}/requirements` — 列表（?status=&q=）
  - `POST /api/projects/{pid}/requirements` — 新建
  - `GET /api/projects/{pid}/requirements/stats` — 统计
  - `GET /api/projects/{pid}/requirements/{rid}` — 详情
  - `PATCH /api/projects/{pid}/requirements/{rid}` — 更新
  - `DELETE /api/projects/{pid}/requirements/{rid}` — 删除
- [x] Pydantic schema：RequirementIn（title 必填，priority/status/manager 可选）、RequirementOut、RequirementStats
- [x] 遵循抗枚举 403 模式
- [x] 验证：curl 测试各端点

## Task 5: Project Stats 端点在 Projects Router

- [x] 在 `backend/app/routers/projects.py` 新增 `GET /api/projects/stats` 端点（返回 project 总数、active 数、需求总数、按状态分布需求数）
- [x] ProjectIn/ProjectOut schema 扩展 status/color/progress 字段
- [x] 验证：curl 获取统计 + 带新字段的项目列表

## Task 6: 后端测试

- [x] 新建 `backend/tests/test_requirements.py`，覆盖：
  - CRUD 6 端点（创建/列表/详情/更新/删除/统计）
  - 状态筛选：按 status 过滤
  - 搜索：按标题模糊搜索
  - 抗枚举 403：非成员访问需求接口
  - Project stats 端点
- [x] 更新 `backend/tests/test_projects.py`（如需要）：ProjectOut 新字段验证
- [x] 验证：`cd backend && python -m pytest tests/ -x -q` 全量通过

## Task 7: 前端 RequirementsPage

- [x] 新建 `frontend/src/pages/RequirementsPage.jsx`
  - 顶部：4 统计卡片（需求总数/待处理/测试中/已完成）
  - 筛选栏：状态筛选按钮组 + 搜索输入框
  - 表格：需求 ID（自动生成显示 ID）/标题/优先级（彩色标签）/状态（标签）/负责人/创建日期/操作
  - 操作栏：「测试流水线」按钮（disabled + tooltip "即将开放"）
  - 新建按钮 → 弹窗（标题 + 优先级 + 负责人 + 状态）
- [x] 在 `frontend/src/api.js` 新增 `requirementsApi` 方法
- [x] 在 `frontend/src/App.jsx` 新增 `/projects/:pid/requirements` 路由（懒加载）
- [x] 验证：`npm run build` 无报错，路由可访问

## Task 8: 前端 ProjectsPage 改造

- [x] 更新 `frontend/src/pages/ProjectsPage.jsx`：
  - 新增统计卡片行（项目总数/进行中/用例/缺陷）
  - 新增状态筛选按钮（全部/进行中/草稿/已归档）
  - 点击项目行跳转至 `/projects/:pid/requirements`
  - 新建项目时可选择 status/color
- [x] 更新 `frontend/src/api.js` 的项目相关方法
- [x] 验证：`npm run build` 无报错，项目列表交互正常
