from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional


SKILL_NAME = "ui-test-script-runner"
SCHEMA_VERSION = "1.0.0"


def load_json_any(value: Optional[str]) -> Any:
    if not value:
        return None
    path = Path(value)
    if path.exists():
        with path.open("r", encoding="utf-8") as file_obj:
            return json.load(file_obj)
    return json.loads(value)


def load_json_value(value: Optional[str]) -> Dict[str, Any]:
    data = load_json_any(value)
    if data is None:
        return {}
    if not isinstance(data, Mapping):
        raise ValueError("JSON input must be an object")
    return dict(data)


def load_plan(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    with Path(path).open("r", encoding="utf-8") as file_obj:
        data = json.load(file_obj)
    if not isinstance(data, Mapping):
        raise ValueError("Plan must be a JSON object")
    return dict(data)


def deep_update(target: Dict[str, Any], updates: Mapping[str, Any]) -> Dict[str, Any]:
    for key, value in updates.items():
        if isinstance(value, Mapping) and isinstance(target.get(key), dict):
            deep_update(target[key], value)
        else:
            target[key] = value
    return target


def now_run_id() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def tail(text: str, limit: int = 12000) -> str:
    text = text or ""
    return text[-limit:] if len(text) > limit else text


def parse_json_object(text: str) -> Dict[str, Any]:
    cleaned = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.S)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start:end + 1]
    data = json.loads(cleaned)
    if not isinstance(data, Mapping):
        raise ValueError("AI assertion response must be a JSON object")
    return dict(data)


def collect_reports(report_root: Path, started_at: float) -> List[Dict[str, Any]]:
    reports = []
    if not report_root.exists():
        return reports
    for path in sorted(report_root.glob("*.json"), key=lambda item: item.stat().st_mtime):
        try:
            if path.stat().st_mtime < started_at - 2:
                continue
            with path.open("r", encoding="utf-8") as file_obj:
                payload = json.load(file_obj)
            if isinstance(payload, Mapping):
                item = dict(payload)
                item["report_file"] = str(path)
                reports.append(item)
        except Exception:
            continue
    return reports


def collect_artifacts(reports: List[Mapping[str, Any]]) -> Dict[str, List[str]]:
    artifacts = {"screenshots": [], "videos": [], "traces": []}
    for report in reports:
        report_artifacts = report.get("artifacts") or {}
        screenshot_dir = Path(str(report_artifacts.get("screenshots") or ""))
        video_dir = Path(str(report_artifacts.get("videos") or ""))
        trace_dir = Path(str(report_artifacts.get("traces") or ""))
        if screenshot_dir.exists():
            artifacts["screenshots"].extend(str(path) for path in sorted(screenshot_dir.glob("*.png")))
        if video_dir.exists():
            artifacts["videos"].extend(str(path) for path in sorted(video_dir.rglob("*")) if path.is_file())
        if trace_dir.exists():
            artifacts["traces"].extend(str(path) for path in sorted(trace_dir.rglob("*")) if path.is_file())
    return artifacts


def merge_artifacts(items: List[Mapping[str, List[str]]]) -> Dict[str, List[str]]:
    merged = {"screenshots": [], "videos": [], "traces": []}
    for item in items:
        for key in merged:
            merged[key].extend(str(path) for path in item.get(key, []))
    return merged


def classify_startup_failure(pytest_result: Mapping[str, Any], reports: List[Mapping[str, Any]]) -> Dict[str, Any]:
    if reports or int(pytest_result.get("returncode") or 0) == 0:
        return {}

    stdout_tail = str(pytest_result.get("stdout_tail") or "")
    stderr_tail = str(pytest_result.get("stderr_tail") or "")
    message = tail((stderr_tail + "\n" + stdout_tail).strip(), 4000)
    lowered = message.lower()

    script_markers = (
        "syntaxerror",
        "importerror",
        "modulenotfounderror",
        "importpathmismatcherror",
        "error collecting",
        "collected 0 items",
        "pytest collection",
    )
    browser_markers = (
        "browsertype.launch",
        "executable doesn't exist",
        "playwright install",
        "browser process",
        "browser has been closed",
        "target page, context or browser has been closed",
        "failed to launch",
        "chromium",
    )

    if any(marker in lowered for marker in browser_markers):
        error_type = "browser_startup_error"
    elif any(marker in lowered for marker in script_markers):
        error_type = "script_import_error"
    else:
        error_type = "runner_startup_error"

    return {
        "phase": "startup",
        "error_type": error_type,
        "message": message,
    }


def post_assertion_config(plan: Mapping[str, Any], assertion_override: str = "") -> Dict[str, Any]:
    config = dict(plan.get("post_assertion") or {})
    if assertion_override:
        config.update(
            {
                "enabled": True,
                "type": "ai_assertion",
                "assertion_description": assertion_override,
                "trigger": "after_playwright_execution",
            }
        )
    return config


def latest_report(reports: List[Mapping[str, Any]]) -> Dict[str, Any]:
    return dict(reports[-1]) if reports else {}


def format_step_summary(report: Mapping[str, Any]) -> List[str]:
    lines = []
    for index, step in enumerate(report.get("steps") or [], start=1):
        if not isinstance(step, Mapping):
            lines.append(f"  - 步骤 {index}: {step}")
            continue
        step_no = step.get("index") or step.get("step") or index
        status = step.get("status") or "-"
        action = step.get("action") or step.get("description") or step.get("name") or ""
        error = step.get("error") or step.get("message") or ""
        line = f"  - 步骤 {step_no}: {status}"
        if action:
            line += f" | {action}"
        if error:
            line += f" | 错误: {error}"
        lines.append(line)
    return lines


def format_execution_logs(result: Mapping[str, Any]) -> str:
    executions = result.get("executions") or []
    reports = result.get("reports") or []
    artifacts = result.get("artifacts") or {}
    pytest_result = result.get("pytest") or {}
    post_assertion = result.get("post_assertion") or {}

    lines = [
        "",
        "[执行概览]",
        f"执行状态: {result.get('status') or '-'}",
        f"脚本数量: {len(result.get('scripts') or [])}",
        f"报告数量: {len(reports)}",
        f"总耗时: {pytest_result.get('duration_ms', '-')} ms",
    ]

    if result.get("script"):
        lines.append(f"执行脚本: {result.get('script')}")
    elif result.get("scripts"):
        lines.append("执行脚本:")
        lines.extend(f"  - {script}" for script in result.get("scripts") or [])

    if pytest_result.get("command"):
        lines.append("pytest 命令:")
        lines.append("  " + " ".join(str(item) for item in pytest_result.get("command") or []))

    lines.append("")
    lines.append("[脚本执行明细]")
    if executions:
        for item in executions:
            lines.append(f"- {item.get('script')}: {item.get('status')}")
            item_pytest = item.get("pytest") or {}
            lines.append(f"  returncode: {item_pytest.get('returncode')}, duration: {item_pytest.get('duration_ms')} ms")
    else:
        lines.append("- 暂无脚本执行明细")

    lines.append("")
    lines.append("[步骤摘要]")
    if reports:
        for report in reports:
            lines.append(f"- 用例: {report.get('case_name') or '-'} | 状态: {report.get('status') or '-'}")
            summary = report.get("summary") or {}
            if summary:
                lines.append(
                    "  统计: "
                    f"total={summary.get('total_steps', '-')}, "
                    f"passed={summary.get('passed_steps', '-')}, "
                    f"failed={summary.get('failed_steps', '-')}"
                )
            step_lines = format_step_summary(report)
            lines.extend(step_lines or ["  - 报告中未记录步骤明细"])
            final_url = report.get("final_url")
            final_title = report.get("final_title")
            if final_url:
                lines.append(f"  最终页面 URL: {final_url}")
            if final_title:
                lines.append(f"  最终页面标题: {final_title}")
    else:
        lines.append("- 未找到运行时报告，通常表示脚本在启动、导入或 pytest 收集阶段失败。")

    lines.append("")
    lines.append("[截图/视频/Trace]")
    lines.append(f"截图数量: {len(artifacts.get('screenshots') or [])}")
    lines.extend(f"  - {path}" for path in (artifacts.get("screenshots") or [])[-10:])
    lines.append(f"视频数量: {len(artifacts.get('videos') or [])}")
    lines.extend(f"  - {path}" for path in (artifacts.get("videos") or [])[-5:])
    lines.append(f"Trace 数量: {len(artifacts.get('traces') or [])}")
    lines.extend(f"  - {path}" for path in (artifacts.get("traces") or [])[-5:])

    if post_assertion:
        lines.append("")
        lines.append("[AI 后置断言]")
        lines.append(f"状态: {post_assertion.get('status') or '-'}")
        if post_assertion.get("assertion"):
            lines.append(f"断言: {post_assertion.get('assertion')}")
        if post_assertion.get("reason"):
            lines.append(f"原因: {post_assertion.get('reason')}")
        evidence = post_assertion.get("evidence") if isinstance(post_assertion.get("evidence"), list) else []
        lines.extend(f"  - 依据: {item}" for item in evidence[:5])

    lines.append("")
    lines.append("[pytest stdout]")
    lines.append(pytest_result.get("stdout_tail") or "")
    lines.append("")
    lines.append("[pytest stderr]")
    lines.append(pytest_result.get("stderr_tail") or "")
    lines.append("")
    lines.append("[runner result]")
    lines.append(json.dumps(result, ensure_ascii=False))
    return "\n".join(lines)


@dataclass
class EnvAIModelConfig:
    api_key: str
    base_url: str
    model_name: str
    temperature: float = 0.0
    top_p: float = 0.9
    max_tokens: int = 1200

    def get_model_type_display(self) -> str:
        return "OpenAI compatible"


def env_ai_config() -> Optional[EnvAIModelConfig]:
    api_key = os.getenv("AUTH_TOKEN") or os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("BASE_URL") or os.getenv("OPENAI_BASE_URL")
    model_name = os.getenv("MODEL_NAME") or os.getenv("OPENAI_MODEL")
    if not (api_key and base_url and model_name):
        return None
    return EnvAIModelConfig(api_key=api_key, base_url=base_url, model_name=model_name)


def django_ai_config(user_id: Optional[int] = None) -> Any:
    try:
        import django

        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
        django.setup()
        from apps.requirement_analysis.models import AIModelConfig

        configs = AIModelConfig.objects.filter(is_active=True)
        if user_id:
            config = (
                configs.filter(created_by_id=user_id, role="browser_use_text", is_default=True).first()
                or configs.filter(created_by_id=user_id, role="browser_use_text").order_by("-updated_at", "-id").first()
                or configs.filter(created_by_id=user_id, is_default=True).first()
                or configs.filter(created_by_id=user_id).order_by("-updated_at", "-id").first()
            )
            if config:
                return config
        return (
            configs.filter(role="browser_use_text", is_default=True).first()
            or configs.filter(role="browser_use_text").order_by("-updated_at", "-id").first()
            or configs.filter(is_default=True).first()
            or configs.order_by("-updated_at", "-id").first()
        )
    except Exception:
        return None


def build_assertion_context(
    assertion: str,
    plan: Mapping[str, Any],
    reports: List[Mapping[str, Any]],
    artifacts: Mapping[str, List[str]],
    pytest_result: Mapping[str, Any],
) -> Dict[str, Any]:
    report = latest_report(reports)
    return {
        "assertion": assertion,
        "case": plan.get("case") or {},
        "pytest": {
            "returncode": pytest_result.get("returncode"),
            "duration_ms": pytest_result.get("duration_ms"),
        },
        "execution_report": {
            "case_name": report.get("case_name"),
            "status": report.get("status"),
            "summary": report.get("summary"),
            "steps": report.get("steps", [])[-20:],
            "final_url": report.get("final_url"),
            "final_title": report.get("final_title"),
            "final_page_text": report.get("final_page_text"),
        },
        "artifacts": {
            "screenshots": artifacts.get("screenshots", [])[-5:],
            "videos": artifacts.get("videos", [])[-3:],
            "traces": artifacts.get("traces", [])[-3:],
        },
    }


def run_ai_assertion(
    config: Mapping[str, Any],
    plan: Mapping[str, Any],
    reports: List[Mapping[str, Any]],
    artifacts: Mapping[str, List[str]],
    pytest_result: Mapping[str, Any],
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    assertion = str(config.get("assertion_description") or "").strip()
    if not config.get("enabled") or not assertion:
        return {"enabled": False, "status": "skipped", "assertion": assertion, "reason": "post assertion disabled", "evidence": []}
    if not reports:
        return {"enabled": True, "status": "skipped", "assertion": assertion, "reason": "no runtime report found", "evidence": []}

    model_config = django_ai_config(user_id) or env_ai_config()
    if not model_config:
        return {"enabled": True, "status": "skipped", "assertion": assertion, "reason": "no AI model config found", "evidence": []}

    try:
        import django

        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
        django.setup()
    except Exception:
        pass

    from apps.requirement_analysis.models import AIModelService

    context = build_assertion_context(assertion, plan, reports, artifacts, pytest_result)
    messages = [
        {
            "role": "system",
            "content": (
                "You are a post-execution UI automation assertion judge. "
                "Decide whether the natural-language assertion is satisfied using only the final page content, "
                "execution report, step logs, and artifact paths. Return only JSON: "
                "{\"passed\": true/false, \"reason\": \"short reason\", \"evidence\": [\"evidence\"]}."
            ),
        },
        {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
    ]
    response = asyncio.run(AIModelService.call_openai_compatible_api(model_config, messages, max_tokens=1200))
    content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
    parsed = parse_json_object(content)
    passed = bool(parsed.get("passed"))
    return {
        "enabled": True,
        "status": "passed" if passed else "failed",
        "assertion": assertion,
        "reason": str(parsed.get("reason") or ""),
        "evidence": parsed.get("evidence") if isinstance(parsed.get("evidence"), list) else [],
    }


def run_pytest(script_path: Path, environment_overrides: Mapping[str, Any], timeout_seconds: int) -> Dict[str, Any]:
    env = os.environ.copy()
    env.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
    env.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
    python_paths = [str(Path.cwd())]
    backend_root = Path(__file__).resolve().parents[7]
    if backend_root.exists():
        python_paths.append(str(backend_root))
    cwd_backend = Path.cwd() / "backend"
    if cwd_backend.exists():
        python_paths.append(str(cwd_backend))
    env["PYTHONPATH"] = os.pathsep.join(python_paths + [env.get("PYTHONPATH", "")])
    env["UI_AUTOMATION_ENVIRONMENT_OVERRIDES"] = json.dumps(environment_overrides, ensure_ascii=False)

    command = [sys.executable, "-m", "pytest", str(script_path), "-q", "-s", "--tb=short"]
    started = time.time()
    completed = subprocess.run(
        command,
        cwd=str(Path.cwd()),
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout_seconds,
    )
    finished = time.time()
    return {
        "returncode": completed.returncode,
        "command": command,
        "duration_ms": int((finished - started) * 1000),
        "stdout_tail": tail(completed.stdout),
        "stderr_tail": tail(completed.stderr),
    }


def resolve_script_paths(args: argparse.Namespace) -> List[Path]:
    paths: List[str] = []
    for group in args.script or []:
        paths.extend(group)

    scripts_json = load_json_any(args.scripts_json)
    if scripts_json:
        if isinstance(scripts_json, Mapping):
            scripts_json = scripts_json.get("scripts") or scripts_json.get("script_paths") or []
        if not isinstance(scripts_json, list):
            raise ValueError("--scripts-json must be a JSON array or an object containing scripts")
        paths.extend(str(item) for item in scripts_json)

    unique_paths = []
    seen = set()
    for item in paths:
        script_path = Path(item)
        key = str(script_path)
        if key in seen:
            continue
        if not script_path.exists():
            raise FileNotFoundError(f"Script not found: {script_path}")
        unique_paths.append(script_path)
        seen.add(key)

    if not unique_paths:
        raise ValueError("At least one --script or --scripts-json entry is required")
    return unique_paths


def execute_one_script(
    script_path: Path,
    environment_overrides: Mapping[str, Any],
    timeout_seconds: int,
    seen_report_files: Optional[set[str]] = None,
) -> Dict[str, Any]:
    report_root = Path(str(environment_overrides.get("report_root") or "backend/app/modules/automation/ui_automation/reports"))
    started_at = time.time()
    try:
        pytest_result = run_pytest(script_path, environment_overrides, timeout_seconds)
    except subprocess.TimeoutExpired as exc:
        pytest_result = {
            "returncode": 124,
            "command": [sys.executable, "-m", "pytest", str(script_path), "-q", "-s", "--tb=short"],
            "duration_ms": timeout_seconds * 1000,
            "stdout_tail": tail(exc.stdout if isinstance(exc.stdout, str) else ""),
            "stderr_tail": f"pytest timed out after {timeout_seconds} seconds",
        }

    seen_report_files = seen_report_files if seen_report_files is not None else set()
    reports = [
        report for report in collect_reports(report_root, started_at)
        if str(report.get("report_file") or "") not in seen_report_files
    ]
    seen_report_files.update(str(report.get("report_file") or "") for report in reports if report.get("report_file"))
    artifacts = collect_artifacts(reports)
    startup_diagnostics = classify_startup_failure(pytest_result, reports)
    status = "passed" if pytest_result["returncode"] == 0 else "failed"
    result = {
        "script": str(script_path),
        "status": status,
        "pytest": pytest_result,
        "reports": reports,
        "artifacts": artifacts,
    }
    if startup_diagnostics:
        result["startup_diagnostics"] = startup_diagnostics
    return result


def write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file_obj:
        json.dump(payload, file_obj, ensure_ascii=False, indent=2)
        file_obj.write("\n")


def write_database_result(args: argparse.Namespace, result: Mapping[str, Any]) -> Dict[str, Any]:
    if not args.db_write:
        return {"enabled": False, "target": "", "record_id": None, "status": "skipped", "error": ""}
    try:
        import django
        from django.utils import timezone

        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
        django.setup()
        from apps.ui_automation.models import AICase, AIExecutionRecord, TestExecution, TestScript

        status = "passed" if result.get("status") == "passed" else "failed"
        logs = format_execution_logs(result)

        if args.ai_execution_id:
            record = AIExecutionRecord.objects.get(id=args.ai_execution_id)
            target = "AIExecutionRecord"
        elif args.ai_case_id:
            ai_case = AICase.objects.get(id=args.ai_case_id)
            record = AIExecutionRecord.objects.create(
                project=ai_case.project,
                ai_case=ai_case,
                case_name=ai_case.name,
                task_description=ai_case.task_description,
                status="running",
                executed_by_id=args.user_id if args.user_id else None,
                logs="ui-test-script-runner started\n",
            )
            target = "AIExecutionRecord"
        elif args.test_script_id:
            test_script = TestScript.objects.select_related("project").get(id=args.test_script_id)
            record = TestExecution.objects.create(
                project=test_script.project,
                test_script=test_script,
                environment=str(result.get("environment_overrides", {}).get("browser") or "CHROME").upper(),
                status="RUNNING",
                started_at=timezone.now(),
                executed_by_id=args.user_id if args.user_id else None,
                engine="playwright",
                browser=str(result.get("environment_overrides", {}).get("browser") or "chromium"),
                headless=bool(result.get("environment_overrides", {}).get("headless", True)),
            )
            target = "TestExecution"
        else:
            return {"enabled": True, "target": "", "record_id": None, "status": "skipped", "error": "no database target id provided"}

        if target == "AIExecutionRecord":
            report = latest_report(result.get("reports") or [])
            record.status = status
            record.end_time = timezone.now()
            if record.start_time and record.end_time:
                record.duration = (record.end_time - record.start_time).total_seconds()
            record.logs = (record.logs or "") + "\n" + logs
            record.steps_completed = report.get("steps") or []
            record.screenshots_sequence = result.get("artifacts", {}).get("screenshots") or []
            record.save()
        else:
            executions = result.get("executions") or []
            total = len(executions) or 1
            passed = sum(1 for item in executions if item.get("status") == "passed")
            failed = total - passed
            record.status = "SUCCESS" if status == "passed" else "FAILED"
            record.finished_at = timezone.now()
            if record.started_at:
                record.duration = (record.finished_at - record.started_at).total_seconds()
            record.total_cases = total
            record.passed_cases = passed
            record.failed_cases = failed
            record.skipped_cases = 0
            record.result_data = dict(result)
            record.error_message = "" if status == "passed" else result.get("pytest", {}).get("stderr_tail", "")
            record.report_url = str(result.get("output_file") or "")
            record.save()

        return {"enabled": True, "target": target, "record_id": record.id, "status": "updated", "error": ""}
    except Exception as exc:
        return {"enabled": True, "target": "", "record_id": None, "status": "failed", "error": str(exc)}


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a generated UI automation pytest script.")
    parser.add_argument("--script", nargs="+", action="append", help="Generated pytest script path. Can be repeated or contain multiple paths.")
    parser.add_argument("--scripts-json", default="", help="JSON array or file path containing generated pytest script paths.")
    parser.add_argument("--plan", default="", help="Optional ui-test-case-planner test_plan.json path.")
    parser.add_argument("--environment-json", default="", help="Environment override JSON object or file path.")
    parser.add_argument("--variables-json", default="", help="Variables JSON object or file path.")
    parser.add_argument("--mock-json", default="", help="Mock data JSON object or file path.")
    parser.add_argument("--assertion", default="", help="Optional natural-language post assertion.")
    parser.add_argument("--output", default="backend/app/modules/automation/ui_automation/script_runs", help="Runner output root.")
    parser.add_argument("--timeout-seconds", type=int, default=300, help="Pytest subprocess timeout.")
    parser.add_argument("--db-write", action="store_true", help="Write result back to Django database.")
    parser.add_argument("--ai-case-id", type=int, default=None, help="Create/update AIExecutionRecord for this AICase.")
    parser.add_argument("--ai-execution-id", type=int, default=None, help="Update an existing AIExecutionRecord.")
    parser.add_argument("--test-script-id", type=int, default=None, help="Create TestExecution for this TestScript.")
    parser.add_argument("--user-id", type=int, default=None, help="Executed-by user id.")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    script_paths = resolve_script_paths(args)

    plan = load_plan(args.plan)
    environment_overrides = load_json_value(args.environment_json)
    variables = load_json_value(args.variables_json)
    mocks = load_json_value(args.mock_json)
    if variables:
        environment_overrides.setdefault("variables", {})
        deep_update(environment_overrides["variables"], variables)
    if mocks:
        environment_overrides.setdefault("mock_data", {})
        deep_update(environment_overrides["mock_data"], mocks)

    output_name = script_paths[0].stem if len(script_paths) == 1 else "batch"
    output_dir = Path(args.output) / output_name / now_run_id()
    environment_overrides.setdefault("artifact_root", "backend/app/modules/automation/ui_automation/artifacts")
    environment_overrides.setdefault("report_root", "backend/app/modules/automation/ui_automation/reports")

    seen_report_files: set[str] = set()
    executions = [
        execute_one_script(script_path, environment_overrides, args.timeout_seconds, seen_report_files)
        for script_path in script_paths
    ]
    reports = [report for item in executions for report in item.get("reports", [])]
    artifacts = merge_artifacts([item.get("artifacts", {}) for item in executions])
    passed_scripts = sum(1 for item in executions if item.get("status") == "passed")
    failed_scripts = len(executions) - passed_scripts
    total_duration_ms = sum(int(item.get("pytest", {}).get("duration_ms") or 0) for item in executions)
    if len(executions) == 1:
        pytest_result = executions[0]["pytest"]
    else:
        pytest_result = {
            "returncode": 0 if failed_scripts == 0 else 1,
            "duration_ms": total_duration_ms,
            "scripts_total": len(executions),
            "passed_scripts": passed_scripts,
            "failed_scripts": failed_scripts,
        }
    assertion_result = run_ai_assertion(
        post_assertion_config(plan, args.assertion),
        plan,
        reports,
        artifacts,
        pytest_result,
        user_id=args.user_id,
    )
    status = "passed" if failed_scripts == 0 else "failed"
    if assertion_result.get("status") == "failed":
        status = "failed"

    result: Dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "runner": SKILL_NAME,
        "script": str(script_paths[0]) if len(script_paths) == 1 else "",
        "scripts": [str(path) for path in script_paths],
        "plan": args.plan or "",
        "status": status,
        "pytest": pytest_result,
        "executions": executions,
        "environment_overrides": environment_overrides,
        "reports": reports,
        "artifacts": artifacts,
        "post_assertion": assertion_result,
        "database": {"enabled": bool(args.db_write), "target": "", "record_id": None, "status": "pending" if args.db_write else "skipped", "error": ""},
    }
    output_file = output_dir / "run_result.json"
    result["output_file"] = str(output_file)
    result["database"] = write_database_result(args, result)
    write_json(output_file, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
