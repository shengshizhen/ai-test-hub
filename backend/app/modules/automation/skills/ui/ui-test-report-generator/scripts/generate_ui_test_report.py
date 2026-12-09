#!/usr/bin/env python3
"""Generate UI automation test plan report artifacts."""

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
        "PASSED": "执行通过",
        "FAILED": "失败",
        "passed": "通过",
        "failed": "失败",
        "running": "执行中",
        "pending": "等待中",
        "stopped": "已停止",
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


def normalize_step(step: Any, index: int) -> Dict[str, Any]:
    if not isinstance(step, Mapping):
        return {"index": index, "status": "-", "description": str(step), "error": ""}
    return {
        "index": step.get("index") or step.get("step") or index,
        "status": step.get("status") or "-",
        "action": step.get("action") or "",
        "description": step.get("description") or step.get("name") or "",
        "error": step.get("error") or step.get("message") or "",
        "raw": dict(step),
    }


def collect_ai_analysis(logs: str, steps: Iterable[Mapping[str, Any]], runner_result: Mapping[str, Any]) -> Dict[str, Any]:
    post_assertion = runner_result.get("post_assertion") or {}
    failure_analysis = runner_result.get("failure_analysis") or {}
    failure_steps = [
        step for step in steps
        if str(step.get("action") or "").find("AI 错误推断") >= 0 or str(step.get("description") or "").find("AI") >= 0
    ]
    return {
        "post_assertion": post_assertion,
        "failure_analysis": failure_analysis or (failure_steps[-1] if failure_steps else {}),
        "logs_tail": (logs or "")[-4000:],
    }


def normalize_case(item: Mapping[str, Any]) -> Dict[str, Any]:
    execution = dict(item.get("execution") or {})
    runner_result = dict(item.get("runner_result") or {})
    reports = as_list(runner_result.get("reports"))
    runtime_report = reports[-1] if reports and isinstance(reports[-1], Mapping) else {}
    artifacts = runner_result.get("artifacts") or {}
    locator_statistics = runtime_report.get("locator_statistics") or runner_result.get("locator_statistics") or {}
    element_changes = runtime_report.get("element_changes") or runner_result.get("element_changes") or []
    raw_steps = runtime_report.get("steps") or execution.get("steps_completed") or []
    steps = [normalize_step(step, index) for index, step in enumerate(as_list(raw_steps), start=1)]
    status = execution.get("status") or runner_result.get("status") or "failed"
    passed = status in ("passed", "PASSED")
    step_failed = sum(1 for step in steps if str(step.get("status")).lower() in {"failed", "error"})
    step_total = len(steps)
    step_passed = max(step_total - step_failed, 0)
    screenshots = as_list(artifacts.get("screenshots")) or as_list(item.get("screenshots"))
    videos = as_list(artifacts.get("videos")) or as_list(item.get("videos"))
    traces = as_list(artifacts.get("traces")) or as_list(item.get("traces"))
    return {
        "case_id": item.get("case_id"),
        "case_name": item.get("case_name") or execution.get("case_name") or "-",
        "task_description": item.get("task_description") or execution.get("task_description") or "",
        "assertion_description": item.get("assertion_description") or "",
        "execution_id": execution.get("id"),
        "status": status,
        "status_text": status_text(status),
        "passed": passed,
        "duration_ms": int(float(execution.get("duration") or 0) * 1000),
        "step_total": step_total,
        "step_passed": step_passed,
        "step_failed": step_failed,
        "steps": steps,
        "final_url": runtime_report.get("final_url") or "",
        "final_title": runtime_report.get("final_title") or "",
        "final_page_text": runtime_report.get("final_page_text") or "",
        "logs": execution.get("logs") or "",
        "script_file": item.get("script_file") or "",
        "script_snapshot": item.get("script_snapshot") or "",
        "artifacts": {
            "screenshots": screenshots,
            "videos": videos,
            "traces": traces,
        },
        "locator_statistics": locator_statistics,
        "element_changes": element_changes,
        "ai_analysis": collect_ai_analysis(execution.get("logs") or "", steps, runner_result),
        "runner_result_file": item.get("runner_result_file") or "",
    }


def build_summary(cases: Iterable[Mapping[str, Any]], duration_ms: Any) -> Dict[str, Any]:
    case_list = list(cases)
    case_total = len(case_list)
    case_failed = sum(1 for item in case_list if not item.get("passed"))
    case_passed = case_total - case_failed
    step_total = sum(int(item.get("step_total") or 0) for item in case_list)
    step_passed = sum(int(item.get("step_passed") or 0) for item in case_list)
    step_failed = sum(int(item.get("step_failed") or 0) for item in case_list)
    screenshot_total = sum(len(as_list((item.get("artifacts") or {}).get("screenshots"))) for item in case_list)
    video_total = sum(len(as_list((item.get("artifacts") or {}).get("videos"))) for item in case_list)
    trace_total = sum(len(as_list((item.get("artifacts") or {}).get("traces"))) for item in case_list)
    status = "PASSED" if case_failed == 0 else "FAILED"
    pass_rate = round((case_passed / case_total) * 100, 1) if case_total else 0
    return {
        "status": status,
        "status_text": status_text(status),
        "case_total": case_total,
        "case_passed": case_passed,
        "case_failed": case_failed,
        "step_total": step_total,
        "step_passed": step_passed,
        "step_failed": step_failed,
        "screenshot_total": screenshot_total,
        "video_total": video_total,
        "trace_total": trace_total,
        "pass_rate": pass_rate,
        "duration_ms": int(float(duration_ms or 0)),
        "duration_text": format_duration(duration_ms),
    }


def build_logs(cases: Iterable[Mapping[str, Any]]) -> str:
    chunks = []
    for case in cases:
        lines = [
            f"用例：{case.get('case_name')}",
            f"状态：{case.get('status_text') or status_text(case.get('status'))}",
            f"步骤：总数 {case.get('step_total', 0)}，通过 {case.get('step_passed', 0)}，失败 {case.get('step_failed', 0)}",
        ]
        ai_failure = (case.get("ai_analysis") or {}).get("failure_analysis") or {}
        if ai_failure:
            lines.append(f"AI错误推断：{ai_failure.get('reason') or ai_failure}")
        if case.get("logs"):
            lines.extend(["执行日志：", str(case.get("logs"))])
        locator_statistics = case.get("locator_statistics") or {}
        if locator_statistics:
            lines.append(
                "定位统计："
                f"{locator_statistics.get('passed_attempts', 0)}/"
                f"{locator_statistics.get('total_attempts', 0)} "
                f"({locator_statistics.get('success_rate', 0)}%)"
            )
        element_changes = as_list(case.get("element_changes"))
        if element_changes:
            lines.append(f"元素变更：{len(element_changes)}")
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks)


def render_markdown(payload: Mapping[str, Any]) -> str:
    test_plan = payload.get("test_plan") or {}
    report = payload.get("report") or {}
    summary = payload.get("summary") or {}
    cases = as_list(payload.get("cases"))
    lines = [
        f"# {report.get('name') or test_plan.get('name') or 'UI自动化测试报告'}",
        "",
        "## 汇总",
        "",
        f"- 测试计划：{test_plan.get('name') or '-'}",
        f"- 执行状态：{summary.get('status_text') or status_text(summary.get('status'))}",
        f"- 用例结果：{summary.get('case_passed', 0)}/{summary.get('case_total', 0)}",
        f"- 步骤结果：{summary.get('step_passed', 0)}/{summary.get('step_total', 0)}",
        f"- 通过率：{summary.get('pass_rate', 0)}%",
        f"- 执行耗时：{summary.get('duration_text') or format_duration(summary.get('duration_ms'))}",
        f"- 截图/视频/Trace：{summary.get('screenshot_total', 0)}/{summary.get('video_total', 0)}/{summary.get('trace_total', 0)}",
        f"- 开始时间：{report.get('started_at') or '-'}",
        f"- 结束时间：{report.get('ended_at') or '-'}",
        f"- 执行人：{report.get('executed_by') or '-'}",
        "",
        "## 用例结果",
        "",
    ]
    for case in cases:
        lines.extend([
            f"### {case.get('case_name') or '-'}",
            "",
            f"- 状态：{case.get('status_text') or status_text(case.get('status'))}",
            f"- 步骤：{case.get('step_passed', 0)}/{case.get('step_total', 0)}",
            f"- 最终页面：{case.get('final_title') or '-'} {case.get('final_url') or ''}",
            f"- 脚本：`{case.get('script_file') or '-'}`",
            "",
            "| 步骤 | 状态 | 动作 | 说明 | 错误 |",
            "| --- | --- | --- | --- | --- |",
        ])
        for step in as_list(case.get("steps")):
            action = str(step.get("action") or "").replace("|", "\\|")
            desc = str(step.get("description") or "").replace("|", "\\|")
            error = str(step.get("error") or "").replace("\n", " ").replace("|", "\\|")
            lines.append(f"| {step.get('index') or '-'} | {step.get('status') or '-'} | {action or '-'} | {desc or '-'} | {error or '-'} |")
        ai = case.get("ai_analysis") or {}
        if ai.get("post_assertion") or ai.get("failure_analysis"):
            lines.extend(["", "AI分析：", ""])
            lines.append("```json")
            lines.append(json.dumps(ai, ensure_ascii=False, indent=2))
            lines.append("```")
        artifacts = case.get("artifacts") or {}
        if artifacts:
            lines.extend(["", "执行产物：", ""])
            for key, label in [("screenshots", "截图"), ("videos", "视频"), ("traces", "Trace")]:
                for path in as_list(artifacts.get(key)):
                    lines.append(f"- {label}: `{path}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def generate(input_path: Path, output_dir: Path, prefix: str) -> Dict[str, Any]:
    with input_path.open("r", encoding="utf-8-sig") as file:
        source = json.load(file)
    cases = [normalize_case(item) for item in as_list(source.get("cases"))]
    report = dict(source.get("report") or {})
    test_plan = dict(source.get("test_plan") or {})
    duration_ms = report.get("duration_ms") or source.get("duration_ms") or 0
    summary = build_summary(cases, duration_ms)
    if not report.get("ended_at"):
        report["ended_at"] = datetime.now(timezone(timedelta(hours=8), name="Asia/Shanghai")).replace(tzinfo=None).isoformat(timespec="seconds")
    payload = {
        "summary": summary,
        "test_plan": test_plan,
        "report": report,
        "selected_case_ids": source.get("selected_case_ids") or [],
        "cases": cases,
    }
    logs = build_logs(cases)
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
            "selected_case_ids": source.get("selected_case_ids") or [],
            "cases": cases,
            "artifact_json": str(json_path),
            "artifact_md": str(md_path),
        },
        "logs": logs,
        "json_path": str(json_path),
        "md_path": str(md_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate UI test plan report artifacts.")
    parser.add_argument("input_json", help="Execution result JSON file.")
    parser.add_argument("--out-dir", required=True, help="Directory for generated report artifacts.")
    parser.add_argument("--prefix", default="ui_test_report", help="Output file prefix.")
    args = parser.parse_args()
    try:
        result = generate(Path(args.input_json), Path(args.out_dir), args.prefix)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
