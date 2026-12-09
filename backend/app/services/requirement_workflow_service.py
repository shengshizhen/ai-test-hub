"""Node-by-node execution for a requirement's single bound workflow."""

from __future__ import annotations

import asyncio
import json
import shutil
from collections import deque
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.paths import WorkspacePathError, resolve_workspace_path
from app.agent.tools.read import ReadError, UnsupportedFormatError, read_file
from app.config import settings
from app.db.models import (
    Pipeline,
    PipelineRun,
    Project,
    Requirement,
    User,
    WorkflowNodeDocument,
    WorkflowNodeMessage,
    WorkflowNodeRun,
)
from app.db import session as db_session
from app.services import model_repository, suite_repository, user_git_credentials
from app.services.project_git_archive import (
    GitArchiveError,
    archive_project_workspace,
)
from app.services.provider import get_client
from app.services.skill_usage_service import (
    SkillInvocationContext,
    finish_failure,
    finish_success,
    next_attempt_no,
    start_invocation,
)
from app.services.workflow_executor import execute_workflow


class WorkflowStateError(ValueError):
    pass


BUILTIN_NODE_NAMES = {
    "requirement-analysis": "需求分析",
    "plan-design": "方案设计",
    "case-design": "用例设计",
    "architecture-diagram": "架构图生成",
    "test-scope-analysis": "测试范围分析",
    "test-plan-generation": "测试方案生成",
    "case-deduplication": "用例去重",
    "case-generation": "用例生成",
    "adoption-statistics": "采纳统计",
    "upload-rongzhi-chain": "上传融智链",
    "code-analysis": "代码分析",
    "test-execution": "测试执行",
    "regression-test": "回归测试",
    "defect-submit": "缺陷提交",
    "report-gen": "报告生成",
}


_WRITE_TOOL_OUTPUT_RE = re.compile(r"^\[调用\s*write\]\s*(\{.*\})\s*$", re.S)
_WRITE_DETAIL_RE = re.compile(r"^已写入\s+(.+?)（\d+\s*字符）$")
_TESTCASE_BLOCK_RE = re.compile(r"```(?:markdown|md)?\s*([\s\S]*?#\s*测试用例[\s\S]*?)```", re.I)
_TESTCASE_ROOT_RE = re.compile(r"(?m)^#\s*测试用例\s*$")
_TESTCASE_MODULE_RE = re.compile(r"^##\s+(.+)$")
_TESTCASE_CASE_RE = re.compile(r"^#{3,4}\s*(tc-[^:\s]+)\s*[:：]\s*(.+)$", re.I)
_TESTCASE_PRECONDITION_RE = re.compile(r"^#####\s*pc\s*[:：]?\s*(.*)$", re.I)
_TESTCASE_STEP_RE = re.compile(r"^#####\s*步骤\s*(\d*)\s*[:：]\s*(.*)$", re.I)
_TESTCASE_RESULT_RE = re.compile(r"^######\s*结果\s*(\d*)\s*[:：]\s*(.*)$", re.I)
_TESTCASE_DETAIL_RE = re.compile(r"^######\s+(.+)$")
_ADOPTED_CASE_RE = re.compile(r"<!--\s*adopted:(.+?)\s*-->", re.I)
_ADOPTED_STEP_RE = re.compile(r"<!--\s*adopted-step:(.+?)#step:([^>\s]+)\s*-->", re.I)
_ADOPTION_NONE_RE = re.compile(r"<!--\s*adoption-selection:none\s*-->", re.I)
_MIN_RECOVERED_REPORT_CHARS = 500
_DISPLAY_TIMEZONE = timezone(timedelta(hours=8))
_PROJECT_ARCHIVE_LOCKS: dict[int, asyncio.Lock] = {}


def safe_path_component(value: str, fallback: str = "未命名") -> str:
    """Keep display names readable without permitting path traversal."""
    cleaned = re.sub(r"[\\/:*?\"<>|\x00-\x1f]+", "-", value or "")
    cleaned = re.sub(r"\s+", "-", cleaned).strip(" .-")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    return cleaned[:100] or fallback


def project_directory(project_name: str, project_id: int) -> str:
    return f"{project_id}-{safe_path_component(project_name, '项目')}"


def requirement_directory(
    *, project_name: str, project_id: int, requirement_title: str,
    requirement_id: int, create_date: date,
) -> str:
    return (
        f"{project_directory(project_name, project_id)}/tasks/"
        f"{requirement_id}-{safe_path_component(requirement_title, '需求')}"
    )


def project_directory_for(project: Project) -> str:
    """Return the stable workspace directory for a persisted project."""
    project_id = (
        project.external_project_id
        if project.source == "teamcycle" and project.external_project_id
        else project.id
    )
    return project_directory(project.name, project_id)


def _is_teamcycle_requirement(
    project: Project,
    requirement: Requirement,
) -> bool:
    return bool(
        project.source == "teamcycle"
        and requirement.source == "teamcycle"
        and requirement.external_project_id
        and requirement.external_requirement_id
    )


def requirement_directory_for(project: Project, requirement: Requirement) -> str:
    """Return the stable workspace directory for a persisted requirement."""
    requirement_id = (
        requirement.external_requirement_id
        if _is_teamcycle_requirement(project, requirement)
        else requirement.id
    )
    project_id = (
        project.external_project_id
        if _is_teamcycle_requirement(project, requirement)
        else project.id
    )
    return requirement_directory(
        project_name=project.name,
        project_id=project_id,
        requirement_title=requirement.title,
        requirement_id=requirement_id,
        create_date=requirement.create_date,
    )


def workflow_node_directory(
    *, project_name: str, project_id: int, requirement_title: str,
    requirement_id: int, create_date: date, run_id: int,
    node_name: str, node_id: str,
) -> str:
    return (
        f"{requirement_directory(project_name=project_name, project_id=project_id, requirement_title=requirement_title, requirement_id=requirement_id, create_date=create_date)}/"
        f"output/{safe_path_component(node_name, '节点')}-{safe_path_component(node_id, 'node')}"
    )


def workflow_node_directory_for(
    project: Project,
    requirement: Requirement,
    *,
    run: PipelineRun,
    node: WorkflowNodeRun,
) -> str:
    """Return the node output directory for persisted workflow records."""
    return (
        f"{requirement_directory_for(project, requirement)}/output/"
        f"{node.position + 1}-{safe_path_component(node.node_name, '节点')}"
    )


def _move_legacy_knowledge_contents(source_root: Path, target_root: Path) -> None:
    target_root.mkdir(parents=True, exist_ok=True)
    for source in source_root.iterdir():
        target = target_root / source.name
        if source.is_dir() and target.is_dir():
            _move_legacy_knowledge_contents(source, target)
            if not any(source.iterdir()):
                source.rmdir()
            continue
        if target.exists():
            index = 1
            while True:
                candidate = target.with_name(
                    f"{target.stem}-legacy-{index}{target.suffix}"
                )
                if not candidate.exists():
                    target = candidate
                    break
                index += 1
        shutil.move(str(source), str(target))


def ensure_project_directory(project: Project) -> str:
    """Create and return the mapped workspace directory for a project."""
    directory = project_directory_for(project)
    root = resolve_workspace_path(settings.workspace_dir, directory)
    root.mkdir(parents=True, exist_ok=True)
    knowledge_root = root / "kb"
    legacy_knowledge_root = root / "知识库"
    knowledge_root.mkdir(exist_ok=True)
    if legacy_knowledge_root.is_dir():
        _move_legacy_knowledge_contents(legacy_knowledge_root, knowledge_root)
        if not any(legacy_knowledge_root.iterdir()):
            legacy_knowledge_root.rmdir()
    skills_root = root / "Skills"
    skills_root.mkdir(exist_ok=True)
    (root / "tasks").mkdir(exist_ok=True)
    legacy_skills = settings.workspace_dir / "skills"
    if legacy_skills.is_dir():
        for source in legacy_skills.iterdir():
            target = skills_root / source.name
            if source.is_dir() and not target.exists():
                shutil.copytree(source, target)
    return directory


def ensure_requirement_directory(project: Project, requirement: Requirement) -> str:
    """Create and return the dated mapped directory for a requirement."""
    ensure_project_directory(project)
    directory = requirement_directory_for(project, requirement)
    root = resolve_workspace_path(settings.workspace_dir, directory)
    root.mkdir(parents=True, exist_ok=True)
    return directory


def ensure_requirement_flow_directories(
    project: Project, requirement: Requirement,
) -> dict[str, str]:
    """Create and return the stable node and chat flow roots for a requirement."""
    requirement_root = ensure_requirement_directory(project, requirement)
    root = resolve_workspace_path(settings.workspace_dir, requirement_root)
    (root / "input").mkdir(exist_ok=True)
    (root / "output").mkdir(exist_ok=True)
    return {
        "input": f"{requirement_root}/input",
        "output": f"{requirement_root}/output",
    }


def workflow_node_name(node: dict) -> str:
    return (
        BUILTIN_NODE_NAMES.get(node.get("type"))
        or (node.get("data") or {}).get("label")
        or node["id"]
    )


def workflow_node_skill_name(node: dict | None, fallback: str = "Skill") -> str:
    if not isinstance(node, dict):
        return fallback
    data = node.get("data") if isinstance(node.get("data"), dict) else {}
    value = data.get("skill") or data.get("skill_name") or data.get("skillName")
    return str(value).strip() if value else fallback


def _workflow_graph_node(run: PipelineRun, node: WorkflowNodeRun) -> dict | None:
    return next(
        (
            item for item in (run.graph_snapshot or {}).get("nodes", [])
            if isinstance(item, dict) and item.get("id") == node.node_id
        ),
        None,
    )


def _skill_log(action: str, skill_name: str | None) -> str:
    name = (skill_name or "").strip()
    return f"{action}：{name}" if name and name != "Skill" else action


def is_testcase_generation_node_name(node_name: str | None) -> bool:
    compact = (node_name or "").replace(" ", "")
    return "用例生成" in compact or "生成用例" in compact


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ordered_workflow_nodes(graph: dict) -> list[dict]:
    nodes = [
        node for node in (graph or {}).get("nodes", [])
        if isinstance(node, dict) and node.get("id")
        and node.get("type") not in {"start", "end"}
    ]
    if not nodes:
        raise WorkflowStateError("工作流没有可执行节点")

    node_map = {node["id"]: node for node in nodes}
    order_index = {node["id"]: index for index, node in enumerate(nodes)}
    indegree = {node_id: 0 for node_id in node_map}
    outgoing = {node_id: [] for node_id in node_map}
    for edge in (graph or {}).get("edges", []):
        if not isinstance(edge, dict):
            continue
        source, target = edge.get("source"), edge.get("target")
        if source in node_map and target in node_map:
            outgoing[source].append(target)
            indegree[target] += 1

    ready = deque(sorted(
        (node_id for node_id, degree in indegree.items() if degree == 0),
        key=order_index.get,
    ))
    result: list[dict] = []
    while ready:
        node_id = ready.popleft()
        result.append(node_map[node_id])
        for target in sorted(outgoing[node_id], key=order_index.get):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    if len(result) != len(nodes):
        raise WorkflowStateError("工作流节点存在环，无法执行")
    return result


def ensure_bound_pipeline_node_directories(
    project: Project, requirement: Requirement, pipeline: Pipeline,
) -> list[str]:
    """Create stable directories for every executable node in a bound pipeline."""
    flow_directories = ensure_requirement_flow_directories(project, requirement)
    graph = pipeline.graph or {}
    executable_nodes = [
        node for node in graph.get("nodes", [])
        if isinstance(node, dict)
        and node.get("id")
        and node.get("type") not in {"start", "end"}
    ]
    if not executable_nodes:
        return []
    ordered_nodes = ordered_workflow_nodes(graph)
    directory_names = [
        f"{position}-{safe_path_component(workflow_node_name(node), '节点')}"
        for position, node in enumerate(ordered_nodes, start=1)
    ]
    directories = []
    for directory_name in directory_names:
        input_directory = f"{flow_directories['input']}/{directory_name}"
        output_directory = f"{flow_directories['output']}/{directory_name}"
        resolve_workspace_path(settings.workspace_dir, input_directory).mkdir(
            parents=True, exist_ok=True,
        )
        resolve_workspace_path(settings.workspace_dir, output_directory).mkdir(
            parents=True, exist_ok=True,
        )
        directories.append(output_directory)
    return directories


def build_node_input(
    *, source_refs: list[str], original_content: str,
    prior_reports: dict[str, str], ordered_prior_ids: list[str],
    document_inputs: dict[str, str] | None = None,
    workflow_context: dict | None = None,
) -> str:
    document_inputs = document_inputs or {}
    selected = set(source_refs)
    valid = {"original", *ordered_prior_ids, *document_inputs}
    if not selected or not selected.issubset(valid):
        raise WorkflowStateError("请选择合法的数据来源")
    sections: list[str] = []
    context_section = _format_workflow_context(workflow_context or {})
    if context_section:
        sections.append(context_section)
    if "original" in selected:
        sections.append(f"## 原始需求内容\n\n{original_content}")
    for node_id in ordered_prior_ids:
        if node_id in selected:
            report = prior_reports.get(node_id)
            if report is None:
                raise WorkflowStateError("所选数据来源尚未通过审核")
            sections.append(f"## 前序节点报告：{node_id}\n\n{report}")
    for ref, content in document_inputs.items():
        if ref in selected:
            sections.append(f"## 前序节点产出文档：{ref}\n\n{content}")
    return "\n\n---\n\n".join(sections)


def _format_workflow_context(context: dict) -> str:
    rows = []
    if context.get("project_name"):
        rows.append(f"- 项目名称：{context['project_name']}")
    if context.get("requirement_title"):
        rows.append(f"- 绑定需求名称：{context['requirement_title']}")
    if context.get("current_username"):
        rows.append(f"- 当前登录用户：{context['current_username']}")
    if not rows:
        return ""
    return "## 当前需求上下文\n\n" + "\n".join(rows)


def normalize_node_output(output: str) -> str:
    text = (output or "").strip()
    if not text:
        return ""
    match = _WRITE_TOOL_OUTPUT_RE.match(text)
    if not match:
        return text
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return text
    content = payload.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    return text


def _looks_like_skill_command_echo(value: str) -> bool:
    return bool(re.match(r"^/\s*[a-z0-9][a-z0-9-]*(?:\s+.*)?$", (value or "").strip(), re.I))


def _message_is_invalid_command_echo(message: dict) -> bool:
    return message.get("role") == "assistant" and _looks_like_skill_command_echo(message.get("content") or "")


def _extract_testcase_markdown(content: str) -> str:
    source = content or ""
    match = _TESTCASE_BLOCK_RE.search(source)
    if match:
        return match.group(1).strip()
    root = _TESTCASE_ROOT_RE.search(source)
    if root:
        return source[root.start():].strip()
    return ""


def _adopted_step_keys(content: str) -> set[tuple[str, str]]:
    return {
        (match.group(1).strip(), match.group(2).strip())
        for match in _ADOPTED_STEP_RE.finditer(content or "")
    }


def _adopted_case_keys(content: str) -> set[str]:
    return {
        match.group(1).strip()
        for match in _ADOPTED_CASE_RE.finditer(content or "")
    }


def _strip_testcase_adoption_markers(content: str) -> str:
    return re.sub(
        r"\n?<!--\s*(?:adopted|adopted-step|adoption-selection):[\s\S]*?-->\n?",
        "\n",
        content or "",
        flags=re.I,
    ).strip()


def _testcase_case_keys(content: str) -> list[str]:
    keys: list[str] = []
    for line in (content or "").splitlines():
        match = _TESTCASE_CASE_RE.match(line.strip())
        if match:
            keys.append(f"{match.group(1).strip()}:{match.group(2).strip()}")
    return keys


def build_testcase_adoption_analysis_markdown(content: str) -> str:
    """Return full testcase Markdown plus case-level adoption markers for analysis nodes."""
    testcase = _extract_testcase_markdown(content)
    if not testcase:
        return ""
    clean = _strip_testcase_adoption_markers(testcase)
    case_keys = _testcase_case_keys(clean)
    if not case_keys:
        return ""

    adopted_steps = _adopted_step_keys(content)
    adopted_cases = _adopted_case_keys(content)
    explicit_none = bool(_ADOPTION_NONE_RE.search(content or ""))
    if adopted_steps:
        selected_cases = {case_key for case_key, _step_no in adopted_steps}
    elif adopted_cases:
        selected_cases = set(adopted_cases)
    elif explicit_none:
        selected_cases = set()
    else:
        selected_cases = set(case_keys)

    markers = [f"<!-- adopted:{case_key} -->" for case_key in case_keys if case_key in selected_cases]
    return f"{clean}\n{chr(10).join(markers)}\n".strip()


def build_adopted_testcase_markdown(content: str) -> str:
    """Return a standalone Markdown file containing only adopted testcase steps."""
    testcase = _extract_testcase_markdown(content)
    if not testcase:
        return ""
    adopted_steps = _adopted_step_keys(content)
    adopted_cases = _adopted_case_keys(content)
    explicit_none = bool(_ADOPTION_NONE_RE.search(content or ""))
    if not adopted_steps and not adopted_cases and not explicit_none:
        return _strip_testcase_adoption_markers(testcase)

    lines = testcase.splitlines()
    modules: list[dict] = []
    current_module: dict | None = None
    current_case: dict | None = None
    pending_detail = ""

    def ensure_module(name: str) -> dict:
        nonlocal current_module
        if current_module is None or current_module["name"] != name:
            current_module = {"name": name, "cases": []}
            modules.append(current_module)
        return current_module

    def push_case() -> None:
        nonlocal current_case
        if not current_case:
            return
        module = ensure_module(current_case["module"])
        module["cases"].append(current_case)
        current_case = None

    module_name = ""
    for line in lines:
        trimmed = line.strip()
        if not trimmed or trimmed.startswith("<!--"):
            continue
        if _TESTCASE_ROOT_RE.match(trimmed):
            continue
        module_match = _TESTCASE_MODULE_RE.match(trimmed)
        if module_match:
            push_case()
            module_name = module_match.group(1).strip()
            current_module = {"name": module_name, "cases": []}
            modules.append(current_module)
            continue
        case_match = _TESTCASE_CASE_RE.match(trimmed)
        if case_match:
            push_case()
            case_id = case_match.group(1).strip()
            title = case_match.group(2).strip()
            current_case = {
                "module": module_name,
                "id": case_id,
                "title": title,
                "key": f"{case_id}:{title}",
                "precondition": "",
                "steps": [],
            }
            pending_detail = ""
            continue
        if not current_case:
            continue
        precondition_match = _TESTCASE_PRECONDITION_RE.match(trimmed)
        if precondition_match:
            inline = precondition_match.group(1).strip()
            current_case["precondition"] = "" if inline == "前置条件" else inline
            pending_detail = "precondition"
            continue
        step_match = _TESTCASE_STEP_RE.match(trimmed)
        if step_match:
            current_case["steps"].append({
                "number": step_match.group(1).strip() or str(len(current_case["steps"]) + 1),
                "action": step_match.group(2).strip(),
                "result": "",
            })
            pending_detail = "step"
            continue
        result_match = _TESTCASE_RESULT_RE.match(trimmed)
        if result_match and current_case["steps"]:
            current_case["steps"][-1]["result"] = result_match.group(2).strip()
            pending_detail = ""
            continue
        detail_match = _TESTCASE_DETAIL_RE.match(trimmed)
        if detail_match and pending_detail == "precondition":
            current_case["precondition"] = detail_match.group(1).strip()
            pending_detail = ""
    push_case()

    output = ["# 测试用例"]
    for module in modules:
        kept_cases = []
        for case in module["cases"]:
            if adopted_steps:
                selected_steps = [
                    step for step in case["steps"]
                    if (case["key"], step["number"]) in adopted_steps
                ]
            elif case["key"] in adopted_cases:
                selected_steps = list(case["steps"])
            else:
                selected_steps = []
            if selected_steps:
                kept_cases.append((case, selected_steps))
        if not kept_cases:
            continue
        if module["name"]:
            output.extend(["", f"## {module['name']}"])
        for case, selected_steps in kept_cases:
            output.extend(["", f"### {case['id']}:{case['title']}"])
            if case["precondition"]:
                output.extend(["##### pc:前置条件", f"###### {case['precondition']}"])
            for step in selected_steps:
                output.append(f"##### 步骤{step['number']}:{step['action']}")
                if step["result"]:
                    output.append(f"###### 结果{step['number']}:{step['result']}")
    return "\n".join(output).strip()


def _extract_written_path(detail: str | None) -> str | None:
    if not detail:
        return None
    match = _WRITE_DETAIL_RE.match(detail.strip())
    return match.group(1).strip() if match else None


def _node_scoped_written_path(node_directory: str, written_path: str) -> str:
    normalized = (written_path or "").replace("\\", "/").strip("/")
    directory = node_directory.replace("\\", "/").strip("/")
    if not normalized:
        return normalized
    if normalized == directory or normalized.startswith(f"{directory}/"):
        return normalized
    return f"{directory}/{normalized}"


def _read_workspace_report(rel_path: str) -> tuple[str, str] | None:
    try:
        source = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError:
        return None
    if not source.is_file() or source.suffix.lower() not in {".md", ".markdown", ".txt"}:
        return None
    content = source.read_text(encoding="utf-8", errors="replace")
    if not _is_recoverable_report(content):
        return None
    try:
        display_path = str(source.relative_to(settings.workspace_dir))
    except ValueError:
        display_path = rel_path
    return display_path.replace("\\", "/"), content


def _is_recoverable_report(content: str) -> bool:
    text = (content or "").strip()
    if len(text) < _MIN_RECOVERED_REPORT_CHARS:
        return False
    heading_count = len(re.findall(r"(?m)^#{1,3}\s+", text))
    return heading_count >= 3


def _format_analysis_time(value: datetime | None) -> str:
    if not value:
        return "未知"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_DISPLAY_TIMEZONE).strftime("%H:%M:%S")


def _markdown_cell(value: str) -> str:
    return (value or "").replace("|", "\\|").replace("\n", "<br>")


def _tool_result_label(status: str, detail: str) -> str:
    normalized = (status or "").lower()
    prefix = "成功" if normalized == "ok" else "失败"
    return f"{prefix}{f'：{detail}' if detail else ''}"


def _failure_reason(error_text: str, tool_events: list[dict]) -> tuple[str, str]:
    failed_tools = [
        item for item in tool_events
        if (item.get("status") or "").lower() not in {"ok", "success"}
    ]
    last_failed = failed_tools[-1] if failed_tools else None
    reason = error_text or "节点执行过程中发生未知错误。"
    suggestion = "请根据失败工具和错误信息修正技能逻辑或输入文件后重试当前节点。"

    if last_failed:
        tool_name = last_failed.get("name") or "工具"
        detail = last_failed.get("detail") or reason
        reason = f"{tool_name} 工具执行失败：{detail}"
        if "暂不支持" in detail:
            suggestion = f"请避免让 {tool_name} 工具读取当前不支持的文件格式，或改为读取已生成的 Markdown/TXT 等受支持文件。"
        elif "为空或不完整" in detail:
            suggestion = f"请让模型在调用 {tool_name} 工具时提供完整内容，避免空内容写入。"
    elif "工具执行失败次数过多" in reason:
        suggestion = "工具连续失败次数达到上限，请先检查最近的工具调用参数和文件格式。"

    return reason, suggestion


def build_skill_failure_analysis(
    *, run: PipelineRun, node: WorkflowNodeRun, error_text: str,
    tool_events: list[dict], written_paths: list[str] | None = None,
) -> str:
    finished_at = _now()
    started = _format_analysis_time(node.started_at)
    finished = _format_analysis_time(finished_at)
    reason, suggestion = _failure_reason(error_text, tool_events)
    rows = []
    for item in tool_events:
        rows.append(
            "| "
            f"{_format_analysis_time(item.get('time'))} | "
            f"{_markdown_cell(item.get('name') or '-')} | "
            f"{_markdown_cell(_tool_result_label(item.get('status') or '', item.get('detail') or ''))} |"
        )
    tool_table = "\n".join(rows) if rows else "| - | - | 未记录到工具调用 |"
    written = "\n".join(f"- `{path}`" for path in written_paths or []) or "无"
    duration_hint = ""
    if node.started_at:
        duration_seconds = max(0, int((finished_at - node.started_at).total_seconds()))
        duration_hint = f"（约 {duration_seconds} 秒）"

    return (
        f"# Run#{run.id} - {node.node_name}异常分析\n\n"
        f"节点：#{node.id} {node.node_name}\n\n"
        f"执行时间：{started} -> {finished} {duration_hint}\n\n"
        "状态：failed（Skill 执行报错）\n\n"
        "## 工具调用序列\n\n"
        "| 时间 | 工具 | 结果 |\n"
        "| --- | --- | --- |\n"
        f"{tool_table}\n\n"
        "## 失败原因\n\n"
        f"{reason}\n\n"
        "## 已写入文件\n\n"
        f"{written}\n\n"
        "## 处理建议\n\n"
        f"{suggestion}\n\n"
        f"原始错误：{error_text or '未知错误'}"
    )


def recover_written_report(
    *, node_name: str, scan_dirs: list[str] | None = None,
    written_paths: list[str] | None = None,
) -> tuple[str, str] | None:
    for rel_path in reversed(written_paths or []):
        recovered = _read_workspace_report(rel_path)
        if recovered is not None:
            return recovered

    node_keywords = [
        node_name.replace(" ", ""), "分析", "报告", "PRD", "需求",
        "方案", "设计", "用例", "评审", "P1", "P2", "P3", "P4", "P5",
    ]
    exclude_keywords = ["测试用例", "功能用例", "TC-FUNC", "基线用例", "test"]
    candidates = []
    for candidate_dir in scan_dirs or ["output", "projects"]:
        try:
            base = resolve_workspace_path(settings.workspace_dir, candidate_dir)
            if not base.is_dir():
                continue
            for file_path in base.rglob("*"):
                if not file_path.is_file() or file_path.suffix.lower() not in {".md", ".markdown", ".txt"}:
                    continue
                file_size = file_path.stat().st_size
                if file_size < 50 or file_size > 500000:
                    continue
                filename = file_path.name.replace(" ", "").replace("-", "").replace("_", "")
                content = file_path.read_text(encoding="utf-8", errors="replace").strip()
                if any(keyword in filename or keyword in content[:200] for keyword in exclude_keywords):
                    continue
                relevance = sum(
                    1 for keyword in node_keywords
                    if keyword in filename or keyword in content[:500]
                )
                if relevance >= 2 and _is_recoverable_report(content):
                    score = relevance * min(file_size, 20000)
                    candidates.append((score, file_path.stat().st_mtime, file_size, file_path, content))
        except Exception:
            continue
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], -item[1], -item[2]))
    best_file, best_content = candidates[0][3], candidates[0][4]
    return str(best_file.relative_to(settings.workspace_dir)).replace("\\", "/"), best_content


async def report_recovery_scan_dirs(db: AsyncSession, project_id: int) -> list[str]:
    scan_dirs = ["output", "projects"]
    try:
        project = await db.get(Project, project_id)
    except Exception:
        return scan_dirs
    if project:
        scan_dirs.insert(0, f"projects/{safe_path_component(project.name, '项目')}-{project_id}")
    return scan_dirs


def _requirement_material(requirement: Requirement) -> tuple[str, str | None, str]:
    if requirement.source == "teamcycle":
        snapshot = "\n".join([
            "TeamCycle 需求快照",
            f"标题: {requirement.title}",
            f"负责人: {requirement.manager or ''}",
            f"状态: {requirement.external_status_name or ''}",
            f"本地项目 ID: {requirement.project_id}",
            f"TeamCycle 项目 ID: {requirement.external_project_id or ''}",
            f"本地需求 ID: {requirement.id}",
            f"TeamCycle 需求 ID: {requirement.external_requirement_id or ''}",
        ])
        path = requirement.prd_filename or ""
        if path:
            try:
                document = read_file(settings.workspace_dir, path).strip()
            except (
                ReadError,
                UnsupportedFormatError,
                WorkspacePathError,
                OSError,
            ) as exc:
                raise WorkflowStateError(
                    f"需求文档读取失败：{path}"
                ) from exc
            return (
                "prd",
                path,
                f"{snapshot}\n\n主需求文档\n{document}",
            )
        return "teamcycle_snapshot", None, snapshot
    if (requirement.type or "功能需求") == "接口需求":
        value = requirement.commit_id or ""
        return "commit_id", None, value
    path = requirement.prd_filename or ""
    if path and "/" not in path and "\\" not in path:
        candidate_rel = (
            f"projects/{requirement.project_id}/requirements/{requirement.id}/{path}"
        )
        try:
            if resolve_workspace_path(settings.workspace_dir, candidate_rel).is_file():
                path = candidate_rel
        except WorkspacePathError:
            pass
    if not path:
        raise WorkflowStateError("需求未上传需求文档")
    try:
        text = read_file(settings.workspace_dir, path).strip()
    except (ReadError, UnsupportedFormatError, WorkspacePathError, OSError) as exc:
        raise WorkflowStateError(f"需求文档读取失败：{path}") from exc
    return "prd", path, f"需求文档路径: {path}\n\n{text}"


async def refresh_run_requirement_material(
    db: AsyncSession, *, run: PipelineRun, current_username: str | None = None,
) -> None:
    """Refresh run input snapshot from the currently bound requirement material."""
    requirement = await db.get(Requirement, run.requirement_id)
    if requirement is None:
        raise WorkflowStateError("工作流关联的需求不存在")
    material_type, material_path, material_content = _requirement_material(requirement)
    context = {**(run.trigger_context or {})}
    context.update({
        "requirement_title": requirement.title,
        "material_type": material_type,
        "material_value": material_path or requirement.commit_id,
        "material_content": material_content,
    })
    if current_username is not None:
        context["current_username"] = current_username
    run.trigger_context = context


async def _node_document_directory(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> str:
    project = await db.get(Project, run.project_id)
    requirement = await db.get(Requirement, run.requirement_id)
    if project is None or requirement is None:
        raise WorkflowStateError("工作流关联的项目或需求不存在")
    return workflow_node_directory_for(
        project,
        requirement,
        run=run,
        node=node,
    )


def _serialize_document(document: WorkflowNodeDocument) -> dict:
    return {
        "id": document.id,
        "path": document.path,
        "filename": document.filename,
        "category": document.category,
        "created_at": document.created_at,
    }


async def list_node_documents(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> list[dict]:
    result = await db.execute(select(WorkflowNodeDocument).where(
        WorkflowNodeDocument.node_run_id == node.id,
        WorkflowNodeDocument.category == "report",
    ).order_by(WorkflowNodeDocument.id))
    documents = list(result.scalars().all())
    if not documents and node.report_content.strip():
        # Historical records had no document mapping. Keep them visible/readable.
        return [{
            "id": None,
            "path": None,
            "filename": "报告.md",
            "category": "report",
            "created_at": node.updated_at,
            "legacy_content": node.report_content,
        }]
    return [_serialize_document(document) for document in documents]


async def selected_document_inputs(
    db: AsyncSession, *, source_refs: list[str], prior_nodes: list[WorkflowNodeRun],
) -> dict[str, str]:
    """Resolve explicitly selected prior-node report files into workflow input."""
    selected_ids = {
        int(ref.removeprefix("document:"))
        for ref in source_refs if ref.startswith("document:") and ref.removeprefix("document:").isdigit()
    }
    if not selected_ids:
        return {}
    result = await db.execute(select(WorkflowNodeDocument).where(
        WorkflowNodeDocument.id.in_(selected_ids),
        WorkflowNodeDocument.node_run_id.in_([item.id for item in prior_nodes]),
        WorkflowNodeDocument.category == "report",
    ))
    documents = {document.id: document for document in result.scalars().all()}
    if len(documents) != len(selected_ids):
        raise WorkflowStateError("请选择合法的数据来源")
    values: dict[str, str] = {}
    for document_id, document in documents.items():
        try:
            values[f"document:{document_id}"] = read_file(settings.workspace_dir, document.path).strip()
        except (ReadError, UnsupportedFormatError, WorkspacePathError, OSError) as exc:
            raise WorkflowStateError("节点产出文档读取失败") from exc
    return values


async def _upsert_document(
    db: AsyncSession, *, node: WorkflowNodeRun, path: str,
    filename: str, category: str,
) -> WorkflowNodeDocument:
    document = await db.scalar(select(WorkflowNodeDocument).where(
        WorkflowNodeDocument.node_run_id == node.id,
        WorkflowNodeDocument.path == path,
    ))
    if document is None:
        document = WorkflowNodeDocument(
            node_run_id=node.id, path=path, filename=filename, category=category,
        )
        db.add(document)
        await db.flush()
    else:
        document.filename = filename
        document.category = category
    return document


async def persist_written_report_documents(
    db: AsyncSession, *, node: WorkflowNodeRun, written_paths: list[str],
) -> None:
    """Expose markdown/text files written by a skill as node report documents."""
    seen: set[str] = set()
    for rel_path in written_paths:
        if not rel_path or rel_path in seen:
            continue
        seen.add(rel_path)
        suffix = Path(rel_path).suffix.lower()
        if suffix not in {".md", ".markdown", ".txt"}:
            continue
        try:
            source = resolve_workspace_path(settings.workspace_dir, rel_path)
        except WorkspacePathError:
            continue
        if not source.is_file():
            continue
        await _upsert_document(
            db,
            node=node,
            path=rel_path,
            filename=Path(rel_path).name,
            category="report",
        )


async def persist_report_document(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> WorkflowNodeDocument:
    """Write the adopted/editable report and retain a single report metadata row."""
    directory = await _node_document_directory(db, run=run, node=node)
    rel_path = f"{directory}/报告.md"
    try:
        target = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError as exc:
        raise WorkflowStateError(str(exc)) from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(node.report_content, encoding="utf-8")
    return await _upsert_document(
        db, node=node, path=rel_path, filename="报告.md", category="report",
    )


async def persist_adopted_testcase_document(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> WorkflowNodeDocument | None:
    """Persist final adopted testcases for downstream upload nodes."""
    if not is_testcase_generation_node_name(node.node_name):
        return None
    content = build_adopted_testcase_markdown(node.report_content)
    if not content.strip():
        return None
    directory = await _node_document_directory(db, run=run, node=node)
    rel_path = f"{directory}/最终采纳测试用例.md"
    try:
        target = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError as exc:
        raise WorkflowStateError(str(exc)) from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return await _upsert_document(
        db, node=node, path=rel_path, filename="最终采纳测试用例.md", category="report",
    )


async def persist_testcase_adoption_analysis_document(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> WorkflowNodeDocument | None:
    """Persist full testcase Markdown with case-level adoption markers for analysis nodes."""
    if not is_testcase_generation_node_name(node.node_name):
        return None
    content = build_testcase_adoption_analysis_markdown(node.report_content)
    if not content.strip():
        return None
    directory = await _node_document_directory(db, run=run, node=node)
    rel_path = f"{directory}/用例采纳分析输入.md"
    try:
        target = resolve_workspace_path(settings.workspace_dir, rel_path)
    except WorkspacePathError as exc:
        raise WorkflowStateError(str(exc)) from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return await _upsert_document(
        db, node=node, path=rel_path, filename="用例采纳分析输入.md", category="report",
    )


async def create_workflow_run(
    db: AsyncSession, *, project_id: int, requirement: Requirement, pipeline: Pipeline,
    current_username: str | None = None,
) -> PipelineRun:
    ordered = ordered_workflow_nodes(pipeline.graph or {})
    material_type, material_path, material_content = _requirement_material(requirement)
    suite = await suite_repository.get_or_create_placeholder(db, project_id)
    project = await db.get(Project, project_id)
    run = PipelineRun(
        project_id=project_id,
        pipeline_id=pipeline.id,
        requirement_id=requirement.id,
        suite_id=suite.id,
        model_config_ids=[],
        status="pending",
        workflow_status="pending",
        graph_snapshot=pipeline.graph or {},
        trigger_context={
            "source": "requirement_workflow",
            "project_name": project.name if project is not None else "",
            "requirement_title": requirement.title,
            "current_username": current_username or "",
            "material_type": material_type,
            "material_value": material_path or requirement.commit_id,
            "material_content": material_content,
        },
        summary={},
    )
    db.add(run)
    await db.flush()
    node_runs = []
    for position, node in enumerate(ordered):
        node_run = WorkflowNodeRun(
            run_id=run.id,
            node_id=node["id"],
            node_name=workflow_node_name(node),
            node_type=node.get("type") or "run",
            position=position,
            status="locked",
            source_refs=[],
            raw_output="",
            report_content="",
        )
        db.add(node_run)
        node_runs.append(node_run)
    await db.flush()
    if project is not None:
        ensure_requirement_directory(project, requirement)
        for node_run in node_runs:
            directory = workflow_node_directory_for(
                project,
                requirement,
                run=run,
                node=node_run,
            )
            resolve_workspace_path(settings.workspace_dir, directory).mkdir(
                parents=True, exist_ok=True,
            )
    await db.commit()
    await db.refresh(run)
    return run


async def get_workflow_run(
    db: AsyncSession, *, run_id: int, project_id: int, requirement_id: int,
) -> PipelineRun | None:
    result = await db.execute(select(PipelineRun).where(
        PipelineRun.id == run_id,
        PipelineRun.project_id == project_id,
        PipelineRun.requirement_id == requirement_id,
        PipelineRun.workflow_status.is_not(None),
    ))
    return result.scalars().first()


async def list_workflow_nodes(db: AsyncSession, run_id: int) -> list[WorkflowNodeRun]:
    result = await db.execute(select(WorkflowNodeRun).where(
        WorkflowNodeRun.run_id == run_id
    ).order_by(WorkflowNodeRun.position))
    return list(result.scalars().all())


async def get_workflow_node(
    db: AsyncSession, run_id: int, node_id: str,
) -> WorkflowNodeRun | None:
    result = await db.execute(select(WorkflowNodeRun).where(
        WorkflowNodeRun.run_id == run_id, WorkflowNodeRun.node_id == node_id
    ))
    return result.scalars().first()


def _serialize_node_message(message: WorkflowNodeMessage) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at,
        "read_only": False,
    }


async def list_node_messages(db: AsyncSession, node: WorkflowNodeRun) -> list[dict]:
    """Return persisted turns, with a read-only legacy output fallback."""
    result = await db.execute(select(WorkflowNodeMessage).where(
        WorkflowNodeMessage.node_run_id == node.id
    ).order_by(WorkflowNodeMessage.id))
    messages = list(result.scalars().all())
    if messages:
        return [_serialize_node_message(message) for message in messages]
    legacy_output = (node.report_content or node.raw_output or "").strip()
    if not legacy_output:
        return []
    return [{
        "id": None,
        "role": "assistant",
        "content": legacy_output,
        "created_at": node.finished_at or node.started_at,
        "read_only": True,
    }]


async def start_workflow_run(
    db: AsyncSession, *, run: PipelineRun, current_username: str | None = None,
) -> None:
    """Start a pending workflow by executing its first persisted business node."""
    if run.workflow_status != "pending":
        raise WorkflowStateError("当前工作流状态不允许开始执行")
    nodes = await list_workflow_nodes(db, run.id)
    first = next((node for node in nodes if node.position == 0), None)
    if first is None:
        raise WorkflowStateError("工作流没有可执行节点")
    await refresh_run_requirement_material(db, run=run, current_username=current_username)
    first_skill = workflow_node_skill_name(_workflow_graph_node(run, first))

    run_result = await db.execute(update(PipelineRun).where(
        PipelineRun.id == run.id,
        PipelineRun.workflow_status == "pending",
    ).values(status="running", workflow_status="running"))
    if run_result.rowcount != 1:
        await db.rollback()
        raise WorkflowStateError("工作流状态已变化，请刷新后重试")
    node_result = await db.execute(update(WorkflowNodeRun).where(
        WorkflowNodeRun.id == first.id,
        WorkflowNodeRun.status == "locked",
    ).values(
        status="running",
        source_refs=["original"],
        started_at=_now(),
        finished_at=None,
    ))
    if node_result.rowcount != 1:
        await db.rollback()
        raise WorkflowStateError("首节点状态已变化，请刷新后重试")
    run.status = "running"
    run.workflow_status = "running"
    first.status = "running"
    first.source_refs = ["original"]
    first.started_at = _now()
    db.add(WorkflowNodeMessage(
        node_run_id=first.id, role="system", content=_skill_log("发起调用 Skill", first_skill),
    ))
    await db.commit()
    asyncio.create_task(_execute_node_task(run.id, first.id))


async def start_node(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
    source_refs: list[str], current_username: str | None = None,
) -> None:
    if run.workflow_status != "running" or node.status not in {"ready", "failed"}:
        raise WorkflowStateError("当前节点状态不允许执行")
    nodes = await list_workflow_nodes(db, run.id)
    prior = [item for item in nodes if item.position < node.position]
    reports = {item.node_id: item.report_content for item in prior if item.status == "pass"}
    allowed_ids = [item.node_id for item in prior if item.status == "pass"]
    document_inputs = await selected_document_inputs(
        db, source_refs=source_refs, prior_nodes=prior,
    )
    await refresh_run_requirement_material(db, run=run, current_username=current_username)
    workflow_context = {**(run.trigger_context or {})}
    build_node_input(
        source_refs=source_refs,
        original_content=(run.trigger_context or {}).get("material_content") or "",
        prior_reports=reports,
        ordered_prior_ids=allowed_ids,
        document_inputs=document_inputs,
        workflow_context=workflow_context,
    )
    result = await db.execute(update(WorkflowNodeRun).where(
        WorkflowNodeRun.id == node.id,
        WorkflowNodeRun.status.in_(["ready", "failed"]),
    ).values(
        status="running", source_refs=list(dict.fromkeys(source_refs)),
        started_at=_now(), finished_at=None,
    ))
    if result.rowcount != 1:
        await db.rollback()
        raise WorkflowStateError("节点状态已变化，请刷新后重试")
    skill_name = workflow_node_skill_name(_workflow_graph_node(run, node))
    db.add(WorkflowNodeMessage(
        node_run_id=node.id, role="system", content=_skill_log("发起调用 Skill", skill_name),
    ))
    await db.commit()
    asyncio.create_task(_execute_node_task(run.id, node.id))


async def _execute_node_task(
    run_id: int, node_row_id: int, conversation_context: str | None = None,
    event_queue: asyncio.Queue | None = None,
) -> None:
    async with db_session.SessionLocal() as db:
        run = await db.get(PipelineRun, run_id)
        node = await db.get(WorkflowNodeRun, node_row_id)
        if run is None or node is None or node.status != "running":
            return
        graph_node = _workflow_graph_node(run, node)
        skill_name = workflow_node_skill_name(graph_node)
        db.add(WorkflowNodeMessage(
            node_run_id=node.id, role="system", content=_skill_log("Skill 开始执行", skill_name),
        ))
        await db.commit()
        config = await model_repository.get_default(db, run.project_id)
        if config is None:
            node.status = "failed"
            node.raw_output = "未配置默认模型"
            node.finished_at = _now()
            await db.commit()
            return
        nodes = await list_workflow_nodes(db, run.id)
        prior = [item for item in nodes if item.position < node.position]
        node_name = node.node_name
        node_directory = await _node_document_directory(db, run=run, node=node)
        project = await db.get(Project, run.project_id)
        if project is None:
            raise WorkflowStateError("工作流关联的项目不存在")
        project_workspace = resolve_workspace_path(
            settings.workspace_dir,
            project_directory_for(project),
        )
        try:
            node_workspace = resolve_workspace_path(settings.workspace_dir, node_directory)
        except WorkspacePathError as exc:
            raise WorkflowStateError(str(exc)) from exc
        node_workspace.mkdir(parents=True, exist_ok=True)
        recovery_scan_dirs = await report_recovery_scan_dirs(db, run.project_id)
        recovery_scan_dirs.insert(0, node_directory)
        written_paths: list[str] = []
        tool_events: list[dict] = []
        invocation_id: str | None = None
        invocation_succeeded = False
        invocation_error: BaseException | None = None
        try:
            document_inputs = await selected_document_inputs(
                db, source_refs=list(node.source_refs or []), prior_nodes=prior,
            )
            content = build_node_input(
                source_refs=list(node.source_refs or []),
                original_content=(run.trigger_context or {}).get("material_content") or "",
                prior_reports={item.node_id: item.report_content for item in prior if item.status == "pass"},
                ordered_prior_ids=[item.node_id for item in prior if item.status == "pass"],
                document_inputs=document_inputs,
                workflow_context=run.trigger_context or {},
            )
            if conversation_context:
                content = f"{content}\n\n---\n\n## 节点对话上下文\n\n{conversation_context}"
            requirement = await db.get(Requirement, run.requirement_id)
            if requirement is None:
                raise WorkflowStateError("工作流关联的需求不存在")
            input_directory = (
                f"{requirement_directory_for(project, requirement)}/input/"
                f"{node.position + 1}-{safe_path_component(node.node_name, '节点')}"
            )
            input_workspace = resolve_workspace_path(
                settings.workspace_dir, input_directory,
            )
            input_workspace.mkdir(parents=True, exist_ok=True)
            (input_workspace / "节点输入.md").write_text(content, encoding="utf-8")
            if graph_node is None:
                raise WorkflowStateError("工作流节点配置不存在")
            material_attachment = (run.trigger_context or {}).get(
                "material_value"
            )
            if material_attachment:
                try:
                    material_attachment = (
                        resolve_workspace_path(
                            settings.workspace_dir,
                            material_attachment,
                        )
                        .relative_to(project_workspace)
                        .as_posix()
                    )
                except (WorkspacePathError, ValueError):
                    material_attachment = None
            output = ""
            business_key = f"workflow:{run.id}:node:{node.id}"
            attempt_no = await next_attempt_no(run.project_id, business_key)
            invocation_id = await start_invocation(
                SkillInvocationContext(
                    project_id=run.project_id,
                    skill_name=skill_name,
                    skill_source="project",
                    caller_type="system",
                    invocation_kind="workflow",
                    source_module="requirement_workflow",
                    requirement_id=run.requirement_id,
                    pipeline_run_id=run.id,
                    node_run_id=node.id,
                    business_key=business_key,
                    attempt_no=attempt_no,
                )
            )
            async for event in execute_workflow(
                content=content,
                nodes=[graph_node],
                edges=[],
                attachments=[material_attachment]
                if (run.trigger_context or {}).get("material_type") == "prd"
                and material_attachment else [],
                model_config=config,
                workspace=project_workspace,
                write_base=node_workspace,
                skills_dir=project_workspace / "Skills",
            ):
                if event["kind"] == "tool":
                    tool_name = event.get("tool_name", "?")
                    tool_status = event.get("tool_status", "?")
                    detail = event.get("detail") or ""
                    tool_events.append({
                        "time": _now(),
                        "name": tool_name,
                        "status": tool_status,
                        "detail": detail,
                    })
                    if tool_name == "write" and tool_status == "ok":
                        written_path = _extract_written_path(detail)
                        if written_path:
                            written_paths.append(_node_scoped_written_path(node_directory, written_path))
                    db.add(WorkflowNodeMessage(
                        node_run_id=node.id,
                        role="tool",
                        content=f"[{tool_status}] {tool_name}"
                                f"{': '+detail if detail else ''}",
                    ))
                elif event["kind"] == "node_end":
                    output = event.get("output") or ""
                elif event["kind"] == "token" and event_queue is not None:
                    await event_queue.put({
                        "kind": "token",
                        "delta": event.get("delta") or "",
                    })
                elif event["kind"] == "error":
                    raise WorkflowStateError(event.get("detail") or "节点执行失败")
            raw_skill_output = (output or "").strip()
            node.raw_output = normalize_node_output(output)
            command_echo = _looks_like_skill_command_echo(raw_skill_output)
            assistant_content = raw_skill_output if raw_skill_output and not command_echo else node.raw_output
            # 如果模型只调工具没返回文本，或只回显了 /skill 命令，尝试从最近写入的文件读取内容
            if not node.raw_output.strip() or command_echo:
                recovered = recover_written_report(
                    node_name=node_name,
                    scan_dirs=[node_directory],
                    written_paths=written_paths,
                )
                if recovered:
                    path, content = recovered
                    node.raw_output = f"（从 {path} 读取）\n\n{content}"
                    assistant_content = content
                    command_echo = False
            if command_echo:
                raise WorkflowStateError(
                    f"{skill_name} 未返回有效内容，仅返回了调用命令。请检查 skill 输出或重新执行当前节点。"
                )
            if not node.raw_output.strip():
                raise WorkflowStateError(
                    f"{skill_name} 未返回有效内容，也没有在当前节点目录写入可恢复的报告。请检查 skill 输出或重新执行当前节点。"
                )
            db.add(WorkflowNodeMessage(
                node_run_id=node.id, role="system", content=_skill_log("Skill 返回结果", skill_name),
            ))
            db.add(WorkflowNodeMessage(
                node_run_id=node.id,
                role="assistant",
                content=assistant_content,
            ))
            await persist_written_report_documents(
                db, node=node, written_paths=written_paths,
            )
            node.status = "review"
            invocation_succeeded = True
        except Exception as exc:
            invocation_succeeded = False
            invocation_error = exc
            error_text = str(exc)
            analysis = build_skill_failure_analysis(
                run=run,
                node=node,
                error_text=error_text,
                tool_events=tool_events,
                written_paths=written_paths,
            )
            node.status = "failed"
            node.raw_output = analysis
            node.report_content = ""
            node.accepted_message_id = None
            db.add(WorkflowNodeMessage(
                node_run_id=node.id,
                role="system",
                content=f"{_skill_log('Skill 执行报错', skill_name)}，已标记为执行失败：{error_text}",
            ))
            db.add(WorkflowNodeMessage(
                node_run_id=node.id,
                role="assistant",
                content=analysis,
            ))
            await persist_written_report_documents(
                db, node=node, written_paths=written_paths,
            )
        node.finished_at = _now()
        await db.commit()
        if invocation_id is not None:
            if invocation_succeeded:
                await finish_success(invocation_id)
            else:
                await finish_failure(
                    invocation_id,
                    invocation_error or RuntimeError("节点执行失败"),
                )
        if event_queue is not None:
            await db.refresh(node)
            await event_queue.put({
                "kind": "done",
                "node_status": node.status,
                "messages": await list_node_messages(db, node),
            })


async def _execute_node_task_with_events(
    run_id: int,
    node_row_id: int,
    conversation_context: str,
    event_queue: asyncio.Queue,
) -> None:
    try:
        await _execute_node_task(
            run_id,
            node_row_id,
            conversation_context,
            event_queue,
        )
    except Exception as exc:
        await event_queue.put({
            "kind": "error",
            "detail": str(exc) or "节点对话生成失败，请重试",
            "retryable": True,
        })
    finally:
        await event_queue.put({"kind": "terminal"})


async def save_report(db: AsyncSession, node: WorkflowNodeRun, content: str) -> None:
    if node.status != "review":
        raise WorkflowStateError("只有待审核报告可以编辑")
    if node.accepted_message_id is None and not _has_legacy_report(node):
        raise WorkflowStateError("请先采纳一条节点回复")
    if not content.strip():
        raise WorkflowStateError("报告内容不能为空")
    node.report_content = content.strip()
    run = await db.get(PipelineRun, node.run_id)
    if run is None:
        raise WorkflowStateError("工作流不存在")
    await persist_report_document(db, run=run, node=node)
    await db.commit()


def _has_legacy_report(node: WorkflowNodeRun) -> bool:
    return bool(node.report_content.strip()) and not node.accepted_message_id


async def send_node_message(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun, content: str,
    stream: bool = False,
) -> asyncio.Queue | None:
    if run.workflow_status != "running" or node.status != "review":
        raise WorkflowStateError("当前节点状态不允许继续对话")
    text = content.strip()
    if not text:
        raise WorkflowStateError("对话内容不能为空")
    skill_name = workflow_node_skill_name(_workflow_graph_node(run, node))
    db.add(WorkflowNodeMessage(node_run_id=node.id, role="user", content=text))
    db.add(WorkflowNodeMessage(
        node_run_id=node.id, role="system", content=_skill_log("发起调用 Skill", skill_name),
    ))
    node.status = "running"
    node.finished_at = None
    await db.commit()
    messages = await list_node_messages(db, node)
    context = "\n\n".join(
        f"{'用户' if message['role'] == 'user' else '助手'}：{message['content']}"
        for message in messages
        if message["role"] != "system" and not _message_is_invalid_command_echo(message)
    )
    if stream:
        event_queue: asyncio.Queue = asyncio.Queue()
        asyncio.create_task(_execute_node_task_with_events(
            run.id, node.id, context, event_queue,
        ))
        return event_queue
    asyncio.create_task(_execute_node_task(run.id, node.id, context))
    return None


async def accept_node_message(
    db: AsyncSession, *, node: WorkflowNodeRun, message_id: int,
) -> None:
    if node.status != "review":
        raise WorkflowStateError("只有待审核节点可以采纳回复")
    message = await db.get(WorkflowNodeMessage, message_id)
    if message is None or message.node_run_id != node.id or message.role != "assistant":
        raise WorkflowStateError("待采纳的节点回复不存在")
    if not message.content.strip():
        raise WorkflowStateError("待采纳的节点回复不能为空")
    node.report_content = normalize_node_output(message.content)
    node.accepted_message_id = message.id
    run = await db.get(PipelineRun, node.run_id)
    if run is None:
        raise WorkflowStateError("工作流不存在")
    await persist_report_document(db, run=run, node=node)
    await db.commit()


async def regenerate_node_message(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
    message_id: int,
) -> None:
    if run.workflow_status != "running" or node.status != "review":
        raise WorkflowStateError("只有待审核节点的助手回复可以重新生成")
    message = await db.get(WorkflowNodeMessage, message_id)
    if (
        message is None
        or message.node_run_id != node.id
        or node.run_id != run.id
        or message.role != "assistant"
    ):
        raise WorkflowStateError("待重新生成的助手回复不存在")

    db.add(WorkflowNodeMessage(
        node_run_id=node.id, role="user", content="重新生成当前报告",
    ))

    result = await db.execute(select(WorkflowNodeMessage).where(
        WorkflowNodeMessage.node_run_id == node.id
    ).order_by(WorkflowNodeMessage.id))
    messages = list(result.scalars().all())
    conversation = "\n\n".join(
        f"{'用户' if item.role == 'user' else '助手'}：{item.content}"
        for item in messages
        if item.role != "system"
        and not (item.role == "assistant" and _looks_like_skill_command_echo(item.content))
    )
    context = (
        f"{conversation}\n\n"
        f"## 指定的助手回复\n\n{message.content}\n\n"
        "请基于指定的助手回复重新生成一份完整候选报告。"
        "保留正确内容，修正表达和结构，不要覆盖历史回复。"
    )
    transition = await db.execute(update(WorkflowNodeRun).where(
        WorkflowNodeRun.id == node.id,
        WorkflowNodeRun.run_id == run.id,
        WorkflowNodeRun.status == "review",
    ).values(status="running", finished_at=None))
    if transition.rowcount != 1:
        await db.rollback()
        raise WorkflowStateError("节点状态已变化，请刷新后重试")
    skill_name = workflow_node_skill_name(_workflow_graph_node(run, node))
    db.add(WorkflowNodeMessage(
        node_run_id=node.id, role="system", content=_skill_log("发起调用 Skill", skill_name),
    ))
    await db.commit()
    asyncio.create_task(_execute_node_task(run.id, node.id, context))


async def regenerate_node(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> None:
    if run.workflow_status != "running" or node.status != "review":
        raise WorkflowStateError("只有待审核节点可以重新生成")
    source_refs = list(node.source_refs or [])
    if not source_refs:
        raise WorkflowStateError("当前节点没有可复用的数据来源")
    result = await db.execute(update(WorkflowNodeRun).where(
        WorkflowNodeRun.id == node.id,
        WorkflowNodeRun.status == "review",
    ).values(
        status="running",
        raw_output="",
        report_content="",
        started_at=_now(),
        finished_at=None,
    ))
    if result.rowcount != 1:
        await db.rollback()
        raise WorkflowStateError("节点状态已变化，请刷新后重试")
    await db.commit()
    asyncio.create_task(_execute_node_task(run.id, node.id))


async def approve_node(
    db: AsyncSession, *, run: PipelineRun, node: WorkflowNodeRun,
) -> None:
    if node.status == "pass":
        return
    if (
        node.status != "review"
        or not node.report_content.strip()
        or (node.accepted_message_id is None and not _has_legacy_report(node))
    ):
        raise WorkflowStateError("当前节点报告不能通过")
    nodes = await list_workflow_nodes(db, run.id)
    node.status = "pass"
    node.approved_at = _now()
    await persist_adopted_testcase_document(db, run=run, node=node)
    testcase_analysis_content = build_testcase_adoption_analysis_markdown(node.report_content)
    if testcase_analysis_content and is_testcase_generation_node_name(node.node_name):
        node.report_content = testcase_analysis_content
        await persist_report_document(db, run=run, node=node)
        await persist_testcase_adoption_analysis_document(db, run=run, node=node)
    next_node = next((item for item in nodes if item.position == node.position + 1), None)
    if next_node:
        next_node.status = "ready"
    else:
        run.workflow_status = "ready_to_archive"
        run.status = "done"
        run.finished_at = _now()
    await db.commit()


async def archive_run(
    db: AsyncSession, *, run: PipelineRun, requirement: Requirement,
    project: Project, user: User,
    complete_requirement: bool,
) -> None:
    if run.workflow_status == "archived":
        return
    if run.workflow_status != "ready_to_archive":
        raise WorkflowStateError("全部节点通过后才能归档")
    run_id = run.id
    project_id = project.id
    requirement_id = requirement.id
    user_id = user.id
    lock = _PROJECT_ARCHIVE_LOCKS.setdefault(project_id, asyncio.Lock())
    if lock.locked():
        raise WorkflowStateError("项目正在归档")
    await lock.acquire()
    try:
        # End the request's read transaction before reloading under the lock.
        # This avoids an old MySQL/InnoDB REPEATABLE READ snapshot triggering
        # a duplicate push after an earlier archive has already committed.
        await db.rollback()
        run = await db.get(PipelineRun, run_id, populate_existing=True)
        project = await db.get(Project, project_id, populate_existing=True)
        requirement = await db.get(
            Requirement, requirement_id, populate_existing=True
        )
        user = await db.get(User, user_id, populate_existing=True)
        if run is None or project is None or requirement is None or user is None:
            raise WorkflowStateError("归档对象已发生变化，请刷新后重试")
        if run.workflow_status == "archived":
            return
        if run.workflow_status != "ready_to_archive":
            raise WorkflowStateError("全部节点通过后才能归档")
        if not (
            project.source == "teamcycle"
            and project.external_project_id
            and requirement.source == "teamcycle"
            and requirement.external_project_id == project.external_project_id
            and requirement.external_requirement_id
        ):
            raise WorkflowStateError("仅 TeamCycle 项目需求支持 Git 归档")
        if not project.git_repository_url:
            raise WorkflowStateError("请先去项目 Git 配置仓库地址")
        base_branch = project.git_base_branch or "main"
        token = await user_git_credentials.get_plaintext_for_user(db, user.id)
        if not token:
            raise WorkflowStateError("请先在个人中心配置 Git Token")
        config = await model_repository.get_default(db, project.id)
        if config is None:
            raise WorkflowStateError("请先去模型管理配置模型")

        previous_result = await db.execute(
            select(
                PipelineRun.archive_git_branch,
                PipelineRun.archive_git_commit_sha,
            ).where(
                PipelineRun.project_id == project.id,
                PipelineRun.id != run.id,
                PipelineRun.workflow_status == "archived",
                PipelineRun.archive_git_branch.is_not(None),
                PipelineRun.archive_git_commit_sha.is_not(None),
                PipelineRun.archive_git_repository_url
                == project.git_repository_url,
                PipelineRun.archive_git_base_branch == base_branch,
            ).order_by(
                PipelineRun.archived_at.desc(),
                PipelineRun.id.desc(),
            ).limit(1)
        )
        previous_row = previous_result.first()
        previous_archive = (
            (previous_row[0], previous_row[1])
            if previous_row is not None
            else None
        )
        nodes = await list_workflow_nodes(db, run.id)
        model_context = {
            "project": {
                "id": project.external_project_id,
                "name": project.name,
            },
            "requirement": {
                "id": requirement.external_requirement_id,
                "title": requirement.title,
            },
            "run": {
                "id": run.id,
                "nodes": [
                    {
                        "name": node.node_name,
                        "status": node.status,
                    }
                    for node in nodes
                ],
            },
        }
        result = await archive_project_workspace(
            repository_url=project.git_repository_url,
            base_branch=base_branch,
            token=token,
            external_project_id=project.external_project_id,
            requirement_id=requirement.external_requirement_id,
            workspace_root=settings.workspace_dir,
            model_client=get_client(config),
            model_context=model_context,
            previous_archive=previous_archive,
        )

        run.archive_git_branch = result.branch
        run.archive_git_commit_sha = result.commit_sha
        run.archive_git_repository_url = project.git_repository_url
        run.archive_git_base_branch = base_branch
        run.workflow_status = "archived"
        run.archived_at = _now()
        if complete_requirement:
            requirement.status = "已完成"
        commit_task = asyncio.create_task(db.commit())
        try:
            await asyncio.shield(commit_task)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(commit_task)
            except Exception as exc:
                try:
                    await db.rollback()
                except Exception:
                    pass
                raise WorkflowStateError(
                    "Git 已推送，但归档状态保存失败，请联系管理员"
                ) from exc
            raise
        except Exception as exc:
            try:
                await db.rollback()
            except Exception:
                pass
            raise WorkflowStateError(
                "Git 已推送，但归档状态保存失败，请联系管理员"
            ) from exc
    finally:
        lock.release()
        if _PROJECT_ARCHIVE_LOCKS.get(project_id) is lock:
            _PROJECT_ARCHIVE_LOCKS.pop(project_id, None)


async def serialize_workflow_run(db: AsyncSession, run: PipelineRun) -> dict:
    nodes = await list_workflow_nodes(db, run.id)
    graph_names = {
        graph_node["id"]: workflow_node_name(graph_node)
        for graph_node in (run.graph_snapshot or {}).get("nodes", [])
        if isinstance(graph_node, dict) and graph_node.get("id")
        and graph_node.get("type") not in {"start", "end"}
    }
    has_started_node = any(node.started_at is not None for node in nodes)
    start_status = "pass" if (
        has_started_node or run.workflow_status in {"ready_to_archive", "archived"}
    ) else "ready"
    end_status = (
        "pass" if run.workflow_status == "archived"
        else "ready" if run.workflow_status == "ready_to_archive"
        else "locked"
    )
    result_nodes = [{
        "id": None,
        "node_id": "__start__",
        "node_name": "开始",
        "node_type": "start",
        "position": -1,
        "status": start_status,
        "source_refs": [],
        "raw_output": "",
        "report_content": "",
        "available_sources": [],
        "started_at": None,
        "finished_at": None,
        "approved_at": None,
    }]
    for node in nodes:
        prior_sources = []
        for item in nodes:
            if item.position >= node.position or item.status != "pass":
                continue
            documents = [
                {**document, "ref": f"document:{document['id']}"}
                for document in await list_node_documents(db, run=run, node=item)
                if document.get("id") is not None
            ]
            prior_sources.append({
                "ref": item.node_id,
                "label": graph_names.get(item.node_id, item.node_name),
                "documents": documents,
            })
        material_value = (run.trigger_context or {}).get("material_value") or ""
        original_filename = Path(material_value).name if material_value else "原始需求内容"
        result_nodes.append({
            "id": node.id,
            "node_id": node.node_id,
            "node_name": graph_names.get(node.node_id, node.node_name),
            "node_type": node.node_type,
            "position": node.position,
            "status": node.status,
            "source_refs": list(node.source_refs or []),
            "raw_output": node.raw_output,
            "report_content": node.report_content,
            "available_sources": [{
                "ref": "original", "label": "原始文件",
                "documents": [{"filename": original_filename}],
            }, *prior_sources],
            "started_at": node.started_at,
            "finished_at": node.finished_at,
            "approved_at": node.approved_at,
            "accepted_message_id": node.accepted_message_id,
        })
    result_nodes.append({
        "id": None,
        "node_id": "__end__",
        "node_name": "结束",
        "node_type": "end",
        "position": len(nodes),
        "status": end_status,
        "source_refs": [],
        "raw_output": "",
        "report_content": "",
        "available_sources": [],
        "started_at": None,
        "finished_at": run.archived_at if run.workflow_status == "archived" else None,
        "approved_at": None,
    })
    return {
        "id": run.id,
        "project_id": run.project_id,
        "requirement_id": run.requirement_id,
        "pipeline_id": run.pipeline_id,
        "status": run.workflow_status,
        "graph_snapshot": run.graph_snapshot or {},
        "archived_at": run.archived_at,
        "git_branch": run.archive_git_branch,
        "git_commit_sha": run.archive_git_commit_sha,
        "nodes": result_nodes,
    }
