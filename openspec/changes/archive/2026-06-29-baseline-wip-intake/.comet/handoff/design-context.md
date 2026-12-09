# Comet Design Handoff

- Change: baseline-wip-intake
- Phase: design
- Mode: compact
- Context hash: 87939119328858ac538f9ba28e7e56e80dfc4e2e28a01631a71242174b1e48c4

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/baseline-wip-intake/proposal.md

- Source: openspec/changes/baseline-wip-intake/proposal.md
- Lines: 1-28
- SHA256: 611096ce19c91591b17fd20bd55f7ce0a81acf6ae400e6bef2158940d4b2a1cf

```md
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
```

## openspec/changes/baseline-wip-intake/design.md

- Source: openspec/changes/baseline-wip-intake/design.md
- Lines: 1-63
- SHA256: f37103f4ee88ea9418be4f4b644fe794cdc1a1242164470c3296f77ed960127b

```md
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
```

## openspec/changes/baseline-wip-intake/tasks.md

- Source: openspec/changes/baseline-wip-intake/tasks.md
- Lines: 1-39
- SHA256: 23977ec17eccfdb3e4082bbd8843754c309996d0bd7e2656049b9ea1e1745cdd

```md
# Tasks — baseline-wip-intake

> 本 change 是**收编**已实现的 24 文件 WIP：多数代码已在工作区，任务以「核对实现是否符合新规格 + 补齐迁移/测试/清理缺口」为主。

## 1. AppKey 直填（模型配置）

- [ ] 1.1 核对 `ModelConfig.appkey_encrypted` 列与 `masked_appkey()` 实现，确认与 `model-configuration` delta spec 一致（密文落盘、末 4 位掩码、未设返 `<unset>`）
- [ ] 1.2 核对 `configs.py`：`ConfigIn.appkey` 接收 → `encrypt_secret` 加密落盘 → `del appkey_encrypted` 内存即弃；`ConfigOut.masked_appkey` 透出
- [ ] 1.3 核对 `model_repository.create_config` 接受并写入 `appkey_encrypted`
- [ ] 1.4 核对 `provider.py` 双源 key 解析（AppKey 优先 → `secret_id` → 皆无报错），`_OpenAICompatClient` 与 `_AnthropicClient` 对称
- [ ] 1.5 核对 `ConfigPage.jsx`：appkey 输入框（password）+ 已配置区展示 `masked_appkey`
- [ ] 1.6 补 AppKey 路径测试：直填密文落盘、AppKey 优先于绑定秘钥、两者皆无调用报错、全程掩码

## 2. Schema 迁移收编

- [ ] 2.1 核对 `init_db` 改为幂等 `create_all`（保留数据，去掉 `drop_all`）
- [ ] 2.2 实现启动期幂等加列：`PRAGMA table_info(model_configs)` 检测无 `appkey_encrypted` 则 `ALTER TABLE ... ADD COLUMN appkey_encrypted TEXT`
- [ ] 2.3 补迁移测试：既有库（缺列）启动后自动补列、新库正常建表、已加列幂等跳过

## 3. 画布移除（前端）+ 项目优先重构

- [ ] 3.1 核对删除 `CanvasPage.jsx` + `/canvas` 路由 + 画布导航项 + 懒加载引入
- [ ] 3.2 核对删除 `ProjectSwitcher.jsx` 及 NavBar 中对其引用
- [ ] 3.3 核对 `App.jsx`：首页 `/` = ProjectsPage、对话移至 `/chat`、NavBar 自取 user、未选项目时收缩导航、登出走 `window.location`
- [ ] 3.4 核对 `ProjectContext.jsx`：持久化 id 失效时清空（不自动选首个项目）
- [ ] 3.5 前端 `npm run build` 通过，无 canvas/ProjectSwitcher 残留引用

## 4. i18n / 错误体验打磨

- [ ] 4.1 核对后端各 router + `auth.py` 错误文案中文化（pipelines/runs/projects/skills/suites/sessions/auth/registry，如 matcher 非法列出可用值、KeyError 带缺失参数名）
- [ ] 4.2 核对 `api.js`：`_translate` 翻译 pydantic 校验错误数组 + 友好回退文案
- [ ] 4.3 核对 `Login.jsx` / `Register.jsx`：加载态 + 登录/注册后跳转

## 5. 范围收尾与验收

- [ ] 5.1 解决 Open Question：核查 `api.js` pipeline 客户端调用方，清理前端死代码（保留后端 pipeline API）
- [ ] 5.2 后端全量测试通过（注意本地 `backend/.env` 致 `test_kek_missing_fails_fast` 假失败，跑前移走 .env）
- [ ] 5.3 前端 `npm run build` 通过
- [ ] 5.4 验收场景对照：AppKey 直填成功、双路径均掩码、项目卡首页、无画布入口、无 key 调用报错、Login/Register 正常
```

## openspec/changes/baseline-wip-intake/specs/model-configuration/spec.md

- Source: openspec/changes/baseline-wip-intake/specs/model-configuration/spec.md
- Lines: 1-28
- SHA256: cd6deba8a37b835d25ffc4668d037e0f8717541de85701861e8d4c7505812a22

```md
## MODIFIED Requirements

### Requirement: api_key 加密存储于项目秘钥库且全程掩码
系统 SHALL 允许项目成员以下两种方式之一为模型配置提供 api_key：（a）**绑定一个项目加密秘钥**（见 `project-secrets` 能力），或（b）在配置上**直接填写 AppKey**；两种方式 SHALL 均以 Fernet 密文持久化，运行时调用时在内存中解密。系统 SHALL NOT 在任何持久化存储、日志或响应中以明文保存或返回 key；UI、API 响应、日志 SHALL 对 key 全程掩码（仅显末 4 位）。provider 调用解析 key 时 SHALL 按 **AppKey 优先 → 绑定的项目秘钥 → 两者皆无则报错**的顺序解析，SHALL NOT 在两者皆无时静默降级为无 key 调用。

#### Scenario: 绑定项目秘钥密文落盘
- **WHEN** 项目成员保存一个 provider 配置并选择绑定一个项目秘钥
- **THEN** 配置记录持有该秘钥引用（`secret_id`），秘钥仅以密文（`ProjectSecret.encrypted_value`）存储，配置记录不含明文 key

#### Scenario: AppKey 直填密文落盘
- **WHEN** 项目成员保存一个 provider 配置并直接填写 AppKey
- **THEN** 系统 Fernet 加密 AppKey 后写入该配置的 `appkey_encrypted` 列，持久化记录不含明文 key

#### Scenario: AppKey 优先于绑定秘钥
- **WHEN** 一个配置同时填写了 AppKey 并绑定了项目秘钥
- **THEN** provider 调用使用由 AppKey 解密得到的 key

#### Scenario: 无 key 配置调用被拒
- **WHEN** 一个配置既未填 AppKey 也未绑定秘钥，且 provider 调用需要 key
- **THEN** 系统返回明确错误（不静默降级为无 key 调用）

#### Scenario: UI 与日志掩码
- **WHEN** 任意页面、API 响应或日志需要展示 key 相关信息
- **THEN** 仅显示掩码（如 ****1234），不出现完整 key；AppKey 与绑定秘钥均掩码

#### Scenario: 调用时内存解密不持久化
- **WHEN** provider 发起调用需要 api_key
- **THEN** 系统在内存中解密喂给 SDK，解密值不写回任何持久存储
```

## openspec/changes/baseline-wip-intake/specs/pipeline-canvas/spec.md

- Source: openspec/changes/baseline-wip-intake/specs/pipeline-canvas/spec.md
- Lines: 1-24
- SHA256: fa070abd9f4bb69f14cca11962de26cbcc9acb7f9882c226413b6a9794d72048

```md
## MODIFIED Requirements

### Requirement: 画布节点与连线
系统 SHALL 通过 API 接受并持久化评测流程图：节点类型 SHALL 限定为评测域四类——`dataset`（引用一个项目内 TestSuite）、`model`（引用一个项目内 ModelConfig）、`rule`（设默认 matcher）、`run`（触发执行并汇出结果）；节点间 SHALL 以有向连线表达数据流；同一图 SHALL 允许放置多个 model 节点以表达横评扇出；系统 SHALL NOT 支持任意条件分支、循环或自定义代码节点。作为产品简化，系统**不再在前端提供可视化画布编辑器 UI**，但 SHALL 继续通过后端 API 维护上述图语义，供 API / skill 驱动的 run 使用。

#### Scenario: 组装评测流程
- **WHEN** 成员通过 API 提交并连接 dataset、model、rule、run 节点
- **THEN** 系统记录节点与其有向连线，形成评测流程图

#### Scenario: 多模型扇出
- **WHEN** 图中放置多个 model 节点并连向 run
- **THEN** 触发 run 时系统对全部 model 节点执行横评（用例集 × 各模型）

#### Scenario: 节点引用项目资源
- **WHEN** 成员配置 dataset/model 节点
- **THEN** 节点引用该项目内的 TestSuite / ModelConfig；跨项目引用被拒

#### Scenario: 不支持的控制流被拒
- **WHEN** 成员试图配置条件分支/循环/自定义代码节点
- **THEN** 系统后端拒绝此类图（不提供此类节点类型）

#### Scenario: 前端不再提供可视化画布编辑器
- **WHEN** 成员在前端导航中寻找画布入口
- **THEN** 系统不提供画布编辑器页面或导航项（`/canvas` 路由与画布导航已移除），后端 pipeline API 仍可用
```

