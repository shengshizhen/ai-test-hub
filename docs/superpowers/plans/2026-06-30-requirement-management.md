---
change: requirement-management
design-doc: docs/superpowers/specs/2026-06-30-requirement-management-design.md
base-ref: 21cf998c00cc9d937f0bd19cd6e65e0fbb611d3d
archived-with: 2026-06-30-requirement-management
---

# requirement-management 实施计划

> 设计文档：[requirement-management 技术设计](../specs/2026-06-30-requirement-management-design.md)
> 任务清单：[tasks.md](../../../openspec/changes/requirement-management/tasks.md)

## 全局约束

1. **抗枚举 403 模式**：所有 `/api/projects/{pid}/requirements/*` 端点，非项目成员访问一律返回 403 `"禁止访问"`，不区分"项目不存在"与"无权限"。由 `require_project_member()` 依赖统一保证（与现有 `secrets`、`configs`、`suites`、`runs`、`sessions` 等 router 一致）。

2. **`require_project_member` 鉴权**：需求的所有端点均使用 `require_project_member()` 作为 FastAPI 依赖，不得使用 `get_current_user` 或自行实现鉴权。端点获取 `(project, member)` 元组后，从 `project.id` 取项目 ID 用于业务逻辑。

3. **前端错误提示必须具体可操作**：每个错误提示都要告诉用户"哪里出了问题 + 怎么解决"。禁止出现"操作失败"、"服务器错误"、"未知错误"等无指导意义的提示。遵循 Design Doc 4.2 节的错误码与提示映射表。网络异常独立处理："网络连接失败，请检查网络后重试"。

4. **中文优先**：所有前端文案、后端 `detail` 消息、Pydantic 校验错误提示均使用中文。

archived-with: 2026-06-30-requirement-management
---

## Task 1: Requirement 数据模型与迁移

### 目标

在 `backend/app/db/models.py` 新增 `Requirement` ORM 类，在 `init_db` 中确保表被创建。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/app/db/models.py` | 新增 `Requirement` 类（在 `ProjectMember` 类之后插入） |
| `backend/app/db/session.py` | `init_db` 中 `create_all` 已自动覆盖（`Base.metadata.create_all` 会根据模型创建新表），但需确认是否需要额外的列迁移逻辑（见实现要点） |

### 实现要点

1. **模型定义**（design doc 2.1）：
   ```python
   class Requirement(Base):
       __tablename__ = "requirements"
       id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
       project_id: Mapped[int] = mapped_column(
           ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
       )
       title: Mapped[str] = mapped_column(String(200), nullable=False)
       priority: Mapped[str] = mapped_column(String(8), default="中")
       status: Mapped[str] = mapped_column(String(8), default="待处理")
       manager: Mapped[str] = mapped_column(String(64), default="")
       create_date: Mapped[date] = mapped_column(Date, default=func.current_date())
   ```

2. **import 依赖**：需在 `models.py` 顶部确认 `date` 已从 `datetime` 导入，`func` 已从 `sqlalchemy` 导入。

3. **`init_db` 中的处理**：`create_all` 自动为新表建表。若数据库中已有旧数据文件（无 `requirements` 表），`create_all` 会自动创建。无需单独写 `CREATE TABLE` 逻辑。

4. **`display_id` 不在模型中**：`display_id`（格式 `RZ-{pk:05d}`）不存储为独立列，在 repository 层动态拼接返回。INSERT 提交后通过 `lastrowid` 获取 PK 并在同一事务中拼接，确保 CREATE 响应中即可获得。

### 验收标准

- [x] `backend/app/db/models.py` 中 `Requirement` 类定义正确，包含全部字段和 FK CASCADE
- [x] 启动后端（`python -m app.main` 或 `uvicorn`），确认数据库中 `requirements` 表被创建（可通过 `sqlite3 data/app.db ".schema requirements"` 验证）
- [x] 类型检查通过

archived-with: 2026-06-30-requirement-management
---

## Task 2: Project 模型增强

### 目标

在已有 `Project` 模型新增 `status`、`color`、`progress` 三列，更新 Pydantic schema，添加 migration 逻辑。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/app/db/models.py` | `Project` 类新增三列 |
| `backend/app/db/session.py` | `init_db` 中新增列迁移逻辑（`_ensure_project_columns`） |
| `backend/app/routers/projects.py` | `ProjectIn` 新增可选字段；`ProjectOut` 新增输出字段；`from_model` 更新 |

### 实现要点

1. **Project 模型新增列**：
   ```python
   # 在 Project 类中追加
   status: Mapped[str] = mapped_column(String(16), default="active")
   color: Mapped[str] = mapped_column(String(7), default="#7c3aed")
   progress: Mapped[int] = mapped_column(Integer, default=0)
   ```

2. **Migration 逻辑**（参考 `session.py` 中已有的 `_ensure_model_configs_appkey` 模式）：
   - 新增 `_ensure_project_columns` 异步函数
   - 对 `status`、`color`、`progress` 三列逐一检测 `PRAGMA table_info`，缺失则 `ALTER TABLE ADD COLUMN`
   - 添加列后，对已有项目行执行 `UPDATE projects SET status='active', color='#7c3aed', progress=0 WHERE status IS NULL`（每次只更新一行以避免锁问题，或用单个 UPDATE 直接批量填充）
   - 在 `init_db` 中 `create_all` 之后调用 `_ensure_project_columns`

3. **Pydantic Schema 更新**：
   - `ProjectIn`：新增 `status: Optional[str]`、`color: Optional[str]`、`progress: Optional[int]`，均为可选字段
   - `ProjectOut`：新增 `status: str`、`color: str`、`progress: int`，均为必返字段
   - `from_model` 类方法同步更新，映射新字段

4. **`create_project` 端点**：创建项目时如有传入 status/color/progress 则使用传入值，否则使用模型默认值。需在 repository 层 `create_project` 函数签名中支持这些可选参数。

### 验收标准

- [x] `GET /api/projects` 返回包含 `status`、`color`、`progress` 字段的项目列表
- [x] 已有项目（无新列数据的旧库）启动后自动填充默认值
- [x] 新建项目时可传入 status/color（可选），未传入时使用默认值
- [x] 类型检查通过，后端启动无报错

archived-with: 2026-06-30-requirement-management
---

## Task 3: Requirement Repository 服务层

### 目标

新建 `backend/app/services/requirement_repository.py`，实现需求的 CRUD + 统计 + display_id 生成。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/app/services/requirement_repository.py` | **新建**，实现全部服务函数 |
| `backend/app/services/__init__.py` | 可选：导出模块（如项目有导出惯例） |

### 实现要点

1. **函数签名与实现**（全部 `async`，使用 `AsyncSession`）：

   - `create_requirement(db, project_id, title, priority="中", status="待处理", manager="") -> Requirement`
     - INSERT 后 `await db.flush()` 获取 `lastrowid`（或直接 `await db.refresh(requirement)` 获取 `requirement.id`）
     - 在返回前将 `display_id` 设为实例属性（非持久化列），格式 `f"RZ-{requirement.id:05d}"`
     - 注意：`display_id` 不存库，是在 ORM 对象上动态设置的一个属性，供 router 层读取

   - `list_requirements(db, project_id, status=None, search=None) -> list[Requirement]`
     - 基础过滤：`WHERE project_id = :pid`
     - status 筛选：如果传入且非空字符串，追加 `WHERE status = :status`
     - search 模糊搜索：如果传入且非空，追加 `WHERE title LIKE '%' || :q || '%'`（SQLite 语法）
     - 按 `create_date DESC, id DESC` 排序

   - `get_requirement(db, project_id, req_id) -> Requirement | None`
     - `WHERE id = :req_id AND project_id = :project_id`（双重校验，防止跨项目访问）

   - `update_requirement(db, project_id, req_id, **fields) -> Requirement | None`
     - 先 `get_requirement` 获取 ORM 对象
     - 仅更新 fields 中非 None 的字段（`title`、`priority`、`status`、`manager`）
     - 不需要更新 `display_id`（它依赖 PK，PK 不变）

   - `delete_requirement(db, project_id, req_id) -> bool`
     - 先 `get_requirement`，存在则 `await db.delete(req)`，返回 `True`
     - 不存在返回 `False`

   - `get_stats(db, project_id) -> dict`
     - 单次查询返回：`{"total": N, "pending": N, "testing": N, "completed": N}`
     - 实现方式：`SELECT status, COUNT(*) FROM requirements WHERE project_id=:pid GROUP BY status`，然后在 Python 中组装结果

2. **参考现有 repository 风格**：`backend/app/services/` 下已有 `project_repository.py`、`secret_repository.py` 等，保持一致的 async/await 模式和错误处理风格。

3. **`display_id` 的动态设置**：在 `create_requirement` 函数内，flush 获取 PK 后设置 `req.display_id = f"RZ-{req.id:05d}"`，该属性不是数据库列，仅在内存中存在，通过 ORM 对象传回 router。

### 验收标准

- [x] 所有 6 个函数导入路径正确（如 `from app.services.requirement_repository import create_requirement`）
- [x] `display_id` 在创建后立即可用（格式 `RZ-00001`）
- [x] `list_requirements` 的 status 筛选和 search 模糊搜索逻辑正确
- [x] `get_stats` 返回准确的各状态计数
- [x] Python 类型检查通过（无 `Any` 类型警告）

archived-with: 2026-06-30-requirement-management
---

## Task 4: Requirements API Router

### 目标

新建 `backend/app/routers/requirements.py`，注册到 `main.py`，实现 6 个 REST 端点。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/app/routers/requirements.py` | **新建**，6 端点 + Pydantic schemas |
| `backend/app/main.py` | 注册新 router |

### 实现要点

1. **Router 注册**：
   ```python
   router = APIRouter(prefix="/api/projects/{pid}/requirements", tags=["requirements"])
   ```

2. **Pydantic Schemas**（与 design doc 3.1 完全一致）：
   - `RequirementIn`：`title` 必填（min_length=1, max_length=200），`priority` 可选（默认为"中"，pattern 校验），`status` 可选（默认为"待处理"，pattern 校验），`manager` 可选（默认为""，max_length=64）
   - `RequirementUpdate`：全部字段 `Optional`，pattern 校验同 `RequirementIn`
   - `RequirementOut`：包含 `id`、`display_id`、`project_id`、`title`、`priority`、`status`、`manager`、`create_date`（str 格式 "YYYY-MM-DD"）
   - `RequirementStats`：`total`、`pending`、`testing`、`completed`，全部 int

3. **6 个端点实现**：

   | 方法 | 路径 | 鉴权 | 说明 |
   |------|------|------|------|
   | `GET /` | `/{pid}/requirements` | `require_project_member()` | 列表，query params: `status`、`q` |
   | `POST /` | `/{pid}/requirements` | `require_project_member()` | 新建，返回 201 + `RequirementOut` |
   | `GET /stats` | `/{pid}/requirements/stats` | `require_project_member()` | 统计，返回 `RequirementStats` |
   | `GET /{rid}` | `/{pid}/requirements/{rid}` | `require_project_member()` | 详情；rid 不存在返回 404 |
   | `PATCH /{rid}` | `/{pid}/requirements/{rid}` | `require_project_member()` | 部分更新；rid 不存在返回 404 |
   | `DELETE /{rid}` | `/{pid}/requirements/{rid}` | `require_project_member()` | 删除，返回 204 |

4. **鉴权模式**（与现有 `secrets`、`configs` 等 router 一致）：
   ```python
   async def create_requirement(
       payload: RequirementIn,
       ctx: tuple[Project, object] = Depends(require_project_member()),
       db: AsyncSession = Depends(get_session),
   ):
       project, _member = ctx
       # 使用 project.id
   ```

5. **错误处理映射**（严格遵循 design doc 4.2）：
   - title 为空：Pydantic 自动校验 → 422，前端映射为"请输入需求标题"
   - priority/status 非法：Pydantic pattern 校验 → 422，前端映射为具体提示
   - 非成员：`require_project_member` → 403 `"禁止访问"`
   - rid 不存在：`get_requirement` 返回 None → 404 `"需求不存在或已被删除"`
   - 非成员访问详情端点（rid 不存在）：先过 `require_project_member` 挡掉非成员（403），再判断 rid 是否存在（404）——顺序不能颠倒

6. **`main.py` 注册**：参考现有 `app.include_router(projects.router)` 等模式，加入 `requirements.router`。

7. **`display_id` 的输出**：router 的 `from_model` 类方法（或直接在端点中构造 `RequirementOut`）需要从 ORM 对象读取动态设置的 `display_id` 属性。建议在 repository 层的 `create_requirement` 和 `list_requirements`/`get_requirement` 中都设置该属性（对已有数据，通过 `req.id` 动态拼接）。

### 验收标准

- [x] `curl -X POST /api/projects/1/requirements -d '{"title":"测试需求"}'` 返回 201 + 含 `display_id` 的完整对象
- [x] `curl /api/projects/1/requirements` 返回列表
- [x] `curl "/api/projects/1/requirements?status=待处理&q=测试"` 正确筛选
- [x] `curl /api/projects/1/requirements/stats` 返回 `{total, pending, testing, completed}`
- [x] `curl /api/projects/1/requirements/1` (不存在时) 返回 404
- [x] 非成员访问返回 403 `"禁止访问"`
- [x] `curl -X DELETE /api/projects/1/requirements/1` 返回 204
- [x] 后端启动无 import 错误

archived-with: 2026-06-30-requirement-management
---

## Task 5: Project Stats 端点

### 目标

在 `backend/app/routers/projects.py` 新增 `GET /api/projects/stats` 端点，返回全局项目统计。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/app/routers/projects.py` | 新增 stats endpoint + `ProjectStatsOut` schema |
| `backend/app/services/project_repository.py` | 可能需要新增 `get_project_stats` 函数 |

### 实现要点

1. **`ProjectStatsOut` Schema**（design doc 3.2）：
   ```python
   class ProjectStatsOut(BaseModel):
       total_projects: int
       active_projects: int
       total_testcases: int   # = sum(all projects' requirements count)
       pending_defects: int   # 预留，固定返回 0
   ```

2. **端点签名**：
   ```python
   @router.get("/stats", response_model=ProjectStatsOut)
   async def get_project_stats(
       db: AsyncSession = Depends(get_session),
       current_user: User = Depends(get_current_user),
   ):
   ```
   注意：stats 是全局统计（用户可见的所有项目），使用 `get_current_user` 鉴权而非 `require_project_member`（不需要项目级路径参数）。

3. **统计计算**：
   - `total_projects`：`SELECT COUNT(*) FROM projects p JOIN project_members pm ON p.id=pm.project_id WHERE pm.user_id=:uid`
   - `active_projects`：同上 + `AND p.status='active'`
   - `total_testcases`：`SELECT COUNT(*) FROM requirements r JOIN project_members pm ON r.project_id=pm.project_id WHERE pm.user_id=:uid`
   - `pending_defects`：固定返回 `0`

4. **注意**：需先完成 Task 1（Requirement 模型）和 Task 2（Project status 列），此端点才能正确统计。实现计划上建议在 Task 4 之后执行此任务，因为需要 Requirement 表存在。

5. **ProjectIn/ProjectOut 已包含新字段**（Task 2 已完成），若创建项目时需要支持传入 status/color，需更新 `create_project` 端点和 `project_repository.create_project` 函数。

### 验收标准

- [x] `curl /api/projects/stats` 返回 `{total_projects, active_projects, total_testcases, pending_defects}` 四字段
- [x] `total_testcases` 等于当前用户可见项目的需求总数
- [x] `pending_defects` 恒为 `0`
- [x] 未登录返回 401（由 `get_current_user` 保证）

archived-with: 2026-06-30-requirement-management
---

## Task 6: 后端测试

### 目标

新建 `backend/tests/test_requirements.py`，覆盖需求 CRUD 全流程 + 抗枚举 403 + Project stats。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `backend/tests/test_requirements.py` | **新建**，全部测试用例 |
| `backend/tests/test_projects.py` | 按需更新：验证 ProjectOut 新字段 |
| `backend/tests/conftest.py` | 阅读确认现有 fixture 是否可复用 |

### 实现要点

1. **测试结构**（参考现有 `backend/tests/test_rbac.py` 等文件的 fixture 和 client 使用模式）：

   - `TestCreateRequirement`：正常创建（验证 display_id 格式 `RZ-\d{5}`）、title 空值 400、非法 priority 400、非法 status 400、非成员 403
   - `TestListRequirements`：全量列表、status 筛选、title 模糊搜索、空结果、非成员 403
   - `TestGetRequirement`：正常获取、rid 不存在 404（已验证成员身份后）、非成员 403
   - `TestUpdateRequirement`：部分更新各字段（只传 title/只传 priority/只传 status/只传 manager）、更新 display_id 不变（PK 不变）、非法值 400、非成员 403
   - `TestDeleteRequirement`：正常删除（验证 204 + 再次 GET 返回 404）、非成员 403
   - `TestRequirementStats`：各状态计数准确性（创建多个不同 status 的需求后验证计数）、空项目统计（全为 0）、非成员 403
   - `TestProjectStats`：全局统计准确性（验证 `total_projects`、`active_projects`、`total_testcases` 计数）、验证 ProjectOut 包含新字段 status/color/progress
   - `TestCascadeDelete`：删除项目 → 该项目的 requirements 被级联清除

2. **Fixture 复用**：
   - 使用已有的 `client`（`httpx.AsyncClient`）
   - 创建测试用户、项目、项目成员 setup fixture
   - 参考 `test_rbac.py` 的 auth fixture 模式（注册 + 登录 + 获取 cookie）

3. **非成员 403 测试的关键验证**：
   - 创建用户 A 的项目 P1
   - 用户 B 尝试访问 `/api/projects/{p1_id}/requirements` → 期望 403
   - 验证响应体 `{"detail": "禁止访问"}`

4. **`test_projects.py` 更新**：如果已有测试验证 `ProjectOut` 字段，需确认新增的 status/color/progress 字段不会导致断言失败。如有字段列表严格校验，更新期望值。

### 验收标准

- [x] `cd backend && python -m pytest tests/test_requirements.py -x -q` 全部通过
- [x] `cd backend && python -m pytest tests/ -x -q` 全量测试（含已有测试）全部通过
- [x] 每个测试类中均有 403 抗枚举用例
- [x] 级联删除测试验证 FK CASCADE 生效
- [x] 测试覆盖 display_id 格式验证

archived-with: 2026-06-30-requirement-management
---

## Task 7: 前端 RequirementsPage

### 目标

新建 `frontend/src/pages/RequirementsPage.jsx`，实现需求管理页面（统计卡片 + 筛选 + 表格 + 新建/编辑弹窗）。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `frontend/src/pages/RequirementsPage.jsx` | **新建** |
| `frontend/src/api.js` | 新增 `requirementsApi` 和 `projectsApi.stats` 方法 |
| `frontend/src/App.jsx` | 新增 `/projects/:pid/requirements` 路由（懒加载） |

### 实现要点

1. **`api.js` 新增方法**（design doc 5.5）：
   ```javascript
   export const requirementsApi = {
     list: (pid, params) => request("GET", `/projects/${pid}/requirements`, { params }), // 注意：query string 需手动拼接 或 修改 request 支持 params
     create: (pid, data) => request("POST", `/projects/${pid}/requirements`, { body: data }),
     get: (pid, rid) => request("GET", `/projects/${pid}/requirements/${rid}`),
     update: (pid, rid, data) => request("PATCH", `/projects/${pid}/requirements/${rid}`, { body: data }),
     delete: (pid, rid) => request("DELETE", `/projects/${pid}/requirements/${rid}`),
     stats: (pid) => request("GET", `/projects/${pid}/requirements/stats`),
   };
   ```
   - 注意：`request` 函数目前不支持 `params` 参数。`list` 方法中筛选参数 `?status=&q=` 需要手动构建 URL query string，或扩展 `request` 函数支持 `params` 对象自动拼接。建议在 `requirementsApi.list` 内部手动构建 query string（更简单，影响面小）。

2. **`projectsApi.stats` 新增**：
   ```javascript
   export const projectsApi = {
     // ...现有方法保持不动
     stats: () => request("GET", "/projects/stats"),
   };
   ```
   注意：当前 `api.js` 中的项目方法是直接挂在 `api` 对象上的（如 `api.listProjects`），并非独立 `projectsApi` 对象。新增的 `stats` 方法应直接挂到 `api` 对象上，如 `api.projectStats: () => request("GET", "/projects/stats")`。

3. **`RequirementsPage` 组件结构**（design doc 5.3）：

   - **状态管理**：
     - `useParams()` 获取 `:pid`
     - 三个 `useEffect`：获取项目信息（名称/颜色）、stats、需求列表
     - 筛选 state：`filterStatus`、`searchQuery`
     - 弹窗 state：`dialogOpen`、`editingReq`（null 为新建，非 null 为编辑）、表单字段

   - **PageHeader**：面包屑（项目列表 > 项目名 > 需求管理）+ 新建需求按钮

   - **StatsCards**：4 个统计卡片（需求总数 / 待处理 / 测试中 / 已完成），**始终全量显示**，不受筛选影响

   - **FilterBar**：
     - 状态筛选按钮组：全部 / 待处理 / 测试中 / 已完成，点击切换 `filterStatus`
     - 搜索输入框：`onChange` 更新 `searchQuery`，使用 debounce（300ms）触发列表刷新

   - **RequirementTable**：
     - 列：display_id（需求 ID）/ 标题 / 优先级（彩色标签：高=红色、中=黄色、低=灰色）/ 状态（标签：待处理=蓝色、测试中=橙色、已完成=绿色）/ 负责人 / 创建日期 / 操作
     - 操作列：编辑按钮 + 删除按钮 + 「测试流水线」按钮（`disabled` + `title="即将开放"` tooltip）
     - 空状态：无需求时显示"暂无需求，点击上方按钮新建"

   - **RequirementDialog**（弹窗）：
     - title 输入框（必填，maxLength=200）
     - priority 下拉（高/中/低，默认"中"）
     - status 下拉（待处理/测试中/已完成，默认"待处理"）
     - manager 输入框（可选，maxLength=64）
     - 保存按钮 + 取消按钮
     - 表单校验：title 为空时在字段下方显示红色错误提示
     - 编辑模式下预填现有值

4. **错误处理**（严格遵循 design doc 4.2 + 4.3）：
   - 400/422 错误：在表单对应字段下方显示红色错误提示（使用后端返回的 `detail`）
   - 403 错误：toast 提示"您不是该项目的成员，无法查看需求"
   - 404 错误：toast 提示"该需求不存在或已被删除"
   - 500 错误：toast 提示"操作失败，请稍后重试"
   - 网络异常：toast 提示"网络连接失败，请检查网络后重试"
   - **禁止模糊提示**：不得出现"操作失败"、"服务器错误"、"未知错误"等无指导意义文案

5. **CSS 样式**：使用项目已有的 CSS 约定（查看 `frontend/src/` 下现有 `.css` 文件的类名命名风格）。建议新增样式追加到 `frontend/src/index.css` 或页面内联 `<style>`。

6. **路由注册**（`App.jsx`）：
   ```jsx
   import { lazy, Suspense } from "react";  // 如果尚未导入
   const RequirementsPage = lazy(() => import("./pages/RequirementsPage.jsx"));
   // 在 <Routes> 中新增：
   <Route path="/projects/:pid/requirements" element={
     <ProtectedRoute><RequirementsPage /></ProtectedRoute>
   } />
   ```
   注意：`RequirementsPage` 不依赖 `ProjectContext`（design doc 5.2），因此不需要包裹在 `RequireProject` 中。但需要保留 `ProtectedRoute` 确保登录态。

### 验收标准

- [x] `npm run build` 无报错
- [x] 访问 `/projects/:pid/requirements` 页面正常渲染
- [x] 创建需求后 display_id 即刻显示在表格中
- [x] 统计卡片数字与列表数据一致
- [x] 状态筛选时卡片全量不变，仅列表过滤
- [x] 搜索框输入后列表按标题模糊匹配过滤
- [x] 空 title 提交时表单下方显示"请输入需求标题"
- [x] 非成员直接访问 URL 看到 toast"您不是该项目的成员，无法查看需求"
- [x] 「测试流水线」按钮 disabled + tooltip "即将开放"
- [x] 编辑需求弹窗预填现有值，保存后列表刷新
- [x] 删除需求有确认弹窗，删除后列表刷新
- [x] 优先级和状态标签颜色正确

archived-with: 2026-06-30-requirement-management
---

## Task 8: 前端 ProjectsPage 改造

### 目标

改造 `frontend/src/pages/ProjectsPage.jsx`，新增统计卡片、状态筛选、项目行点击跳转至需求页。

### 涉及文件

| 文件 | 操作 |
|------|------|
| `frontend/src/pages/ProjectsPage.jsx` | 改造现有页面 |
| `frontend/src/api.js` | 确认 `projectStats` 方法已存在（Task 7 中已添加） |

### 实现要点

1. **统计卡片行**（在项目列表上方）：
   - 4 个卡片：项目总数 / 进行中 / 用例（需求总数） / 缺陷待处理
   - 页面加载时调用 `api.projectStats()` 获取数据
   - 卡片样式参考设计稿/现有卡片模式，使用 flexbox 排列

2. **状态筛选按钮组**（在统计卡片和项目列表之间）：
   - 按钮：全部 / 进行中（active）/ 草稿（draft）/ 已归档（archived）
   - 点击切换筛选状态，前端本地过滤 `projects` 数组（不需要后端接口支持）
   - `c = projects.filter(p => filter === 'all' ? true : p.status === filter)`

3. **项目行点击跳转**：
   - 当前行为：点击项目名或进入箭头 → `setCurrent(p.id); nav("/chat")`
   - 改造后：点击项目名或进入箭头 → `setCurrent(p.id); nav(`/projects/${p.id}/requirements`)`
   - 或者保留点击项目名跳转需求页，新增一个独立按钮进入对话

   建议方案（最小改动）：将项目卡片的点击目标改为 `/projects/${p.id}/requirements`，在项目卡片中新增一个"进入对话"快捷按钮（小图标按钮）跳转到 `/chat`。

4. **项目卡片展示增强**：
   - 在项目卡片中显示 status 标签（如"进行中"绿色、"草稿"灰色、"已归档"灰色）
   - 显示 color 色块（小圆点或左边框色条）
   - 显示 progress 进度条（0-100）
   - `created_at` 日期继续显示在副标题位置

5. **新建项目表单增强**：
   - 在现有"项目名称"输入框基础上，可选新增 status 下拉和 color 颜色选择器
   - status 默认为 `active`（不选即可）
   - color 可提供几个预设色块供选择（如 `#7c3aed`、`#3b82f6`、`#10b981`、`#f59e0b`、`#ef4444`），或使用 `<input type="color">`

6. **错误处理**：
   - 统计接口加载失败时，卡片显示为 0（不阻塞页面渲染），toast 提示"统计加载失败"
   - 项目操作（创建/重命名/删除）的错误处理保持现有模式

7. **保持现有功能不变**：
   - 成员管理（展开/收起、添加、移除）
   - 秘钥管理（展开区内的创建/删除）
   - 重命名（owner 内联编辑）
   - 删除（owner 确认弹窗）
   - 设为当前（member 可见）

### 验收标准

- [x] `npm run build` 无报错
- [x] 项目列表上方显示 4 个统计卡片，数字正确
- [x] 状态筛选按钮可切换项目显示范围
- [x] 点击项目名跳转至 `/projects/:pid/requirements`
- [x] 项目卡片显示 status 标签、color 色块、progress 进度条
- [x] 新建项目时可选择 status 和 color
- [x] 已有项目默认显示 status="进行中"、color="#7c3aed"、progress=0
- [x] 重命名、删除、成员管理、秘钥管理功能不变

archived-with: 2026-06-30-requirement-management
---

## 执行顺序与依赖

```
Task 1 (Requirement 模型)
  └─▶ Task 2 (Project 增强) ──▶ Task 5 (Project Stats 端点)
  └─▶ Task 3 (Repository)  ──▶ Task 4 (Requirements Router) ──▶ Task 6 (后端测试)
                                                                      │
Task 4 (Requirements Router) ──▶ Task 7 (前端 RequirementsPage) ──▶ Task 8 (前端 ProjectsPage 改造)
```

- Task 1 和 Task 2 可并行或顺序执行（互不依赖）
- Task 3 依赖 Task 1（需要 Requirement 模型）
- Task 4 依赖 Task 3（需要 repository）
- Task 5 依赖 Task 1 + Task 2（需要 Requirement 表和 Project status 列）
- Task 6 依赖 Task 4 + Task 5（需要全部后端端点就绪）
- Task 7 依赖 Task 4（需要后端 API 就绪）
- Task 8 依赖 Task 5 + Task 7（需要 Project Stats API 和需求页路由）

建议执行策略：**Task 1 → Task 2 → (Task 3 → Task 4) → Task 5 → Task 6，然后 Task 7 → Task 8**。其中 Task 3→4 是紧密连续依赖；Task 5 可在 Task 4 进行中或完成后执行。
