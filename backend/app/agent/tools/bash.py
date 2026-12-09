"""Run non-interactive bash commands from the repository root.

The Windows branch intentionally uses ``subprocess.run`` inside a worker thread.
Some ASGI servers use a selector event loop on Windows, where
``asyncio.create_subprocess_exec`` raises ``NotImplementedError`` with an empty
message. That used to surface in the UI as a blank "tool exception".
"""

from __future__ import annotations

import asyncio
import logging
import platform
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger("aitesthub.bash")


class BashError(Exception):
    """Command execution failed."""


def _find_bash() -> str | None:
    candidates = [
        r"D:\git\Git\usr\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\bash.exe",
        r"C:\Program Files (x86)\Git\usr\bin\bash.exe",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return shutil.which("bash")


def _format_output(out_data, err_data) -> str:
    parts: list[str] = []
    if out_data:
        if isinstance(out_data, bytes):
            parts.append(out_data.decode(errors="replace").rstrip())
        else:
            parts.append(str(out_data).rstrip())
    if err_data:
        if isinstance(err_data, bytes):
            decoded = err_data.decode(errors="replace").rstrip()
        else:
            decoded = str(err_data).rstrip()
        if decoded:
            parts.append(f"[stderr]\n{decoded}")
    return "\n".join(parts)


def _raise_for_completed_process(returncode: int | None, output: str) -> None:
    if returncode and returncode != 0:
        raise BashError(f"exit code {returncode}:\n{output}")


def _run_bash_blocking(bash_path: str | None, command: str, cwd: str, timeout: int) -> str:
    try:
        if bash_path:
            completed = subprocess.run(
                [bash_path, "-c", command],
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        else:
            completed = subprocess.run(
                command,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
                shell=True,
                check=False,
            )
    except subprocess.TimeoutExpired as exc:
        raise BashError(f"command timed out after {timeout}s") from exc
    except (FileNotFoundError, OSError, ValueError) as exc:
        raise BashError(f"failed to start shell: {exc}") from exc

    output = _format_output(completed.stdout, completed.stderr)
    _raise_for_completed_process(completed.returncode, output)
    return output or "(no output)"


async def run_bash(project_root: Path, command: str, timeout: int = 60) -> str:
    if not command.strip():
        raise BashError("command cannot be empty")

    log.info("bash command (timeout=%ds): %.200s", timeout, command)

    cwd = str(project_root)
    if platform.system().lower() == "windows":
        return await asyncio.to_thread(_run_bash_blocking, _find_bash(), command, cwd, timeout)

    try:
        process = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )
    except (FileNotFoundError, NotImplementedError, OSError, ValueError) as exc:
        raise BashError(f"failed to start shell: {exc or type(exc).__name__}") from exc

    try:
        out_data, err_data = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError as exc:
        try:
            process.kill()
        except Exception:
            pass
        raise BashError(f"command timed out after {timeout}s") from exc
    except Exception as exc:
        try:
            process.kill()
        except Exception:
            pass
        raise BashError(f"command interrupted: {exc or type(exc).__name__}") from exc

    output = _format_output(out_data, err_data)
    _raise_for_completed_process(process.returncode, output)
    return output or "(no output)"
