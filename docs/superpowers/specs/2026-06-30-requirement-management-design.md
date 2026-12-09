---
comet_change: requirement-management
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-30-requirement-management
status: final
---

# requirement-management 技术设计

## 1. 架构概览

```
┌──────────────────────────────────────────────────────────────────┐
│  Frontend (React SPA)                                            │
│  ┌──────────────────┐    ┌────────────────────────┐              │
│  │  ProjectsPage    │───▶│  RequirementsPage      │              │
│  │  + stats cards   │    │  stats + filter +      │              │
│  │  + status filter │    │  table + dialog        │              │
│  └──────────────────┘    └───────────┬────────────┘              │
│                                      │                           │
│  api.js: projectsApi / requirementsApi                           │
└──────────────────────────────────────┼───────────────────────────┘
                                       │ JWT httpOnly cookie
┌──────────────────────────────────────┼───────────────────────────┐
│  Backend (FastAPI + async SQLAlchemy)│                           │
│                                      ▼                           │
│  routers/projects.py          routers/requirements.py            │
│  + GET /api/projects/stats    GET/POST /api/projects/{pid}/...   │
│  + ProjectIn/Out 扩展         6 endpoints + anti-enum 403        │
│                                      │                           │
│  services/requirement_repository.py (新)                         │
│  create / list / get / update / delete / stats                   │
│                                      │                           │
│  db/models.py                       │                           │
│  Requirement (新)  Project (+status/color/progress)              │
└──────────────────────────────────────┼───────────────────────────┘
                                       │
                              ┌────────▼────────┐
                              │  SQLite (async)  │
                              └─────────────────┘
```

## 2. 数据模型

### 2.1 Requirement（新表）

```python
class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), default="中")   # 高/中/低
    status: Mapped[str] = mapped_column(String(8), default="待处理")  # 待处理/测试中/已完成
    manager: Mapped[str] = mapped_column(String(64), default="")
    create_date: Mapped[date] = mapped_column(Date, default=func.current_date())
```

**display_id**：不存储为独立列，在 repository 层通过 `f"RZ-{pk:05d}"` 动态拼接返回。INSERT 提交后从 `lastrowid` 获取 PK 并在同一事务中拼接，确保 CREATE 响应中即可获得。

### 2.2 Project 增强（修改已有表）

```python
# 在已有 Project 模型新增三列
status: Mapped[str] = mapped_column(String(16), default="active")     # active/draft/archived
color: Mapped[str] = mapped_column(String(7), default="#7c3aed")
progress: Mapped[int] = mapped_column(Integer, default=0)             # 0-100
```

**Migration 策略**：已有项目自动填充默认值（`status='active'`, `color='#7c3aed'`, `progress=0`），通过 `init_db` 中的 ALTER TABLE 逻辑或 server_default 实现。

### 2.3 设计决策总结

| 决策 | 选择 | 理由 |
|------|------|------|
| Requirement PK | int 自增 | 与 Project/Config 一致 |
| display_id 格式 | "RZ-{pk:05d}" | spec demo 要求格式 |
| display_id 生成 | INSERT 后同步返回 | 前端无需二次刷新 |
| priority/status | 中文枚举存储 | 与 spec 一致，无转换层 |
| manager | 自由文本 | spec 未要求 User FK，可填非平台用户 |
| project_id | FK CASCADE | 与 Session/Config 级联语义一致 |
| progress | 存储+默认0+手动 | 字段存在，#2 接入后自动计算 |

## 3. API 设计

### 3.1 Requirements Router

路径前缀：`/api/projects/{pid}/requirements`
鉴权：全部端点使用 `require_project_member()` 依赖

| 方法 | 路径 | 请求体 | 响应 |
|------|------|--------|------|
| `GET` | `/` | Query: `?status=&q=` | `list[RequirementOut]` |
| `POST` | `/` | `RequirementIn` | `RequirementOut` (含 display_id) |
| `GET` | `/stats` | — | `RequirementStats(total, by_status)` |
| `GET` | `/{rid}` | — | `RequirementOut` |
| `PATCH` | `/{rid}` | `RequirementUpdate` (全部字段可选) | `RequirementOut` |
| `DELETE` | `/{rid}` | — | `204 No Content` |

**Pydantic Schemas**：

```python
class RequirementIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    priority: str = Field(default="中", pattern="^(高|中|低)$")
    status: str = Field(default="待处理", pattern="^(待处理|测试中|已完成)$")
    manager: str = Field(default="", max_length=64)

class RequirementUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    priority: Optional[str] = Field(None, pattern="^(高|中|低)$")
    status: Optional[str] = Field(None, pattern="^(待处理|测试中|已完成)$")
    manager: Optional[str] = Field(None, max_length=64)

class RequirementOut(BaseModel):
    id: int
    display_id: str  # "RZ-00001"
    project_id: int
    title: str
    priority: str
    status: str
    manager: str
    create_date: str  # "YYYY-MM-DD"

class RequirementStats(BaseModel):
    total: int
    pending: int      # 待处理
    testing: int      # 测试中
    completed: int    # 已完成
```

### 3.2 Projects Router 增强

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/projects/stats` | 全局项目统计 |

```python
class ProjectStatsOut(BaseModel):
    total_projects: int
    active_projects: int
    total_testcases: int     # = sum(all projects' requirements count)
    pending_defects: int     # 预留，返回 0
```

`ProjectIn` 新增可选字段 `status`, `color`, `progress`。
`ProjectOut` 新增必返字段 `status`, `color`, `progress`。

### 3.3 抗枚举 403 模式

与现有 router 一致：所有 `/api/projects/{pid}/requirements/*` 端点中，非项目成员访问一律返回 403，不区分"项目不存在"与"无权限"。

实现方式：
```python
router = APIRouter(prefix="/api/projects/{pid}/requirements")
# 所有端点依赖 require_project_member(pid)，内部已实现 403 抗枚举
```

详细需求端点（`GET /{rid}`）中，若 rid 不存在，在已验证项目成员身份后返回 404。

## 4. 错误处理与前端提示

### 4.1 后端错误响应格式

```json
{
  "detail": "具体错误描述"
}
```

### 4.2 错误码与前端提示映射

| HTTP | 触发条件 | 后端 detail | 前端展示 |
|------|---------|------------|---------|
| 400 | title 为空 | `"需求标题不能为空"` | 表单字段下方红色提示："请输入需求标题" |
| 400 | priority 非法 | `"优先级必须为 高/中/低"` | 下拉框下方："请选择有效的优先级" |
| 400 | status 非法 | `"状态必须为 待处理/测试中/已完成"` | 下拉框下方："请选择有效的状态" |
| 403 | 非项目成员 | `"无权限访问该项目"` | toast/页面提示："您不是该项目的成员，无法查看需求" |
| 404 | rid 不存在 | `"需求不存在或已被删除"` | toast："该需求不存在或已被删除" |
| 422 | 字段类型错误 | Pydantic 自动生成 | 表单字段下方："{字段名} 格式不正确，请检查后重试" |
| 500 | 未知服务器错误 | `"服务器内部错误，请稍后重试"` | toast："操作失败，请稍后重试"（含"稍后重试"建议） |

### 4.3 前端错误处理原则

1. **每个错误提示必须具体、可操作**：告诉用户哪里出了问题 + 怎么解决
2. **禁止模糊描述**：不得出现"操作失败"、"服务器错误"、"未知错误"等无指导意义的提示
3. **网络异常独立处理**：fetch 失败时提示"网络连接失败，请检查网络后重试"
4. **后端 detail 直接可用**：前端优先展示后端返回的 `detail`，仅在 detail 为空或网络错误时使用 fallback 文案

## 5. 前端设计

### 5.1 路由

```
/projects                          → ProjectsPage（增强：统计卡片 + 状态筛选）
/projects/:pid/requirements        → RequirementsPage（新增）
```

### 5.2 RequirementsPage 状态管理

- 通过 `useParams()` 获取 `:pid`
- `useEffect` → `GET /api/projects/{pid}` 获取项目名称/颜色（面包屑、页面标题）
- `useEffect` → `GET /api/projects/{pid}/requirements/stats` 获取统计卡片数据
- `useEffect` → `GET /api/projects/{pid}/requirements?status=&q=` 获取列表数据
- 新建/编辑弹窗操作后刷新列表 + stats
- 不依赖 ProjectContext（解耦，页面可独立访问和书签）

### 5.3 RequirementsPage 组件结构

```
RequirementsPage
├── PageHeader（面包屑：项目列表 > 项目名 > 需求管理 + 新建按钮）
├── StatsCards（4 卡片：需求总数/待处理/测试中/已完成，始终全量）
├── FilterBar（状态筛选按钮组 + 搜索输入框）
├── RequirementTable
│   ├── 列：display_id / 标题 / 优先级(彩色标签) / 状态(标签) / 负责人 / 创建日期 / 操作
│   └── 操作列：[测试流水线] 按钮（disabled + tooltip "即将开放"）
└── RequirementDialog（新建/编辑弹窗）
    ├── title 输入框（必填）
    ├── priority 下拉（高/中/低）
    ├── status 下拉（待处理/测试中/已完成）
    └── manager 输入框（可选）
```

### 5.4 ProjectsPage 改造

```
ProjectsPage
├── StatsCards（项目总数 / 进行中 / 用例 / 缺陷待处理）
├── StatusFilter（全部 / 进行中 / 草稿 / 已归档）
├── ProjectTable（新增 status/color/progress 列）
└── 点击行 → navigate(`/projects/${pid}/requirements`)
```

### 5.5 api.js 新增方法

```javascript
export const requirementsApi = {
  list: (pid, params) => api.get(`/projects/${pid}/requirements`, { params }),
  create: (pid, data) => api.post(`/projects/${pid}/requirements`, data),
  get: (pid, rid) => api.get(`/projects/${pid}/requirements/${rid}`),
  update: (pid, rid, data) => api.patch(`/projects/${pid}/requirements/${rid}`, data),
  delete: (pid, rid) => api.delete(`/projects/${pid}/requirements/${rid}`),
  stats: (pid) => api.get(`/projects/${pid}/requirements/stats`),
};

export const projectsApi = {
  // ...现有方法
  stats: () => api.get('/projects/stats'),
};
```

## 6. 测试策略

### 6.1 后端测试（`backend/tests/test_requirements.py`）

| 测试类 | 覆盖内容 |
|--------|---------|
| `TestCreateRequirement` | 正常创建（含 display_id 验证）、title 空值 400、非法 priority/status 400、非成员 403 |
| `TestListRequirements` | 全量列表、status 筛选、title 模糊搜索、空结果、非成员 403 |
| `TestGetRequirement` | 正常获取、rid 不存在 404（已验证成员）、非成员 403 |
| `TestUpdateRequirement` | 部分更新各字段、非法值 400、非成员 403 |
| `TestDeleteRequirement` | 正常删除（含级联验证）、非成员 403 |
| `TestRequirementStats` | 各状态计数准确性、空项目统计、非成员 403 |
| `TestProjectStats` | 全局统计准确性（含新 Project 字段验证） |
| `TestCascadeDelete` | 删除项目 → requirements 级联清除 |

### 6.2 前端验收（手动）

- [ ] 创建需求 → display_id 即刻显示
- [ ] 统计卡片数字与列表一致
- [ ] 筛选时卡片全量不变、列表过滤
- [ ] 空 title 提交 → 表单下显示具体错误
- [ ] 非成员直接访问 URL → toast 提示无权限
- [ ] "测试流水线"按钮 disabled + tooltip
- [ ] 项目列表统计卡片正确

## 7. 风险与边界

| 风险 | 缓解 | 严重程度 |
|------|------|---------|
| display_id 依赖自增 PK，并发 INSERT 时顺序可能不连续 | SQLite 单写锁天然序列化，实际无风险；即使跳号也符合预期 | 低 |
| progress=0 语义不准确 | 前端项目列表进度条显示 0 是诚实的；#2 接入后切换 | 低 |
| manager 自由文本无用户关联 | spec 未要求，且 manager 可能非平台用户 | 低 |
| 中文枚举切换多语言需迁移 | 当前无 i18n 需求，后续迁移成本低（替换字符串） | 低 |

## 8. 实现顺序

按 tasks.md 的 8 个 task 依次执行：
1. Requirement 数据模型 → 2. Project 增强 → 3. Repository 层 → 4. Router → 5. Project Stats → 6. 后端测试 → 7. 前端 RequirementsPage → 8. 前端 ProjectsPage 改造

tasks.md 中已覆盖全部 8 个 task 的详细描述，不再重复。
