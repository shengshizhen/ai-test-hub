## Why

main 工作区累积了一批**未归属的已实现 WIP**（24 文件，横跨后端模型配置 / 鉴权 / 多个 router 与前端重构）。它已经引发过一次线上 schema 漂移——`ModelConfig.appkey_encrypted` 列在 `data/app.db` 缺失，导致模型配置保存直接 500——且整批改动缺乏 OpenSpec 规格与验收。本 change 的目的是把这批 WIP **正式收编**：补齐规格、固化 schema 迁移、把「砍掉画布」这一产品决策写进 spec，使其可被验证与归档，避免长期游离成无人认领的脏树。

## What Changes

- **AppKey 直填（模型配置）**：`ModelConfig` 新增 `appkey_encrypted` 加密列；用户可在配置页**直接粘贴 API Key**（Fernet 加密落盘），与原有「绑定项目秘钥」二选一；provider 调用时 **AppKey 优先 → 回退 secret_id → 两者皆无则报错**；UI / API 响应全程掩码（末 4 位）。
- **画布移除（产品简化）**[**BREAKING · UX**]：删除前端 `CanvasPage`（React Flow 画布）、`/canvas` 路由与导航入口、`ProjectSwitcher` 下拉；首页由「对话」改为「项目卡片」（项目优先），对话移至 `/chat`；NavBar 改为自取用户态、按是否选中项目收缩导航。**后端 pipeline 图与 run 触发 API 全部保留**（仅错误文案中文化）。
- **Schema migration 收编**：`init_db` 由 `drop_all + create_all` 改为**幂等 `create_all`**（保留既有数据，不再每次启动清库）；为已存在的库补 `appkey_encrypted` 列的幂等迁移（取代之前手工 ALTER）。
- **i18n / 错误体验打磨**（实现级，非 spec 变更）：后端各 router 与 `auth.py` 的错误文案中文化并更具指引性（如 matcher 非法时列出可用值、`KeyError` 带上缺失参数名）；前端 `api.js` 将 pydantic 校验错误翻译为中文；`Login` / `Register` 增加载入态与登录后跳转。

## Capabilities

### New Capabilities

（无——本 change 是对既有能力的收编与调整，不引入新 capability。）

### Modified Capabilities

- `model-configuration`：「api_key 加密存储于项目秘钥库且全程掩码」需求新增 **AppKey 直填**路径——key 可来自**项目秘钥绑定**或**直接填写的 AppKey**，二者均 Fernet 加密、全程掩码；调用时 AppKey 优先、回退 secret_id、两者皆无则报错。
- `pipeline-canvas`：**前端可视化画布编辑器入口移除**（`/canvas` 路由、导航项、`CanvasPage` 删除）；后端 pipeline 图持久化 / 结构校验 / run 触发 API 保留。需求中「可视化画布编辑器」的前端 UI 形态相应调整。

## Impact

- **后端**：`db/models.py`（+列 + `masked_appkey`）、`db/session.py`（幂等初始化）、`services/{model_repository,provider}.py`、`routers/{configs,pipelines,runs,projects,sessions,skills,suites,auth}.py`、`auth.py`、`agent/tools/registry.py`。
- **前端**：`App.jsx`（路由 / 导航重构）、`api.js`（校验错误翻译）、`context/ProjectContext.jsx`（持久化 id 失效不再自动选首个项目）、`pages/{ConfigPage,Login,Register,ProjectsPage}.jsx`、`index.css`；**删除** `components/ProjectSwitcher.jsx`、`pages/CanvasPage.jsx`。
- **数据**：`data/app.db` 的 `model_configs` 需补 `appkey_encrypted` 列（已有临时手工 ALTER，本 change 固化为幂等迁移脚本）。
- **BREAKING（UX）**：画布前端入口消失；首页由「对话」改为「项目列表」；未选中项目时导航收缩。
