from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.services.skill_usage_service import (
    SkillInvocationContext,
    run_tracked_internal_skill,
)


def module_skill_dir(domain: str, name: str) -> Path:
    return Path(__file__).resolve().parents[1] / "skills" / domain / name


def module_skill_path(name: str, domain: str = "api") -> Path:
    return module_skill_dir(domain, name) / "SKILL.md"


async def parse_har_file_tracked(
    context: SkillInvocationContext,
    har_path: Path,
    output_dir: Path,
    prefix: str = "interfaces",
) -> tuple[list[dict], str, Path, Path]:
    """Async wrapper that records a har-interface-parser invocation around the sync helper."""
    return await run_tracked_internal_skill(
        context,
        lambda: parse_har_file(har_path, output_dir, prefix),
    )


def parse_har_file(har_path: Path, output_dir: Path, prefix: str = "interfaces") -> tuple[list[dict], str, Path, Path]:
    skill_dir = module_skill_dir("api", "har-interface-parser")
    script = skill_dir / "scripts" / "parse_har_interfaces.py"
    if not script.exists():
        raise RuntimeError("har-interface-parser script not found")

    output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, str(script), str(har_path), "--out-dir", str(output_dir), "--prefix", prefix],
        check=True,
        capture_output=True,
        text=True,
    )
    json_path = output_dir / f"{prefix}_interfaces.json"
    md_path = output_dir / f"{prefix}_interfaces.md"
    return json.loads(json_path.read_text(encoding="utf-8")), md_path.read_text(encoding="utf-8"), json_path, md_path


def _body_value(body: Any) -> Any:
    if isinstance(body, dict) and "value" in body:
        return body.get("value")
    return body


def interface_from_skill_item(item: dict, position: int) -> dict:
    request = item.get("request") or {}
    response = item.get("response") or {}
    status = int(response.get("status") or item.get("status") or 200)
    method = str(item.get("method") or "GET").upper()
    path = item.get("path") or "/"
    return {
        "name": f"{method} {path}",
        "method": method,
        "path": path,
        "url": item.get("url") or "",
        "scheme": item.get("scheme") or "",
        "host": item.get("host") or "",
        "path_with_query": item.get("path_with_query") or path,
        "headers": request.get("headers") or {},
        "request_params": request.get("query_params") or {},
        "body": _body_value(request.get("body")),
        "assertions": [{"type": "status_code", "op": "eq", "value": status}],
        "wait_assertion": {},
        "parameter_extractors": [],
        "ai_assertion_params": {},
        "position": position,
    }
