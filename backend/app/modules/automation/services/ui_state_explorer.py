from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from app.modules.automation.services import ui_auth, ui_skills
from app.services.skill_usage_service import SkillInvocationContext


_STATE_TYPES = {"default", "dropdown", "modal", "drawer", "tabs", "hover", "pagination", "page"}


def _safe_key(value: str, fallback: str = "state") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value or "").strip("-").lower()
    return cleaned or fallback


def _fingerprint(html: str) -> str:
    return hashlib.sha1(html.encode("utf-8", errors="ignore")).hexdigest()


async def _candidate_descriptors(page: Any, max_candidates: int = 30) -> list[dict[str, Any]]:
    return await page.evaluate(
        """
        (limit) => {
          const selectors = 'button,a,input,select,textarea,[role="button"],[role="tab"],[aria-haspopup],[data-testid]';
          const nodes = Array.from(document.querySelectorAll(selectors));
          const cssPath = (node) => {
            if (node.id) return `#${CSS.escape(node.id)}`;
            if (node.dataset && node.dataset.testid) return `[data-testid="${CSS.escape(node.dataset.testid)}"]`;
            const parts = [];
            let current = node;
            while (current && current.nodeType === 1 && current !== document.body && parts.length < 5) {
              let part = current.tagName.toLowerCase();
              if (current.getAttribute('role')) part += `[role="${CSS.escape(current.getAttribute('role'))}"]`;
              const siblings = current.parentElement ? Array.from(current.parentElement.children).filter((item) => item.tagName === current.tagName) : [];
              if (siblings.length > 1) part += `:nth-of-type(${siblings.indexOf(current) + 1})`;
              parts.unshift(part);
              current = current.parentElement;
            }
            return parts.join(' > ');
          };
          return nodes.slice(0, limit).map((node, index) => ({
            index,
            selector: cssPath(node),
            tag: node.tagName.toLowerCase(),
            role: node.getAttribute('role') || '',
            text: (node.innerText || node.getAttribute('aria-label') || node.getAttribute('title') || node.getAttribute('placeholder') || '').trim().slice(0, 100),
            ariaHasPopup: node.getAttribute('aria-haspopup') || '',
            ariaControls: node.getAttribute('aria-controls') || '',
            href: node.getAttribute('href') || '',
            type: node.getAttribute('type') || '',
          })).filter((item) => item.selector);
        }
        """,
        max_candidates,
    )


async def _visible_state_markers(page: Any) -> dict[str, Any]:
    return await page.evaluate(
        """
        () => {
          const visible = (node) => {
            if (!node) return false;
            const style = window.getComputedStyle(node);
            const rect = node.getBoundingClientRect();
            return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
          };
          const find = (selectors) => selectors.some((selector) => Array.from(document.querySelectorAll(selector)).some(visible));
          return {
            modal: find(['dialog', '[role="dialog"]', '.modal', '[class*="modal"]']),
            drawer: find(['[role="complementary"]', '.drawer', '[class*="drawer"]', '[class*="sidebar"]']),
            menu: find(['[role="menu"]', '[role="listbox"]', '.dropdown-menu', '[class*="dropdown"]']),
            tabPanel: find(['[role="tabpanel"]']),
          };
        }
        """,
    )


def _classify_candidate(candidate: dict[str, Any], markers: dict[str, Any], changed: bool, url_changed: bool) -> str | None:
    tag = str(candidate.get("tag") or "")
    role = str(candidate.get("role") or "")
    text = str(candidate.get("text") or "").lower()
    href = str(candidate.get("href") or "").lower()
    if markers.get("modal"):
        return "modal"
    if markers.get("drawer"):
        return "drawer"
    if role == "tab" or candidate.get("ariaControls") or markers.get("tabPanel"):
        return "tabs"
    if tag == "select" or candidate.get("ariaHasPopup") in {"listbox", "menu", "true"} or markers.get("menu"):
        return "dropdown"
    if any(word in text for word in ("下一页", "上一页", "next", "previous", "分页")) or "page" in href or "pagination" in str(candidate.get("selector")):
        return "pagination"
    if url_changed:
        return "page"
    return "hover" if changed and candidate.get("_action") == "hover" else None


async def _capture_state(
    page: Any,
    state_dir: Path,
    state_key: str,
    state_name: str,
    state_type: str,
    page_url: str,
    candidate: dict[str, Any] | None,
    parent_state_key: str,
    project_id: int | None = None,
) -> dict[str, Any]:
    state_dir.mkdir(parents=True, exist_ok=True)
    html = await page.content()
    html_path = state_dir / "page.html"
    screenshot_path = state_dir / "page.png"
    html_path.write_text(html, encoding="utf-8")
    screenshot_path.write_bytes(await page.screenshot(full_page=True, type="png"))
    elements_json_path = state_dir / "elements.json"
    element_summary: dict[str, Any] = {}
    try:
        extracted = await ui_skills.extract_web_page_from_html_tracked(
            SkillInvocationContext(
                project_id=project_id,
                skill_name="web-page-extractor",
                skill_source="automation",
                caller_type="system",
                invocation_kind="internal",
                source_module="ui_automation",
                metadata={"state_key": state_key},
            ),
            html_path,
            page_name=state_name,
            page_url=page_url,
            output_dir=state_dir / "extracted",
        )
        elements_json_path.write_text(json.dumps(extracted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        element_summary = extracted.get("summary") or {}
    except Exception as exc:
        elements_json_path.write_text(json.dumps({"error": str(exc), "testableElements": []}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "state_key": state_key,
        "state_name": state_name,
        "state_type": state_type,
        "page_url": page_url,
        "trigger_selector": str((candidate or {}).get("selector") or ""),
        "trigger_action": str((candidate or {}).get("_action") or "navigate"),
        "parent_state_key": parent_state_key,
        "html_path": str(html_path),
        "screenshot_path": str(screenshot_path),
        "elements_json_path": str(elements_json_path),
        "metadata": {
            "trigger_text": str((candidate or {}).get("text") or ""),
            "trigger_role": str((candidate or {}).get("role") or ""),
            "element_count": int(element_summary.get("testableElementCount") or element_summary.get("elementCount") or 0),
        },
    }


async def explore_authenticated_page(
    profile: dict[str, Any],
    state_path: Path,
    page_url: str,
    output_dir: Path,
    max_states: int = 30,
    project_id: int | None = None,
) -> dict[str, Any]:
    playwright = browser = context = None
    try:
        playwright, browser, context, page, response = await ui_auth._open_authenticated_page(profile, state_path, page_url)
        await ui_auth._assert_authenticated(profile, page, response)
        states: list[dict[str, Any]] = []
        state_by_key: dict[str, dict[str, Any]] = {}
        default_html = await page.content()
        default_state = await _capture_state(page, output_dir / "default", "default", "默认状态", "default", page.url, None, "", project_id=project_id)
        default_state["_fingerprint"] = _fingerprint(default_html)
        states.append(default_state)
        state_by_key["default"] = default_state
        candidates = await _candidate_descriptors(page, max_candidates=max(1, min(max_states - 1, 30)))
        for candidate in candidates:
            if len(states) >= max_states:
                break
            try:
                await page.goto(page_url, wait_until="domcontentloaded", timeout=60_000)
                await ui_auth.wait_for_page_ready(page)
                locator = page.locator(candidate["selector"]).first
                before_html = await page.content()
                candidate["_action"] = "hover" if candidate.get("role") in {"menuitem", "tooltip"} else "click"
                if candidate["_action"] == "hover":
                    await locator.hover(timeout=3000)
                elif candidate.get("tag") == "select":
                    await locator.click(timeout=3000)
                else:
                    await locator.click(timeout=3000)
                await page.wait_for_timeout(250)
                after_html = await page.content()
                markers = await _visible_state_markers(page)
                changed = _fingerprint(before_html) != _fingerprint(after_html)
                state_type = _classify_candidate(candidate, markers, changed, page.url.rstrip("/") != page_url.rstrip("/"))
                if not state_type or (state_type == "hover" and not changed):
                    continue
                key_suffix = _safe_key(candidate.get("text") or candidate.get("selector") or f"state-{candidate['index']}")
                state_key = f"default--{key_suffix}"
                if state_key in state_by_key:
                    continue
                state = await _capture_state(
                    page,
                    output_dir / _safe_key(state_key),
                    state_key,
                    f"{candidate.get('text') or state_type}（{state_type}）",
                    state_type,
                    page.url,
                    candidate,
                    "default",
                    project_id=project_id,
                )
                state["_fingerprint"] = _fingerprint(after_html)
                states.append(state)
                state_by_key[state_key] = state
            except Exception:
                continue
        for state in states:
            state.pop("_fingerprint", None)
        type_summary: dict[str, int] = {}
        for state in states:
            type_summary[state["state_type"]] = type_summary.get(state["state_type"], 0) + 1
        return {"states": states, "summary": {"state_count": len(states), "state_types": type_summary, "max_states": max_states}}
    finally:
        if context is not None:
            await context.close()
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()
