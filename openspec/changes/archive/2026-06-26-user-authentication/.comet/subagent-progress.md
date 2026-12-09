# Subagent Progress — user-authentication

> Comet 协调状态检查点（subagent-dispatch.md §4）。仅保存恢复所需协调状态，
> 不替代 plan 或 OpenSpec checkbox。当前 task 完成后保留其最终记录，下一个 task 开始时替换。

## 全局上下文（build 阶段）

- **change:** user-authentication
- **phase:** build
- **workflow:** full
- **isolation:** branch → `feature/20260625/user-authentication`（基线提交 `4447c07`，base-ref `ae8bef6`）
- **build_mode:** subagent-driven-development
- **subagent_dispatch:** confirmed
- **tdd_mode:** direct（不强制 TDD；implementer 自测，无需 RED/GREEN 硬证据）
- **review_mode:** standard（无 per-task reviewer；implementer 自测+提交+证据 → 协调者定向勾选 → 全部完成后 1 次最终轻量 reviewer；CRITICAL/IMPORTANT 最多 1 轮自动修复）
- **plan:** docs/superpowers/plans/2026-06-25-user-authentication.md
- **design-doc:** docs/superpowers/specs/2026-06-25-user-authentication-design.md
- **build gate:** `bash scripts/build.sh`（pytest -q + npm run build）

## Task → OpenSpec 映射

| Plan Task | OpenSpec tasks.md | 主题 |
|-----------|-------------------|------|
| Task 1 | 1.1, 1.2, 1.3, 1.4 | 依赖/数据模型/配置基础 |
| Task 2 | 2.1, 2.2, 2.3, 2.4, 2.5 | auth.py + auth router |
| Task 3 | (foundation) 3.1,3.2,3.4 数据层 | configs/sessions repo owner 感知；只勾 plan 步骤，3.x 推迟 T4 |
| Task 4 | 3.1, 3.2, 3.3, 3.4, 3.5 | routers 鉴权 + 403 + skills + 测试对齐（3.x 全勾） |
| Task 5 | 4.1, 4.2, 4.3, 4.4, 4.5, 4.6 | 前端登录态/路由守卫 |
| Task 6 | 5.1, 5.2, 5.3, 5.4, 5.5 | 测试与门禁/安全复核 |

## Pre-Flight 发现（已注入 Task 1，必须由 implementer 落地）

**缺陷：** `app/config.py:28` 在模块导入期执行 `settings = Settings()`。Task 1 Step 3 把 `jwt_secret` 设为必填（`Field(..., validation_alias="JWT_SECRET")`，无默认）。`backend/tests/conftest.py:8` `from app.config import settings` 在 pytest **collection 期**触发 `Settings()` 实例化；而 `JWT_SECRET` 既不在 shell env 也无 `backend/.env`（已验证）→ pydantic-settings 抛 `ValidationError` → **整个后端测试套件 collection 失败**。Plan Step 6 的 `monkeypatch.setenv/setattr` 在 `temp_db` fixture 内（test-runtime），在 collection 之后，太晚。

**修复（implementer 必须落地，叠加在 plan Step 6 之上）：** 在 `backend/tests/conftest.py` 文件最顶部、**所有 `from app...` import 之前**，加入：

```python
import os
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789abcdef")
```

Plan Step 6 fixture 内的 `monkeypatch.setenv/setattr` 保留（无害，防御性）。真实应用（uvicorn）仍要求 `JWT_SECRET` 在 env（fail-fast by design）；`build.sh` 只跑 pytest + npm build（不启 dev server），故 build 流自洽。

## 当前状态：全部 6 task 完成（build 末段）

- **Task 6:** ✅ complete（commit `1fec943`，`--allow-empty` 门禁记录，base `82b4c25`）
- **report:** `.superpowers/sdd/task-6-report.md`
- **协调者独立验证:** build.sh `=== ALL PASSED ===`（内含 pytest 155 + npm build）；安全 grep 三项独立确认（UserOut 无 password_hash / app/ 无 shell-exec / models 仅 key_env+masked_key）；JWT fail-fast `ValidationError: JWT_SECRET Field required` 子 shell 复现
- **定向勾选:** plan Task 6 Step 1-6 + OpenSpec 5.1-5.5 共 11 项 task-checkoff ALL_PASS；plan/tasks.md 未勾选数均为 0
- **下一步:** review_mode=standard 派发 1 次最终轻量 reviewer（whole-branch ae8bef6..1fec943）→ 通过后 `comet-guard build --apply` → phase verify

### 已完成 Task 的定向勾选记录
- Task 3：plan Step 1-3 PASS（OpenSpec 3.x 推迟 T4）
- Task 4：plan Step 1-9 + OpenSpec 3.1-3.5 共 14 项 task-checkoff ALL_PASS
- Task 5：plan Step 1-7 + OpenSpec 4.1-4.6 共 13 项 task-checkoff ALL_PASS
- Task 6：plan Step 1-6 + OpenSpec 5.1-5.5 共 11 项 task-checkoff ALL_PASS

## 恢复指令（压缩后）

1. 重新 source `comet-env.sh` 并 `comet-state check user-authentication build --recover`
2. 读取本文件确认当前 stage + review_mode + Pre-Flight 修复
3. 若 stage=implementing 且无实现提交 → 派发 Task N 的 implementer（后台，`run_in_background: true`），注入当前 Task 的 brief + report 路径 + 任何 Pre-Flight/上下文修复
4. implementer 回报 DONE → 协调者确认提交/文件在工作树可见 → 按 review_mode 验收（standard=定向勾选验证，无 per-task reviewer）→ 勾选 plan Step checkbox + OpenSpec task → 提交进度 → 立即派发下一 task
5. 全部 6 task 完成后 → stage 切 `final-review`，派发 1 次最终轻量 reviewer（正确性/安全/边界）
6. final review 通过/接受非 CRITICAL → 返回 comet-build 执行退出条件（build.sh + guard --apply）

## 已完成 Task 记录

### Task 1 — 依赖、数据模型与配置基础 ✅
- **提交:** `bd66c43` (base `4447c07`)
- **变更:** requirements.txt(+3 deps) / config.py(+jwt fields) / models.py(+User+owner_id+partial unique index) / session.py(drop_all+create_all) / conftest.py(顶部 JWT_SECRET setdefault + fixture monkeypatch)
- **证据:** smoke test schema 全绿（users/owner_id/partial unique index unique=1）；pytest collection 无 ValidationError（104 passed，25 expected owner_id 失败留给 Task 3/4）
- **Pre-Flight 修复已落地:** conftest.py:2-3 `os.environ.setdefault("JWT_SECRET",...)` 在所有 app import 前
- **定向勾选验证:** plan Step 1-8 + OpenSpec 1.1-1.4 全部 task-checkoff PASS
- **Minor（待最终 review 三角化）:** bcrypt 5.0.0（brief 锁 >=4.0 满足）+ passlib 1.7.4 可能有 deprecation 警告，功能正常
### Task 2 — 后端认证核心（auth.py + auth router）✅
- **提交:** `1ccdc03` (base `bd66c43`)
- **变更:** auth.py(+99, bcrypt+JWT+get_current_user) / routers/auth.py(+102, register/login/logout/me) / main.py(+2 mount) / test_auth_core.py(5) / test_auth_api.py(12)
- **证据:** 独立重跑 test_auth_core+test_auth_api 17/17 passed；全量 121 passed/25 failed，失败恰好只在 4 个预期 owner_id 文件，未引入新失败
- **安全契约确认（读实际代码）:** 抗枚举 DUMMY_HASH verify 路径、httpOnly+samesite=lax+path=/ cookie、注册不发 cookie、UserOut 排除 password_hash、409/422 语义
- **定向勾选验证:** plan Task 2 Step 1-10 + OpenSpec 2.1-2.5 全部 task-checkoff PASS
- **CONCERN（已自行解决，security-equivalent，记为 Minor 待最终 review 三角化）:** passlib 1.7.4 + bcrypt 5.0.0 + Python 3.14 后端探测失败（bcrypt 5 移除 `__about__`）。auth.py 加探测+回退到直接 `bcrypt.hashpw/checkpw`（产物仍 `$2b$`、checkpw 常量时间、verify 语义不变、DUMMY_HASH 同后端生成）。建议最终 review 决定是否 pin `bcrypt<5` 或迁移。已确认非 CRITICAL/IMPORTANT。

### Task 3 — 资源仓库层加 owner 感知（repo owner-aware）✅
- **提交:** `4e33598` (base `e7772e7`)
- **变更:** model_repository.py（create_config/list_configs/get_config/get_default/set_default/delete_config 全加 owner_id；set_default 事务内先清同 owner 默认再置目标）/ session_repository.py（create_session/get_session/list_sessions 加 owner_id；add_message/list_messages 不变，归属经 session 间接）
- **证据:** import 检查 `python3 -c "from app.services import model_repository, session_repository"` → `imports ok`（exit 0）；未跑测试（brief Step 3 指定，router 仍调旧签名的失败属 Task 4）
- **安全契约确认（读实际提交代码）:** 每个查询都按 owner_id 限定（无跨 owner 泄露）；set_default `.where(owner_id==, is_default==True)` 清零仅限同 owner；key_env 仅原样传递、无明文处理；import 仅 select/update/AsyncSession/ModelConfig 与 Message/Session
- **定向勾选验证:** plan Task 3 Step 1-3 全部 task-checkoff PASS；OpenSpec 3.x 推迟到 Task 4（校正说明见上）
- **Minor:** 无新增（`python` 别名指向 Py2.7 是环境现象，非代码问题；implementer 用 python3 验证）

### Task 4 — 资源 router 加鉴权与隔离 + 测试对齐 ✅
- **提交:** `a89f3ec` (base `c92898a`)
- **变更:** configs.py/sessions.py/skills.py 全端点 `Depends(get_current_user)` + owner_id 取自 current_user.id + 跨 owner 403「禁止访问」(不泄露)；conftest.py +login helper/registered_user；test_isolation.py(新建，6 测试覆盖列表隔离/跨用户 403/owner 绑定/per-user is_default/session 隔离/skills 登录)；额外对齐 test_session_repository.py(直接 repo 调用补 owner_id+先建 user) + test_integration.py(3 端到端加 login)
- **证据:** 协调者独立重跑 `python3 -m pytest -q` → **155 passed, 0 failed**（6 warnings 为已记录的良性 asyncio-mark）；全量后端首次全绿
- **安全契约确认（读实际提交代码）:** configs.py(get/set_default/delete/test → None 抬 403；create 写 current_user.id；ConfigOut.from_model 用 masked_key 掩码不变)；sessions.py(_own_session 守卫覆盖 list_messages/chat/upload；chat 用 mrepo.get_default(db, current_user.id) per-user 默认；upload 保留 basename 剥离+resolve_workspace_path 沙箱)；skills.py(两端点 require login，落实 3.5；保留 NAME_RE 越界守卫)
- **定向勾选验证:** plan Task 4 Step 1-9 + OpenSpec 3.1-3.5 共 14 项 task-checkoff ALL_PASS
- **Minor:** 无新增

### Task 5 — 前端登录态（cookie 鉴权 + 登录页 + 路由守卫）✅
- **提交:** `1e96462` (base `3fbf5da`)
- **变更:** api.js（request/testConfig/streamChat/uploadFile 全加 credentials:'include' + 401 非 /auth/* 跳 /login + api 加 register/login/logout/me）/ ProtectedRoute.jsx（靠 api.me，401 或网络异常→unauth→Navigate /login）/ Login.jsx·Register.jsx（表单调 login/register）/ App.jsx（/login·/register 公开，/·/skills·/config 包 ProtectedRoute；NavBar 用户名+登出）
- **证据:** 协调者独立重跑 `npm run build` → ✓ 205 modules transformed（无 ESLint/TS 错）；安全 grep 前端 src 无 Bearer/localStorage/sessionStorage/aitesthub_token（仅注释与 SSE `case "token"` 事件名）
- **安全契约确认（读实际提交代码）:** 前端绝不接触 token 串（cookie 浏览器自携）；credentials:'include' 全 4 fetch 点；/auth/* 白名单无自跳；路由守卫正确；NavBar 登出调 api.logout→跳 /login
- **定向勾选验证:** plan Task 5 Step 1-7 + OpenSpec 4.1-4.6 共 13 项 task-checkoff ALL_PASS
- **Minor:** 无

### Task 6 — 全量门禁与安全复核 ✅
- **提交:** `1fec943` (base `82b4c25`，`--allow-empty` 无源码改动)
- **范围:** 无新文件。跑 pytest + npm build + build.sh + 安全 grep + JWT fail-fast
- **证据（协调者独立重跑）:** build.sh `=== ALL PASSED ===`（含后端 pytest 155 passed + 前端 npm build ✓ 205 modules）；安全 grep 三项——① password_hash 仅 register 写入(auth.py:72)+login 校验(auth.py:87)，UserOut=id/username/created_at 无 password_hash；② app/ 无 subprocess/os.system/eval/exec（`no shell/exec`）；③ models.py 仅 key_env(line38)+masked_key(line42，运行时 os.environ 读取)，无明文 key 字段；JWT fail-fast `(unset JWT_SECRET; python3 -c "from app.config import settings")` → `ValidationError: JWT_SECRET Field required`
- **安全契约确认:** 4 项全成立（无明文密钥暴露 / 无 exec-shell 新增 / api_key 仅 key_env+掩码 / JWT_SECRET 缺失即崩）
- **定向勾选验证:** plan Task 6 Step 1-6 + OpenSpec 5.1-5.5 共 11 项 task-checkoff ALL_PASS；plan 与 tasks.md 未勾选数均为 0
- **Minor:** 无新增（Task 1/2 的 bcrypt 版本项已在上方记录，等最终 review 三角化）

## 已记录的非 CRITICAL 接受项 / Minor

1. **Task 1/2 — bcrypt 版本**：环境装 bcrypt 5.0.0（requirements 锁 `>=4.0` 满足）。passlib 1.7.4 在 bcrypt 5 + Py3.14 后端探测失败；Task 2 auth.py 已加探测+回退到直接 `bcrypt`（security-equivalent）。最终 review 决定是否 pin `bcrypt<5` 或迁移到直接 bcrypt 调用。非 CRITICAL。
2. **Task 2 — 6 个 pytest warnings**：brief 原文 `@pytest.mark.asyncio` 标在同步 `test_decode_expired_token_returns_none` 上导致良性 PytestWarning。非本任务引入的噪声问题，brief 原样。可选清理。
