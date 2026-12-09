# Comet Design Handoff

- Change: requirement-management
- Phase: design
- Mode: compact
- Context hash: f5de38d4992cd69fa9194f95846835da526b23adcd7f212fdf66c6986a882e13

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/requirement-management/proposal.md

- Source: openspec/changes/requirement-management/proposal.md
- Lines: 1-27
- SHA256: be3222c05cbd109c422ac781babd9f88e8280dc7856a886aa5eba9d8902d07cd

```md
## Why

当前平台已有项目容器、测试套件、流水线画布、技能和模型管理，但缺失测试需求管理这一关键模块。spec 定义的测试生命周期起点是「需求 → 5 阶段测试流水线」，没有需求管理，后续的流水线关联（#2 canvas-pipeline）就缺少锚点实体。本次 change 补齐这个基础模块，为后续流水线阶段关联提供数据基础。

## What Changes

- **新增 `Requirement` 数据模型**：包含 id、title、priority（高/中/低）、status（待处理/测试中/已完成）、manager、create_date、project_id（外键关联 Project）
- **新增 `requirements` 后端路由**：CRUD + 按项目列表 + 按状态筛选 + 统计看板接口（全项目需求总数/待处理/测试中/已完成计数）
- **增强 `Project` 模型**：新增 status（active/draft/archived）、color（主题色 hex）、progress（0-100 进度百分比）字段；新增项目统计看板接口
- **新增前端需求管理页**：统计卡片 + 需求列表（表格含筛选/搜索/分页）+ 新建需求弹窗
- **「测试流水线」按钮**：需求行操作栏中的占位按钮，当前 disabled 或空操作，留待 #2 canvas-pipeline 接入
- **项目详情 → 需求页导航**：从项目列表点击进入需求管理视图

## Capabilities

### New Capabilities
- `requirement-management`: 需求 CRUD、按项目/状态筛选、统计看板。为后续 5 阶段测试流水线提供需求锚点。

### Modified Capabilities
- `project-management`: Project 模型新增 status/color/progress 字段；项目列表支持按状态筛选（全部/进行中/草稿/已归档）；新增项目统计看板（项目总数、进行中数、用例数、缺陷待处理数）。

## Impact

- **后端**：`backend/app/db/models.py`（新增 Requirement 模型、Project 增强）、`backend/app/routers/requirements.py`（新文件）、`backend/app/services/requirement_repository.py`（新文件）、`backend/app/routers/projects.py`（新增统计端点 + ProjectIn/Out schema 扩展）
- **前端**：`frontend/src/App.jsx`（新增路由）、`frontend/src/pages/RequirementsPage.jsx`（新文件）、`frontend/src/pages/ProjectsPage.jsx`（导航改造 + 统计卡片）、`frontend/src/api.js`（新增 requirements API 方法）
- **数据库**：新增 `requirements` 表；`projects` 表新增 `status`、`color`、`progress` 列（ALTER TABLE migration）
- **无依赖**：不依赖其他未完成的 change；后续 #2 canvas-pipeline 依赖本 change 的 Requirement 模型
```

## openspec/changes/requirement-management/design.md

- Source: openspec/changes/requirement-management/design.md
- Lines: 1-133
- SHA256: d001b9921c913211c45de58fb7c7b66d9004b59f848424fb62bcfa688b327ff3

[TRUNCATED]

```md
## 架构概览

```
┌─────────────────────────────────────────────────────────────────────┐
│                     requirement-management                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐     ┌──────────────────┐     ┌────────────────┐  │
│  │ ProjectsPage │────▶│ RequirementsPage │────▶│ (未来) Pipeline │  │
│  │  + stats     │     │  stats + list    │     │ 关联视图 (#2)  │  │
│  └──────────────┘     └──────────────────┘     └────────────────┘  │
│         │                      │                                   │
│         ▼                      ▼                                   │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    Backend API                                │  │
│  │  GET /api/projects/stats  (增强 project-management)           │  │
│  │  GET /api/projects/{pid}/requirements                         │  │
│  │  POST /api/projects/{pid}/requirements                        │  │
│  │  GET /api/projects/{pid}/requirements/stats                   │  │
│  │  PATCH /api/projects/{pid}/requirements/{rid}                 │  │
│  │  DELETE /api/projects/{pid}/requirements/{rid}                │  │
│  └──────────────────────────────────────────────────────────────┘  │
│         │                                                          │
│         ▼                                                          │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    SQLite (async)                             │  │
│  │  projects: +status, +color, +progress                         │  │
│  │  requirements: id, title, priority, status, manager,          │  │
│  │                 create_date, project_id                       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

## 数据模型

### Requirement（新表）

| 列 | 类型 | 说明 |
|----|------|------|
| id | INTEGER PK | 自增主键 |
| project_id | FK(projects.id) | 项目外键，CASCADE 删除 |
| title | String(200) | 需求标题 |
| priority | String(8) | 高 / 中 / 低 |
| status | String(8) | 待处理 / 测试中 / 已完成 |
| manager | String(64) | 负责人姓名 |
| create_date | Date | 创建日期 |

设计决策：
- **project_id CASCADE**：删除项目时自动清理关联需求，保持项目级联删除语义一致（与现有 Session/Config 一致）
- **priority/status 用中文枚举存储**：与 spec 数据模型一致，无需转换层；前端直接用中文展示
- **manager 为自由文本**：不关联 User 表（spec 未要求用户外键，且 manager 可能是非平台用户）
- **create_date 为日期**：spec 格式为 YYYY-MM-DD，非 datetime（无时间戳精度需求）

### Project 增强（修改已有表）

| 新增列 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| status | String(16) | 'active' | active / draft / archived |
| color | String(7) | '#7c3aed' | 主题色 hex |
| progress | Integer | 0 | 0-100 进度百分比 |

设计决策：
- **所有新增列为可空**：现有项目在 migration 时自动填充默认值
- **status 默认 'active'**：保持向后兼容——现有项目在升级后自动变为 active 状态
- **ProjectOut schema 扩展**：响应新增 status、color、progress 字段，前端按需使用

## API 设计

### Requirements Router

路径前缀：`/api/projects/{pid}/requirements`
鉴权：`require_project_member()` — 项目 member 即可 CRUD

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 列表（支持 `?status=` 筛选 + `?q=` 搜索标题） |
| POST | `/` | 新建需求 |
| GET | `/stats` | 统计：按 status 分组计数 |
| GET | `/{rid}` | 单条需求详情 |
```

Full source: openspec/changes/requirement-management/design.md

## openspec/changes/requirement-management/tasks.md

- Source: openspec/changes/requirement-management/tasks.md
- Lines: 1-78
- SHA256: 2b10af3b52bd6b76deb941c01d3ba5dc0516f36616056a3ef404384a856a0819

```md
# Tasks: requirement-management

## Task 1: Requirement 数据模型与迁移

- [ ] 在 `backend/app/db/models.py` 新增 `Requirement` 类（id, title, priority, status, manager, create_date, project_id FK CASCADE）
- [ ] 在 `backend/app/db/session.py` 的 `init_db` 中新增 `requirements` 表创建逻辑
- [ ] 验证：启动后端，确认 `requirements` 表被创建

## Task 2: Project 模型增强

- [ ] 在 `Project` 模型新增 `status`（默认 'active'）、`color`（默认 '#7c3aed'）、`progress`（默认 0）列
- [ ] 更新 `backend/app/routers/projects.py` 的 `ProjectIn`（新增 status/color/progress 可选字段）和 `ProjectOut`（新增 status/color/progress 输出字段）
- [ ] 添加 migration 逻辑：已有项目自动填充默认值
- [ ] 验证：GET /api/projects 返回包含新字段的项目列表

## Task 3: Requirement Repository 服务层

- [ ] 新建 `backend/app/services/requirement_repository.py`，实现：
  - `create_requirement(db, project_id, **fields)` — 创建需求
  - `list_requirements(db, project_id, status?, search?)` — 按项目+可选筛选列出
  - `get_requirement(db, project_id, req_id)` — 单条查询（含项目校验）
  - `update_requirement(db, project_id, req_id, **fields)` — 部分更新
  - `delete_requirement(db, project_id, req_id)` — 删除
  - `get_stats(db, project_id)` — 按 status 分组计数
- [ ] 验证：导入路径正确，类型检查通过

## Task 4: Requirements API Router

- [ ] 新建 `backend/app/routers/requirements.py`，注册到 `main.py`
- [ ] 实现端点（全部使用 `require_project_member` 鉴权）：
  - `GET /api/projects/{pid}/requirements` — 列表（?status=&q=）
  - `POST /api/projects/{pid}/requirements` — 新建
  - `GET /api/projects/{pid}/requirements/stats` — 统计
  - `GET /api/projects/{pid}/requirements/{rid}` — 详情
  - `PATCH /api/projects/{pid}/requirements/{rid}` — 更新
  - `DELETE /api/projects/{pid}/requirements/{rid}` — 删除
- [ ] Pydantic schema：RequirementIn（title 必填，priority/status/manager 可选）、RequirementOut、RequirementStats
- [ ] 遵循抗枚举 403 模式
- [ ] 验证：curl 测试各端点

## Task 5: Project Stats 端点在 Projects Router

- [ ] 在 `backend/app/routers/projects.py` 新增 `GET /api/projects/stats` 端点（返回 project 总数、active 数、需求总数、按状态分布需求数）
- [ ] ProjectIn/ProjectOut schema 扩展 status/color/progress 字段
- [ ] 验证：curl 获取统计 + 带新字段的项目列表

## Task 6: 后端测试

- [ ] 新建 `backend/tests/test_requirements.py`，覆盖：
  - CRUD 6 端点（创建/列表/详情/更新/删除/统计）
  - 状态筛选：按 status 过滤
  - 搜索：按标题模糊搜索
  - 抗枚举 403：非成员访问需求接口
  - Project stats 端点
- [ ] 更新 `backend/tests/test_projects.py`（如需要）：ProjectOut 新字段验证
- [ ] 验证：`cd backend && python -m pytest tests/ -x -q` 全量通过

## Task 7: 前端 RequirementsPage

- [ ] 新建 `frontend/src/pages/RequirementsPage.jsx`
  - 顶部：4 统计卡片（需求总数/待处理/测试中/已完成）
  - 筛选栏：状态筛选按钮组 + 搜索输入框
  - 表格：需求 ID（自动生成显示 ID）/标题/优先级（彩色标签）/状态（标签）/负责人/创建日期/操作
  - 操作栏：「测试流水线」按钮（disabled + tooltip "即将开放"）
  - 新建按钮 → 弹窗（标题 + 优先级 + 负责人 + 状态）
- [ ] 在 `frontend/src/api.js` 新增 `requirementsApi` 方法
- [ ] 在 `frontend/src/App.jsx` 新增 `/projects/:pid/requirements` 路由（懒加载）
- [ ] 验证：`npm run build` 无报错，路由可访问

## Task 8: 前端 ProjectsPage 改造

- [ ] 更新 `frontend/src/pages/ProjectsPage.jsx`：
  - 新增统计卡片行（项目总数/进行中/用例/缺陷）
  - 新增状态筛选按钮（全部/进行中/草稿/已归档）
  - 点击项目行跳转至 `/projects/:pid/requirements`
  - 新建项目时可选择 status/color
- [ ] 更新 `frontend/src/api.js` 的项目相关方法
- [ ] 验证：`npm run build` 无报错，项目列表交互正常
```

