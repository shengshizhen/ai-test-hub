from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError


def test_app_settings_env_file_override_preserves_repository_default(
    monkeypatch, tmp_path,
):
    from app.config import REPO_ROOT, _settings_env_file

    monkeypatch.delenv("AITESTHUB_SETTINGS_ENV_FILE", raising=False)
    assert _settings_env_file() == REPO_ROOT / ".env"

    fake_env = tmp_path / "isolated-test.env"
    monkeypatch.setenv("AITESTHUB_SETTINGS_ENV_FILE", str(fake_env))
    assert _settings_env_file() == fake_env


def test_settings_builds_mysql_url_from_env(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("JWT_SECRET", "test-secret-0123456789abcdef")
    monkeypatch.setenv("PROJECT_SECRET_KEY", Fernet.generate_key().decode())
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("AITESTHUB_DATABASE_URL", raising=False)
    monkeypatch.setenv("MYSQL_HOST", "db.example.internal")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_USER", "qa_user")
    monkeypatch.setenv("MYSQL_PASSWORD", "p@ss word")
    monkeypatch.setenv("MYSQL_DATABASE", "ai_test_hub")

    settings = Settings(_env_file=None)

    assert settings.database_url == (
        "mysql+aiomysql://qa_user:p%40ss+word@db.example.internal:3307/ai_test_hub?charset=utf8mb4"
    )


def test_settings_accepts_explicit_database_url(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("JWT_SECRET", "test-secret-0123456789abcdef")
    monkeypatch.setenv("PROJECT_SECRET_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", "mysql+aiomysql://user:pass@host:3306/dbname")
    monkeypatch.delenv("AITESTHUB_DATABASE_URL", raising=False)
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    monkeypatch.delenv("MYSQL_PORT", raising=False)
    monkeypatch.delenv("MYSQL_USER", raising=False)
    monkeypatch.delenv("MYSQL_PASSWORD", raising=False)
    monkeypatch.delenv("MYSQL_DATABASE", raising=False)

    settings = Settings(_env_file=None)

    assert settings.database_url == "mysql+aiomysql://user:pass@host:3306/dbname"


def test_settings_require_database_env(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("JWT_SECRET", "test-secret-0123456789abcdef")
    monkeypatch.setenv("PROJECT_SECRET_KEY", Fernet.generate_key().decode())
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("AITESTHUB_DATABASE_URL", raising=False)
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    monkeypatch.delenv("MYSQL_PORT", raising=False)
    monkeypatch.delenv("MYSQL_USER", raising=False)
    monkeypatch.delenv("MYSQL_PASSWORD", raising=False)
    monkeypatch.delenv("MYSQL_DATABASE", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_load_repository_root_env_independent_of_cwd(
    monkeypatch, tmp_path,
):
    from app.config import REPO_ROOT, Settings

    configured_env_file = Path(Settings.model_config["env_file"])
    assert configured_env_file == REPO_ROOT / ".env"

    rebound_root = tmp_path / "repository"
    rebound_root.mkdir()
    rebound_env = rebound_root / ".env"
    rebound_env.write_text(
        "TEAMCYCLE_TOKEN=test-teamcycle-token\n",
        encoding="utf-8",
    )
    monkeypatch.setitem(Settings.model_config, "env_file", rebound_env)
    monkeypatch.delenv("TEAMCYCLE_TOKEN", raising=False)
    monkeypatch.chdir(REPO_ROOT / "backend")

    settings = Settings()

    assert settings.teamcycle_token == "test-teamcycle-token"
