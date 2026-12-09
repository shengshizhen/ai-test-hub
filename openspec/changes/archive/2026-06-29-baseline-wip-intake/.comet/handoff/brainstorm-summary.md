# Brainstorm Summary

- Change: baseline-wip-intake
- Date: 2026-06-29

## 确认的技术方案

收编 main 未归属的 24 文件已实现 WIP，三条线索 + 跨切迁移：

1. **AppKey 直填（model-configuration）**：`ModelConfig.appkey_encrypted` Fernet 加密列；key 双源解析 **AppKey 优先 → 绑定 secret_id → 两者皆无报错**（不静默降级）；UI/API 全程末 4 位掩码；前端 ConfigPage 直填 + 展示 masked_appkey。
2. **画布移除（前端 only）**：删 CanvasPage / `/canvas` 路由 / 画布导航 / ProjectSwitcher；首页=项目卡、对话移至 `/chat`、NavBar 自取 user 按项目收缩；ProjectContext 持久 id 失效清空。**后端 pipeline/run API 全保留**（仅文案中文化）。
3. **幂等 schema 迁移**：`init_db` 去 drop_all、只 create_all（保留数据）；**启动钩子**幂等加列 `appkey_encrypted`（`PRAGMA table_info` 检测 + ALTER）。无 alembic。
4. **i18n/错误打磨**（实现级）：后端 router/auth 直返中文错误（matcher 列可用值、KeyError 带参数名）；前端 api.js 翻译 pydantic 校验错误数组；Login/Register 加载态+跳转。

## 关键取舍与风险

- **AppKey 落 ModelConfig 而非统一进 project-secrets**：直填即填即用 vs 秘钥库集中复用是两种心智，共存更贴合真实用法。
- **无 alembic**：原型阶段单 SQLite，alembic 属范围蔓延；幂等启动加列最小代价。风险：未来加列需复刻同模式。
- **画布后端成「无 UI 消费者」**：接受，保留供 API/skill 用；前端 5 个 pipeline CRUD 函数已确认无调用方 → **清理**。
- **init_db 不再清库**：靠幂等加列补偿已知漂移。
- **AppKey + secret_id 同时设置**：AppKey 优先（已实现默认），合理不另问。

## 测试策略

- AppKey 路径：直填密文落盘、优先级、皆无报错、掩码（单元+集成）。
- 迁移：缺列库启动补列、新库正常、已加列幂等跳过。
- 前端：`npm run build` 无 canvas/ProjectSwitcher/死代码残留引用。
- 后端全量：跑前移走 `backend/.env`（避免 `test_kek_missing_fails_fast` 环境假失败，见 memory）。

## Spec Patch

- `model-configuration`：MODIFY「api_key 加密存储」需求，新增 AppKey 直填路径（6 场景）。已写入 delta spec。
- `pipeline-canvas`：MODIFY「画布节点与连线」需求，移除前端可视化编辑器 UI 形态、保留后端图语义（5 场景）。已写入 delta spec。

## 已解决的 Open Question

1. **api.js pipeline 客户端死代码** → 清理 5 个画布 CRUD 函数（listPipelines/createPipeline/getPipeline/updatePipeline/deletePipeline）；保留 RunsPage 用的 triggerRun/getRun/listRuns 与后端 pipeline API。
2. **幂等加列位置** → 启动钩子（init_db 内，与 create_all 同处）。
