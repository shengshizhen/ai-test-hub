"""Safely archive one TeamCycle project into an isolated Git clone."""

from __future__ import annotations

import asyncio
import errno
import json
import os
import re
import secrets
import shutil
import signal
import stat
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


class GitArchiveError(Exception):
    """A user-safe Git archive failure."""


@dataclass(frozen=True)
class GitArchiveResult:
    branch: str
    commit_sha: str


@dataclass(frozen=True)
class _TreeFile:
    content: bytes
    executable: bool = False


@dataclass(frozen=True)
class _ProcessResult:
    returncode: int
    stdout: bytes
    stderr: bytes


_CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")
_COMMIT_SHA = re.compile(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})")
_CONFLICT_MARKERS = ("<<<<<<<", "=======", ">>>>>>>")
_BINARY_SUFFIXES = {
    ".7z",
    ".avi",
    ".bmp",
    ".doc",
    ".docx",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jpeg",
    ".jpg",
    ".mov",
    ".mp3",
    ".mp4",
    ".pdf",
    ".png",
    ".ppt",
    ".pptx",
    ".rar",
    ".tar",
    ".webp",
    ".xls",
    ".xlsx",
    ".zip",
}
_GIT_COMMAND_TIMEOUT_SECONDS = 120.0
_GIT_TERMINATE_TIMEOUT_SECONDS = 5.0
_MODEL_COMMAND_TIMEOUT_SECONDS = 120.0
_MAX_PROJECT_FILE_COUNT = 5_000
_MAX_SINGLE_FILE_BYTES = 50 * 1024 * 1024
_MAX_PROJECT_TOTAL_BYTES = 500 * 1024 * 1024
_MAX_MERGE_TEXT_BYTES = 2 * 1024 * 1024
_MAX_TREE_LISTING_BYTES = 8 * 1024 * 1024
_MAX_GIT_OUTPUT_BYTES = 8 * 1024 * 1024
_MAX_GIT_TEMP_BYTES = 768 * 1024 * 1024
_MAX_GIT_TEMP_ENTRIES = 100_000
# Production accepts only credential-free HTTP(S). Tests may explicitly scope
# local bare repositories to their own temporary root through this private seam.
_LOCAL_REPOSITORY_ROOTS: tuple[Path, ...] = ()


def _archive_timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def _random_suffix() -> str:
    return secrets.token_hex(3)


def _safe_component(value: str) -> bool:
    if not isinstance(value, str) or not value or value in {".", ".."}:
        return False
    if _CONTROL_CHARACTER.search(value) or "/" in value or "\\" in value:
        return False
    return PurePosixPath(value).parts == (value,)


def _safe_slug(value: str, *, default: str) -> str:
    normalized = unicodedata.normalize("NFKC", str(value)).strip()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", normalized)
    slug = re.sub(r"-{2,}", "-", slug).strip(".-")
    return (slug or default)[:80]


def _safe_requirement_label(value: str) -> str:
    return _CONTROL_CHARACTER.sub(" ", str(value)).strip()[:120] or "unknown"


def _branch_shape_safe(branch: str) -> bool:
    if not isinstance(branch, str) or not branch or len(branch.encode("utf-8")) > 240:
        return False
    if branch.startswith("-") or _CONTROL_CHARACTER.search(branch):
        return False
    return True


def _validate_repository_url(repository_url: str, token: str) -> None:
    if (
        not isinstance(repository_url, str)
        or not repository_url.strip()
        or repository_url != repository_url.strip()
        or _CONTROL_CHARACTER.search(repository_url)
    ):
        raise GitArchiveError("Git 仓库地址无效")
    if token and token in unquote(repository_url):
        raise GitArchiveError("Git 仓库地址不得包含凭证")
    parsed = urlsplit(repository_url)
    if parsed.scheme:
        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise GitArchiveError("Git 仓库地址无效")
        return

    candidate = Path(repository_url)
    if not candidate.is_absolute():
        raise GitArchiveError("Git 仓库地址无效")
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        raise GitArchiveError("Git 仓库地址无效") from None
    if not any(
        resolved.is_relative_to(root.resolve(strict=True))
        for root in _LOCAL_REPOSITORY_ROOTS
    ):
        raise GitArchiveError("Git 仓库地址无效")


def _redact_token(value: str, token: str) -> str:
    return value.replace(token, "[已脱敏]") if token else value


def _safe_relative_file(path: PurePosixPath) -> bool:
    return bool(path.parts) and all(
        part not in {"", ".", ".."}
        and "\\" not in part
        and _CONTROL_CHARACTER.search(part) is None
        for part in path.parts
    )


def _excluded_project_path(path: PurePosixPath) -> bool:
    return any(
        part.casefold() == ".env" or part.casefold().startswith(".env.")
        for part in path.parts
    )


def _read_workspace_files(
    workspace_root: Path,
    external_project_id: str,
) -> dict[PurePosixPath, _TreeFile]:
    if not _safe_component(external_project_id):
        raise GitArchiveError("项目路径不安全")
    files: dict[PurePosixPath, _TreeFile] = {}
    total_bytes = 0

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW

    def open_directory(
        name: str | Path,
        *,
        directory_fd: int | None = None,
        missing_is_empty: bool = False,
    ) -> int:
        try:
            return os.open(
                name,
                directory_flags,
                dir_fd=directory_fd,
            )
        except OSError as exc:
            if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
                raise GitArchiveError("项目目录包含符号链接，无法归档") from None
            if missing_is_empty and exc.errno == errno.ENOENT:
                raise GitArchiveError("当前项目没有可归档文件") from None
            raise GitArchiveError("无法读取当前项目文件") from None

    def visit(directory_fd: int, relative_directory: PurePosixPath) -> None:
        nonlocal total_bytes
        try:
            with os.scandir(directory_fd) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name)
        except OSError:
            raise GitArchiveError("无法读取当前项目文件") from None
        for entry in entries:
            name = entry.name
            if _CONTROL_CHARACTER.search(name) or "\\" in name:
                raise GitArchiveError("项目文件路径不安全")
            relative = relative_directory / name
            if _excluded_project_path(relative):
                continue
            try:
                entry_stat = entry.stat(follow_symlinks=False)
            except OSError:
                raise GitArchiveError("无法读取当前项目文件") from None
            if stat.S_ISLNK(entry_stat.st_mode):
                raise GitArchiveError("项目目录包含符号链接，无法归档")
            if stat.S_ISDIR(entry_stat.st_mode):
                child_fd = open_directory(name, directory_fd=directory_fd)
                try:
                    if not stat.S_ISDIR(os.fstat(child_fd).st_mode):
                        raise GitArchiveError("项目目录包含不支持的文件类型")
                    visit(child_fd, relative)
                finally:
                    os.close(child_fd)
                continue
            if not stat.S_ISREG(entry_stat.st_mode):
                raise GitArchiveError("项目目录包含不支持的文件类型")
            if len(files) >= _MAX_PROJECT_FILE_COUNT:
                raise GitArchiveError("项目文件数量超过归档限制")
            try:
                file_fd = os.open(name, file_flags, dir_fd=directory_fd)
                opened_stat = os.fstat(file_fd)
                if not stat.S_ISREG(opened_stat.st_mode):
                    os.close(file_fd)
                    raise GitArchiveError("项目目录包含不支持的文件类型")
                if opened_stat.st_size > _MAX_SINGLE_FILE_BYTES:
                    os.close(file_fd)
                    raise GitArchiveError("项目文件超过单文件大小限制")
                with os.fdopen(file_fd, "rb", closefd=True) as handle:
                    content = handle.read(_MAX_SINGLE_FILE_BYTES + 1)
            except OSError as exc:
                if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
                    raise GitArchiveError("项目目录包含符号链接，无法归档") from None
                raise GitArchiveError("无法读取当前项目文件") from None
            if len(content) > _MAX_SINGLE_FILE_BYTES:
                raise GitArchiveError("项目文件超过单文件大小限制")
            total_bytes += len(content)
            if total_bytes > _MAX_PROJECT_TOTAL_BYTES:
                raise GitArchiveError("项目文件总大小超过归档限制")
            files[relative] = _TreeFile(
                content=content,
                executable=bool(opened_stat.st_mode & stat.S_IXUSR),
            )

    root_fd = open_directory(
        Path(workspace_root),
        missing_is_empty=True,
    )
    try:
        projects_fd = open_directory(
            "projects",
            directory_fd=root_fd,
            missing_is_empty=True,
        )
        try:
            project_fd = open_directory(
                external_project_id,
                directory_fd=projects_fd,
                missing_is_empty=True,
            )
            try:
                visit(project_fd, PurePosixPath())
            finally:
                os.close(project_fd)
        finally:
            os.close(projects_fd)
    finally:
        os.close(root_fd)
    if not files:
        raise GitArchiveError("当前项目没有可归档文件")
    return files


def _git_environment(temp_root: Path, askpass: Path, token: str) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    env.update(
        {
            "GIT_ASKPASS": str(askpass),
            "GIT_ARCHIVE_USERNAME": "git",
            "GIT_ARCHIVE_TOKEN": token,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_TEMPLATE_DIR": str(temp_root / "git-template"),
            "LC_ALL": "C",
        }
    )
    return env


async def _stop_process(process) -> None:
    process_group = getattr(process, "pid", None)
    if getattr(process, "returncode", None) is None:
        if isinstance(process_group, int):
            try:
                os.killpg(process_group, signal.SIGTERM)
            except ProcessLookupError:
                process_group = None
        else:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
    try:
        await asyncio.wait_for(
            process.wait(),
            timeout=_GIT_TERMINATE_TIMEOUT_SECONDS,
        )
    except (asyncio.TimeoutError, ProcessLookupError):
        pass
    if isinstance(process_group, int):
        try:
            os.killpg(process_group, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif getattr(process, "returncode", None) is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
    try:
        await process.wait()
    except ProcessLookupError:
        pass


class _GitOutputTooLarge(Exception):
    pass


class _GitDiskQuotaExceeded(Exception):
    pass


def _temporary_usage_exceeds(root: Path) -> bool:
    total_bytes = 0
    entries_seen = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            iterator = os.scandir(directory)
        except FileNotFoundError:
            continue
        except OSError:
            raise _GitDiskQuotaExceeded from None
        with iterator:
            for entry in iterator:
                entries_seen += 1
                if entries_seen > _MAX_GIT_TEMP_ENTRIES:
                    return True
                try:
                    entry_stat = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                except OSError:
                    raise _GitDiskQuotaExceeded from None
                if stat.S_ISDIR(entry_stat.st_mode):
                    pending.append(Path(entry.path))
                elif stat.S_ISREG(entry_stat.st_mode):
                    allocated_bytes = getattr(entry_stat, "st_blocks", 0) * 512
                    total_bytes += max(entry_stat.st_size, allocated_bytes)
                    if total_bytes > _MAX_GIT_TEMP_BYTES:
                        return True
    return False


async def _monitor_temporary_usage(process, root: Path) -> None:
    while True:
        if await asyncio.to_thread(_temporary_usage_exceeds, root):
            raise _GitDiskQuotaExceeded
        if getattr(process, "returncode", None) is not None:
            return
        await asyncio.sleep(0.01)


async def _read_bounded(stream, limit: int) -> bytes:
    output = bytearray()
    while True:
        chunk = await stream.read(64 * 1024)
        if not chunk:
            return bytes(output)
        output.extend(chunk)
        if len(output) > limit:
            raise _GitOutputTooLarge


async def _communicate_bounded(
    process,
    *,
    stdout_limit: int,
) -> tuple[bytes, bytes]:
    if getattr(process, "stdout", None) is None or getattr(process, "stderr", None) is None:
        return await process.communicate()
    stdout_task = asyncio.create_task(_read_bounded(process.stdout, stdout_limit))
    stderr_task = asyncio.create_task(
        _read_bounded(process.stderr, _MAX_GIT_OUTPUT_BYTES)
    )
    tasks = {stdout_task, stderr_task}
    try:
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_EXCEPTION,
        )
        failure = next(
            (task.exception() for task in done if task.exception() is not None),
            None,
        )
        if failure is not None:
            raise failure
        stdout, stderr = await asyncio.gather(stdout_task, stderr_task)
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    await process.wait()
    return stdout, stderr


async def _communicate_with_quota(
    process,
    *,
    stdout_limit: int,
    temp_root: Path,
) -> tuple[bytes, bytes]:
    communication = asyncio.create_task(
        _communicate_bounded(process, stdout_limit=stdout_limit)
    )
    quota_monitor = asyncio.create_task(
        _monitor_temporary_usage(process, temp_root)
    )
    try:
        done, _pending = await asyncio.wait(
            {communication, quota_monitor},
            return_when=asyncio.FIRST_COMPLETED,
        )
        if quota_monitor in done:
            quota_failure = quota_monitor.exception()
            if quota_failure is not None:
                raise quota_failure
        result = await communication
        if await asyncio.to_thread(_temporary_usage_exceeds, temp_root):
            raise _GitDiskQuotaExceeded
        return result
    finally:
        for task in (communication, quota_monitor):
            if not task.done():
                task.cancel()
        await asyncio.gather(communication, quota_monitor, return_exceptions=True)


def _git_stdout_limit(args: list[str]) -> int:
    if args and args[0] == "ls-tree":
        return _MAX_TREE_LISTING_BYTES
    if len(args) >= 2 and args[0] == "cat-file" and args[1] == "blob":
        return _MAX_SINGLE_FILE_BYTES
    return _MAX_GIT_OUTPUT_BYTES


async def _run_git(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
) -> _ProcessResult:
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            "git",
            *args,
            cwd=str(cwd),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        stdout, stderr = await asyncio.wait_for(
            _communicate_with_quota(
                process,
                stdout_limit=_git_stdout_limit(args),
                temp_root=Path(env["GIT_ASKPASS"]).parent,
            ),
            timeout=_GIT_COMMAND_TIMEOUT_SECONDS,
        )
        if process.returncode == -signal.SIGXFSZ:
            raise _GitDiskQuotaExceeded
    except _GitDiskQuotaExceeded:
        if process is not None:
            await _stop_process(process)
        raise GitArchiveError("Git 临时空间超过归档限制") from None
    except _GitOutputTooLarge:
        if process is not None:
            await _stop_process(process)
        raise GitArchiveError("Git 输出超过安全限制") from None
    except asyncio.TimeoutError:
        if process is not None:
            await _stop_process(process)
        raise GitArchiveError("Git 操作超时，请稍后重试") from None
    except asyncio.CancelledError:
        if process is not None:
            cleanup = asyncio.create_task(_stop_process(process))
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                await cleanup
        raise
    except OSError:
        raise GitArchiveError("无法启动 Git 归档操作") from None
    return _ProcessResult(process.returncode, stdout, stderr)


async def _require_git(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    error: str,
) -> _ProcessResult:
    result = await _run_git(args, cwd=cwd, env=env)
    if result.returncode != 0:
        raise GitArchiveError(error)
    return result


async def _git_branch_is_valid(
    branch: str,
    *,
    cwd: Path,
    env: dict[str, str],
) -> bool:
    if not _branch_shape_safe(branch):
        return False
    result = await _run_git(
        ["check-ref-format", "--branch", branch],
        cwd=cwd,
        env=env,
    )
    return result.returncode == 0


async def _load_git_tree(
    *,
    repository: Path,
    commit: str,
    project_prefix: PurePosixPath,
    env: dict[str, str],
) -> dict[PurePosixPath, _TreeFile]:
    listing = await _require_git(
        [
            "ls-tree",
            "-rz",
            "-r",
            commit,
            "--",
            project_prefix.as_posix(),
        ],
        cwd=repository,
        env=env,
        error="无法读取 Git 归档基线",
    )
    if len(listing.stdout) > _MAX_TREE_LISTING_BYTES:
        raise GitArchiveError("Git 归档基线文件数量超过限制")
    tree: dict[PurePosixPath, _TreeFile] = {}
    total_bytes = 0
    expected_prefix = project_prefix.as_posix() + "/"
    for raw_entry in listing.stdout.split(b"\0"):
        if not raw_entry:
            continue
        try:
            header, raw_path = raw_entry.split(b"\t", 1)
            mode, object_type, object_sha = header.decode("ascii").split(" ", 2)
            path_text = raw_path.decode("utf-8")
        except (UnicodeDecodeError, ValueError):
            raise GitArchiveError("Git 归档基线包含不安全路径") from None
        if not path_text.startswith(expected_prefix):
            raise GitArchiveError("Git 归档基线包含越界路径")
        relative = PurePosixPath(path_text[len(expected_prefix) :])
        if not _safe_relative_file(relative):
            raise GitArchiveError("Git 归档基线包含不安全路径")
        if _excluded_project_path(relative):
            continue
        if mode == "120000":
            raise GitArchiveError("Git 归档基线包含符号链接，无法归档")
        if object_type != "blob" or mode == "160000":
            raise GitArchiveError("Git 归档基线包含不支持的文件类型")
        if len(tree) >= _MAX_PROJECT_FILE_COUNT:
            raise GitArchiveError("Git 归档基线文件数量超过限制")
        size_result = await _require_git(
            ["cat-file", "-s", object_sha],
            cwd=repository,
            env=env,
            error="无法读取 Git 归档基线",
        )
        try:
            blob_size = int(size_result.stdout.strip())
        except ValueError:
            raise GitArchiveError("无法读取 Git 归档基线") from None
        if blob_size > _MAX_SINGLE_FILE_BYTES:
            raise GitArchiveError("Git 归档基线文件超过大小限制")
        total_bytes += blob_size
        if total_bytes > _MAX_PROJECT_TOTAL_BYTES:
            raise GitArchiveError("Git 归档基线总大小超过限制")
        blob = await _require_git(
            ["cat-file", "blob", object_sha],
            cwd=repository,
            env=env,
            error="无法读取 Git 归档基线",
        )
        if len(blob.stdout) != blob_size:
            raise GitArchiveError("无法读取 Git 归档基线")
        tree[relative] = _TreeFile(
            content=blob.stdout,
            executable=mode == "100755",
        )
    return tree


def _same_file(left: _TreeFile | None, right: _TreeFile | None) -> bool:
    return left == right


def _decode_merge_text(path: PurePosixPath, file: _TreeFile) -> str:
    if path.suffix.lower() in _BINARY_SUFFIXES or b"\0" in file.content:
        raise GitArchiveError(f"二进制文件冲突：{path.as_posix()}")
    try:
        text = file.content.decode("utf-8")
    except UnicodeDecodeError:
        raise GitArchiveError(f"二进制文件冲突：{path.as_posix()}") from None
    if any(
        ord(character) < 32 and character not in "\t\n\r"
        for character in text
    ):
        raise GitArchiveError(f"二进制文件冲突：{path.as_posix()}")
    return text


async def _merge_text_conflict(
    *,
    path: PurePosixPath,
    base: _TreeFile | None,
    main: _TreeFile | None,
    local: _TreeFile | None,
    model_client,
    token: str,
) -> _TreeFile:
    if base is None or main is None or local is None:
        raise GitArchiveError(f"模型文本合并失败：{path.as_posix()}")
    if any(
        len(file.content) > _MAX_MERGE_TEXT_BYTES
        for file in (base, main, local)
    ):
        raise GitArchiveError("文本冲突文件超过模型合并限制")
    base_text = _decode_merge_text(path, base)
    main_text = _decode_merge_text(path, main)
    local_text = _decode_merge_text(path, local)
    if token and any(
        token in value
        for value in (path.as_posix(), base_text, main_text, local_text)
    ):
        raise GitArchiveError("项目文件包含敏感凭证，无法归档")
    messages = [
        {
            "role": "system",
            "content": (
                "你是严格的 UTF-8 文本三方合并器。根据共同基线、最新主分支和"
                "当前项目文件解决冲突。仅返回合并后的完整文本，不要返回 Markdown、"
                "解释或 Git 冲突标记。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"相对路径：{path.as_posix()}\n"
                f"<base>\n{base_text}\n</base>\n"
                f"<main>\n{main_text}\n</main>\n"
                f"<local>\n{local_text}\n</local>"
            ),
        },
    ]
    try:
        merged = await asyncio.wait_for(
            model_client.complete(messages, max_tokens=8192),
            timeout=_MODEL_COMMAND_TIMEOUT_SECONDS,
        )
    except Exception:
        raise GitArchiveError(f"模型文本合并失败：{path.as_posix()}") from None
    if (
        not isinstance(merged, str)
        or any(marker in merged for marker in _CONFLICT_MARKERS)
        or (token and token in merged)
    ):
        raise GitArchiveError(f"模型文本合并失败：{path.as_posix()}")
    try:
        content = merged.encode("utf-8")
    except UnicodeEncodeError:
        raise GitArchiveError(f"模型文本合并失败：{path.as_posix()}") from None
    if (
        len(content) > _MAX_MERGE_TEXT_BYTES
        or len(content) > _MAX_SINGLE_FILE_BYTES
    ):
        raise GitArchiveError("模型合并结果超过大小限制")
    return _TreeFile(content=content, executable=local.executable)


async def _reconcile_trees(
    *,
    base: dict[PurePosixPath, _TreeFile],
    main: dict[PurePosixPath, _TreeFile],
    local: dict[PurePosixPath, _TreeFile],
    model_client,
    token: str,
) -> dict[PurePosixPath, _TreeFile]:
    output: dict[PurePosixPath, _TreeFile] = {}
    for path in sorted(set(base) | set(main) | set(local), key=lambda item: item.as_posix()):
        base_file = base.get(path)
        main_file = main.get(path)
        local_file = local.get(path)
        if _same_file(main_file, local_file):
            selected = local_file
        elif _same_file(main_file, base_file):
            selected = local_file
        elif _same_file(local_file, base_file):
            selected = main_file
        else:
            selected = await _merge_text_conflict(
                path=path,
                base=base_file,
                main=main_file,
                local=local_file,
                model_client=model_client,
                token=token,
            )
        if selected is not None:
            output[path] = selected
    return output


def _replace_project_tree(
    *,
    repository: Path,
    project_prefix: PurePosixPath,
    files: dict[PurePosixPath, _TreeFile],
) -> None:
    current = repository
    for part in project_prefix.parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise GitArchiveError("Git 归档目标包含符号链接，无法归档")
        if current.exists() and not current.is_dir():
            raise GitArchiveError("Git 归档目标路径不安全")
        current.mkdir(exist_ok=True)

    target = repository.joinpath(*project_prefix.parts)
    if target.is_symlink():
        raise GitArchiveError("Git 归档目标包含符号链接，无法归档")
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    target.mkdir()

    for relative, file in sorted(files.items(), key=lambda item: item[0].as_posix()):
        destination = target.joinpath(*relative.parts)
        if not destination.resolve(strict=False).is_relative_to(target.resolve()):
            raise GitArchiveError("Git 归档目标路径不安全")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(file.content)
        destination.chmod(0o755 if file.executable else 0o644)


def _ensure_tree_has_no_token(
    files: dict[PurePosixPath, _TreeFile],
    token: str,
) -> None:
    token_bytes = token.encode("utf-8")
    for path, file in files.items():
        if token in path.as_posix() or token_bytes in file.content:
            raise GitArchiveError("项目文件包含敏感凭证，无法归档")


def _validate_reconciled_tree_limits(
    files: dict[PurePosixPath, _TreeFile],
) -> None:
    if len(files) > _MAX_PROJECT_FILE_COUNT:
        raise GitArchiveError("项目文件数量超过归档限制")
    total_bytes = 0
    for file in files.values():
        if len(file.content) > _MAX_SINGLE_FILE_BYTES:
            raise GitArchiveError("项目文件超过单文件大小限制")
        total_bytes += len(file.content)
        if total_bytes > _MAX_PROJECT_TOTAL_BYTES:
            raise GitArchiveError("项目文件总大小超过归档限制")


def _sparse_checkout_pattern(project_prefix: PurePosixPath) -> str:
    escaped = "".join(
        f"\\{character}" if character in "\\*?[]" else character
        for character in project_prefix.as_posix()
    )
    return f"/{escaped}/\n"


async def _configure_sparse_checkout(
    *,
    repository: Path,
    project_prefix: PurePosixPath,
    env: dict[str, str],
) -> None:
    await _require_git(
        ["config", "core.sparseCheckout", "true"],
        cwd=repository,
        env=env,
        error="无法配置隔离的 Git 工作树",
    )
    await _require_git(
        ["config", "core.sparseCheckoutCone", "false"],
        cwd=repository,
        env=env,
        error="无法配置隔离的 Git 工作树",
    )
    git_directory = repository / ".git"
    if git_directory.is_symlink() or not git_directory.is_dir():
        raise GitArchiveError("Git 临时仓库结构不安全")
    info_directory = git_directory / "info"
    if info_directory.is_symlink():
        raise GitArchiveError("Git 临时仓库结构不安全")
    info_directory.mkdir(exist_ok=True)
    sparse_file = info_directory / "sparse-checkout"
    if sparse_file.is_symlink():
        raise GitArchiveError("Git 临时仓库结构不安全")
    sparse_file.write_text(
        _sparse_checkout_pattern(project_prefix),
        encoding="utf-8",
    )


def _normalize_model_branch(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).strip()
    return re.sub(r"\s+", "-", normalized)


def _parse_model_metadata(raw: str) -> tuple[str, str] | None:
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(payload, dict) or set(payload) != {"branchName", "commitMessage"}:
        return None
    branch = payload["branchName"]
    commit_message = payload["commitMessage"]
    if not isinstance(branch, str) or not isinstance(commit_message, str):
        return None
    branch = _normalize_model_branch(branch)
    commit_message = commit_message.strip()
    if (
        not branch
        or len(branch.encode("utf-8")) > 200
        or not commit_message
        or len(commit_message) > 240
        or "\n" in commit_message
        or "\r" in commit_message
        or _CONTROL_CHARACTER.search(commit_message)
    ):
        return None
    return branch, commit_message


async def _metadata(
    *,
    model_client,
    model_context: dict,
    change_list: str,
    external_project_id: str,
    requirement_id: str,
    repository: Path,
    env: dict[str, str],
    token: str,
) -> tuple[str, str]:
    safe_project_id = _redact_token(external_project_id, token)
    safe_requirement_id = _redact_token(requirement_id, token)
    fallback_branch = (
        "archive/"
        f"{_safe_slug(safe_project_id, default='project')}-"
        f"{_safe_slug(safe_requirement_id, default='requirement')}-"
        f"{_archive_timestamp()}"
    )
    fallback_message = (
        "docs: archive requirement "
        f"{_safe_requirement_label(safe_requirement_id)} workflow outputs"
    )
    try:
        context_json = json.dumps(model_context, ensure_ascii=False, sort_keys=True, default=str)
        context_json = _redact_token(context_json, token)
        safe_change_list = _redact_token(change_list, token)
        raw = await asyncio.wait_for(
            model_client.complete(
                [
                    {
                        "role": "system",
                        "content": (
                            "为项目 Git 归档生成元数据。仅返回严格 JSON 对象，且只能包含"
                            '字符串字段 {"branchName":"...","commitMessage":"..."}。'
                            "分支名必须是有效 Git branch，提交信息必须是单行。"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"模型上下文：{context_json}\n"
                            f"项目 ID：{safe_project_id}\n"
                            f"需求 ID：{safe_requirement_id}\n"
                            f"变更清单：\n{safe_change_list or '（无文件差异）'}"
                        ),
                    },
                ],
                max_tokens=512,
            ),
            timeout=_MODEL_COMMAND_TIMEOUT_SECONDS,
        )
        parsed = _parse_model_metadata(raw)
    except Exception:
        parsed = None
    if (
        parsed is not None
        and not (token and (token in parsed[0] or token in parsed[1]))
        and await _git_branch_is_valid(
        parsed[0],
        cwd=repository,
        env=env,
        )
    ):
        return parsed
    if not await _git_branch_is_valid(fallback_branch, cwd=repository, env=env):
        raise GitArchiveError("无法生成安全的 Git 分支名")
    return fallback_branch, fallback_message


async def _unique_remote_branch(
    branch: str,
    *,
    repository: Path,
    env: dict[str, str],
) -> str:
    candidate = branch
    for attempt in range(10):
        exists = await _run_git(
            ["ls-remote", "--exit-code", "--heads", "origin", f"refs/heads/{candidate}"],
            cwd=repository,
            env=env,
        )
        if exists.returncode == 2:
            return candidate
        if exists.returncode != 0:
            raise GitArchiveError("无法检查远程分支，请检查 Token 或仓库权限")
        suffix = f"-{_archive_timestamp()}-{_random_suffix()}"
        encoded_limit = 240 - len(suffix.encode("utf-8"))
        base = branch.encode("utf-8")[:encoded_limit].decode("utf-8", errors="ignore").rstrip("./")
        candidate = base + suffix
        if not await _git_branch_is_valid(candidate, cwd=repository, env=env):
            raise GitArchiveError("无法生成唯一的 Git 分支名")
    raise GitArchiveError("无法生成唯一的 Git 分支名")


async def _push_new_branch(
    branch: str,
    *,
    base_branch: str,
    base_commit_sha: str,
    repository: Path,
    env: dict[str, str],
) -> str:
    base_ref = f"refs/heads/{base_branch}"
    for _attempt in range(5):
        destination_ref = f"refs/heads/{branch}"
        pushed = await _run_git(
            [
                "push",
                "--porcelain",
                "--atomic",
                f"--force-with-lease={base_ref}:{base_commit_sha}",
                f"--force-with-lease={destination_ref}:",
                "origin",
                f"{base_commit_sha}:{base_ref}",
                f"HEAD:{destination_ref}",
            ],
            cwd=repository,
            env=env,
        )
        if pushed.returncode == 0:
            return branch
        if (
            await _remote_branch_sha(
                base_branch,
                repository=repository,
                env=env,
            )
            != base_commit_sha
        ):
            raise GitArchiveError("基准分支已更新，请重试归档")
        collision = await _run_git(
            ["ls-remote", "--exit-code", "--heads", "origin", destination_ref],
            cwd=repository,
            env=env,
        )
        if collision.returncode != 0:
            raise GitArchiveError("Git 推送失败，请检查 Token 或推送权限")
        replacement = await _unique_remote_branch(
            branch,
            repository=repository,
            env=env,
        )
        await _require_git(
            ["branch", "-m", replacement],
            cwd=repository,
            env=env,
            error="无法创建唯一的 Git 归档分支",
        )
        branch = replacement
    raise GitArchiveError("Git 推送失败，请检查 Token 或推送权限")


async def _remote_branch_sha(
    branch: str,
    *,
    repository: Path,
    env: dict[str, str],
) -> str:
    destination_ref = f"refs/heads/{branch}"
    result = await _run_git(
        ["ls-remote", "--exit-code", "--heads", "origin", destination_ref],
        cwd=repository,
        env=env,
    )
    if result.returncode != 0:
        raise GitArchiveError("基准分支不存在或无权限")
    lines = [line for line in result.stdout.splitlines() if line]
    if len(lines) != 1:
        raise GitArchiveError("无法读取最新基准分支")
    try:
        raw_sha, raw_ref = lines[0].split(b"\t", 1)
        commit_sha = raw_sha.decode("ascii")
        ref = raw_ref.decode("utf-8")
    except (UnicodeDecodeError, ValueError):
        raise GitArchiveError("无法读取最新基准分支") from None
    if ref != destination_ref or _COMMIT_SHA.fullmatch(commit_sha) is None:
        raise GitArchiveError("无法读取最新基准分支")
    return commit_sha


async def _archive(
    *,
    repository_url: str,
    base_branch: str,
    token: str,
    external_project_id: str,
    requirement_id: str,
    workspace_root: Path,
    model_client,
    model_context: dict,
    previous_archive: tuple[str, str] | None,
) -> GitArchiveResult:
    _validate_repository_url(repository_url, token)
    if not isinstance(token, str) or not token:
        raise GitArchiveError("请先在个人中心配置 Git Token")
    if not _branch_shape_safe(base_branch) or token in base_branch:
        raise GitArchiveError("基准分支不存在或无权限")
    if token in external_project_id:
        raise GitArchiveError("项目路径不安全")
    local_tree = _read_workspace_files(workspace_root, external_project_id)
    project_prefix = PurePosixPath("workspace", "projects", external_project_id)

    with tempfile.TemporaryDirectory(prefix="ai-test-hub-git-archive-") as temp_name:
        temp_root = Path(temp_name)
        askpass = temp_root / "git-askpass.sh"
        askpass.write_text(
            "#!/bin/sh\n"
            'case "$1" in\n'
            '  *sername*) printf "%s\\n" "$GIT_ARCHIVE_USERNAME" ;;\n'
            '  *) printf "%s\\n" "$GIT_ARCHIVE_TOKEN" ;;\n'
            "esac\n",
            encoding="utf-8",
        )
        askpass.chmod(0o700)
        (temp_root / "git-template").mkdir()
        env = _git_environment(temp_root, askpass, token)
        repository = temp_root / "repository"

        if not await _git_branch_is_valid(base_branch, cwd=temp_root, env=env):
            raise GitArchiveError("基准分支不存在或无权限")
        clone_result = await _run_git(
            [
                "clone",
                "--no-checkout",
                "--filter=blob:none",
                "--no-tags",
                "--single-branch",
                "--branch",
                base_branch,
                "--depth=1",
                "--no-local",
                "--origin",
                "origin",
                "--",
                repository_url,
                str(repository),
            ],
            cwd=temp_root,
            env=env,
        )
        if clone_result.returncode != 0:
            clone_error = clone_result.stderr.lower()
            if b"remote branch" in clone_error and (
                b"not found" in clone_error or b"could not find" in clone_error
            ):
                raise GitArchiveError("基准分支不存在或无权限")
            raise GitArchiveError("无法访问 Git 仓库，请检查 Token 或仓库权限")
        await _require_git(
            [
                "fetch",
                "--depth=1",
                "--no-tags",
                "--prune",
                "origin",
                f"+refs/heads/{base_branch}:refs/remotes/origin/{base_branch}",
            ],
            cwd=repository,
            env=env,
            error="基准分支不存在或无权限",
        )
        main_ref = f"refs/remotes/origin/{base_branch}"
        base_commit_sha = (
            await _require_git(
                ["rev-parse", main_ref],
                cwd=repository,
                env=env,
                error="无法读取最新基准分支",
            )
        ).stdout.decode("ascii", errors="strict").strip()
        if _COMMIT_SHA.fullmatch(base_commit_sha) is None:
            raise GitArchiveError("无法读取最新基准分支")
        await _require_git(
            ["config", "user.name", "AI Test Hub Archive"],
            cwd=repository,
            env=env,
            error="无法配置 Git 提交身份",
        )
        await _require_git(
            ["config", "user.email", "archive@ai-test-hub.invalid"],
            cwd=repository,
            env=env,
            error="无法配置 Git 提交身份",
        )
        main_tree = await _load_git_tree(
            repository=repository,
            commit=main_ref,
            project_prefix=project_prefix,
            env=env,
        )
        base_tree = main_tree

        if previous_archive is not None:
            if (
                not isinstance(previous_archive, tuple)
                or len(previous_archive) != 2
                or not _branch_shape_safe(previous_archive[0])
                or token in previous_archive[0]
                or _COMMIT_SHA.fullmatch(previous_archive[1]) is None
                or not await _git_branch_is_valid(
                    previous_archive[0],
                    cwd=repository,
                    env=env,
                )
            ):
                raise GitArchiveError("上次归档版本无效")
            previous_branch, previous_sha = previous_archive
            previous_ref = "refs/remotes/archive-previous"
            await _require_git(
                [
                    "fetch",
                    "--depth=1",
                    "--no-tags",
                    "origin",
                    f"+refs/heads/{previous_branch}:{previous_ref}",
                ],
                cwd=repository,
                env=env,
                error="无法读取上次归档版本",
            )
            commit_exists = await _run_git(
                ["cat-file", "-e", f"{previous_sha}^{{commit}}"],
                cwd=repository,
                env=env,
            )
            ancestor = await _run_git(
                ["merge-base", "--is-ancestor", previous_sha, previous_ref],
                cwd=repository,
                env=env,
            )
            if commit_exists.returncode != 0 or ancestor.returncode != 0:
                raise GitArchiveError("上次归档版本无效")
            base_tree = await _load_git_tree(
                repository=repository,
                commit=previous_sha,
                project_prefix=project_prefix,
                env=env,
            )

        reconciled = await _reconcile_trees(
            base=base_tree,
            main=main_tree,
            local=local_tree,
            model_client=model_client,
            token=token,
        )
        _validate_reconciled_tree_limits(reconciled)
        _ensure_tree_has_no_token(reconciled, token)
        await _configure_sparse_checkout(
            repository=repository,
            project_prefix=project_prefix,
            env=env,
        )
        await _require_git(
            ["checkout", "--detach", main_ref],
            cwd=repository,
            env=env,
            error="无法从最新基准分支创建归档",
        )
        _replace_project_tree(
            repository=repository,
            project_prefix=project_prefix,
            files=reconciled,
        )
        await _require_git(
            ["add", "-A", "--", project_prefix.as_posix()],
            cwd=repository,
            env=env,
            error="无法暂存 Git 归档文件",
        )
        changes = await _require_git(
            ["status", "--short", "--", project_prefix.as_posix()],
            cwd=repository,
            env=env,
            error="无法获取 Git 归档变更",
        )
        change_list = changes.stdout.decode("utf-8", errors="replace")
        branch, commit_message = await _metadata(
            model_client=model_client,
            model_context=model_context,
            change_list=change_list,
            external_project_id=external_project_id,
            requirement_id=requirement_id,
            repository=repository,
            env=env,
            token=token,
        )
        branch = await _unique_remote_branch(branch, repository=repository, env=env)
        await _require_git(
            ["checkout", "-b", branch],
            cwd=repository,
            env=env,
            error="无法创建 Git 归档分支",
        )
        await _require_git(
            ["commit", "--no-gpg-sign", "--allow-empty", "-m", commit_message, "--"],
            cwd=repository,
            env=env,
            error="Git 提交失败",
        )
        commit_sha = (
            await _require_git(
                ["rev-parse", "HEAD"],
                cwd=repository,
                env=env,
                error="无法读取 Git 提交结果",
            )
        ).stdout.decode("ascii", errors="strict").strip()
        if _COMMIT_SHA.fullmatch(commit_sha) is None:
            raise GitArchiveError("无法读取 Git 提交结果")
        if (
            await _remote_branch_sha(
                base_branch,
                repository=repository,
                env=env,
            )
            != base_commit_sha
        ):
            raise GitArchiveError("基准分支已更新，请重试归档")
        branch = await _push_new_branch(
            branch,
            base_branch=base_branch,
            base_commit_sha=base_commit_sha,
            repository=repository,
            env=env,
        )
        return GitArchiveResult(branch=branch, commit_sha=commit_sha)


async def archive_project_workspace(
    *,
    repository_url: str,
    base_branch: str,
    token: str,
    external_project_id: str,
    requirement_id: str,
    workspace_root: Path,
    model_client,
    model_context: dict,
    previous_archive: tuple[str, str] | None,
) -> GitArchiveResult:
    """Archive exactly one project without mutating the application repository."""

    try:
        return await _archive(
            repository_url=repository_url,
            base_branch=base_branch,
            token=token,
            external_project_id=external_project_id,
            requirement_id=requirement_id,
            workspace_root=workspace_root,
            model_client=model_client,
            model_context=model_context,
            previous_archive=previous_archive,
        )
    except GitArchiveError as exc:
        message = str(exc)
        if token:
            message = message.replace(token, "[已脱敏]")
        raise GitArchiveError(message) from None
    except Exception:
        raise GitArchiveError("Git 归档失败，请稍后重试") from None
