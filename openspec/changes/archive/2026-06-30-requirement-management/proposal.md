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
