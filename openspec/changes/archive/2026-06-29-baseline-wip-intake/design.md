## Context

main 上有一批已实现但未归属的 WIP（24 文件），横跨三条独立线索：模型配置的 **AppKey 直填**、前端的**项目优先重构 + 画布移除**、以及贯穿全栈的**错误文案中文化**。它已造成过一次事故——`ModelConfig.appkey_encrypted` 列在既有库缺失，模型配置保存直接 500（已用手工 `ALTER TABLE` 临时修复）。当前栈：FastAPI + async SQLAlchemy/aiosqlite（`data/app.db`），React + Vite 前端；**项目无 alembic**，schema 仅靠 `Base.metadata.create_all` 创建新表，从不对既有表加列——这正是漂移根因。本设计把三条线索定型为可验收的规格与迁移。

约束：源码已实现且在工作区，本 change 不重写，只**收编**（补规格、固化迁移、记录决策）。

## Goals / Non-Goals

**Goals:**
- 把 AppKey 直填路径写成 `model-configuration` 的正式需求（含优先级与掩码语义）。
- 用幂等迁移替代手工 ALTER，杜绝 `appkey_encrypted` 类漂移复现。
- 把「砍画布」产品决策落进 `pipeline-canvas` 规格（前端编辑器入口移除、后端 API 保留）。
- 收编 i18n / 错误体验改动（实现级，不产生新 spec）。

**Non-Goals:**
- 不重写或大改既有实现；不引入新 capability。
- 不恢复画布前端；不动 4 个已归档 change 的主线 spec。
- 不引入 alembic 或 i18n 框架（原型阶段 YAGNI）。
- 不改 test-evaluation / skill-execution 等未涉及能力。

## Decisions

### D1. AppKey 与项目秘钥双源、AppKey 优先
key 解析顺序：`appkey_encrypted`（直接填）→ `secret_id` 指向的 `ProjectSecret`（绑定）→ 两者皆无则 `ProviderError`。两者均 Fernet 加密、内存解密、全程掩码。
- **为何 AppKey 落在 `ModelConfig` 而非统一进 `project-secrets`**：直填是「每条配置即填即用」的便利路径，与「秘钥库集中管理可复用」是两种使用心智；共存比强制二选一更贴合真实用法。
- **替代方案**：强制所有 key 走秘钥库（拒绝）——回退体验差，与已实现形态冲突。

### D2. 幂等 schema 迁移（无 alembic）
`init_db` 改为只 `create_all`（保留数据），并在启动时对 `model_configs` 做**幂等加列**：`PRAGMA table_info` 查无 `appkey_encrypted` 则 `ALTER TABLE ... ADD COLUMN appkey_encrypted TEXT`（nullable，无默认）。
- **为何不引入 alembic**：原型阶段、单 SQLite 文件，alembic 属范围蔓延；幂等 ALTER 与既有「create_all-only」风格一致、最小代价。
- **权衡**：未来再加列需复刻同一模式（启动期幂等补列）；可接受，记入风险。

### D3. 画布移除是「前端 only」
删除 `CanvasPage` / `/canvas` 路由 / 画布导航 / `ProjectSwitcher`；**保留** `pipelines.py`、`runs.py` 的图持久化 / 校验 / run 触发 API（仅文案中文化）。
- **为何保留后端**：评测流水线对 API / skill 驱动的 run 仍有价值；砍掉的是「可视化编辑器」这一重 UX，而非评测能力本身。
- **规格映射**：`pipeline-canvas` 中「可视化画布编辑器」的前端 UI 形态相应移除，后端图语义保留。

### D4. 项目优先的前端骨架
首页 `/` = 项目卡片页（原为对话页），对话移至 `/chat`；NavBar 自取用户态、未选项目时收缩导航；`ProjectContext` 在持久化 id 失效时**清空**而非自动选首个（强化「先选项目」）。
- **为何如此**：多用户/多项目后，项目是一等入口；自动选首个会误导用户进入错误项目上下文。

### D5. i18n 策略：后端直返中文 + 前端翻译校验错误
后端 router / auth 直接返回中文错误串（如 matcher 非法时列出可用值）；前端 `api.js` 把 FastAPI 的 pydantic 校验错误数组翻译成中文拼接。不引入 i18n 框架。
- **权衡**：文案散落各处、无多语扩展性——原型阶段面向中文单语用户，YAGNI。

## Risks / Trade-offs

- **既有库未跑迁移 → 漂移复现** → 启动期幂等 `ALTER` 兜底（D2）。
- **`appkey_encrypted` 与 `secret_id` 同时设置** → D1 明确 AppKey 优先，文档与测试覆盖。
- **画布后端成「无 UI 消费者」孤儿** → 接受：保留供 API/skill 使用；前端 `api.js` 残留 pipeline 客户端死代码待清理（见 Open Questions）。
- **`init_db` 不再清库 → 未来列漂移无自动补偿** → 已知，靠幂等 ALTER 模式手动补；记入教训。
- **`ProjectContext` 不再自动选项目 → 老用户刷新后可能落到「无项目」态** → 可接受：首页即项目选择，引导明确。

## Migration Plan

- **部署**：服务启动 → `create_all`（建缺失表）→ 幂等 `ALTER` 补 `appkey_encrypted`（若缺）。既有配置不受影响（新列 nullable）。
- **回滚**：`appkey_encrypted` 为 nullable，回退后端到旧版安全（旧代码忽略该列）；前端画布移除不可逆（产品决策）。
- **数据**：`data/app.db` 已有临时手工 ALTER 产物，幂等迁移会跳过（检测到列已存在）。

## Open Questions

1. **前端 `api.js` pipeline 客户端死代码**：画布移除后是否还有调用方？倾向**清理前端死代码、保留后端 pipeline API**——待 build 阶段确认调用关系后定。
2. **幂等加列的位置**：放进 `init_db` 启动钩子，还是独立迁移脚本？倾向**启动钩子**（与 `create_all` 同处，零额外运维）。
