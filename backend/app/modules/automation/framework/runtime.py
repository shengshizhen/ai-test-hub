from __future__ import annotations

import ast
import fnmatch
import logging
import re
import time
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING, Any, Dict, Optional

from app.modules.automation.services import ui_captcha

if TYPE_CHECKING:
    from playwright.sync_api import Page

from .artifacts import ArtifactManager, StepRecord
from .config import RuntimeEnvironment
from .elements import UIElement
from .mocking import MockDataProvider


log = logging.getLogger(__name__)


class AutomationRuntime(AbstractContextManager):
    """Playwright runtime used by generated pytest scripts."""

    def __init__(self, environment: RuntimeEnvironment, case_name: str, variables: Optional[Dict[str, Any]] = None):
        self.environment = environment
        self.case_name = case_name
        self.mock = MockDataProvider(environment.merged_variables(variables))
        self.artifacts = ArtifactManager(environment.artifact_root, environment.report_root, case_name)
        self.playwright = None
        self.browser = None
        self.context = None
        self.page: Optional["Page"] = None
        self.started_at = 0.0
        self._captcha_context: Optional[Dict[str, Any]] = None
        self._page_states: Dict[str, Dict[str, Any]] = {}
        self._last_locator_diagnostics: Dict[str, Any] = {}
        self.runtime_diagnostics: Dict[str, Dict[str, Any]] = {
            "locator": {},
            "page_ready": {},
        }

    def __enter__(self) -> "AutomationRuntime":
        try:
            from playwright.sync_api import sync_playwright
        except ModuleNotFoundError as exc:
            raise RuntimeError("Playwright is not installed; install playwright before running UI automation scripts") from exc
        self.started_at = time.time()
        self.playwright = sync_playwright().start()
        launcher = getattr(self.playwright, self._browser_name())
        self.browser = launcher.launch(
            headless=self.environment.headless,
            slow_mo=self.environment.slow_mo_ms,
            args=["--ignore-certificate-errors", "--allow-insecure-localhost"],
        )
        context_options: Dict[str, Any] = {
            "viewport": self.environment.as_playwright_viewport(),
            "ignore_https_errors": self.environment.ignore_https_errors,
        }
        if self.environment.enable_video:
            context_options["record_video_dir"] = str(self.artifacts.video_dir)
        if self.environment.storage_state and self.environment.auth_mode != "force_login":
            context_options["storage_state"] = self.environment.storage_state
        self.context = self.browser.new_context(**context_options)
        if self.environment.headers:
            self.context.set_extra_http_headers(self.environment.headers)
        self.page = self.context.new_page()
        self.page.set_default_timeout(self.environment.timeout_ms)
        if self.environment.base_url:
            self.page.goto(
                self.environment.base_url,
                wait_until="domcontentloaded",
                timeout=max(int(self.environment.timeout_ms or 10000), 30000),
            )
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        finished_at = time.time()
        status = "failed" if exc_type else "passed"
        try:
            if self.environment.screenshot_on_failure and exc_type and self.page:
                self.capture_screenshot(len(self.artifacts.steps) + 1, "failure")
            report = self.artifacts.build_report(status, self.started_at, finished_at, extra=self._final_page_snapshot())
            self.artifacts.write_report(report)
        finally:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        return False

    def _browser_name(self) -> str:
        browser = self.environment.browser.lower()
        if browser in {"chrome", "edge", "chromium"}:
            return "chromium"
        if browser in {"firefox"}:
            return "firefox"
        if browser in {"safari", "webkit"}:
            return "webkit"
        return "chromium"

    def register_page_state(
        self,
        page_key: str,
        *,
        page_name: str = "",
        url_pattern: str = "",
        ready_locators: Any = None,
        ready_timeout_ms: int | None = None,
    ) -> None:
        key = str(page_key or "").strip()
        if not key:
            return
        locators = []
        for locator in ready_locators or []:
            if isinstance(locator, dict):
                strategy = str(locator.get("strategy") or "css")
                value = str(locator.get("value") or locator.get("selector") or "").strip()
            else:
                strategy = "css"
                value = str(locator or "").strip()
            if value:
                locators.append({"strategy": strategy, "value": value})
        self._page_states[key] = {
            "page_key": key,
            "page_name": str(page_name or key),
            "url_pattern": str(url_pattern or "").strip(),
            "ready_locators": locators,
            "ready_timeout_ms": max(1000, int(ready_timeout_ms or self.environment.timeout_ms or 15000)),
        }

    def ensure_page_state(self, page_key: str) -> None:
        if not self.page:
            raise RuntimeError("Runtime has not been started")
        state = self._page_states.get(str(page_key or "").strip())
        if not state:
            return

        current_url = str(self.page.url or "")
        expected_url = state.get("url_pattern") or ""
        page_name = state.get("page_name") or state.get("page_key")
        if expected_url and not self._url_matches(current_url, expected_url):
            raise AssertionError(
                f"PageObject state mismatch for {page_name}: current URL {current_url!r} "
                f"does not match expected pattern {expected_url!r}."
            )

        ready_locators = state.get("ready_locators") or []
        if not ready_locators:
            return
        last_error = None
        attempts = []
        locator_timeout = max(1, int(state["ready_timeout_ms"] / len(ready_locators)))
        for candidate_index, locator_config in enumerate(ready_locators):
            try:
                locator = self._build_locator(locator_config["strategy"], locator_config["value"])
                locator.wait_for(state="visible", timeout=locator_timeout)
                attempts.append({
                    "strategy": locator_config["strategy"],
                    "value": locator_config["value"],
                    "candidate_index": candidate_index,
                    "status": "passed",
                })
                self._record_page_ready_diagnostics({
                    "page_key": state["page_key"],
                    "page_name": page_name,
                    "locator_strategy": locator_config["strategy"],
                    "locator_value": locator_config["value"],
                    "fallback_used": candidate_index > 0,
                    "retry_count": candidate_index,
                    "attempts": attempts,
                })
                return
            except Exception as exc:
                last_error = exc
                attempts.append({
                    "strategy": locator_config["strategy"],
                    "value": locator_config["value"],
                    "candidate_index": candidate_index,
                    "status": "failed",
                    "error": str(exc),
                })

        self._record_page_ready_diagnostics({
            "page_key": state["page_key"],
            "page_name": page_name,
            "locator_strategy": ready_locators[-1]["strategy"],
            "locator_value": ready_locators[-1]["value"],
            "fallback_used": len(attempts) > 1,
            "retry_count": max(0, len(attempts) - 1),
            "attempts": attempts,
        })
        try:
            title = self.page.title()
        except Exception:
            title = ""
        expected_ready = ", ".join(
            f"{item['strategy']}:{item['value']}" for item in ready_locators
        )
        raise AssertionError(
            f"PageObject {page_name} is not ready at {current_url!r} (title={title!r}); "
            f"none of the ready locators became visible: {expected_ready}. Last error: {last_error}"
        )

    def _record_page_ready_diagnostics(self, diagnostics: Dict[str, Any]) -> None:
        self.runtime_diagnostics["page_ready"] = diagnostics
        self._last_locator_diagnostics = diagnostics

    @staticmethod
    def _url_matches(current_url: str, expected_pattern: str) -> bool:
        current = str(current_url or "").strip()
        expected = str(expected_pattern or "").strip()
        if not expected:
            return True
        if any(token in expected for token in ("*", "?", "[")):
            return fnmatch.fnmatchcase(current, expected)
        if expected.startswith(("http://", "https://")):
            return current == expected or current.startswith(expected.rstrip("/") + "/")
        return expected in current

    def locator_for(self, element: UIElement):
        if not self.page:
            raise RuntimeError("Runtime has not been started")
        if element.page:
            self.ensure_page_state(element.page)
        last_error = None
        attempts = []
        # Respect the element's own wait_timeout_ms and the environment timeout;
        # a hard floor here silently defeats explicit per-element timeouts
        # (e.g. elements configured to fail fast after a short wait).
        wait_timeout = max(
            1,
            int(element.wait_timeout_ms or 0),
            int(self.environment.timeout_ms or 0),
        )
        for locator_index, locator_config in enumerate(element.locators):
            try:
                locator = self._build_locator(locator_config.strategy, locator_config.value)
                match_count = locator.count()
                if match_count > 1:
                    for candidate_index in range(match_count - 1, -1, -1):
                        candidate = locator.nth(candidate_index)
                        if candidate.is_visible():
                            candidate.wait_for(state="visible", timeout=wait_timeout)
                            self._record_locator_diagnostics(
                                locator_config.strategy,
                                locator_config.value,
                                locator_index,
                                attempts,
                                element=element,
                            )
                            return candidate
                locator.wait_for(state="visible", timeout=wait_timeout)
                self._record_locator_diagnostics(
                    locator_config.strategy,
                    locator_config.value,
                    locator_index,
                    attempts,
                    element=element,
                )
                return locator
            except Exception as exc:
                last_error = exc
                attempts.append({
                    "strategy": locator_config.strategy,
                    "value": locator_config.value,
                    "candidate_index": locator_index,
                    "status": "failed",
                    "error": str(exc),
                })
        self._record_locator_diagnostics(
            element.locators[-1].strategy if element.locators else "",
            element.locators[-1].value if element.locators else "",
            max(0, len(element.locators) - 1),
            attempts,
            failed=True,
            element=element,
        )
        raise AssertionError(f"Element not found: {element.name}. Last error: {last_error}")

    def _record_locator_diagnostics(
        self,
        strategy: str,
        value: str,
        candidate_index: int,
        attempts: list[Dict[str, Any]],
        *,
        failed: bool = False,
        element: Optional[UIElement] = None,
    ) -> None:
        diagnostics = {
            "locator_strategy": strategy,
            "locator_value": value,
            "fallback_used": candidate_index > 0 or len(attempts) > 1,
            "retry_count": max(0, len(attempts) - 1) if failed else candidate_index,
            "attempts": [*attempts],
        }
        primary = element.primary_locator if element else None
        if element and primary and (primary.strategy != strategy or primary.value != value):
            diagnostics["element_change"] = {
                "detected": True,
                "change_type": "locator_fallback",
                "element_name": element.name,
                "element_key": element.key,
                "primary_locator": {"strategy": primary.strategy, "value": primary.value},
                "selected_locator": {"strategy": strategy, "value": value},
                "reason": "primary_locator_failed",
            }
        if not failed:
            diagnostics["attempts"].append({
                "strategy": strategy,
                "value": value,
                "candidate_index": candidate_index,
                "status": "passed",
            })
        self._last_locator_diagnostics = diagnostics
        self.runtime_diagnostics["locator"] = diagnostics

    def _captcha_login_error_text(self) -> str:
        if not self.page:
            return ""
        texts: list[str] = []
        selectors = (
            "[role='alert']",
            ".el-message__content",
            ".ant-message-notice-content",
            ".ant-form-item-explain-error",
            ".error",
            "body",
        )
        for selector in selectors:
            try:
                text = self.page.locator(selector).inner_text(timeout=1000)
            except Exception:
                continue
            if text:
                texts.append(str(text))
        try:
            title = self.page.title()
        except Exception:
            title = ""
        if title:
            texts.append(str(title))
        return "\n".join(texts)

    def solve_captcha(
        self,
        index: int,
        description: str,
        *,
        image_element: UIElement,
        input_element: UIElement,
        mode: str | None = None,
        max_attempts: int | None = None,
    ) -> str:
        started = time.time()
        screenshot = None
        try:
            if not self.page:
                raise RuntimeError("Runtime has not been started")
            requested_mode = str(mode or self.environment.captcha_mode or "disabled")
            policy = ui_captcha.CaptchaPolicy.from_environment()
            policy.assert_allowed(self.environment.name, self.page.url, requested_mode)
            attempts = min(
                int(max_attempts or self.environment.captcha_max_attempts or 1),
                policy.max_attempts,
            )
            image_locator = self.locator_for(image_element)
            input_locator = self.locator_for(input_element)
            image_bytes = image_locator.screenshot(type="png")
            captcha_text = ui_captcha.recognize_captcha(
                image_bytes,
                max_attempts=attempts,
            )
            input_locator.fill(captcha_text)
            self.mock.update({"captcha": captcha_text})
            self._captcha_context = {
                "image_element": image_element,
                "input_element": input_element,
                "mode": requested_mode,
                "max_attempts": attempts,
            }
            if self.environment.screenshot_on_step:
                screenshot = self.capture_screenshot(index, "captcha")
            self.artifacts.add_step(
                StepRecord(
                    index,
                    "captcha",
                    description,
                    "passed",
                    duration_ms=int((time.time() - started) * 1000),
                    screenshot=screenshot,
                )
            )
            return captcha_text
        except Exception as exc:
            if self.environment.screenshot_on_failure and self.page:
                screenshot = self.capture_screenshot(index, "captcha_failed")
            self.artifacts.add_step(
                StepRecord(
                    index,
                    "captcha",
                    description,
                    "failed",
                    message=str(exc),
                    screenshot=screenshot,
                    duration_ms=int((time.time() - started) * 1000),
                )
            )
            raise

    def _build_locator(self, strategy: str, value: str):
        if not self.page:
            raise RuntimeError("Runtime has not been started")
        if strategy == "playwright":
            return self._build_playwright_locator(value)
        if strategy == "id":
            return self.page.locator(f"#{value}")
        if strategy == "xpath":
            return self.page.locator(f"xpath={value}")
        if strategy == "text":
            return self.page.get_by_text(value)
        if strategy == "role":
            return self.page.get_by_role(value)
        if strategy == "testid":
            return self.page.get_by_test_id(value)
        if strategy == "name":
            return self.page.locator(f'[name="{value}"]')
        return self.page.locator(value)

    def _build_playwright_locator(self, expression: str):
        if not self.page:
            raise RuntimeError("Runtime has not been started")
        expr = (expression or "").strip()
        if expr.startswith("page."):
            expr = expr[5:]
        target: Any = self.page
        while expr.startswith("frameLocator("):
            selector, expr = self._consume_string_call(expr, "frameLocator")
            target = target.frame_locator(selector)
            if expr.startswith("."):
                expr = expr[1:]
        nth_index = None
        nth_match = re.search(r"\.nth\((\d+)\)$", expr)
        if nth_match:
            nth_index = int(nth_match.group(1))
            expr = expr[: nth_match.start()]

        locator = None
        if expr.startswith("getByRole("):
            role, rest = self._consume_string_call(expr, "getByRole")
            name_match = re.search(r"name\s*:\s*('(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\")", rest)
            name = ast.literal_eval(name_match.group(1)) if name_match else None
            exact = self._consume_bool_option(rest, "exact")
            options = {}
            if name is not None:
                options["name"] = name
            if exact is not None:
                options["exact"] = exact
            locator = target.get_by_role(role, **options)
        elif expr.startswith("getByTestId("):
            value, _rest = self._consume_string_call(expr, "getByTestId")
            locator = target.get_by_test_id(value)
        elif expr.startswith("getByLabel("):
            value, rest = self._consume_string_call(expr, "getByLabel")
            exact = self._consume_bool_option(rest, "exact")
            locator = target.get_by_label(value, **({"exact": exact} if exact is not None else {}))
        elif expr.startswith("getByPlaceholder("):
            value, rest = self._consume_string_call(expr, "getByPlaceholder")
            exact = self._consume_bool_option(rest, "exact")
            locator = target.get_by_placeholder(value, **({"exact": exact} if exact is not None else {}))
        elif expr.startswith("getByText("):
            value, rest = self._consume_string_call(expr, "getByText")
            exact = self._consume_bool_option(rest, "exact")
            locator = target.get_by_text(value, **({"exact": exact} if exact is not None else {}))
        elif expr.startswith("locator("):
            value, _rest = self._consume_string_call(expr, "locator")
            locator = target.locator(value)
        if locator is None:
            raise ValueError(f"Unsupported Playwright locator expression: {expression}")
        return locator.nth(nth_index) if nth_index is not None else locator

    @staticmethod
    def _consume_bool_option(text: str, name: str) -> bool | None:
        match = re.search(rf"{re.escape(name)}\s*:\s*(true|false)", text or "", re.I)
        if not match:
            return None
        return match.group(1).lower() == "true"

    @staticmethod
    def _consume_string_call(expr: str, method: str) -> tuple[str, str]:
        pattern = rf"^{method}\((['\"])(.*?)\1"
        match = re.match(pattern, expr)
        if not match:
            raise ValueError(f"Unsupported Playwright locator call: {expr}")
        value = ast.literal_eval(match.group(1) + match.group(2) + match.group(1))
        return value, expr[match.end() :]

    def page_locator(self, strategy: str, value: str):
        return self._build_locator(strategy, value)

    def run_step(self, index: int, action: str, description: str, element: Optional[UIElement] = None, value: Any = None, assertion: Optional[Dict[str, Any]] = None) -> None:
        started = time.time()
        screenshot = None
        self._last_locator_diagnostics = {}
        self.runtime_diagnostics["locator"] = {}
        try:
            resolved_value = self.mock.resolve(value)
            if action == "navigate":
                target = str(resolved_value or self.environment.base_url)
                try:
                    self.page.goto(
                        target,
                        wait_until="domcontentloaded",
                        timeout=max(int(self.environment.timeout_ms or 10000), 30000),
                    )
                except Exception:
                    if str(self.page.url or "").rstrip("/") != target.rstrip("/"):
                        raise
                    self.page.wait_for_timeout(15000)
            elif action == "wait":
                self.page.wait_for_timeout(int(resolved_value or 1000))
            elif action == "waitForURL":
                self.page.wait_for_url(
                    str(resolved_value or "**"),
                    timeout=max(int(self.environment.timeout_ms or 10000), 30000),
                    wait_until="domcontentloaded",
                )
            elif action == "screenshot":
                screenshot = self.capture_screenshot(index, "manual")
            elif action == "switchTab":
                pages = self.context.pages
                target_index = int(resolved_value) if str(resolved_value or "").isdigit() else len(pages) - 1
                self.page = pages[target_index]
                self.page.bring_to_front()
            elif action == "reload":
                self.page.reload(
                    wait_until="domcontentloaded",
                    timeout=max(int(self.environment.timeout_ms or 10000), 30000),
                )
            elif action == "clickText":
                text = str(resolved_value or "").strip()
                if not text:
                    raise AssertionError(f"Step {index} clickText requires a non-empty value")
                locator = self.page.get_by_text(text, exact=True).first
                locator.wait_for(state="visible", timeout=max(int(self.environment.timeout_ms or 10000), 10000))
                locator.click()
            elif action == "openCard":
                text = str(resolved_value or "").strip()
                if not text:
                    raise AssertionError(f"Step {index} openCard requires a non-empty value")
                title = self.page.get_by_text(text, exact=True).first
                title.wait_for(state="visible", timeout=max(int(self.environment.timeout_ms or 10000), 10000))
                edit_label = "\u7f16\u8f91"
                card = title.locator(
                    "xpath=ancestor::div[.//*[normalize-space()='" + edit_label + "']][1]"
                )
                edit_button = card.get_by_text(edit_label, exact=True).first
                edit_button.wait_for(state="visible", timeout=max(int(self.environment.timeout_ms or 10000), 10000))
                edit_button.click()
            else:
                if not element:
                    raise AssertionError(f"Step {index} requires an element")
                locator = self.locator_for(element)
                if action == "click":
                    locator.click(force=element.force_action)
                elif action == "captchaLogin":
                    self._run_captcha_login(
                        locator,
                        success_url=str(resolved_value or "**"),
                        force=element.force_action,
                    )
                elif action == "check":
                    try:
                        locator.check(force=element.force_action)
                    except Exception:
                        locator.click(force=element.force_action)
                elif action == "uncheck":
                    try:
                        locator.uncheck(force=element.force_action)
                    except Exception:
                        locator.click(force=element.force_action)
                elif action in {"fill", "input"}:
                    fill_value = str(resolved_value or "")
                    try:
                        locator.fill(fill_value)
                    except Exception as fill_error:
                        try:
                            editable = locator.locator(
                                "textarea, input, [contenteditable='true'], [role='textbox']"
                            ).first
                            editable.wait_for(state="visible", timeout=element.wait_timeout_ms)
                            editable.fill(fill_value)
                        except Exception:
                            raise fill_error
                elif action == "getText":
                    self.mock.update({f"step_{index}_text": locator.inner_text()})
                elif action == "waitFor":
                    locator.wait_for(state="visible", timeout=int(resolved_value or element.wait_timeout_ms))
                elif action == "hover":
                    locator.hover()
                elif action == "select":
                    locator.select_option(str(resolved_value or ""))
                elif action == "scroll":
                    locator.scroll_into_view_if_needed()
                elif action == "assert":
                    self._assert(locator, assertion or {}, resolved_value)
                else:
                    raise AssertionError(f"Unsupported action: {action}")

            if self.environment.screenshot_on_step and action != "screenshot":
                screenshot = self.capture_screenshot(index, action)
            self.artifacts.add_step(
                StepRecord(
                    index,
                    action,
                    description,
                    "passed",
                    duration_ms=int((time.time() - started) * 1000),
                    screenshot=screenshot,
                    diagnostics=dict(self._last_locator_diagnostics),
                )
            )
        except Exception as exc:
            if self.environment.screenshot_on_failure:
                screenshot = self.capture_screenshot(index, "failed")
            self.artifacts.add_step(
                StepRecord(
                    index,
                    action,
                    description,
                    "failed",
                    message=str(exc),
                    screenshot=screenshot,
                    duration_ms=int((time.time() - started) * 1000),
                    diagnostics=dict(self._last_locator_diagnostics),
                )
            )
            raise

    def _run_captcha_login(self, login_locator, *, success_url: str, force: bool = False) -> None:
        if not self.page:
            raise RuntimeError("Runtime has not been started")
        if not self._captcha_context:
            raise AssertionError("\u9a8c\u8bc1\u7801\u767b\u5f55\u7f3a\u5c11\u5df2\u8bc6\u522b\u7684\u9a8c\u8bc1\u7801\u4e0a\u4e0b\u6587")

        attempts = max(1, min(int(self._captcha_context.get("max_attempts") or 1), 4))
        wait_timeout = max(int(self.environment.timeout_ms or 10000), 30000)
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            previous_url = str(self.page.url or "")
            login_locator.click(force=force)
            try:
                if success_url.strip() in {"", "**"}:
                    wildcard_wait_timeout = max(
                        30000,
                        int(self.environment.timeout_ms or 10000),
                    )
                    poll_interval = 250
                    elapsed = 0
                    while elapsed < wildcard_wait_timeout:
                        self.page.wait_for_timeout(poll_interval)
                        elapsed += poll_interval
                        if str(self.page.url or "") != previous_url:
                            break
                    else:
                        raise RuntimeError("\u9a8c\u8bc1\u7801\u6821\u9a8c\u5931\u8d25\uff0c\u767b\u5f55\u9875\u9762\u672a\u53d1\u751f\u8df3\u8f6c")
                else:
                    self.page.wait_for_url(
                        success_url,
                        timeout=wait_timeout,
                        wait_until="domcontentloaded",
                    )
                return
            except Exception as exc:
                last_error = exc
                if ui_captcha.is_non_retryable_login_error(
                    "\n".join([str(exc), self._captcha_login_error_text()])
                ):
                    break
                if attempt >= attempts:
                    break

            image_element = self._captcha_context["image_element"]
            input_element = self._captcha_context["input_element"]
            image_locator = self.locator_for(image_element)
            input_locator = self.locator_for(input_element)
            captcha_text = ""
            for _ in range(max(1, attempts)):
                self._refresh_captcha_image(
                    image_locator,
                    force=image_element.force_action,
                )
                try:
                    captcha_text = ui_captcha.recognize_captcha(
                        image_locator.screenshot(type="png"),
                        max_attempts=1,
                    )
                except ui_captcha.CaptchaRecognitionError as exc:
                    last_error = exc
                    captcha_text = ""
                if captcha_text:
                    break
                self.page.wait_for_timeout(500)
            if captcha_text:
                input_locator.fill(captcha_text)
                self.mock.update({"captcha": captcha_text})

        if str(success_url or "").strip() in {"", "**"}:
            target_text = (
                "\u767b\u5f55\u540e\u7684\u9875\u9762"
                f"\uff08\u5f53\u524d\u4ecd\u5728 {self.page.url if self.page else '\u767b\u5f55\u9875'}\uff09"
            )
        else:
            target_text = f"\u76ee\u6807\u9875\u9762 {success_url}"
        raise AssertionError(
            f"\u9a8c\u8bc1\u7801\u767b\u5f55\u5931\u8d25\uff0c{attempts} \u6b21\u63d0\u4ea4\u540e\u4ecd\u672a\u8fdb\u5165{target_text}\u3002"
            f"\u6700\u540e\u9519\u8bef\uff1a{last_error}"
        )

    def _refresh_captcha_image(
        self,
        image_locator,
        *,
        force: bool = False,
        timeout_ms: int = 5000,
    ) -> None:
        """Refresh the captcha image and wait until a fresh image has loaded.

        A blind fixed wait can screenshot the stale (already-rejected) captcha and
        re-OCR the same wrong value, so the login retry never progresses. After
        clicking the image we wait for its ``src`` to change (cache-busting URL)
        and for the new image to finish loading before returning, so the re-OCR
        reads a freshly rendered captcha instead of the rejected one.
        """
        if not self.page:
            return
        if not (hasattr(image_locator, "get_attribute") and hasattr(image_locator, "evaluate")):
            # Non-Playwright locator (e.g. unit-test doubles): keep the legacy
            # short grace wait so existing behavior is preserved.
            image_locator.click(force=force)
            self.page.wait_for_timeout(300)
            return
        old_src = None
        try:
            old_src = image_locator.get_attribute("src")
        except Exception:
            old_src = None
        image_locator.click(force=force)
        deadline = time.time() + max(1, int(timeout_ms or 5000)) / 1000
        while time.time() < deadline:
            new_src = None
            loaded = False
            try:
                new_src = image_locator.get_attribute("src")
                loaded = bool(
                    image_locator.evaluate("(el) => el.complete && el.naturalWidth > 0")
                )
            except Exception:
                pass
            if new_src and old_src is not None and new_src != old_src and loaded:
                return
            self.page.wait_for_timeout(100)
        # No detectable src change (some captchas serve a stable URL): give the
        # refreshed image a grace period to settle before the re-OCR.
        self.page.wait_for_timeout(500)

    def _assert(self, locator, assertion: Dict[str, Any], value: Any = None) -> None:
        try:
            from playwright.sync_api import expect
        except ModuleNotFoundError as exc:
            raise RuntimeError("Playwright is not installed; install playwright before running UI automation assertions") from exc
        assert_type = assertion.get("type") or assertion.get("assert_type") or "isVisible"
        expected = self.mock.resolve(assertion.get("value") or assertion.get("assert_value") or value)
        if assert_type == "textContains":
            expect(locator).to_contain_text(str(expected))
        elif assert_type == "textEquals":
            expect(locator).to_have_text(str(expected))
        elif assert_type == "exists":
            expect(locator).to_have_count(1)
        elif assert_type == "hasAttribute":
            attr_name = assertion.get("attribute") or assertion.get("name")
            actual = locator.get_attribute(attr_name)
            assert actual == str(expected), f"Expected {attr_name}={expected}, got {actual}"
        else:
            expect(locator).to_be_visible()

    def capture_screenshot(self, step_index: int, label: str) -> str:
        if not self.page:
            return ""
        path = self.artifacts.screenshot_path(step_index, label)
        timeout_ms = min(max(int(self.environment.timeout_ms or 10000), 1000), 5000)
        try:
            self.page.screenshot(path=str(path), full_page=True, timeout=timeout_ms)
        except Exception as exc:
            log.warning(
                "UI screenshot skipped: case=%s step=%s label=%s error=%s",
                self.case_name,
                step_index,
                label,
                exc,
            )
            return ""
        return str(path)

    def _final_page_snapshot(self) -> Dict[str, Any]:
        if not self.page:
            return {}
        snapshot: Dict[str, Any] = {}
        try:
            snapshot["final_url"] = self.page.url
        except Exception:
            pass
        try:
            snapshot["final_title"] = self.page.title()
        except Exception:
            pass
        try:
            text = self.page.locator("body").inner_text(timeout=1000)
            snapshot["final_page_text"] = text[:12000]
        except Exception:
            pass
        try:
            html = self.page.content()
            snapshot["final_page_html"] = html[:20000]
        except Exception:
            pass
        return snapshot
