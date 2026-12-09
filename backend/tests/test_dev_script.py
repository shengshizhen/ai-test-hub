import os
import stat
import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "dev.sh"


def _make_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _fake_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "backend/.venv/bin").mkdir(parents=True)
    (repo / "frontend/node_modules/.bin").mkdir(parents=True)
    (repo / "frontend").mkdir(exist_ok=True)
    (repo / ".env").write_text("DATABASE_URL=mysql+aiomysql://user:pass@host:3306/db\n", encoding="utf-8")
    _make_executable(
        repo / "backend/.venv/bin/uvicorn",
        "#!/usr/bin/env bash\nexit 0\n",
    )
    _make_executable(
        repo / "backend/.venv/bin/python",
        "#!/usr/bin/env bash\n"
        "if [[ \"$*\" == *\"import aiomysql\"* ]]; then exit 0; fi\n"
        "exit 0\n",
    )
    _make_executable(
        repo / "frontend/node_modules/.bin/vite",
        "#!/usr/bin/env bash\nexit 0\n",
    )
    return repo


def _run_script(repo: Path, *, user_input: str, lan_ip: str | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["AITESTHUB_REPO_ROOT"] = str(repo)
    env["AITESTHUB_DEV_TEST_MODE"] = "1"
    if lan_ip:
        env["AITESTHUB_LAN_IP"] = lan_ip
    return subprocess.run(
        ["/bin/bash", str(SCRIPT_PATH)],
        input=user_input,
        text=True,
        capture_output=True,
        env=env,
        cwd=REPO_ROOT,
        timeout=10,
    )


def test_dev_script_starts_frontend_only(tmp_path):
    repo = _fake_repo(tmp_path)

    result = _run_script(repo, user_input="1\n")

    assert result.returncode == 0
    assert "已选择：frontend" in result.stdout
    assert "[test-mode] frontend" in result.stdout
    assert "[test-mode] backend" not in result.stdout


def test_dev_script_starts_backend_only(tmp_path):
    repo = _fake_repo(tmp_path)

    result = _run_script(repo, user_input="2\n")

    assert result.returncode == 0
    assert "已选择：backend" in result.stdout
    assert "[test-mode] backend" in result.stdout
    assert "[test-mode] frontend" not in result.stdout


def test_dev_script_starts_both_services(tmp_path):
    repo = _fake_repo(tmp_path)

    result = _run_script(repo, user_input="3\n")

    assert result.returncode == 0
    assert "已选择：all" in result.stdout
    assert "[test-mode] backend" in result.stdout
    assert "[test-mode] frontend" in result.stdout
    assert "http://127.0.0.1:5173" in result.stdout
    assert "http://127.0.0.1:8000/api/health" in result.stdout


def test_dev_script_prints_lan_access_urls_when_network_ip_is_available(tmp_path):
    repo = _fake_repo(tmp_path)

    result = _run_script(repo, user_input="3\n", lan_ip="192.168.50.20")

    assert result.returncode == 0
    assert "http://192.168.50.20:5173" in result.stdout
    assert "http://192.168.50.20:8000/api/health" in result.stdout


def test_dev_script_requires_env_file(tmp_path):
    repo = _fake_repo(tmp_path)
    (repo / ".env").unlink()

    result = _run_script(repo, user_input="3\n")

    assert result.returncode == 1
    assert "缺少 .env" in result.stderr


def test_dev_script_requires_aiomysql_for_backend(tmp_path):
    repo = _fake_repo(tmp_path)
    _make_executable(
        repo / "backend/.venv/bin/python",
        "#!/usr/bin/env bash\n"
        "if [[ \"$*\" == *\"import aiomysql\"* ]]; then exit 1; fi\n"
        "exit 0\n",
    )

    result = _run_script(repo, user_input="2\n")

    assert result.returncode == 1
    assert "缺少 aiomysql" in result.stderr
