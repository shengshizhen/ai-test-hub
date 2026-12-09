from __future__ import annotations

import base64
import html
import json
import mimetypes
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AutomationUiElement, AutomationUiPageImport, ModelConfig
from app.db import session as db_session
from app.modules.automation.services import ui_artifacts
from app.modules.automation.services import ui_skills
from app.modules.automation.services.ui_skills import UI_SKILLS_DIR, UiSkillError
from app.modules.automation.services.ui_element_semantics import normalize_element_semantics
from app.modules.automation.services.ui_locator_ranking import normalize_locator_candidates, select_primary_locator
from app.services.provider import ProviderError, get_client
from app.services.skill_usage_service import SkillInvocationContext


ACTIONABLE_TAGS = {"input", "textarea", "select", "button", "a"}


def score_element(
    item: dict[str, Any],
    selector: str,
    selector_type: str,
    selector_counts: dict[str, int] | None = None,
    screenshot_available: bool = False,
    selected_locator: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any], str]:
    """Score locator quality before an imported element enters the library."""
    counts = selector_counts or {}
    details: dict[str, Any] = {"points": [], "penalties": [], "selector": selector}
    score = 0
    recommended = item.get("recommendedLocator") or {}
    runtime = recommended.get("runtime") if isinstance(recommended, dict) else {}
    has_selected_validation = selected_locator is not None and any(
        selected_locator.get(key) is not None
        for key in ("match_count", "visible", "unique")
    )
    if has_selected_validation:
        validation = {
            "matchCount": selected_locator.get("match_count"),
            "isVisible": selected_locator.get("visible"),
            "realTimeChecked": selected_locator.get("runtime_verified"),
            "isUnique": selected_locator.get("unique"),
        }
    else:
        validation = item.get("validation") or runtime or {}
    raw_match_count = validation.get("matchCount")
    if raw_match_count is None:
        raw_match_count = item.get("matchCount")
    if raw_match_count is None:
        raw_match_count = counts.get(selector, 1)
    match_count = int(raw_match_count)
    if match_count == 1:
        score += 25
        details["points"].append("selector_unique:+25")
    elif match_count == 0:
        score -= 50
        details["penalties"].append("selector_not_found:-50")
    else:
        score -= 40
        details["penalties"].append(f"selector_multiple({match_count}):-40")

    lowered = selector.lower()
    if any(token in lowered for token in ("data-testid", "data-test", "aria-label", "placeholder", "[name=")):
        score += 25
        details["points"].append("stable_attribute:+25")
    elif re.match(r"^#[a-z][a-z0-9_-]*$", selector, re.I) and not re.search(r"(\d{3,}|[a-f0-9]{8,})", selector, re.I):
        score += 23
        details["points"].append("static_id:+23")
    elif selector_type == "text" or (item.get("text") and item.get("tag") in {"button", "a"}):
        score += 18
        details["points"].append("semantic_text:+18")
    elif selector_type == "xpath":
        score += 6
        details["points"].append("xpath:+6")
    else:
        score += 10
        details["points"].append("generic_locator:+10")

    semantic = sum(bool(item.get(key)) for key in ("tag", "name", "text", "role"))
    semantic_points = 15 if item.get("tag") and item.get("name") else min(15, semantic * 4)
    score += semantic_points
    details["points"].append(f"dom_semantics:+{semantic_points}")
    if validation.get("isVisible", item.get("visible", True)):
        score += 10
        details["points"].append("visible:+10")
    else:
        score -= 15
        details["penalties"].append("not_visible:-15")
    strong_selector = selector.startswith("#") or any(token in lowered for token in ("data-testid", "data-test", "aria-label", "placeholder", "[name="))
    if validation.get("checked") or validation.get("realTimeChecked") or item.get("isUnique") is True or (match_count == 1 and strong_selector):
        score += 10
        details["points"].append("runtime_verified:+10")
    if screenshot_available and item.get("visualMatch", item.get("visual_match", False)):
        score += 15
        details["points"].append("screenshot_dom_match:+15")
    if selector_type == "xpath" and selector.startswith("/html"):
        score -= 25
        details["penalties"].append("fragile_xpath:-25")
    elif len(selector) > 120:
        score -= 20
        details["penalties"].append("long_selector:-20")
    if re.search(r"(?:id|data-[^=]+)=?[\"']?[a-z_-]*\d{3,}[\"']?", selector, re.I):
        score -= 25
        details["penalties"].append("dynamic_id:-25")
    if len(re.findall(r"nth-child|:nth-of-type|\.nth\(", selector)) >= 2:
        score -= 15
        details["penalties"].append("many_nth:-15")
    score = max(0, min(100, score))
    status = "accepted" if score >= 80 else "pending_review" if score >= 60 else "rejected"
    details.update({"score": score, "review_status": status, "match_count": match_count})
    return score, details, status


def _safe_name(value: str, fallback: str = "page") -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", value or "").strip("_").lower()
    return value or fallback


def _selector_type(selector: str) -> str:
    if selector.startswith("//") or selector.startswith("xpath="):
        return "xpath"
    if selector.startswith("text=") or selector.startswith('text="'):
        return "text"
    return "css"


def _locator_info(item: dict[str, Any]) -> tuple[str, str]:
    locator = item.get("recommendedLocator") or item.get("selector") or ""
    if isinstance(locator, dict):
        selector = str(locator.get("value") or locator.get("selector") or "")
        selector_type = str(locator.get("strategy") or item.get("selector_type") or "css")
    else:
        selector = str(locator)
        selector_type = str(item.get("selector_type") or _selector_type(selector))
    return selector, selector_type[:32]


def _best_selector(tag: str, attrs: dict[str, str], text: str) -> str:
    if attrs.get("data-testid"):
        return f'[data-testid="{html.escape(attrs["data-testid"], quote=True)}"]'
    if attrs.get("id"):
        return f"#{attrs['id']}"
    if attrs.get("name"):
        return f'[{tag == "input" and "name" or "name"}="{html.escape(attrs["name"], quote=True)}"]'
    if attrs.get("placeholder"):
        return f'[placeholder="{html.escape(attrs["placeholder"], quote=True)}"]'
    if text and tag in {"button", "a"}:
        return f'text="{html.escape(text[:50], quote=True)}"'
    class_name = attrs.get("class", "")
    if class_name:
        classes = ".".join(part for part in re.split(r"\s+", class_name.strip()) if part)
        if classes:
            return f"{tag}.{classes}"
    return tag


def _infer_action(tag: str, attrs: dict[str, str]) -> str:
    input_type = (attrs.get("type") or "").lower()
    if tag in {"input", "textarea"} and input_type not in {"button", "submit", "checkbox", "radio"}:
        return "fill"
    if tag == "select":
        return "selectOption"
    if input_type in {"checkbox", "radio"}:
        return "check"
    return "click"


def _display_name(tag: str, attrs: dict[str, str], text: str) -> str:
    for key in ("aria-label", "placeholder", "name", "id", "value", "title"):
        if attrs.get(key):
            return attrs[key][:80]
    if text:
        return text[:80]
    return f"{tag}元素"


class HtmlElementParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict[str, Any]] = []
        self._stack: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {key.lower(): value or "" for key, value in attrs}
        index = -1
        if tag in ACTIONABLE_TAGS:
            index = len(self.elements)
            self.elements.append({"tag": tag, "attrs": attr_map, "text": ""})
        self._stack.append(index)

    def handle_endtag(self, _tag: str) -> None:
        if self._stack:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        text = re.sub(r"\s+", " ", data or "").strip()
        if not text:
            return
        for index in reversed(self._stack):
            if index >= 0:
                current = self.elements[index]
                current["text"] = (current.get("text", "") + " " + text).strip()[:200]
                break


def extract_elements_from_html(html_text: str, page_name: str, page_url: str = "") -> dict[str, Any]:
    parser = HtmlElementParser()
    parser.feed(html_text)
    testable = []
    for index, raw in enumerate(parser.elements, start=1):
        tag = raw["tag"]
        attrs = raw["attrs"]
        text = raw.get("text", "")
        selector = _best_selector(tag, attrs, text)
        action = _infer_action(tag, attrs)
        display_name = _display_name(tag, attrs, text)
        testable.append(
            {
                "index": index,
                "name": display_name,
                "tag": tag,
                "text": text,
                "type": attrs.get("type", ""),
                "id": attrs.get("id", ""),
                "className": attrs.get("class", ""),
                "placeholder": attrs.get("placeholder", ""),
                "recommendedLocator": selector,
                "allLocators": [selector],
                "isUnique": True,
                "matchCount": 1,
                "action": action,
                "actionDescription": "输入文本" if action == "fill" else "点击元素",
            }
        )
    return {
        "schemaVersion": "1.0.0",
        "source": {"url": page_url, "title": page_name},
        "pageInfo": {"pageType": _safe_name(page_name), "purpose": page_name, "capabilities": []},
        "analysis": {"url": page_url, "title": page_name},
        "elements": testable,
        "testableElements": testable,
        "summary": {
            "elementCount": len(testable),
            "testableElementCount": len(testable),
            "actions": {action: sum(1 for item in testable if item["action"] == action) for action in {item["action"] for item in testable}},
        },
        "metadata": {
            "skill": "web-page-extractor",
            "skill_script": str(UI_SKILLS_DIR / "web-page-extractor" / "scripts" / "extract_elements.mjs"),
            "extractor": "backend_html_import_adapter",
        },
    }


def _model_json(content: str) -> Any:
    text = str(content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _screenshot_content_block(screenshot_path: Path, provider: str) -> dict[str, Any]:
    mime = mimetypes.guess_type(str(screenshot_path))[0] or "image/png"
    encoded = base64.b64encode(screenshot_path.read_bytes()).decode("ascii")
    if provider == "anthropic":
        return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": encoded}}
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}}


async def _ai_enrich_elements(
    db: AsyncSession,
    project_id: int,
    page_name: str,
    elements: list[dict[str, Any]],
    screenshot_path: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    result = await db.execute(
        select(ModelConfig)
        .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
        .order_by(ModelConfig.id.desc())
    )
    config = result.scalars().first()
    screenshot_available = bool(screenshot_path and screenshot_path.is_file())
    if config is None or not elements:
        return elements, {
            "used": False,
            "reason": "no_default_model" if config is None else "no_elements",
            "vision_used": False,
            "screenshot_available": screenshot_available,
            "visual_findings": [],
        }

    candidates = []
    for fallback_index, item in enumerate(elements[:100], start=1):
        candidate = dict(item)
        candidate["index"] = int(candidate.get("index") or fallback_index)
        candidates.append(candidate)
    prompt = (
        "你是 UI 自动化页面元素融合分析助手。候选元素由 web-page-extractor Skill 从 DOM 提取，"
        "截图用于确认可见文本、布局区域和实际用途。请勿生成或修改 selector，只能通过 index 匹配候选元素。"
        "请只返回 JSON，格式为 {\"elements\":[{\"index\":1,\"name\":\"中文名称\","
        "\"description\":\"用途\",\"section\":\"页面区域\",\"visible\":true,\"confidence\":0.9}],"
        "\"visual_findings\":[{\"name\":\"截图可见文本\",\"section\":\"区域\","
        "\"reason\":\"未匹配 DOM 候选的原因\"}]}。visual_findings 仅记录截图可见但无法匹配候选索引的内容。\n"
        f"页面：{page_name}\nDOM 候选：{json.dumps(candidates, ensure_ascii=False)}"
    )
    message_content: Any = prompt
    if screenshot_available:
        message_content = [
            {"type": "text", "text": prompt},
            _screenshot_content_block(screenshot_path, str(config.provider or "openai")),
        ]
    try:
        client = get_client(config)
        fallback = ""
        try:
            content = await client.complete([{"role": "user", "content": message_content}], max_tokens=3000)
        except ProviderError:
            if not screenshot_available:
                raise
            content = await client.complete([{"role": "user", "content": prompt}], max_tokens=3000)
            fallback = "text_only"
        payload = _model_json(content)
        if isinstance(payload, list):
            ai_elements = payload
            visual_findings: list[dict[str, Any]] = []
        elif isinstance(payload, dict):
            ai_elements = payload.get("elements") or []
            visual_findings = [item for item in payload.get("visual_findings") or [] if isinstance(item, dict)][:50]
        else:
            raise ValueError("AI result must be a JSON object or array")
        if not isinstance(ai_elements, list):
            raise ValueError("AI elements result is not a list")

        indexed = {int(item.get("index")): item for item in ai_elements if isinstance(item, dict) and str(item.get("index") or "").isdigit()}
        matched_count = 0
        for fallback_index, item in enumerate(elements, start=1):
            source_index = int(item.get("index") or fallback_index)
            ai_item = indexed.get(source_index)
            if ai_item is None and not indexed and fallback_index <= len(ai_elements):
                candidate = ai_elements[fallback_index - 1]
                ai_item = candidate if isinstance(candidate, dict) else None
            if not ai_item:
                continue
            item["name"] = str(ai_item.get("name") or item.get("name") or "")
            item["description"] = str(ai_item.get("description") or item.get("description") or "")
            item["section"] = str(ai_item.get("section") or item.get("section") or "")
            item["visible"] = bool(ai_item.get("visible", item.get("visible", True)))
            try:
                item["visualConfidence"] = max(0.0, min(1.0, float(ai_item.get("confidence", 0))))
            except (TypeError, ValueError):
                item["visualConfidence"] = 0.0
            matched_count += 1
        return elements, {
            "used": True,
            "model": config.model,
            "vision_used": screenshot_available and not fallback,
            "screenshot_available": screenshot_available,
            "fallback": fallback,
            "matched_count": matched_count,
            "visual_findings": visual_findings,
        }
    except (ProviderError, json.JSONDecodeError, TypeError, ValueError, OSError):
        return elements, {
            "used": False,
            "reason": "model_parse_failed",
            "model": config.model,
            "vision_used": False,
            "screenshot_available": screenshot_available,
            "visual_findings": [],
        }


def _import_dir(project_id: int, import_id: int, page_name: str) -> Path:
    return ui_artifacts.automation_workspace() / "element-imports" / f"project_{project_id}" / f"{import_id}_{_safe_name(page_name)}"


def _page_source_dir(project_id: int, import_id: int, page_name: str) -> Path:
    return ui_artifacts.automation_workspace() / "page-sources" / f"project_{project_id}" / _safe_name(page_name) / f"import_{import_id}"


def save_import_html_file(
    project_id: int,
    import_id: int,
    page_name: str,
    page_url: str,
    file_name: str,
    content: bytes,
) -> Path:
    target_dir = _page_source_dir(project_id, import_id, page_name)
    target_dir.mkdir(parents=True, exist_ok=True)
    html_path = target_dir / Path(file_name or "page.html").name
    html_path.write_bytes(content)
    manifest = {
        "project_id": project_id,
        "import_id": import_id,
        "page_name": page_name,
        "page_url": page_url or "",
        "html_file_path": str(html_path),
        "original_file_name": Path(file_name or "page.html").name,
    }
    (target_dir / "source-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return html_path


def save_import_screenshot_file(html_path: Path, file_name: str, content: bytes) -> Path:
    suffix = Path(file_name or "page-screenshot.png").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("页面截图仅支持 PNG、JPG、JPEG、WebP 格式")
    if not content:
        raise ValueError("页面截图内容为空")
    if len(content) > 15 * 1024 * 1024:
        raise ValueError("页面截图不能超过 15MB")
    normalized_suffix = ".jpg" if suffix == ".jpeg" else suffix
    screenshot_path = html_path.parent / f"page-screenshot{normalized_suffix}"
    screenshot_path.write_bytes(content)
    manifest_path = html_path.parent / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update({"screenshot_path": str(screenshot_path), "screenshot_file_name": Path(file_name).name})
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return screenshot_path


def save_captured_page(
    project_id: int,
    import_id: int,
    page_name: str,
    page_url: str,
    html: str,
    screenshot: bytes,
) -> tuple[Path, Path]:
    html_path = save_import_html_file(
        project_id, import_id, page_name, page_url, "captured-page.html", html.encode("utf-8")
    )
    screenshot_path = html_path.parent / "page-screenshot.png"
    screenshot_path.write_bytes(screenshot)
    manifest_path = html_path.parent / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update({"capture_mode": "url", "screenshot_path": str(screenshot_path)})
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return html_path, screenshot_path


def _elements_dir(project_id: int) -> Path:
    return ui_artifacts.automation_workspace() / "elements" / f"project_{project_id}"


def _element_payload(element: AutomationUiElement) -> dict[str, Any]:
    return {
        "id": element.id,
        "project_id": element.project_id,
        "import_id": element.import_id,
        "name": element.name,
        "page_name": element.page_name or "",
        "page_url": element.page_url or "",
        "selector": element.selector,
        "selector_type": element.selector_type,
        "description": element.description or "",
        "source_kind": element.source_kind or "manual",
        "artifact_path": element.artifact_path or "",
        "confidence_score": element.confidence_score if element.confidence_score is not None else 100,
        "confidence_details": element.confidence_details or {},
        "review_status": element.review_status or "accepted",
    }


def _markdown_document(page_name: str, result: dict[str, Any], elements: list[AutomationUiElement]) -> str:
    lines = [
        f"# UI 元素解析结果 - {page_name}",
        "",
        f"- Skill: `web-page-extractor`",
        f"- 元素数量: {len(elements)}",
        "",
        "| 元素名称 | 页面 | 选择器类型 | 选择器值 | 描述 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for element in elements:
        lines.append(
            f"| {element.name} | {element.page_name or '-'} | {element.selector_type} | `{element.selector}` | {element.description or '-'} |"
        )
    visual_findings = result.get("visualFindings") or []
    if visual_findings:
        lines.extend(["", "## 截图可见但未匹配 DOM 的内容", "", "| 名称 | 页面区域 | 说明 |", "| --- | --- | --- |"])
        for finding in visual_findings:
            lines.append(
                f"| {finding.get('name') or '-'} | {finding.get('section') or '-'} | {finding.get('reason') or '-'} |"
            )
    lines.extend(["", "## 原始摘要", "", "```json", json.dumps(result.get("summary") or {}, ensure_ascii=False, indent=2), "```", ""])
    lines.extend(["", "## Extractor JSON", "", "```json", json.dumps(result, ensure_ascii=False, indent=2), "```", ""])
    return "\n".join(lines)


async def sync_project_elements_file(db: AsyncSession, project_id: int) -> Path:
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.project_id == project_id, AutomationUiElement.review_status == "accepted")
        .order_by(AutomationUiElement.id.asc())
    )
    elements = result.scalars().all()
    root = _elements_dir(project_id)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "elements.json"
    path.write_text(json.dumps([_element_payload(item) for item in elements], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


async def sync_import_files(db: AsyncSession, import_id: int) -> None:
    task = await db.get(AutomationUiPageImport, import_id)
    if task is None:
        return
    result = await db.execute(
        select(AutomationUiElement)
        .where(AutomationUiElement.import_id == import_id)
        .order_by(AutomationUiElement.id.asc())
    )
    elements = result.scalars().all()
    payload = {
        "schemaVersion": "1.0.0",
        "source": {"url": task.page_url or "", "title": task.page_name},
        "pageInfo": {"pageType": _safe_name(task.page_name), "purpose": task.page_name, "capabilities": []},
        "testableElements": [
            {
                "name": element.name,
                "page": element.page_name,
                "recommendedLocator": element.selector,
                "action": "fill" if element.selector_type in {"input", "textarea"} else "click",
                "description": element.description or "",
            }
            for element in elements
        ],
        "summary": {"elementCount": len(elements), "testableElementCount": len(elements)},
        "metadata": {"skill": "web-page-extractor", "import_id": import_id},
    }
    if task.extracted_json_path:
        Path(task.extracted_json_path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if task.extracted_md_path:
        Path(task.extracted_md_path).write_text(_markdown_document(task.page_name, payload, elements), encoding="utf-8")


async def process_ui_element_import(import_id: int, project_id: int) -> None:
    async with db_session.SessionLocal() as db:
        task = await db.get(AutomationUiPageImport, import_id)
        if task is None or task.project_id != project_id:
            return
        try:
            task.status = "running"
            await db.commit()

            html_path = Path(task.html_file_path)
            target_dir = _import_dir(project_id, import_id, task.page_name)
            target_dir.mkdir(parents=True, exist_ok=True)
            try:
                extracted = await ui_skills.extract_web_page_from_html_tracked(
                    SkillInvocationContext(
                        project_id=project_id,
                        skill_name="web-page-extractor",
                        skill_source="automation",
                        caller_type="system",
                        invocation_kind="internal",
                        source_module="ui_automation",
                        business_key=f"ui_import:{import_id}",
                        metadata={"import_id": import_id},
                    ),
                    html_path,
                    page_name=task.page_name,
                    page_url=task.page_url or "",
                    output_dir=target_dir,
                )
            except UiSkillError as exc:
                html_text = html_path.read_text(encoding="utf-8-sig", errors="ignore")
                extracted = extract_elements_from_html(html_text, task.page_name, task.page_url or "")
                extracted.setdefault("metadata", {})["skill_error"] = {
                    "message": str(exc),
                    "stderr": exc.stderr,
                }
            screenshot_path = Path(task.screenshot_path) if task.screenshot_path else None
            enriched_items, ai_info = await _ai_enrich_elements(
                db,
                project_id,
                task.page_name,
                list(extracted.get("testableElements") or []),
                screenshot_path=screenshot_path,
            )
            normalized_items = [normalize_element_semantics(item) for item in enriched_items]
            extracted["testableElements"] = normalized_items
            extracted["elements"] = normalized_items
            extracted["visualFindings"] = ai_info.get("visual_findings") or []
            extracted.setdefault("metadata", {})["ai"] = ai_info

            artifacts = extracted.get("artifacts") or {}
            json_path = Path(artifacts.get("json") or target_dir / "extracted-elements.json")
            md_path = Path(artifacts.get("markdown") or target_dir / "extracted-elements.md")

            elements = []
            imported_items = list(extracted.get("testableElements") or [])
            selected_items: list[dict[str, Any]] = []
            used_selectors: set[str] = set()
            for item in imported_items:
                fallback_selector, fallback_type = _locator_info(item)
                locator_candidates = normalize_locator_candidates(
                    list(item.get("locatorCandidates") or []),
                    primary_value=fallback_selector,
                    primary_strategy=fallback_type,
                    source_kind="imported",
                )
                primary_locator = select_primary_locator(
                    locator_candidates,
                    source_kind="imported",
                    exclude_values=used_selectors,
                )
                selector = str(primary_locator.get("value") or fallback_selector)
                selector_type = str(primary_locator.get("strategy") or fallback_type)
                if not selector:
                    continue
                selected_items.append({
                    "item": item,
                    "locator_candidates": locator_candidates,
                    "primary_locator": primary_locator,
                    "selector": selector,
                    "selector_type": selector_type,
                })
                used_selectors.add(selector)

            selector_counts: dict[str, int] = {}
            for selected in selected_items:
                selector = selected["selector"]
                selector_counts[selector] = selector_counts.get(selector, 0) + 1
            review_counts = {"accepted": 0, "pending_review": 0, "rejected": 0}
            for selected in selected_items:
                item = selected["item"]
                locator_candidates = selected["locator_candidates"]
                primary_locator = selected["primary_locator"]
                selector = selected["selector"]
                selector_type = selected["selector_type"]
                confidence_score, confidence_details, risk_status = score_element(
                    item,
                    selector,
                    selector_type,
                    selector_counts,
                    bool(task.screenshot_path),
                    selected_locator=primary_locator,
                )
                semantic_evidence = item.get("semantic_evidence") or {}
                semantic_conflicts = list(item.get("semantic_conflicts") or [])
                risk_codes = ["semantic_conflict"] if semantic_conflicts else []
                if selector_counts.get(selector, 0) > 1:
                    risk_codes.append("duplicate_primary_locator")
                confidence_details.update(
                    {
                        "risk_level": risk_status,
                        "dom_type": semantic_evidence.get("tag") or "",
                        "normalized_type": item.get("element_type") or "BUTTON",
                        "normalized_action": item.get("action_type") or "click",
                        "semantic_evidence": semantic_evidence,
                        "semantic_conflicts": semantic_conflicts,
                        "risk_codes": risk_codes,
                        "locator_candidates": locator_candidates,
                    }
                )
                review_status = "pending_review"
                element = AutomationUiElement(
                    project_id=project_id,
                    import_id=import_id,
                    name=str(item.get("name") or item.get("text") or item.get("tag") or "????")[:160],
                    page_name=task.page_name,
                    page_url=task.page_url or "",
                    selector=selector[:512],
                    selector_type=selector_type,
                    description=str(item.get("description") or item.get("actionDescription") or "")[:1000],
                    source_kind="imported",
                    artifact_path=str(json_path),
                    confidence_score=confidence_score,
                    confidence_details=confidence_details,
                    review_status=review_status,
                )
                db.add(element)
                elements.append(element)
                review_counts[review_status] += 1
            await db.flush()

            task.status = "completed" if elements else "failed"
            task.error = "" if elements else "未解析到可操作元素，请上传包含完整页面 DOM 的 HTML 文件"
            task.extracted_json_path = str(json_path)
            task.extracted_md_path = str(md_path)
            capture_summary = dict((task.summary or {}).get("capture") or {})
            task.summary = {
                "element_count": len(elements),
                "review_counts": review_counts,
                "capture_mode": task.capture_mode or "html",
                "screenshot_path": task.screenshot_path or "",
                "auth_profile_id": task.auth_profile_id,
                "collector_id": task.collector_id,
                "capture": capture_summary,
                "skill": "web-page-extractor",
                "ai": ai_info,
                "image_fusion": {
                    "screenshot_available": bool(task.screenshot_path),
                    "used": bool(ai_info.get("vision_used")),
                    "matched_count": int(ai_info.get("matched_count") or 0),
                    "visual_finding_count": len(ai_info.get("visual_findings") or []),
                },
                "locator_validation": (extracted.get("metadata") or {}).get("locatorValidation") or {},
                "artifacts": extracted.get("artifacts") or {},
            }
            json_path.write_text(json.dumps(extracted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            md_path.write_text(_markdown_document(task.page_name, extracted, elements), encoding="utf-8")
            await sync_project_elements_file(db, project_id)
            await db.commit()
        except Exception as exc:  # pragma: no cover - defensive task boundary
            task = await db.get(AutomationUiPageImport, import_id)
            if task is not None:
                task.status = "failed"
                task.error = str(exc)
                await db.commit()
