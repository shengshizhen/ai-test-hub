# Tasks — baseline-wip-intake

> 本 change 是**收编**已实现的 24 文件 WIP：多数代码已在工作区，任务以「核对实现是否符合新规格 + 补齐迁移/测试/清理缺口」为主。

## 1. AppKey 直填（模型配置）

- [x] 1.1 核对 `ModelConfig.appkey_encrypted` 列与 `masked_appkey()` 实现，确认与 `model-configuration` delta spec 一致（密文落盘、末 4 位掩码、未设返 `<unset>`）
- [x] 1.2 核对 `configs.py`：`ConfigIn.appkey` 接收 → `encrypt_secret` 加密落盘 → `del appkey_encrypted` 内存即弃；`ConfigOut.masked_appkey` 透出
- [x] 1.3 核对 `model_repository.create_config` 接受并写入 `appkey_encrypted`
- [x] 1.4 核对 `provider.py` 双源 key 解析（AppKey 优先 → `secret_id` → 皆无报错），`_OpenAICompatClient` 与 `_AnthropicClient` 对称
- [x] 1.5 核对 `ConfigPage.jsx`：appkey 输入框（password）+ 已配置区展示 `masked_appkey`
- [x] 1.6 补 AppKey 路径测试：直填密文落盘、AppKey 优先于绑定秘钥、两者皆无调用报错、全程掩码

## 2. Schema 迁移收编

- [x] 2.1 核对 `init_db` 改为幂等 `create_all`（保留数据，去掉 `drop_all`）
- [x] 2.2 实现启动期幂等加列：`PRAGMA table_info(model_configs)` 检测无 `appkey_encrypted` 则 `ALTER TABLE ... ADD COLUMN appkey_encrypted TEXT`
- [x] 2.3 补迁移测试：既有库（缺列）启动后自动补列、新库正常建表、已加列幂等跳过

## 3. 画布移除（前端）+ 项目优先重构

- [x] 3.1 核对删除 `CanvasPage.jsx` + `/canvas` 路由 + 画布导航项 + 懒加载引入
- [x] 3.2 核对删除 `ProjectSwitcher.jsx` 及 NavBar 中对其引用
- [x] 3.3 核对 `App.jsx`：首页 `/` = ProjectsPage、对话移至 `/chat`、NavBar 自取 user、未选项目时收缩导航、登出走 `window.location`
- [x] 3.4 核对 `ProjectContext.jsx`：持久化 id 失效时清空（不自动选首个项目）
- [x] 3.5 前端 `npm run build` 通过，无 canvas/ProjectSwitcher 残留引用

## 4. i18n / 错误体验打磨

- [x] 4.1 核对后端各 router + `auth.py` 错误文案中文化（pipelines/runs/projects/skills/suites/sessions/auth/registry，如 matcher 非法列出可用值、KeyError 带缺失参数名）
- [x] 4.2 核对 `api.js`：`_translate` 翻译 pydantic 校验错误数组 + 友好回退文案
- [x] 4.3 核对 `Login.jsx` / `Register.jsx`：加载态 + 登录/注册后跳转

## 5. 范围收尾与验收

- [x] 5.1 解决 Open Question：核查 `api.js` pipeline 客户端调用方，清理前端死代码（保留后端 pipeline API）
- [x] 5.2 后端全量测试通过（注意本地 `backend/.env` 致 `test_kek_missing_fails_fast` 假失败，跑前移走 .env）
- [x] 5.3 前端 `npm run build` 通过
- [x] 5.4 验收场景对照：AppKey 直填成功、双路径均掩码、项目卡首页、无画布入口、无 key 调用报错、Login/Register 正常

## Build 阶段最终审查记录（review_mode=standard）

<!-- review skipped: skill unavailable —— requesting-code-review skill 未安装，按 comet-build 规则跳过自动审查门，改由协调者内联 standard 审查 -->

**审查范围**：base-ref `5a84ff2`..HEAD（7 commits：intake 基线 + 迁移 + AppKey 测试 + 死代码清理 + 断言同步 + bookkeeping）。
**结论**：PASS，无 CRITICAL/IMPORTANT。
- 正确性：AppKey 双源解析（appkey→secret_id→ProviderError）双 provider 对称（test_appkey 覆盖）；迁移幂等 ALTER（test_db_session 3 场景）；画布前端净移除、后端 pipeline API 保留；api.js 5 死代码函数清理零残留。后端 361 passed、前端 build exit 0。
- 安全：AppKey Fernet 加密落盘（appkey_encrypted）；provider._ensure 内存解密 + try/finally `del api_key`；configs.py `del appkey_encrypted`；UI/API 末 4 位掩码；无明文持久化/日志；无新增硬编码密钥。
- 边界：appkey+secret 并存→appkey 优先（测试）；两者皆无→报错（测试）；缺列补列/已列幂等跳过（测试）；ProjectContext 持久 id 失效清空。

