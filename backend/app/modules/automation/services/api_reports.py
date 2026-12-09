from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from app.modules.automation.services.har_parser import module_skill_dir
from app.services.skill_usage_service import SkillInvocationContext, run_tracked_internal_skill


def _status_upper(status: str) -> str:
    return "PASSED" if status == "passed" else "FAILED"


def _fallback_markdown(plan_name: str, scenarios: list[dict], summary: dict) -> str:
    lines = [
        f"# {plan_name}",
        "",
        "## 汇总",
        "",
        f"- 场景：{summary.get('scenario_passed', 0)}/{summary.get('scenario_total', 0)}",
        f"- 接口：{summary.get('interface_passed', 0)}/{summary.get('interface_total', 0)}",
        f"- 状态：{summary.get('status') or '-'}",
        "",
        "## 场景结果",
        "",
    ]
    for scenario in scenarios:
        lines.extend([
            f"### {scenario.get('scenario_name') or '-'}",
            "",
            f"- 所属模块：{scenario.get('scenario_module') or '-'}",
            f"- 状态：{scenario.get('status') or '-'}",
            f"- 接口：{scenario.get('passed_count', 0)}/{scenario.get('total_count', 0)}",
            "",
        ])
        for interface in scenario.get("interfaces") or []:
            result = "通过" if interface.get("passed") else "失败"
            lines.append(
                f"- {interface.get('sequence')}. `{interface.get('method')} {interface.get('url')}`：{result}"
            )
            if interface.get("ai_error_analysis"):
                lines.extend(["", str(interface.get("ai_error_analysis")), ""])
    return "\n".join(lines)


def build_report_input(
    plan_id: int,
    plan_name: str,
    run_id: int,
    scenarios: list[dict],
    started_at: datetime,
    ended_at: datetime,
    executed_by: str = "",
) -> dict[str, Any]:
    duration_ms = int((ended_at - started_at).total_seconds() * 1000)
    return {
        "test_plan": {"id": plan_id, "name": plan_name},
        "report": {
            "id": run_id,
            "name": f"{plan_name}-{ended_at.strftime('%Y%m%d%H%M%S')}",
            "started_at": started_at.isoformat(),
            "ended_at": ended_at.isoformat(),
            "duration_ms": duration_ms,
            "executed_by": executed_by or "-",
        },
        "selected_scenario_ids": [item.get("scenario_id") for item in scenarios],
        "scenarios": scenarios,
    }


def scenario_report_payload(scenario: Any, results: list[dict], summary: dict) -> dict[str, Any]:
    return {
        "scenario_id": scenario.id,
        "scenario_name": scenario.name,
        "scenario_module": scenario.module or "",
        "status": _status_upper("passed" if summary.get("failed", 0) == 0 else "failed"),
        "total_count": summary.get("total", 0),
        "passed_count": summary.get("passed", 0),
        "failed_count": summary.get("failed", 0),
        "logs": "\n".join(
            f"{item.get('method')} {item.get('url')} -> {item.get('status_code')}"
            for item in results
        ),
        "interfaces": [
            {
                "interface_id": item.get("interface_id"),
                "sequence": index + 1,
                "name": item.get("name"),
                "method": item.get("method"),
                "url": item.get("url"),
                "headers": (item.get("request") or {}).get("headers") or {},
                "params": (item.get("request") or {}).get("params") or {},
                "status_code": item.get("status_code"),
                "response_time": item.get("elapsed_ms", 0),
                "passed": item.get("passed"),
                "error": "" if item.get("passed") else item.get("response_preview", ""),
                "assertions_results": item.get("assertions") or [],
                "extracted_variables": item.get("extracted_variables") or {},
                "response_body": item.get("response_preview") or "",
                "ai_error_analysis": item.get("ai_error_analysis") or "",
            }
            for index, item in enumerate(results)
        ],
    }


async def generate_api_test_plan_report_tracked(
    context: SkillInvocationContext,
    input_payload: dict[str, Any],
    output_dir: Path,
    prefix: str,
) -> dict[str, Any]:
    return await run_tracked_internal_skill(
        context,
        lambda: generate_api_test_plan_report(input_payload, output_dir, prefix),
    )


def generate_api_test_plan_report(input_payload: dict[str, Any], output_dir: Path, prefix: str) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    input_path = output_dir / f"{prefix}_input.json"
    input_path.write_text(json.dumps(input_payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    script = module_skill_dir("api", "api-test-report-generator") / "scripts" / "generate_api_test_report.py"
    scenarios = input_payload.get("scenarios") or []
    scenario_total = len(scenarios)
    scenario_failed = sum(1 for item in scenarios if item.get("status") != "PASSED")
    interface_total = sum(int(item.get("total_count") or 0) for item in scenarios)
    interface_passed = sum(int(item.get("passed_count") or 0) for item in scenarios)
    duration_ms = int(((input_payload.get("report") or {}).get("duration_ms")) or 0)
    summary = {
        "status": "PASSED" if scenario_failed == 0 else "FAILED",
        "scenario_total": scenario_total,
        "scenario_passed": scenario_total - scenario_failed,
        "scenario_failed": scenario_failed,
        "interface_total": interface_total,
        "interface_passed": interface_passed,
        "interface_failed": max(interface_total - interface_passed, 0),
        "duration_ms": duration_ms,
    }
    if script.exists():
        try:
            completed = subprocess.run(
                [sys.executable, str(script), str(input_path), "--out-dir", str(output_dir), "--prefix", prefix],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            result = json.loads(completed.stdout)
            md_path = Path(result["md_path"])
            result["content"] = md_path.read_text(encoding="utf-8")
            result_summary = result.setdefault("summary", {})
            result_summary.setdefault("duration_ms", duration_ms)
            return result
        except Exception:
            pass

    content = _fallback_markdown((input_payload.get("test_plan") or {}).get("name") or "接口测试报告", scenarios, summary)
    md_path = output_dir / f"{prefix}_report.md"
    json_path = output_dir / f"{prefix}_report.json"
    md_path.write_text(content, encoding="utf-8")
    json_path.write_text(json.dumps({"summary": summary, **input_payload}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return {"summary": summary, "results": {"scenarios": scenarios}, "logs": "", "json_path": str(json_path), "md_path": str(md_path), "content": content}
