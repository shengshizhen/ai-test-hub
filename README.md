# AI Test Hub

公司内部 QA 自用的 AI 测试平台 MVP。对话式交互，skill 以 `SKILL.md` 指令文本经 `<skill>` 注入执行（架构参考 OpenClaw 的 agent-core 范式）。

## 架构

```
QA 用户 ⇄ React 聊天界面（对话线程 + 图片附件 + /skill 命令）
              ⇅
FastAPI 后端（模型配置 / 会话(SQLite) / Agent Core turn 循环 / Skill 引擎 / SSE）
              ⇅
外部 LLM（OpenAI / Anthropic / OpenAI 兼容）
```

核心：skill = 指令文本（非工具）；手动 `/skill-name` 激活；固定工具集 `read`(含 docx/pdf 抽取) / `vision` / `write/edit`(限 workspace)；渐进披露 + 内容哈希版本指纹。

## 目录

- `backend/` — FastAPI（Python）
- `frontend/` — React + Vite
- `workspace/skills/` — 技能目录（`<skill>/SKILL.md`）+ 用户文件
- `docs/` — 设计文档与实现计划
- `openspec/` — OpenSpec spec 生命周期

## 开发

```bash
# 1) 在仓库根目录创建仅本机可读的环境文件（.env 已被 Git 忽略）
touch .env && chmod 600 .env
# 使用编辑器填写下方列出的变量；真实密钥不要写入 README 或其他受版本控制的文件

# 2) 后端
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 可选：图形验证码识别（ddddocr）不在 requirements.txt 内。
# 它依赖 numpy 2.x，而 numpy 2.x 的 wheel 以 x86-64-v2 为基线：
# 老 CPU 上装了就导入失败，且会连带 openpyxl 在启动时崩溃。
# 需要验证码识别（UI_CAPTCHA_OCR_ENABLED=true）时再单独安装：
# pip install "ddddocr>=1.5"

uvicorn app.main:app --reload   # http://127.0.0.1:8000

# Windows：登录窗口、在线采集和页面状态探索依赖 Playwright 子进程，不能使用 --reload
# 在仓库根目录执行：
# powershell -ExecutionPolicy Bypass -File scripts/start-backend-windows.ps1

# 3) 前端（另开终端）
cd frontend
npm install
npm run dev   # http://127.0.0.1:5173
```

## 环境变量

除模型服务商的 API Key 外，TeamCycle 接入使用以下后端环境变量：

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `TEAMCYCLE_TOKEN` | 是 | TeamCycle 服务端访问密钥。仅由后端读取，禁止写入前端代码或前端构建环境。 |
| `TEAMCYCLE_URL` | 否 | TeamCycle MCP 工具端点；未配置时使用内置默认地址。 |

TeamCycle 项目和需求是只读业务数据。本系统只同步用于本地路由、工作流和历史记录关联的影子记录，不支持修改 TeamCycle 项目或需求。
### 智能 UI 图形验证码 OCR

图形验证码识别默认关闭，仅用于测试、预发布和 UAT 环境。状态探索和自动化执行使用无头浏览器；首次人工登录并保存登录态时仍会打开可见浏览器窗口。

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `UI_AUTOMATION_ENVIRONMENT` | 是 | 当前部署环境名，例如 `test`、`pre` 或 `uat`；本地运行使用 `local`。 |
| `UI_CAPTCHA_OCR_ENABLED` | 是 | 设置为 `true` 后允许 Runtime 调用 `ddddocr`。 |
| `UI_CAPTCHA_OCR_ALLOWED_HOSTS` | 是 | 允许识别验证码的域名白名单，多个域名用英文逗号分隔。 |
| `UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS` | 否 | 允许的环境名，默认 `test,pre,uat`；本地调试需显式加入 `local`。 |
| `UI_CAPTCHA_OCR_MAX_ATTEMPTS` | 否 | 单步骤识别次数，最大值固定为 `2`。 |

示例：

```env
UI_AUTOMATION_ENVIRONMENT=pre
UI_CAPTCHA_OCR_ENABLED=true
UI_CAPTCHA_OCR_ALLOWED_HOSTS=saibotan-pre.100credit.cn
UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS=test,pre,uat
UI_CAPTCHA_OCR_MAX_ATTEMPTS=2
```

该能力不支持短信验证码、MFA、滑块验证码或生产环境自动登录。生成脚本只调用 `runtime.solve_captcha(...)`，环境和域名授权由后端 Runtime 强制校验。

## 测试

```bash
cd backend && pytest -q         # 后端全量；用例数以当前运行输出为准
cd frontend && npm run build    # 前端生产构建
```

## 部署（Docker，单机）

前后端各一个镜像，经 `docker-compose.yml` 编排：前端 nginx 托管静态文件并把 `/api` 反代到后端容器；浏览器同源访问，无需 CORS。`data/`（SQLite）与 `workspace/`（技能 + 上传文件）以 bind 挂载持久化在宿主。

```bash
# 1) 在仓库根目录创建仅本机可读的环境文件（.env 已被 Git 忽略）
touch .env && chmod 600 .env
#   使用编辑器填写 .env：TEAMCYCLE_TOKEN、OPENAI_API_KEY / ANTHROPIC_API_KEY 等
#   如需覆盖默认 TeamCycle 端点，再配置可选的 TEAMCYCLE_URL
#   真实密钥只保存在本机或部署环境中，不要提交到仓库

# 2) 构建并启动
docker compose up -d --build

# 3) 访问 http://localhost:8080
docker compose logs -f          # 查看日志
docker compose down             # 停止（数据保留在 ./data、./workspace）
```

端口：前端 `8080`、后端 `8000`（后端端口可不对外暴露，仅供排障）。首次启动后，在「配置」页填写 provider/model/key_env（key_env 指向容器内已注入的环境变量名），即可在聊天页输入 `/api-test 测 httpbin.org 的 /get 接口` 调用受版本控制的示例技能。

> 运行时数据（`data/app.db`、`workspace/` 内用户上传）已在 `.gitignore` 中；仅 `workspace/skills/` 下随仓库发布的内置技能被追踪。

## 相关文档

- 设计：`docs/superpowers/specs/2026-06-23-skill-driven-test-hub-design.md`
- 计划：`docs/superpowers/plans/2026-06-23-skill-driven-test-hub.md`
- Spec：`openspec/changes/skill-driven-test-hub/`
