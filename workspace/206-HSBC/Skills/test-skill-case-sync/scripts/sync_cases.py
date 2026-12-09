#!/usr/bin/env python3
"""Parse Markdown test cases and create them through TeamCycle MCP tools."""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_URL = "https://teamcycle.100credit.cn/api/mcp/tools/run"
PRIORITY = {"p0": 1, "p1": 2, "p2": 3, "p3": 4}
DIRECTORY_NAMES = ("AI生成", "AI生成用例")
TOKEN_KEYS = ("TEAMCYCLE_TOKEN", "token")


class SyncError(RuntimeError):
    pass


def parse_markdown(text: str) -> list[dict[str, Any]]:
    header = re.compile(
        r"(?mi)^#{3,4}\s+tc-(p[0-3])\s*[:：]\s*(.+?)\s*$"
    )
    matches = list(header.finditer(text))
    cases: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        body = text[match.end() : matches[index + 1].start() if index + 1 < len(matches) else len(text)]
        pre_match = re.search(
            r"(?ms)^#####\s+pc\s*[:：][^\n]*\n(.*?)(?=^#####\s+步骤\d+\s*[:：]|\Z)",
            body,
        )
        precondition = _heading_content(pre_match.group(1)) if pre_match else ""
        step_matches = list(
            re.finditer(
                r"(?ms)^#####\s+步骤(\d+)\s*[:：]\s*(.*?)\n"
                r"(.*?)(?=^#####\s+步骤\d+\s*[:：]|\Z)",
                body,
            )
        )
        steps = []
        for step_match in step_matches:
            number = int(step_match.group(1))
            action = _join_content(step_match.group(2), step_match.group(3).split("######", 1)[0])
            result_match = re.search(
                rf"(?ms)^######\s+结果{number}\s*[:：]\s*(.*?)(?=^#####|\Z)",
                step_match.group(3),
            )
            result = _heading_content(result_match.group(1)) if result_match else ""
            if not action or not result:
                raise SyncError(f"用例“{match.group(2).strip()}”的步骤{number}缺少动作或对应结果")
            steps.append({"number": number, "action": action, "result": result})
        if not precondition:
            raise SyncError(f"用例“{match.group(2).strip()}”缺少前置条件")
        if not steps:
            raise SyncError(f"用例“{match.group(2).strip()}”没有可解析的步骤")
        cases.append(
            {
                "title": match.group(2).strip(),
                "priority": PRIORITY[match.group(1).lower()],
                "precondition": precondition,
                "steps": steps,
            }
        )
    if not cases:
        raise SyncError("未找到 `### tc-p0:` 至 `### tc-p3:` 格式的测试用例")
    return cases


def _heading_content(value: str) -> str:
    lines = []
    for line in value.strip().splitlines():
        cleaned = re.sub(r"^\s*#{1,6}\s*", "", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def _join_content(inline: str, following: str) -> str:
    values = [inline.strip(), _heading_content(following)]
    return "\n".join(value for value in values if value)


def build_payload(
    case: dict[str, Any],
    library_id: int,
    directory_id: int,
    requirement_id: int,
    manager_id: str,
    manager_name: str,
) -> dict[str, Any]:
    return {
        "libraryId": library_id,
        "dirId": directory_id,
        "stepType": 1,
        "title": case["title"],
        "precondition": case["precondition"],
        "testStep": "\n".join(f"步骤{s['number']}：{s['action']}" for s in case["steps"]),
        "expectedResult": "\n".join(f"结果{s['number']}：{s['result']}" for s in case["steps"]),
        "managerId": manager_id,
        "managerName": manager_name,
        "priority": case["priority"],
        "requirementIds": [requirement_id],
        "labelNames": ["AI生成"],
    }


class TeamCycle:
    def __init__(self, url: str, token: str, timeout: int = 30):
        self.url = url
        self.token = token
        self.timeout = timeout

    def run(self, tool_id: str, payload: dict[str, Any]) -> Any:
        request = urllib.request.Request(
            self.url,
            data=json.dumps(
                {"toolId": tool_id, "arguments": {"payload": payload}},
                ensure_ascii=False,
            ).encode("utf-8"),
            headers={
                "token": self.token,
                "User-Agent": "test-skill-case-sync/1.0",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            context = ssl.create_default_context(cafile=_ca_bundle())
            with urllib.request.urlopen(request, timeout=self.timeout, context=context) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise SyncError(f"{tool_id} 请求失败：HTTP {exc.code} {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise SyncError(f"{tool_id} 请求失败：{exc}") from exc
        if data.get("tool_id") != tool_id:
            raise SyncError(f"{tool_id} 返回了意外响应")
        return data.get("result")


def _ca_bundle() -> str | None:
    """Use certifi when available; otherwise retain the system trust store."""
    try:
        import certifi
    except ImportError:
        return None
    return certifi.where()


def resolve_token(env_files: list[Path] | None = None) -> str:
    for key in TOKEN_KEYS:
        value = os.environ.get(key, "").strip()
        if value:
            return value
    for env_file in env_files or _candidate_env_files():
        token = _read_token_from_env_file(env_file)
        if token:
            return token
    return ""


def _candidate_env_files() -> list[Path]:
    candidates: list[Path] = []
    for base in [Path.cwd(), *Path(__file__).resolve().parents]:
        env_file = base / ".env"
        if env_file not in candidates:
            candidates.append(env_file)
    return candidates


def _read_token_from_env_file(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        values[key] = value
    for key in TOKEN_KEYS:
        if values.get(key):
            return values[key]
    return ""


def unique_exact(items: Any, field: str, value: Any, kind: str) -> dict[str, Any]:
    if not isinstance(items, list):
        raise SyncError(f"{kind}查询返回格式不正确")
    exact = [item for item in items if isinstance(item, dict) and item.get(field) == value]
    if len(exact) != 1:
        raise SyncError(f"{kind}“{value}”精确匹配数量为 {len(exact)}，已停止")
    return exact[0]


def find_directories(node: Any, name: str) -> list[dict[str, Any]]:
    found = []
    if isinstance(node, dict):
        if node.get("name") == name:
            found.append(node)
        for child in node.get("children", []) or []:
            found.extend(find_directories(child, name))
    elif isinstance(node, list):
        for child in node:
            found.extend(find_directories(child, name))
    return found


def resolve_targets(client: TeamCycle, project_name: str, requirement_title: str) -> tuple[int, int, int, int]:
    project = unique_exact(
        client.run("project_list", {"projectName": project_name}),
        "projectName",
        project_name,
        "项目",
    )
    project_id = int(project["id"])
    requirement = unique_exact(
        client.run(
            "requirement_list",
            {"projectId": project_id, "requirementTitle": requirement_title},
        ),
        "requirementTitle",
        requirement_title,
        "需求",
    )
    libraries = client.run("case_library_list", {"keyword": project_name})
    candidates = [
        item
        for item in libraries if isinstance(item, dict)
        and item.get("libraryName") == project_name
        and int(item.get("projectId", -1)) == project_id
    ] if isinstance(libraries, list) else []
    if len(candidates) != 1:
        raise SyncError(f"项目对应的用例库精确匹配数量为 {len(candidates)}，已停止")
    library_id = int(candidates[0]["id"])
    tree = client.run("case_directory_tree", {"libraryId": str(library_id)})
    directories = [
        directory
        for name in DIRECTORY_NAMES
        for directory in find_directories(tree, name)
    ]
    if len(directories) != 1:
        raise SyncError(
            f"允许的 AI 生成目录（{' / '.join(DIRECTORY_NAMES)}）"
            f"精确匹配数量为 {len(directories)}，已停止"
        )
    return project_id, int(requirement["id"]), library_id, int(directories[0]["id"])


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 Markdown 测试用例到融智链")
    parser.add_argument("--input", required=True, help="Markdown 文件路径")
    parser.add_argument("--project-name", required=True)
    parser.add_argument("--requirement-title", required=True)
    parser.add_argument("--manager-id", default="yao.xu")
    parser.add_argument("--manager-name", default="yao.xu")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--execute", action="store_true", help="实际查询目标并创建用例")
    args = parser.parse_args()
    try:
        cases = parse_markdown(Path(args.input).read_text(encoding="utf-8"))
        if not args.execute:
            preview = [
                build_payload(case, 0, 0, 0, args.manager_id, args.manager_name)
                for case in cases
            ]
            print(json.dumps({"dryRun": True, "caseCount": len(cases), "payloads": preview}, ensure_ascii=False, indent=2))
            return 0
        token = resolve_token()
        if not token:
            raise SyncError("缺少融智链 token：请配置 TEAMCYCLE_TOKEN，或在项目 .env 中配置 token")
        client = TeamCycle(args.url, token)
        project_id, requirement_id, library_id, directory_id = resolve_targets(
            client, args.project_name, args.requirement_title
        )
        created = []
        for case in cases:
            payload = build_payload(
                case, library_id, directory_id, requirement_id,
                args.manager_id, args.manager_name,
            )
            result = client.run("test_case_save", payload)
            if not isinstance(result, int):
                raise SyncError(f"用例“{case['title']}”创建返回值不是用例 ID")
            created.append({"title": case["title"], "id": result})
            print(
                f"[{len(created)}/{len(cases)}] 已创建 {result}：{case['title']}",
                file=sys.stderr,
                flush=True,
            )
        print(json.dumps({
            "projectId": project_id, "requirementId": requirement_id,
            "libraryId": library_id, "dirId": directory_id,
            "uploaded": len(created), "failed": 0, "created": created,
        }, ensure_ascii=False, indent=2))
        return 0
    except (OSError, SyncError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
