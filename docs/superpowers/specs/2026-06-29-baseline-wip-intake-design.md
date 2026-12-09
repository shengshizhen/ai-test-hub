---
comet_change: baseline-wip-intake
role: technical-design
canonical_spec: openspec
archived-with: 2026-06-29-baseline-wip-intake
status: final
---

# Design Doc — baseline-wip-intake（WIP 收编）

> 本 change 是**收编型**：main 工作区 24 文件 WIP 已实现完毕，本设计是反向提炼其技术决策 + 解决 2 个 open question，为 build 阶段的「核对 + 补测试/迁移/清理」提供参照。不重写既有实现。

## Context

main 累积了一批未归属的已实现 WIP，已引发过一次事故：`ModelConfig.appkey_encrypted` 列在既有库缺失，模型配置保存直接 500（已手工 ALTER 临时修复）。栈为 FastAPI + async SQLAlchemy/aiosqlite（`data/app.db`）+ React/Vite；**无 alembic**，schema 仅 `create_all` 建新表、从不对既有表加列（漂移根因）。三条线索已定型，本设计将其落为可验收规格与迁移。

## 架构与数据流

### AppKey key 解析流（调用期）

```
provider._ensure(cfg)
   │
   ├─ cfg.appkey_encrypted? ──是──► Fernet 内存解密 ──► key
   │   否
   ├─ cfg.secret_id? ────────是──► ProjectSecret.encrypted_value 解密 ──► key
   │   否
   └─ 需要 key 却两者皆无 ──────────────────────────────────────► ProviderError（不静默降级）
```

`_OpenAICompatClient` 与 `_AnthropicClient` 对称实现同一解析序。掩码：`masked_appkey()` / `masked_key()` 均只显末 4 位，未设返 `<unset>`。

### Schema 迁移流（启动期，幂等）

```
init_db()
  ├─ create_all（建缺失表，保留既有数据；不再 drop_all）
  └─ _ensure_column("model_configs", "appkey_encrypted"):
        PRAGMA table_info(model_configs) → 列名集合
        若无 appkey_encrypted → ALTER TABLE model_configs ADD COLUMN appkey_encrypted TEXT
        （nullable，无默认，与 model 定义一致；已存在则跳过）
```

## 文件变更清单（24 文件 → 4 主线）

| 主线 | 后端 | 前端 |
|------|------|------|
| AppKey 直填 | `db/models.py`(+列+masked_appkey)、`services/model_repository.py`、`routers/configs.py`、`services/provider.py` | `pages/ConfigPage.jsx` |
| 幂等迁移 | `db/session.py`(init_db) | — |
| 画布移除+项目优先 | `routers/pipelines.py`、`routers/runs.py`(仅文案) | `App.jsx`、`api.js`(清理死代码)、`context/ProjectContext.jsx`、删除 `CanvasPage.jsx`/`ProjectSwitcher.jsx` |
| i18n/打磨 | `auth.py`、`routers/{auth,projects,sessions,skills,suites}.py`、`agent/tools/registry.py` | `pages/{Login,Register,ProjectsPage}.jsx`、`index.css` |

## 关键技术决策

- **D1 AppKey 双源、AppKey 优先**：直填（落 ModelConfig）与秘钥库绑定（落 ProjectSecret）共存；调用解析序 AppKey→secret→报错。两者均 Fernet 加密、内存解密、全程掩码。
- **D2 幂等迁移、无 alembic**：`init_db` 改只 `create_all`；**启动钩子**幂等加列（`PRAGMA table_info`+`ALTER`）。已确认加列放启动钩子（与 create_all 同处，零额外运维）。
- **D3 画布移除前端 only**：删 CanvasPage/路由/导航/ProjectSwitcher；后端 pipeline/run API 全保留。已确认**清理 api.js 中 5 个画布 CRUD 死代码函数**（listPipelines/createPipeline/getPipeline/updatePipeline/deletePipeline，零调用方）；保留 RunsPage 用的 triggerRun/getRun/listRuns。
- **D4 项目优先骨架**：首页=项目卡、对话→`/chat`、NavBar 自取 user 按项目收缩；ProjectContext 持久 id 失效清空（不自动选首个）。
- **D5 i18n**：后端直返中文错误（matcher 列可用值、KeyError 带参数名）；前端 `_translate` 翻译 pydantic 校验错误数组。不引入 i18n 框架。

## 风险与权衡

- **既有库未迁移 → 漂移复现** → 启动期幂等 ALTER 兜底（D2）。
- **AppKey 与 secret_id 并存** → D1 明确 AppKey 优先，测试覆盖。
- **画布后端成无 UI 消费者** → 接受，保留供 API/skill；前端死代码已确认清理。
- **init_db 不再清库 → 未来列漂移无自动补偿** → 已知，靠幂等加列模式补。
- **ProjectContext 不自动选项目 → 老用户刷新落「无项目」态** → 可接受，首页即项目选择。

## 测试策略

- **AppKey**：直填密文落盘 / AppKey 优先于绑定秘钥 / 皆无调用报错 / 全程掩码。
- **迁移**：缺列库启动补列 / 新库正常建表 / 已加列幂等跳过。
- **前端**：`npm run build` 无 canvas、ProjectSwitcher、5 个死代码函数的残留引用。
- **后端全量**：跑前 `mv backend/.env backend/.env.bak`（避免 `test_kek_missing_fails_fast` 环境假失败，见 memory），跑完还原。

## 迁移与回滚

- **部署**：启动 → create_all → 幂等 ALTER 补 appkey_encrypted（若缺）。既有配置不受影响（新列 nullable）。
- **回滚**：appkey_encrypted nullable，回退后端安全；画布前端移除不可逆（产品决策）。
- **数据**：data/app.db 已有临时手工 ALTER 产物，幂等迁移检测到列已存在会跳过。
