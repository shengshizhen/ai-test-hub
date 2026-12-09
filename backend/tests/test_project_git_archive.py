from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

import pytest

from app.services.project_git_archive import (
    GitArchiveError,
    archive_project_workspace,
)


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def allow_local_git_repositories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.services import project_git_archive as service

    monkeypatch.setattr(
        service,
        "_LOCAL_REPOSITORY_ROOTS",
        (tmp_path.resolve(),),
        raising=False,
    )


class FakeModelClient:
    def __init__(self, *outputs: str | Exception):
        self.outputs = list(outputs)
        self.calls: list[tuple[list[dict], int]] = []

    async def complete(self, messages: list[dict], max_tokens: int = 1024) -> str:
        self.calls.append((messages, max_tokens))
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output


def _git(*args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        },
    )


def _write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")


def _commit_all(repo: Path, message: str) -> str:
    _git("add", "-A", cwd=repo)
    _git("commit", "-m", message, cwd=repo)
    return _git("rev-parse", "HEAD", cwd=repo).stdout.strip()


def _create_remote(tmp_path: Path, files: dict[str, str | bytes] | None = None) -> tuple[Path, Path]:
    remote = tmp_path / "remote.git"
    seed = tmp_path / "seed"
    _git("init", "--bare", str(remote))
    _git("init", str(seed))
    _git("config", "user.name", "Test Author", cwd=seed)
    _git("config", "user.email", "test@example.invalid", cwd=seed)
    for name, content in (files or {"README.md": "base\n"}).items():
        _write(seed / name, content)
    _commit_all(seed, "initial")
    _git("branch", "-M", "main", cwd=seed)
    _git("remote", "add", "origin", str(remote), cwd=seed)
    _git("push", "-u", "origin", "main", cwd=seed)
    _git("symbolic-ref", "HEAD", "refs/heads/main", cwd=remote)
    return remote, seed


def _branch_files(remote: Path, branch: str, destination: Path) -> set[str]:
    _git("clone", "--branch", branch, "--single-branch", str(remote), str(destination))
    return {
        path.relative_to(destination).as_posix()
        for path in destination.rglob("*")
        if path.is_file() and ".git" not in path.parts
    }


async def test_archives_only_current_project_from_latest_base_without_token_leaks(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, seed = _create_remote(tmp_path)
    _write(seed / "latest-main.txt", "latest\n")
    _commit_all(seed, "advance main")
    _git("push", "origin", "main", cwd=seed)

    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "current project\n")
    _write(workspace / "projects" / "99" / "secret.txt", "other project\n")
    _write(workspace / "skills" / "skill.md", "not archived\n")
    _write(workspace / "temp" / "scratch.txt", "not archived\n")
    _write(tmp_path / "application.py", "not archived\n")

    from app.services import project_git_archive as service

    token = "TOKEN-MUST-NEVER-APPEAR"
    original_exec = asyncio.create_subprocess_exec
    invocations: list[tuple[tuple[object, ...], dict]] = []
    askpass_sources: list[str] = []
    temporary_roots: set[Path] = set()

    async def capturing_exec(*args, **kwargs):
        invocations.append((args, kwargs))
        env = kwargs["env"]
        askpass = Path(env["GIT_ASKPASS"])
        assert askpass.is_file()
        askpass_sources.append(askpass.read_text(encoding="utf-8"))
        temporary_roots.add(askpass.parent)
        return await original_exec(*args, **kwargs)

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", capturing_exec)
    model = FakeModelClient(
        '{"branchName":"archive/42-req-7","commitMessage":"docs: archive requirement 7"}'
    )

    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token=token,
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=model,
        model_context={"title": "mail trigger"},
        previous_archive=None,
    )

    assert result.branch == "archive/42-req-7"
    assert len(result.commit_sha) == 40
    command_text = "\n".join(
        "\0".join(str(argument) for argument in args) for args, _ in invocations
    )
    assert token not in command_text
    assert token not in str(remote)
    assert all(token not in source for source in askpass_sources)
    assert all("GIT_ARCHIVE_TOKEN" in source for source in askpass_sources)
    assert all(
        kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        and kwargs["env"]["GIT_ARCHIVE_TOKEN"] == token
        for _, kwargs in invocations
    )
    assert all(kwargs["start_new_session"] is True for _, kwargs in invocations)
    assert all("preexec_fn" not in kwargs for _, kwargs in invocations)
    clone_command = next(
        [str(argument) for argument in args]
        for args, _ in invocations
        if len(args) > 1 and args[1] == "clone"
    )
    assert "--filter=blob:none" in clone_command
    assert "--single-branch" in clone_command
    assert "--depth=1" in clone_command
    fetch_commands = [
        [str(argument) for argument in args]
        for args, _ in invocations
        if len(args) > 1 and args[1] == "fetch"
    ]
    assert fetch_commands
    assert all("--depth=1" in command for command in fetch_commands)
    sparse_config_index = next(
        index
        for index, (args, _) in enumerate(invocations)
        if "core.sparseCheckout" in args
    )
    checkout_index = next(
        index
        for index, (args, _) in enumerate(invocations)
        if len(args) > 1 and args[1] == "checkout"
    )
    assert sparse_config_index < checkout_index
    assert all(not path.exists() for path in temporary_roots)

    files = _branch_files(remote, result.branch, tmp_path / "verify")
    assert "README.md" in files
    assert "latest-main.txt" in files
    assert "workspace/projects/42/result.txt" in files
    assert "workspace/projects/99/secret.txt" not in files
    assert "workspace/skills/skill.md" not in files
    assert "workspace/temp/scratch.txt" not in files
    assert "application.py" not in files
    assert len(model.calls) == 1
    prompt = str(model.calls[0][0])
    assert "workspace/projects/42/result.txt" in prompt
    assert "mail trigger" in prompt
    assert token not in prompt


async def test_excludes_dotenv_files_from_local_and_remote_project_tree(
    tmp_path: Path,
):
    remote, _ = _create_remote(
        tmp_path,
        {
            "workspace/projects/42/.env": "REMOTE_SECRET=must-not-survive\n",
            "workspace/projects/42/.env.production": (
                "REMOTE_PRODUCTION_SECRET=must-not-survive\n"
            ),
            "workspace/projects/42/remote.txt": "remote\n",
        },
    )
    workspace = tmp_path / "workspace"
    _write(
        workspace / "projects" / "42" / ".env",
        "LOCAL_SECRET=must-not-be-archived\n",
    )
    _write(
        workspace / "projects" / "42" / ".env.local",
        "LOCAL_OVERRIDE_SECRET=must-not-be-archived\n",
    )
    _write(workspace / "projects" / "42" / "remote.txt", "remote\n")
    _write(workspace / "projects" / "42" / "result.txt", "safe result\n")

    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(
            '{"branchName":"archive/no-dotenv","commitMessage":"docs: archive"}'
        ),
        model_context={},
        previous_archive=None,
    )

    files = _branch_files(remote, result.branch, tmp_path / "dotenv-checkout")
    assert "workspace/projects/42/result.txt" in files
    assert "workspace/projects/42/remote.txt" in files
    assert all(
        not (
            Path(path).name == ".env"
            or Path(path).name.startswith(".env.")
        )
        for path in files
    )


async def test_invalid_model_metadata_uses_deterministic_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "project-a" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-123456")
    model = FakeModelClient("```json\n{\"branchName\":\"bad branch\"}\n```")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="project-a",
        requirement_id="req-9",
        workspace_root=workspace,
        model_client=model,
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/project-a-req-9-20260724-123456"
    message = _git(
        "--git-dir",
        str(remote),
        "show",
        "-s",
        "--format=%s",
        result.commit_sha,
    ).stdout.strip()
    assert message == "docs: archive requirement req-9 workflow outputs"


async def test_existing_remote_branch_gets_unique_suffix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, seed = _create_remote(tmp_path)
    _git("branch", "archive/same", cwd=seed)
    _git("push", "origin", "archive/same", cwd=seed)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-123456")
    monkeypatch.setattr(service, "_random_suffix", lambda: "a1b2c3")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(
            '{"branchName":"archive/same","commitMessage":"docs: archive"}'
        ),
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/same-20260724-123456-a1b2c3"
    assert _git(
        "--git-dir",
        str(remote),
        "check-ref-format",
        "--branch",
        result.branch,
    ).returncode == 0


@pytest.mark.parametrize("external_project_id", ["../escape", "/absolute", "a/b", ".", ".."])
async def test_rejects_external_project_path_escape(
    tmp_path: Path,
    external_project_id: str,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "safe" / "result.txt", "result\n")

    with pytest.raises(GitArchiveError, match="项目路径不安全"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="DO-NOT-LEAK",
            external_project_id=external_project_id,
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_rejects_source_symlink(tmp_path: Path):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    project = workspace / "projects" / "42"
    project.mkdir(parents=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("must not be read\n", encoding="utf-8")
    (project / "linked.txt").symlink_to(outside)

    with pytest.raises(GitArchiveError, match="符号链接"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="DO-NOT-LEAK",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


@pytest.mark.parametrize("create_empty_directory", [False, True])
async def test_rejects_missing_or_empty_project_directory(
    tmp_path: Path,
    create_empty_directory: bool,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    if create_empty_directory:
        (workspace / "projects" / "42" / "empty").mkdir(parents=True)

    with pytest.raises(GitArchiveError, match="当前项目没有可归档文件"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="DO-NOT-LEAK",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_missing_base_branch_returns_safe_error_and_cleans_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    token = "SUPER-SECRET-BASE-TOKEN"

    from app.services import project_git_archive as service

    original_exec = asyncio.create_subprocess_exec
    temporary_roots: set[Path] = set()

    async def capturing_exec(*args, **kwargs):
        temporary_roots.add(Path(kwargs["env"]["GIT_ASKPASS"]).parent)
        return await original_exec(*args, **kwargs)

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", capturing_exec)
    with pytest.raises(GitArchiveError) as captured:
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="does-not-exist",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert "基准分支不存在或无权限" in str(captured.value)
    assert token not in str(captured.value)
    assert temporary_roots
    assert all(not path.exists() for path in temporary_roots)


async def test_clone_auth_style_failure_returns_safe_error(tmp_path: Path):
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    token = "SUPER-SECRET-CLONE-TOKEN"
    invalid_remote = tmp_path / "missing-remote.git"
    invalid_remote.mkdir()

    with pytest.raises(GitArchiveError) as captured:
        await archive_project_workspace(
            repository_url=str(invalid_remote),
            base_branch="main",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert "无法访问 Git 仓库" in str(captured.value)
    assert token not in str(captured.value)


async def test_push_failure_returns_safe_error_without_subprocess_stderr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    token = "SUPER-SECRET-PUSH-TOKEN"

    from app.services import project_git_archive as service

    original_run_git = service._run_git

    async def failing_push(args, *, cwd, env):
        if args and args[0] == "push":
            return service._ProcessResult(
                128,
                b"",
                f"remote echoed {token}".encode(),
            )
        return await original_run_git(args, cwd=cwd, env=env)

    monkeypatch.setattr(service, "_run_git", failing_push)
    with pytest.raises(GitArchiveError) as captured:
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient(
                '{"branchName":"archive/push-failure","commitMessage":"docs: archive"}'
            ),
            model_context={},
            previous_archive=None,
        )

    assert "Git 推送失败" in str(captured.value)
    assert token not in str(captured.value)
    assert _git(
        "--git-dir",
        str(remote),
        "show-ref",
        "--verify",
        "refs/heads/archive/push-failure",
        check=False,
    ).returncode != 0


@pytest.mark.parametrize(
    "model_output",
    [
        '{"branchName":"archive/strict","commitMessage":"docs: archive","extra":true}',
        '["archive/strict", "docs: archive"]',
        '{"branchName":"bad..branch","commitMessage":"docs: archive"}',
        '{"branchName":"archive/strict","commitMessage":"line one\\nline two"}',
    ],
)
async def test_metadata_requires_exact_strict_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    model_output: str,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-223344")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(model_output),
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/42-7-20260724-223344"


async def test_model_failure_uses_fallback_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-334455")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(RuntimeError("provider leaked a secret")),
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/42-7-20260724-334455"


def _previous_archive_with_conflict(
    tmp_path: Path,
    *,
    base_content: str | bytes,
    main_content: str | bytes,
    local_content: str | bytes,
    filename: str = "conflict.txt",
) -> tuple[Path, Path, tuple[str, str]]:
    relative = f"workspace/projects/42/{filename}"
    remote, seed = _create_remote(tmp_path, {relative: base_content})
    previous_sha = _git("rev-parse", "HEAD", cwd=seed).stdout.strip()
    _git("branch", "archive/previous", previous_sha, cwd=seed)
    _git("push", "origin", "archive/previous", cwd=seed)
    _write(seed / relative, main_content)
    _commit_all(seed, "change on main")
    _git("push", "origin", "main", cwd=seed)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / filename, local_content)
    return remote, workspace, ("archive/previous", previous_sha)


async def test_previous_archive_text_conflict_uses_model_three_way_merge(tmp_path: Path):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base\n",
        main_content="main change\n",
        local_content="local change\n",
    )
    model = FakeModelClient(
        "main change\nlocal change\n",
        '{"branchName":"archive/merged","commitMessage":"docs: merge archive"}',
    )

    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=model,
        model_context={},
        previous_archive=previous_archive,
    )

    checkout = tmp_path / "merged-checkout"
    _branch_files(remote, result.branch, checkout)
    assert (
        checkout / "workspace" / "projects" / "42" / "conflict.txt"
    ).read_text(encoding="utf-8") == "main change\nlocal change\n"
    assert len(model.calls) == 2
    merge_prompt = model.calls[0][0][1]["content"]
    assert "<base>\nbase\n" in merge_prompt
    assert "<main>\nmain change\n" in merge_prompt
    assert "<local>\nlocal change\n" in merge_prompt


@pytest.mark.parametrize(
    ("filename", "base_content", "main_content", "local_content"),
    [
        ("conflict.zip", b"PK\x03\x04base", b"PK\x03\x04main", b"PK\x03\x04local"),
        ("conflict.txt", b"\xffbase", b"\xffmain", b"\xfflocal"),
    ],
)
async def test_previous_archive_binary_conflict_is_rejected(
    tmp_path: Path,
    filename: str,
    base_content: bytes,
    main_content: bytes,
    local_content: bytes,
):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content=base_content,
        main_content=main_content,
        local_content=local_content,
        filename=filename,
    )
    model = FakeModelClient(
        '{"branchName":"archive/must-not-run","commitMessage":"must not run"}'
    )

    with pytest.raises(GitArchiveError, match="二进制文件冲突"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )

    assert model.calls == []


async def test_previous_archive_merge_rejects_conflict_markers(tmp_path: Path):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base\n",
        main_content="main change\n",
        local_content="local change\n",
    )
    model = FakeModelClient("<<<<<<< local\n=======\n>>>>>>> main\n")

    with pytest.raises(GitArchiveError, match="模型文本合并失败"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )


async def test_rejects_symlink_from_remote_project_tree(tmp_path: Path):
    remote, seed = _create_remote(tmp_path)
    linked_path = seed / "workspace" / "projects" / "42" / "linked"
    linked_path.parent.mkdir(parents=True)
    linked_path.symlink_to("../../../../outside")
    _commit_all(seed, "add unsafe symlink")
    _git("push", "origin", "main", cwd=seed)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    with pytest.raises(GitArchiveError, match="符号链接"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_untrusted_model_cannot_put_token_in_git_arguments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    token = "TOKEN-FROM-MALICIOUS-MODEL"

    from app.services import project_git_archive as service

    original_exec = asyncio.create_subprocess_exec
    command_arguments: list[tuple[object, ...]] = []

    async def capturing_exec(*args, **kwargs):
        command_arguments.append(args)
        return await original_exec(*args, **kwargs)

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", capturing_exec)
    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-445566")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token=token,
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(
            f'{{"branchName":"archive/{token}","commitMessage":"docs: archive"}}'
        ),
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/42-7-20260724-445566"
    assert all(token not in "\0".join(map(str, args)) for args in command_arguments)


async def test_token_is_redacted_from_metadata_model_context_and_change_paths(
    tmp_path: Path,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    token = "TOKEN-IN-MODEL-CONTEXT"
    _write(workspace / "projects" / "42" / "safe.txt", "safe file content\n")
    model = FakeModelClient(
        '{"branchName":"archive/redacted","commitMessage":"docs: archive"}'
    )

    await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token=token,
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=model,
        model_context={"accidental": token},
        previous_archive=None,
    )

    assert token not in str(model.calls)
    assert "[已脱敏]" in str(model.calls)


@pytest.mark.parametrize(
    ("filename_template", "content_template"),
    [
        ("safe.txt", b"current token is {token}\n"),
        ("safe.bin", b"\x00{token}\xff"),
        ("{token}.txt", b"safe file content\n"),
    ],
)
async def test_token_in_project_tree_aborts_without_remote_branch(
    tmp_path: Path,
    filename_template: str,
    content_template: bytes,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    token = "TOKEN-MUST-NOT-BE-COMMITTED"
    filename = filename_template.format(token=token)
    content = content_template.replace(b"{token}", token.encode())
    _write(workspace / "projects" / "42" / filename, content)
    model = FakeModelClient(
        '{"branchName":"archive/token-leak","commitMessage":"docs: archive"}'
    )

    with pytest.raises(GitArchiveError, match="项目文件包含敏感凭证") as captured:
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=None,
        )

    assert token not in str(captured.value)
    assert model.calls == []
    assert _git(
        "--git-dir",
        str(remote),
        "show-ref",
        "--verify",
        "refs/heads/archive/token-leak",
        check=False,
    ).returncode != 0


async def test_token_in_merge_content_is_not_sent_to_model(tmp_path: Path):
    token = "TOKEN-IN-CONFLICT-CONTENT"
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content=f"base {token}\n",
        main_content=f"main {token}\n",
        local_content=f"local {token}\n",
    )
    model = FakeModelClient("must not run")

    with pytest.raises(GitArchiveError) as captured:
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )

    assert token not in str(captured.value)
    assert model.calls == []


async def test_rejects_percent_encoded_token_in_repository_url(tmp_path: Path):
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    token = "token:with:colons"

    with pytest.raises(GitArchiveError, match="不得包含凭证") as captured:
        await archive_project_workspace(
            repository_url="https://example.invalid/repo.git?access_token=token%3Awith%3Acolons",
            base_branch="main",
            token=token,
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert token not in str(captured.value)


async def test_rejects_git_remote_helper_url_before_starting_subprocess(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    started = False

    from app.services import project_git_archive as service

    async def must_not_start(*_args, **_kwargs):
        nonlocal started
        started = True
        raise AssertionError("Git subprocess must not start")

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", must_not_start)
    with pytest.raises(GitArchiveError, match="Git 仓库地址无效"):
        await archive_project_workspace(
            repository_url="ext::sh -c 'touch /tmp/owned'",
            base_branch="main",
            token="TOKEN-MUST-NOT-REACH-REMOTE-HELPER",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert started is False


async def test_file_swap_to_symlink_during_scan_is_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    victim = workspace / "projects" / "42" / "result.txt"
    outside = tmp_path / "server.env"
    _write(victim, "safe\n")
    _write(outside, "SERVER_SECRET=must-not-archive\n")
    from app.services import project_git_archive as service

    original_open = service.os.open
    swapped = False

    def racing_open(path, flags, *args, **kwargs):
        nonlocal swapped
        if path == victim.name and kwargs.get("dir_fd") is not None and not swapped:
            swapped = True
            victim.unlink()
            victim.symlink_to(outside)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(service.os, "open", racing_open)
    with pytest.raises(GitArchiveError, match="符号链接"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert swapped is True


class _HangingProcess:
    def __init__(self):
        self.returncode = None
        self.started = asyncio.Event()
        self.terminated = False
        self.killed = False
        self.waited = False

    async def communicate(self):
        self.started.set()
        await asyncio.Event().wait()

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9

    async def wait(self):
        self.waited = True
        return self.returncode


async def test_git_timeout_terminates_and_waits_for_process(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    process = _HangingProcess()

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_GIT_COMMAND_TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(
        service.asyncio,
        "create_subprocess_exec",
        lambda *_args, **_kwargs: asyncio.sleep(0, result=process),
    )

    with pytest.raises(GitArchiveError, match="Git 操作超时"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="TIMEOUT-TOKEN-MUST-NOT-LEAK",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert process.terminated is True
    assert process.waited is True


async def test_cancellation_terminates_process_and_cleans_temporary_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    process = _HangingProcess()
    askpass_paths: list[Path] = []

    from app.services import project_git_archive as service

    async def hanging_exec(*_args, **kwargs):
        askpass_paths.append(Path(kwargs["env"]["GIT_ASKPASS"]))
        return process

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", hanging_exec)
    task = asyncio.create_task(
        archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="CANCELLED-TOKEN-MUST-NOT-LEAK",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )
    )
    await process.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert process.terminated is True
    assert process.waited is True
    assert askpass_paths
    assert all(not path.exists() for path in askpass_paths)


async def test_cancellation_while_spawning_preserves_cancelled_error_and_cleanup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    spawn_started = asyncio.Event()
    askpass_paths: list[Path] = []

    from app.services import project_git_archive as service

    async def hanging_spawn(*_args, **kwargs):
        askpass_paths.append(Path(kwargs["env"]["GIT_ASKPASS"]))
        spawn_started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", hanging_spawn)
    task = asyncio.create_task(
        archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="SPAWN-CANCEL-TOKEN",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )
    )
    await spawn_started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert askpass_paths
    assert all(not path.exists() for path in askpass_paths)


class _LargeOutputProcess:
    def __init__(self, output: bytes):
        self.returncode = 0
        self.pid = None
        self.stdout = asyncio.StreamReader()
        self.stdout.feed_data(output)
        self.stdout.feed_eof()
        self.stderr = asyncio.StreamReader()
        self.stderr.feed_eof()

    async def wait(self):
        return self.returncode


async def test_git_subprocess_output_is_bounded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_MAX_GIT_OUTPUT_BYTES", 8, raising=False)
    process = _LargeOutputProcess(b"x" * 9)
    monkeypatch.setattr(
        service.asyncio,
        "create_subprocess_exec",
        lambda *_args, **_kwargs: asyncio.sleep(0, result=process),
    )

    with pytest.raises(GitArchiveError, match="Git 输出超过安全限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_git_temporary_disk_usage_is_bounded_during_download(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")
    process = _HangingProcess()

    from app.services import project_git_archive as service

    async def quota_exceeding_exec(*_args, **kwargs):
        askpass = Path(kwargs["env"]["GIT_ASKPASS"])
        (askpass.parent / "oversized.pack").write_bytes(b"x" * 256)
        return process

    monkeypatch.setattr(service, "_MAX_GIT_TEMP_BYTES", 128, raising=False)
    monkeypatch.setattr(service, "_GIT_COMMAND_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(
        service.asyncio,
        "create_subprocess_exec",
        quota_exceeding_exec,
    )

    with pytest.raises(GitArchiveError, match="Git 临时空间超过归档限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )

    assert process.terminated is True
    assert process.waited is True


async def test_temporary_entry_limit_stops_streaming_scan_immediately(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    from app.services import project_git_archive as service

    class FakeEntry:
        name = "entry"
        path = str(tmp_path / "entry")

        @staticmethod
        def stat(*, follow_symlinks):
            assert follow_symlinks is False
            return type("Stat", (), {"st_mode": 0o100644, "st_size": 0, "st_blocks": 0})()

    class GuardedIterator:
        def __init__(self):
            self.consumed = 0

        def __iter__(self):
            return self

        def __next__(self):
            self.consumed += 1
            if self.consumed > 4:
                raise AssertionError("scanner consumed entries beyond the configured limit")
            return FakeEntry()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    iterator = GuardedIterator()
    monkeypatch.setattr(service, "_MAX_GIT_TEMP_ENTRIES", 3)
    monkeypatch.setattr(service.os, "scandir", lambda _directory: iterator)

    assert service._temporary_usage_exceeds(tmp_path) is True
    assert iterator.consumed == 4


async def test_push_uses_creation_lease_and_retries_raced_branch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    main_sha = _git(
        "--git-dir",
        str(remote),
        "rev-parse",
        "refs/heads/main",
    ).stdout.strip()
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    original_run_git = service._run_git
    raced = False
    push_commands: list[list[str]] = []

    async def race_first_push(args, *, cwd, env):
        nonlocal raced
        if args and args[0] == "push":
            push_commands.append(args)
            if not raced:
                raced = True
                _git(
                    "--git-dir",
                    str(remote),
                    "update-ref",
                    "refs/heads/archive/race",
                    main_sha,
                )
        return await original_run_git(args, cwd=cwd, env=env)

    monkeypatch.setattr(service, "_run_git", race_first_push)
    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-556677")
    monkeypatch.setattr(service, "_random_suffix", lambda: "abc123")
    result = await archive_project_workspace(
        repository_url=str(remote),
        base_branch="main",
        token="test-token",
        external_project_id="42",
        requirement_id="7",
        workspace_root=workspace,
        model_client=FakeModelClient(
            '{"branchName":"archive/race","commitMessage":"docs: archive"}'
        ),
        model_context={},
        previous_archive=None,
    )

    assert result.branch == "archive/race-20260724-556677-abc123"
    assert _git(
        "--git-dir",
        str(remote),
        "rev-parse",
        "refs/heads/archive/race",
    ).stdout.strip() == main_sha
    assert len(push_commands) == 2
    assert all(
        f"--force-with-lease={command[-1][len('HEAD:') :]}:" in command
        for command in push_commands
    )


async def test_base_advancing_during_model_call_aborts_before_push(tmp_path: Path):
    remote, seed = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    class AdvancingModel:
        def __init__(self):
            self.calls = 0

        async def complete(self, _messages, max_tokens=1024):
            self.calls += 1
            _write(seed / "advanced-during-archive.txt", "new base\n")
            _commit_all(seed, "advance during model")
            _git("push", "origin", "main", cwd=seed)
            return '{"branchName":"archive/stale-base","commitMessage":"docs: archive"}'

    with pytest.raises(GitArchiveError, match="基准分支已更新，请重试归档"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=AdvancingModel(),
            model_context={},
            previous_archive=None,
        )

    assert _git(
        "--git-dir",
        str(remote),
        "show-ref",
        "--verify",
        "refs/heads/archive/stale-base",
        check=False,
    ).returncode != 0


async def test_base_advancing_after_final_check_is_rejected_atomically(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, seed = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    from app.services import project_git_archive as service

    original_run_git = service._run_git
    advanced = False
    push_commands: list[list[str]] = []

    async def advance_immediately_before_archive_push(args, *, cwd, env):
        nonlocal advanced
        if args and args[0] == "push":
            push_commands.append(args)
            if not advanced:
                advanced = True
                _write(seed / "advanced-after-final-check.txt", "new base\n")
                _commit_all(seed, "advance after final check")
                _git("push", "origin", "main", cwd=seed)
        return await original_run_git(args, cwd=cwd, env=env)

    monkeypatch.setattr(
        service,
        "_run_git",
        advance_immediately_before_archive_push,
    )

    with pytest.raises(
        GitArchiveError,
        match="基准分支已更新，请重试归档",
    ):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient(
                '{"branchName":"archive/atomic-base","commitMessage":"docs: archive"}'
            ),
            model_context={},
            previous_archive=None,
        )

    assert push_commands
    assert _git(
        "--git-dir",
        str(remote),
        "show-ref",
        "--verify",
        "refs/heads/archive/atomic-base",
        check=False,
    ).returncode != 0


async def test_metadata_model_timeout_uses_deterministic_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    class HangingModel:
        async def complete(self, _messages, max_tokens=1024):
            await asyncio.Event().wait()

    from app.services import project_git_archive as service

    monkeypatch.setattr(
        service,
        "_MODEL_COMMAND_TIMEOUT_SECONDS",
        0.01,
        raising=False,
    )
    monkeypatch.setattr(service, "_archive_timestamp", lambda: "20260724-778899")
    result = await asyncio.wait_for(
        archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=HangingModel(),
            model_context={},
            previous_archive=None,
        ),
        timeout=1,
    )

    assert result.branch == "archive/42-7-20260724-778899"


async def test_cancellation_during_model_call_propagates_and_cleans_up(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "result.txt", "result\n")

    class HangingModel:
        def __init__(self):
            self.entered = asyncio.Event()

        async def complete(self, _messages, max_tokens=1024):
            self.entered.set()
            await asyncio.Event().wait()

    from app.services import project_git_archive as service

    original_exec = asyncio.create_subprocess_exec
    temporary_roots: set[Path] = set()

    async def capturing_exec(*args, **kwargs):
        temporary_roots.add(Path(kwargs["env"]["GIT_ASKPASS"]).parent)
        return await original_exec(*args, **kwargs)

    monkeypatch.setattr(service.asyncio, "create_subprocess_exec", capturing_exec)
    model = HangingModel()
    task = asyncio.create_task(
        archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=None,
        )
    )
    await asyncio.wait_for(model.entered.wait(), timeout=2)
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert temporary_roots
    assert all(not path.exists() for path in temporary_roots)


async def test_merge_model_timeout_fails_safely(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base\n",
        main_content="main\n",
        local_content="local\n",
    )

    class HangingModel:
        async def complete(self, _messages, max_tokens=1024):
            await asyncio.Event().wait()

    from app.services import project_git_archive as service

    monkeypatch.setattr(
        service,
        "_MODEL_COMMAND_TIMEOUT_SECONDS",
        0.01,
        raising=False,
    )
    with pytest.raises(GitArchiveError, match="模型文本合并失败"):
        await asyncio.wait_for(
            archive_project_workspace(
                repository_url=str(remote),
                base_branch="main",
                token="test-token",
                external_project_id="42",
                requirement_id="7",
                workspace_root=workspace,
                model_client=HangingModel(),
                model_context={},
                previous_archive=previous_archive,
            ),
            timeout=1,
        )


@pytest.mark.parametrize(
    ("limit_name", "limit_value", "files", "expected_error"),
    [
        (
            "_MAX_PROJECT_FILE_COUNT",
            1,
            {"one.txt": b"one", "two.txt": b"two"},
            "项目文件数量超过归档限制",
        ),
        (
            "_MAX_SINGLE_FILE_BYTES",
            4,
            {"large.bin": b"12345"},
            "项目文件超过单文件大小限制",
        ),
        (
            "_MAX_PROJECT_TOTAL_BYTES",
            6,
            {"one.bin": b"1234", "two.bin": b"5678"},
            "项目文件总大小超过归档限制",
        ),
    ],
)
async def test_local_project_resource_limits(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit_name: str,
    limit_value: int,
    files: dict[str, bytes],
    expected_error: str,
):
    remote, _ = _create_remote(tmp_path)
    workspace = tmp_path / "workspace"
    for name, content in files.items():
        _write(workspace / "projects" / "42" / name, content)

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, limit_name, limit_value, raising=False)
    with pytest.raises(GitArchiveError, match=expected_error):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_remote_project_blob_size_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, _ = _create_remote(
        tmp_path,
        {"workspace/projects/42/remote-large.bin": b"123456789"},
    )
    workspace = tmp_path / "workspace"
    _write(workspace / "projects" / "42" / "local-small.txt", "ok\n")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_MAX_SINGLE_FILE_BYTES", 8, raising=False)
    with pytest.raises(GitArchiveError, match="Git 归档基线文件超过大小限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=FakeModelClient("{}"),
            model_context={},
            previous_archive=None,
        )


async def test_merge_text_size_limit_rejects_before_model(tmp_path: Path, monkeypatch):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base content\n",
        main_content="main content\n",
        local_content="local content\n",
    )
    model = FakeModelClient("must not run")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_MAX_MERGE_TEXT_BYTES", 4, raising=False)
    with pytest.raises(GitArchiveError, match="文本冲突文件超过模型合并限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )

    assert model.calls == []


async def test_merge_model_output_size_limit(tmp_path: Path, monkeypatch):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base\n",
        main_content="main\n",
        local_content="local\n",
    )
    model = FakeModelClient("x" * 9)

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_MAX_MERGE_TEXT_BYTES", 8)
    with pytest.raises(GitArchiveError, match="模型合并结果超过大小限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )


async def test_reconciled_tree_rechecks_total_size_after_model_merge(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    remote, workspace, previous_archive = _previous_archive_with_conflict(
        tmp_path,
        base_content="base\n",
        main_content="main\n",
        local_content="local\n",
    )
    model = FakeModelClient("123456789")

    from app.services import project_git_archive as service

    monkeypatch.setattr(service, "_MAX_MERGE_TEXT_BYTES", 20)
    monkeypatch.setattr(service, "_MAX_PROJECT_TOTAL_BYTES", 8)
    with pytest.raises(GitArchiveError, match="项目文件总大小超过归档限制"):
        await archive_project_workspace(
            repository_url=str(remote),
            base_branch="main",
            token="test-token",
            external_project_id="42",
            requirement_id="7",
            workspace_root=workspace,
            model_client=model,
            model_context={},
            previous_archive=previous_archive,
        )
