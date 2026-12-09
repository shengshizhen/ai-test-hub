from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[7]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.modules.automation.services.ui_self_healing import generate_healing_result  # noqa: E402


def _project_id_from_payload(payload: dict, fallback: int | None) -> int:
    if fallback is not None:
        return fallback
    project = payload.get("project") if isinstance(payload.get("project"), dict) else {}
    value = project.get("id") or payload.get("project_id")
    if not value:
        raise SystemExit("--project-id is required when input does not include project.id")
    return int(value)


async def _run(args: argparse.Namespace) -> dict:
    input_path = Path(args.input)
    payload = json.loads(input_path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise SystemExit("input must be a JSON object")
    project_id = _project_id_from_payload(payload, args.project_id)
    async with SessionLocal() as db:
        return await generate_healing_result(db, project_id, payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ui-self-healing against a failed UI script context.")
    parser.add_argument("--input", required=True, help="Path to self-healing context JSON.")
    parser.add_argument("--project-id", type=int, default=None, help="Project id used to load the default model config.")
    args = parser.parse_args()
    result = asyncio.run(_run(args))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
