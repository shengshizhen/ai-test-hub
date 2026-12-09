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
| PATCH | `/{rid}` | 更新（title/priority/status/manager） |
| DELETE | `/{rid}` | 删除需求 |

设计决策：
- **遵循抗枚举 403 模式**：与现有 router 一致，非 member 访问全部返回 403（不区分不存在/无权限）
- **stats 独立端点**：不在 list 端点内嵌统计，前端筛选时独立调用 stats（支持 R5：筛选时统计看板同步更新）
- **PATCH 部分更新**：允许单独修改任意字段组合

### Projects Router 增强

新增端点：

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/projects/stats` | 全局项目统计（总数/进行中/用例/缺陷） |

ProjectIn/ProjectOut 扩展 status/color/progress 字段。

## 前端设计

### 路由

```
/projects                        → ProjectsPage（已有，增强统计卡片）
/projects/:pid/requirements      → RequirementsPage（新增）
```

### RequirementsPage 结构

```
┌─────────────────────────────────────────────────────┐
│  ← 返回项目列表        需求管理                 + 新建 │
├─────────────────────────────────────────────────────┤
│  [需求总数: 12] [待处理: 5] [测试中: 4] [已完成: 3]    │
├─────────────────────────────────────────────────────┤
│  筛选: [全部] [待处理] [测试中] [已完成]   🔍 搜索...  │
├─────────────────────────────────────────────────────┤
│  ID     │ 标题    │ 优先级 │ 状态   │ 负责人 │ 日期  │ 操作 │
│  RZ-... │ ...     │ 高🔴   │ 待处理 │ ...   │ ...  │ [流水线] │
│  ...    │ ...     │ ...   │ ...    │ ...   │ ...  │ ...  │
└─────────────────────────────────────────────────────┘
```

设计决策：
- **统计卡片与筛选联动**：选择筛选条件时，stats 端点返回的是全量统计（不筛选），列表按筛选条件过滤；卡片始终显示全量计数（与 spec demo 行为一致）
- **「测试流水线」按钮 disabled**：按钮可见但禁用态（灰色），hover 时 tooltip 提示"即将开放"，留 #2 接入
- **项目选择**：从 ProjectsPage 点击项目进入时，通过 URL param `:pid` 确定当前项目

## 测试策略

- **后端单元测试**：requirement CRUD 6 端点 + stats 端点 + 抗枚举 403 + Project stats
- **后端集成测试**：project_id CASCADE 删除验证
- **前端**：暂不做前端自动化测试（当前项目前端测试体系尚未建立），通过手动验收场景覆盖
