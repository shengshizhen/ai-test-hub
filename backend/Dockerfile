# AI Test Hub — 后端镜像（FastAPI + uvicorn）
FROM python:3.12-slim

# 防止 Python 写 .pyc 缓存、保证日志即时刷出
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 验证码 OCR 依赖（ddddocr -> numpy / onnxruntime / opencv / Pillow）。
# 单独安装并在 requirements.txt 之外，原因有两个：
#   1. numpy 2.x 的官方 wheel 以 x86-64-v2 为基线，老 CPU（仅 x86-64-v1）导入即抛
#      RuntimeError。而 openpyxl 在启动链里顶层 import numpy，其容错只捕获
#      ImportError，接不住 RuntimeError，于是容器直接起不来。
#   2. 不装 numpy（而非装了再崩）时，openpyxl 会正常降级（NUMPY=False），
#      回归测试等模块不受影响。
# 默认 1 保持本地与常规机器的完整功能；老 CPU 上用
# --build-arg INSTALL_UI_AUTOMATION=0 跳过。
ARG INSTALL_UI_AUTOMATION=1

# 先装依赖（利用 Docker 层缓存）
COPY requirements.txt ./backend/requirements.txt
RUN if [ "$INSTALL_UI_AUTOMATION" = "1" ]; then \
      pip install --no-cache-dir "ddddocr>=1.5"; \
    fi
RUN pip install --no-cache-dir -r backend/requirements.txt

# 源码按仓库布局放置：容器内 /app 即 REPO_ROOT。
# 这点很关键——config.py 用 Path(__file__).parents[2] 推导 REPO_ROOT，
# 布局不一致会让 workspace_dir 落在 /workspace，
# 而 artifact_paths.repo_root() 又会去找 backend/app/modules/automation/ 并落空。
# 保持与宿主机一致的层级，接口资产 / UI 资产功能才能正常工作。
COPY app ./backend/app

# 接口资产的写入目标是 /app/backend/app/modules/automation/{api,ui_automation}/。
# 这些目录只存在于宿主机、未随镜像拷入，所以建出来，避免首次调用因目录缺失而失败。
# 上传 volume 前先建：空的命名卷会继承此处镜像内的属主与权限。
RUN mkdir -p \
      /app/backend/app/modules/automation/api \
      /app/backend/app/modules/automation/ui_automation \
      /app/workspace/skills

# 工作区用 volume 挂载到 /app/workspace（与 settings.workspace_dir 一致）。

EXPOSE 8000

# 监听全部网卡，供 compose 网络内访问。
# --app-dir backend 与 scripts/dev.sh 的启动方式一致：代码在 /app/backend/app，
# 必须把 /app/backend 加入 sys.path，uvicorn 才找得到 app.main。
# 少了它只会报 Could not import module "app.main"。
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
