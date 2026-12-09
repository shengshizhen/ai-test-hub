"""FastAPI 入口。路由在各 Phase 逐步挂载。"""
import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.requests import Request

from app.config import settings
from app.db.session import SessionLocal, init_db
from app.routers import auth as auth_router
from app.routers import api_assets
from app.routers import configs
from app.routers import pipelines
from app.routers import profile
from app.routers import projects
from app.routers import requirements
from app.routers import runs
from app.routers import skill_usage
from app.routers import secrets as secret_router
from app.routers import sessions as session_router
from app.routers import skills
from app.routers.skills import seed_skills_from_filesystem
from app.routers import suites
from app.modules.automation import api_router as automation_api_router
from app.modules.automation import ui_router as automation_ui_router
from app.modules.regression import router as regression_api_router
from app.modules.contract import router as contract_api_router
from app.modules.apicenter import router as apicenter_router
# 确保接口中心的数据模型在 init_db 前被加载（自动建表）
from app.modules.apicenter import models as _apicenter_models  # noqa: F401

# ── 日志配置 ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-5s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("aitesthub")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with SessionLocal() as session:
        await seed_skills_from_filesystem(session)
    worker_task = None
    if getattr(settings, "regression_worker_enabled", True):
        from app.modules.regression.workers import regression_worker

        worker_task = asyncio.create_task(regression_worker.worker_loop())
        log.info("回归 Worker 已随应用启动（REGRESSION_WORKER_ENABLED=%s）", settings.regression_worker_enabled)
    yield
    if worker_task is not None:
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="AI Test Hub", version="0.1.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def redact_profile_token_validation_error(
    request: Request, exc: RequestValidationError
):
    """Keep token-validation details useful without echoing submitted secrets."""
    if request.url.path != "/api/profile/git-token":
        return await request_validation_exception_handler(request, exc)
    detail = [
        {key: value for key, value in error.items() if key != "input"}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content=jsonable_encoder({"detail": detail}))


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"^chrome-extension://[a-z]{16,64}$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录每个请求的方法、路径、状态码和耗时，错误请求输出更多细节。"""
    start = time.time()
    method = request.method
    path = request.url.path
    qs = "" if path == "/api/profile/git-token" else str(request.url.query)

    # 尝试读取请求 body（只对非文件上传的请求）
    body_preview = ""
    content_type = request.headers.get("content-type", "")
    if (
        path != "/api/profile/git-token"
        and "multipart/form-data" not in content_type
        and "octet-stream" not in content_type
    ):
        try:
            body = await request.body()
            if body:
                body_preview = body.decode("utf-8", errors="replace")[:500]
        except Exception:
            pass

    try:
        response = await call_next(request)
    except Exception as exc:
        elapsed = time.time() - start
        log.error("=== %s %s%s | FAIL | %.0fms", method, path, f"?{qs}" if qs else "", elapsed * 1000)
        log.error("  Headers: %s", dict(request.headers))
        if body_preview:
            log.error("  Body: %s", body_preview)
        raise

    elapsed = time.time() - start
    status = response.status_code

    # 正常请求：简洁一行
    if status < 400:
        log.info("%s %s%s | %d | %.0fms", method, path, f"?{qs}" if qs else "", status, elapsed * 1000)
    else:
        # 4xx/5xx：输出更多上下文
        log.warning("=== %s %s%s | %d | %.0fms ===", method, path, f"?{qs}" if qs else "", status, elapsed * 1000)
        log.warning("  Headers: %s", {k: v for k, v in request.headers.items() if k.lower() not in ("cookie", "authorization")})
        if body_preview:
            log.warning("  Body: %s", body_preview)
        if status >= 500:
            log.warning("  Client IP: %s", request.client.host if request.client else "unknown")

    return response


app.include_router(auth_router.router)
app.include_router(api_assets.router)
app.include_router(configs.router)
app.include_router(projects.router)
app.include_router(requirements.router)
app.include_router(secret_router.router)
app.include_router(skills.router)
app.include_router(skills.assist_router)
app.include_router(session_router.router)
app.include_router(suites.router)
app.include_router(suites.cases_router)
app.include_router(runs.router)
app.include_router(skill_usage.router)
app.include_router(pipelines.router)
app.include_router(profile.router)
app.include_router(automation_api_router.router)
app.include_router(automation_ui_router.router)
app.include_router(regression_api_router.router)
app.include_router(contract_api_router.router)
app.include_router(apicenter_router)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}
