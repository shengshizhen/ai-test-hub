"""应用配置：从环境变量读取。

api_key 不在此处集中存放——每个 provider 配置经 ``ModelConfig.secret_id`` 引用
``ProjectSecret``（密文落盘），真实 key 在调用时由 provider 内存解密（见
services/crypto.py + services/provider.py）。
"""
import os
from pathlib import Path
from urllib.parse import quote_plus

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parents[2]
_SETTINGS_ENV_FILE_OVERRIDE = "AITESTHUB_SETTINGS_ENV_FILE"


def _settings_env_file() -> Path | tuple[Path, Path]:
    """Resolve root and backend env files, with backend values taking precedence."""
    override = os.environ.get(_SETTINGS_ENV_FILE_OVERRIDE)
    if override:
        return Path(override)
    return REPO_ROOT / ".env", REPO_ROOT / "backend" / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_prefix="AITESTHUB_",
        extra="ignore",
    )

    # 数据库连接：优先 DATABASE_URL / AITESTHUB_DATABASE_URL；否则由 MYSQL_* 组装。
    database_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_URL", "AITESTHUB_DATABASE_URL"),
    )
    mysql_host: str | None = Field(default=None, validation_alias="MYSQL_HOST")
    mysql_port: int | None = Field(default=None, validation_alias="MYSQL_PORT")
    mysql_user: str | None = Field(default=None, validation_alias="MYSQL_USER")
    mysql_password: str | None = Field(default=None, validation_alias="MYSQL_PASSWORD")
    mysql_database: str | None = Field(default=None, validation_alias="MYSQL_DATABASE")

    # TeamCycle MCP endpoint credentials are server-only configuration.
    teamcycle_token: str | None = Field(default=None, validation_alias="TEAMCYCLE_TOKEN")
    teamcycle_url: str = Field(
        default="https://teamcycle.100credit.cn/api/mcp/tools/run",
        validation_alias="TEAMCYCLE_URL",
    )

    # UI 自动化验证码 OCR 配置。
    ui_captcha_ocr_enabled: bool = Field(
        default=False,
        validation_alias="UI_CAPTCHA_OCR_ENABLED",
    )
    ui_captcha_ocr_allowed_environments: str = Field(
        default="test,pre,uat",
        validation_alias="UI_CAPTCHA_OCR_ALLOWED_ENVIRONMENTS",
    )
    ui_captcha_ocr_allowed_hosts: str = Field(
        default="",
        validation_alias="UI_CAPTCHA_OCR_ALLOWED_HOSTS",
    )
    ui_captcha_ocr_max_attempts: int = Field(
        default=2,
        validation_alias="UI_CAPTCHA_OCR_MAX_ATTEMPTS",
    )

    # 回归测试模块（Phase 1/2）：功能开关、任务 Worker、并发/超时/重试、样例文件目录。
    regression_enabled: bool = Field(default=True, validation_alias="REGRESSION_ENABLED")
    regression_worker_enabled: bool = Field(
        default=True,
        validation_alias="REGRESSION_WORKER_ENABLED",
    )
    regression_worker_poll_interval_seconds: int = Field(
        default=5,
        validation_alias="REGRESSION_WORKER_POLL_INTERVAL_SECONDS",
    )
    regression_task_concurrency: int = Field(
        default=3,
        validation_alias="REGRESSION_TASK_CONCURRENCY",
    )
    regression_project_max_running_tasks: int = Field(
        default=2,
        validation_alias="REGRESSION_PROJECT_MAX_RUNNING_TASKS",
    )
    regression_global_concurrency: int = Field(
        default=10,
        validation_alias="REGRESSION_GLOBAL_CONCURRENCY",
    )
    regression_max_retries: int = Field(
        default=2,
        validation_alias="REGRESSION_MAX_RETRIES",
    )
    regression_item_timeout: int = Field(
        default=240,
        validation_alias="REGRESSION_ITEM_TIMEOUT",
    )
    regression_offline_item_timeout: int = Field(
        default=360,
        validation_alias="REGRESSION_OFFLINE_ITEM_TIMEOUT",
    )
    # Worker 健康检查判定阈值（心跳超过该秒数视为离线）。
    regression_worker_heartbeat_seconds: int = Field(
        default=60,
        validation_alias="REGRESSION_WORKER_HEARTBEAT_SECONDS",
    )
    # 可选：任务失败告警推送的 Webhook 地址（为空则不推送，仅落库）。
    regression_alert_webhook_url: str | None = Field(
        default=None,
        validation_alias="REGRESSION_ALERT_WEBHOOK_URL",
    )
    # 上传验证样例文件目录；为空时使用模块内置 media/（图片、音频样例）。
    regression_media_dir: Path | None = Field(
        default=None,
        validation_alias="REGRESSION_MEDIA_DIR",
    )

    # 接口契约模块：元平台（api-test-platform）地址。只读取其契约数据，不写入。
    contract_platform_base_url: str = Field(
        default="http://192.168.160.66:18111",
        validation_alias="CONTRACT_PLATFORM_BASE_URL",
    )
    contract_platform_timeout: float = Field(
        default=15.0,
        validation_alias="CONTRACT_PLATFORM_TIMEOUT",
    )

    # 运行时工作区：放 skills/ 与用户文件
    workspace_dir: Path = REPO_ROOT / "workspace"

    # CORS（前端开发服务器）
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # JWT 配置（jwt_secret 缺失即启动报错，杜绝弱默认）
    jwt_secret: str = Field(..., validation_alias="JWT_SECRET")
    jwt_ttl_seconds: int = 7 * 24 * 3600  # 7 天
    jwt_cookie_name: str = "aitesthub_token"

    # Project 密钥加密 KEK（project_secret_key 缺失即启动报错，杜绝弱默认；
    # 由 services/crypto.py 用于 ProjectSecret.encrypted_value 的 Fernet 信封加解密）
    project_secret_key: str = Field(..., validation_alias="PROJECT_SECRET_KEY")

    @model_validator(mode="after")
    def resolve_database_url(self):
        if self.database_url:
            return self

        mysql_values = {
            "MYSQL_HOST": self.mysql_host,
            "MYSQL_PORT": self.mysql_port,
            "MYSQL_USER": self.mysql_user,
            "MYSQL_PASSWORD": self.mysql_password,
            "MYSQL_DATABASE": self.mysql_database,
        }
        if any(value not in (None, "") for value in mysql_values.values()):
            missing = [name for name, value in mysql_values.items() if value in (None, "")]
            if missing:
                raise ValueError(f"缺少数据库配置: {', '.join(missing)}")
            user = quote_plus(self.mysql_user or "")
            password = quote_plus(self.mysql_password or "")
            self.database_url = (
                f"mysql+aiomysql://{user}:{password}@{self.mysql_host}:{self.mysql_port}/"
                f"{self.mysql_database}?charset=utf8mb4"
            )
            return self

        raise ValueError(
            "必须通过 .env 提供数据库配置：DATABASE_URL 或 MYSQL_HOST/MYSQL_PORT/"
            "MYSQL_USER/MYSQL_PASSWORD/MYSQL_DATABASE"
        )

    @property
    def skills_dir(self) -> Path:
        return self.workspace_dir / "skills"


settings = Settings(_env_file=_settings_env_file())
