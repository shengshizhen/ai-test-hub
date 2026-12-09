#!/usr/bin/env python3
"""Generate API automation test plan report artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping


def as_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def status_text(status: str) -> str:
    return {
        "RUNNING": "执行中",
        "PASSED": "测试完成",
        "FAILED": "测试失败",
        "PENDING": "待执行",
        "DEBUG_PASSED": "调试通过",
        "DEBUG_FAILED": "调试失败",
        "DEBUG_RUNNING": "调试中",
    }.get(status or "", status or "-")


def format_duration(ms: Any) -> str:
    try:
        value = int(float(ms or 0))
    except (TypeError, ValueError):
        value = 0
    if value < 1000:
        return f"{value}ms"
    if value < 60000:
        return f"{value / 1000:.1f}s"
    return f"{value // 60000}m{round((value % 60000) / 1000)}s"


def json_preview(value: Any, limit: int = 1200) -> str:
    if value in (None, "", [], {}):
        return "无"
    if isinstance(value, str):
        text = value
        try:
            text = json.dumps(json.loads(value), ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            pass
    else:
        text = json.dumps(value, ensure_ascii=False, indent=2)
    return text if len(text) <= limit else text[:limit] + "\n...已截断"


def normalize_interface(item: Mapping[str, Any]) -> Dict[str, Any]:
    assertion_results = item.get("assertions_results")
    if assertion_results is None:
        assertion_results = item.get("assertion_results")
    return {
        "interface_id": item.get("interface_id"),
        "sequence": item.get("sequence") or 0,
        "name": item.get("name") or "-",
        "method": item.get("method") or "-",
        "url": item.get("url") or "-",
        "headers": item.get("headers") or {},
        "params": item.get("params") or {},
        "status_code": item.get("status_code"),
        "response_time": item.get("response_time") or 0,
        "passed": bool(item.get("passed")),
        "error": item.get("error") or "",
        "assertions_results": as_list(assertion_results),
        "wait_assertion_results": as_list(item.get("wait_assertion_results")),
        "extracted_variables": item.get("extracted_variables") or {},
        "response_headers": item.get("response_headers") or {},
        "response_body": item.get("response_body") or "",
        "ai_error_analysis": item.get("ai_error_analysis") or "",
    }


def normalize_scenario(item: Mapping[str, Any]) -> Dict[str, Any]:
    interfaces = [normalize_interface(interface) for interface in as_list(item.get("interfaces"))]
    interfaces.sort(key=lambda interface: interface.get("sequence") or 0)
    ai_error_analysis = [
        {
            "interface_id": interface.get("interface_id"),
            "sequence": interface.get("sequence"),
            "name": interface.get("name"),
            "method": interface.get("method"),
            "url": interface.get("url"),
            "status_code": interface.get("status_code"),
            "error": interface.get("error"),
            "analysis": interface.get("ai_error_analysis"),
        }
        for interface in interfaces
        if not interface.get("passed") and interface.get("ai_error_analysis")
    ]
    total = item.get("total_count")
    passed = item.get("passed_count")
    failed = item.get("failed_count")
    if total is None:
        total = len(interfaces)
    if passed is None:
        passed = sum(1 for interface in interfaces if interface.get("passed"))
    if failed is None:
        failed = max(int(total or 0) - int(passed or 0), 0)
    status = item.get("status") or ("PASSED" if int(failed or 0) == 0 else "FAILED")
    return {
        "scenario_id": item.get("scenario_id"),
        "scenario_name": item.get("scenario_name") or "-",
        "scenario_module": item.get("scenario_module") or "-",
        "status": status,
        "status_text": status_text(status),
        "total_count": int(total or 0),
        "passed_count": int(passed or 0),
        "failed_count": int(failed or 0),
        "error": item.get("error") or "",
        "logs": item.get("logs") or "",
        "ai_error_analysis": ai_error_analysis,
        "interfaces": interfaces,
    }


def build_summary(scenarios: Iterable[Mapping[str, Any]], duration_ms: Any) -> Dict[str, Any]:
    scenario_list = list(scenarios)
    scenario_total = len(scenario_list)
    scenario_failed = sum(1 for item in scenario_list if item.get("status") != "PASSED")
    scenario_passed = scenario_total - scenario_failed
    interface_total = sum(int(item.get("total_count") or 0) for item in scenario_list)
    interface_passed = sum(int(item.get("passed_count") or 0) for item in scenario_list)
    interface_failed = sum(int(item.get("failed_count") or 0) for item in scenario_list)
    status = "PASSED" if scenario_failed == 0 else "FAILED"
    pass_rate = round((interface_passed / interface_total) * 100, 1) if interface_total else 0
    return {
        "status": status,
        "status_text": status_text(status),
        "scenario_total": scenario_total,
        "scenario_passed": scenario_passed,
        "scenario_failed": scenario_failed,
        "interface_total": interface_total,
        "interface_passed": interface_passed,
        "interface_failed": interface_failed,
        "pass_rate": pass_rate,
        "duration_ms": int(float(duration_ms or 0)),
        "duration_text": format_duration(duration_ms),
    }


def render_markdown(payload: Mapping[str, Any]) -> str:
    test_plan = payload.get("test_plan") or {}
    report = payload.get("report") or {}
    summary = payload.get("summary") or {}
    scenarios = as_list(payload.get("scenarios"))
    lines = [
        f"# {report.get('name') or test_plan.get('name') or '接口自动化测试报告'}",
        "",
        "## 汇总",
        "",
        f"- 测试计划：{test_plan.get('name') or '-'}",
        f"- 执行状态：{summary.get('status_text') or status_text(summary.get('status'))}",
        f"- 场景结果：{summary.get('scenario_passed', 0)}/{summary.get('scenario_total', 0)}",
        f"- 接口结果：{summary.get('interface_passed', 0)}/{summary.get('interface_total', 0)}",
        f"- 通过率：{summary.get('pass_rate', 0)}%",
        f"- 执行耗时：{summary.get('duration_text') or format_duration(summary.get('duration_ms'))}",
        f"- 开始时间：{report.get('started_at') or '-'}",
        f"- 结束时间：{report.get('ended_at') or '-'}",
        f"- 执行人：{report.get('executed_by') or '-'}",
        "",
        "## 场景结果",
        "",
    ]
    for scenario in scenarios:
        lines.extend([
            f"### {scenario.get('scenario_name') or '-'}",
            "",
            f"- 所属模块：{scenario.get('scenario_module') or '-'}",
            f"- 状态：{scenario.get('status_text') or status_text(scenario.get('status'))}",
            f"- 接口：{scenario.get('passed_count', 0)}/{scenario.get('total_count', 0)}",
            "",
            "| 顺序 | 方法 | 接口 | 状态码 | 结果 | 耗时 | 错误 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ])
        for interface in as_list(scenario.get("interfaces")):
            result = "通过" if interface.get("passed") else "失败"
            error = str(interface.get("error") or "").replace("\n", " ")
            url = str(interface.get("url") or "-").replace("|", "\\|")
            lines.append(
                f"| {interface.get('sequence') or '-'} | {interface.get('method') or '-'} | "
                f"{url} | {interface.get('status_code') or '-'} | {result} | "
                f"{format_duration(interface.get('response_time'))} | {error or '-'} |"
            )
        failed_interfaces = [item for item in as_list(scenario.get("interfaces")) if not item.get("passed")]
        for interface in failed_interfaces:
            lines.extend([
                "",
                f"#### 失败接口：{interface.get('name') or '-'}",
                "",
                f"- 请求地址：`{interface.get('method') or '-'} {interface.get('url') or '-'}`",
                f"- 错误信息：{interface.get('error') or '-'}",
                "",
                "请求参数：",
                "",
                "```json",
                json_preview(interface.get("params")),
                "```",
                "",
                "响应：",
                "",
                "```json",
                json_preview(interface.get("response_body")),
                "```",
            ])
            if interface.get("ai_error_analysis"):
                lines.extend([
                    "",
                    "AI错误分析：",
                    "",
                    str(interface.get("ai_error_analysis")),
                ])
        if scenario.get("ai_error_analysis"):
            lines.extend([
                "",
                "#### 场景AI错误分析",
                "",
            ])
            for item in as_list(scenario.get("ai_error_analysis")):
                lines.extend([
                    f"- 接口：{item.get('sequence') or '-'} {item.get('method') or '-'} {item.get('name') or '-'}",
                    "",
                    str(item.get("analysis") or "-"),
                    "",
                ])
        if scenario.get("logs"):
            lines.extend([
                "",
                "执行日志：",
                "",
                "```text",
                str(scenario.get("logs")),
                "```",
                "",
            ])
    return "\n".join(lines).rstrip() + "\n"


def build_logs(scenarios: Iterable[Mapping[str, Any]]) -> str:
    chunks = []
    for scenario in scenarios:
        lines = [
            f"场景：{scenario.get('scenario_name')}",
            f"状态：{scenario.get('status_text') or status_text(scenario.get('status'))}",
            f"接口：总数 {scenario.get('total_count', 0)}，通过 {scenario.get('passed_count', 0)}，失败 {scenario.get('failed_count', 0)}",
        ]
        if scenario.get("error"):
            lines.append(f"错误：{scenario.get('error')}")
        if scenario.get("logs"):
            lines.extend(["执行日志：", str(scenario.get("logs"))])
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks)


def generate(input_path: Path, output_dir: Path, prefix: str) -> Dict[str, Any]:
    with input_path.open("r", encoding="utf-8-sig") as file:
        source = json.load(file)
    scenarios = [normalize_scenario(item) for item in as_list(source.get("scenarios"))]
    report = dict(source.get("report") or {})
    test_plan = dict(source.get("test_plan") or {})
    duration_ms = report.get("duration_ms") or source.get("duration_ms") or 0
    summary = build_summary(scenarios, duration_ms)
    if not report.get("ended_at"):
        report["ended_at"] = datetime.now(timezone(timedelta(hours=8), name="Asia/Shanghai")).replace(tzinfo=None).isoformat(timespec="seconds")
    payload = {
        "summary": summary,
        "test_plan": test_plan,
        "report": report,
        "scenarios": scenarios,
    }
    logs = build_logs(scenarios)
    payload["logs"] = logs
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{prefix}_report.json"
    md_path = output_dir / f"{prefix}_report.md"
    with json_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)
    with md_path.open("w", encoding="utf-8") as file:
        file.write(render_markdown(payload))
    return {
        "summary": summary,
        "results": {
            "test_plan_id": test_plan.get("id"),
            "test_plan_name": test_plan.get("name"),
            "selected_scenario_ids": source.get("selected_scenario_ids") or [],
            "scenarios": scenarios,
            "artifact_json": str(json_path),
            "artifact_md": str(md_path),
        },
        "logs": logs,
        "json_path": str(json_path),
        "md_path": str(md_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate API test plan report artifacts.")
    parser.add_argument("input_json", help="Execution result JSON file.")
    parser.add_argument("--out-dir", required=True, help="Directory for generated report artifacts.")
    parser.add_argument("--prefix", default="api_test_report", help="Output file prefix.")
    args = parser.parse_args()
    try:
        result = generate(Path(args.input_json), Path(args.out_dir), args.prefix)
    except Exception as exc:  # pragma: no cover - defensive CLI boundary
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
