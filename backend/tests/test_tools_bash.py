"""Tests for the bash tool runtime adapter."""
import subprocess
from unittest.mock import AsyncMock

import pytest

from app.agent.tools import bash as bash_tool


@pytest.mark.asyncio
async def test_windows_bash_uses_threaded_subprocess(monkeypatch, tmp_path):
    """Uvicorn may run a Windows selector loop that cannot spawn async subprocesses."""
    monkeypatch.setattr(bash_tool.platform, "system", lambda: "Windows")
    monkeypatch.setattr(bash_tool, "_find_bash", lambda: r"C:\Git\usr\bin\bash.exe")
    monkeypatch.setattr(
        bash_tool.asyncio,
        "create_subprocess_exec",
        AsyncMock(side_effect=AssertionError("async subprocess should not be used on Windows")),
    )

    calls = {}

    def fake_run(command, **kwargs):
        calls["command"] = command
        calls["kwargs"] = kwargs
        return subprocess.CompletedProcess(command, 0, stdout="ok\n", stderr="")

    monkeypatch.setattr(bash_tool.subprocess, "run", fake_run)

    output = await bash_tool.run_bash(tmp_path, "echo ok", timeout=12)

    assert output == "ok"
    assert calls["command"] == [r"C:\Git\usr\bin\bash.exe", "-c", "echo ok"]
    assert calls["kwargs"]["cwd"] == str(tmp_path)
    assert calls["kwargs"]["timeout"] == 12
