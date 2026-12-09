from __future__ import annotations

import asyncio
import json
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.modules.automation.services import ui_artifacts
from app.services.crypto import decrypt_secret, encrypt_secret


class UiAuthError(RuntimeError):
    pass


class UiAuthExpiredError(UiAuthError):
    pass


def ensure_playwright_event_loop(
    loop: asyncio.AbstractEventLoop | None = None,
    *,
    platform: str | None = None,
) -> None:
    current_platform = platform or sys.platform
    if current_platform != "win32":
        return
    current_loop = loop or asyncio.get_running_loop()
    if isinstance(current_loop, asyncio.SelectorEventLoop):
        raise UiAuthError(
            "Windows 下 Playwright 不能运行在 uvicorn --reload 的 SelectorEventLoop 中。"
            "请停止当前后端，并使用 scripts/start-backend-windows.ps1 启动（不要添加 --reload）。"
        )


@dataclass
class LoginSession:
    playwright: Any
    browser: Any
    context: Any
    page: Any
    profile_id: int
    expires_at: datetime


_LOGIN_SESSIONS: dict[str, LoginSession] = {}
_SESSION_TTL = timedelta(minutes=15)


def auth_state_path(project_id: int, profile_id: int) -> Path:
    return (
        ui_artifacts.automation_workspace()
        / "projects"
        / f"project_{project_id}"
        / "auth"
        / f"profile_{profile_id}_storage_state.enc"
    )


def write_encrypted_storage_state(path: Path, state: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encrypt_secret(json.dumps(state, ensure_ascii=False)), encoding="utf-8")
    return path


def read_encrypted_storage_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise UiAuthExpiredError("登录状态不存在，请先完成登录")
    try:
        payload = json.loads(decrypt_secret(path.read_text(encoding="utf-8")))
    except Exception as exc:
        raise UiAuthExpiredError("登录状态无法读取，请重新登录") from exc
    if not isinstance(payload, dict):
        raise UiAuthExpiredError("登录状态格式无效，请重新登录")
    return payload


def _profile_value(profile: dict[str, Any], key: str, default: Any = "") -> Any:
    return profile.get(key, default)


_PAGE_READY_PROBE = """
() => {
  const appRoot = document.querySelector('#app, #root, [data-reactroot]');
  const interactiveSelector = 'button,a,input,select,textarea,[role="button"],[role="tab"],[aria-haspopup],[data-testid]';
  const visible = (node) => {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    const rect = node.getBoundingClientRect();
    return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
  };
  return {
    readyState: document.readyState,
    hasAppRoot: Boolean(appRoot),
    appRootChildCount: appRoot ? appRoot.children.length : 0,
    appRootTextLength: appRoot ? (appRoot.innerText || '').trim().length : 0,
    interactiveCount: document.querySelectorAll(interactiveSelector).length,
    visibleInteractiveCount: appRoot ? Array.from(appRoot.querySelectorAll(interactiveSelector)).filter(visible).length : 0,
    visibleMediaCount: appRoot ? Array.from(appRoot.querySelectorAll('img,canvas,video,iframe')).filter(visible).length : 0,
    bodyChildCount: document.body ? document.body.children.length : 0,
    bodyTextLength: document.body ? (document.body.innerText || '').trim().length : 0,
  };
}
"""


async def wait_for_page_ready(
    page: Any,
    timeout_ms: int = 20_000,
    poll_interval_ms: int = 250,
) -> dict[str, Any]:
    elapsed_ms = 0
    snapshot: dict[str, Any] = {}
    while True:
        snapshot = await page.evaluate(_PAGE_READY_PROBE)
        has_app_root = bool(snapshot.get("hasAppRoot"))
        app_root_ready = (
            int(snapshot.get("appRootTextLength") or 0) > 0
            or int(snapshot.get("visibleInteractiveCount") or 0) > 0
            or int(snapshot.get("visibleMediaCount") or 0) > 0
        )
        static_page_ready = not has_app_root and (
            int(snapshot.get("bodyChildCount") or 0) > 0
            or int(snapshot.get("bodyTextLength") or 0) > 0
        )
        if app_root_ready or static_page_ready:
            return snapshot
        if elapsed_ms >= timeout_ms:
            break
        delay_ms = min(poll_interval_ms, timeout_ms - elapsed_ms)
        if delay_ms <= 0:
            break
        await page.wait_for_timeout(delay_ms)
        elapsed_ms += delay_ms

    if snapshot.get("hasAppRoot"):
        raise UiAuthError("页面未完成渲染，请检查页面加载状态后重试")
    return snapshot


def _looks_like_login_redirect(final_url: str, login_url: str, target_url: str) -> bool:
    if not login_url or not target_url or login_url == target_url:
        return False
    return final_url.rstrip("/").startswith(login_url.rstrip("/"))


async def _close_session(session: LoginSession) -> None:
    try:
        await session.context.close()
    finally:
        try:
            await session.browser.close()
        finally:
            await session.playwright.stop()


async def _purge_expired_sessions() -> None:
    now = datetime.now(UTC)
    expired = [key for key, session in _LOGIN_SESSIONS.items() if session.expires_at <= now]
    for key in expired:
        session = _LOGIN_SESSIONS.pop(key)
        await _close_session(session)


async def start_login_session(profile: dict[str, Any]) -> dict[str, Any]:
    ensure_playwright_event_loop()
    from playwright.async_api import async_playwright

    await _purge_expired_sessions()
    login_url = str(_profile_value(profile, "login_url") or _profile_value(profile, "target_url"))
    if not login_url:
        raise UiAuthError("请配置登录地址")
    playwright = await async_playwright().start()
    try:
        browser = await playwright.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(login_url, wait_until="domcontentloaded", timeout=60_000)
    except Exception:
        await playwright.stop()
        raise
    session_id = uuid.uuid4().hex
    _LOGIN_SESSIONS[session_id] = LoginSession(
        playwright=playwright,
        browser=browser,
        context=context,
        page=page,
        profile_id=int(_profile_value(profile, "id", 0)),
        expires_at=datetime.now(UTC) + _SESSION_TTL,
    )
    return {"session_id": session_id, "opened_url": page.url, "expires_in_seconds": int(_SESSION_TTL.total_seconds())}


async def save_login_session(session_id: str, state_path: Path) -> Path:
    session = _LOGIN_SESSIONS.pop(session_id, None)
    if session is None:
        raise UiAuthError("登录会话不存在或已过期")
    try:
        state = await session.context.storage_state(indexed_db=True)
        return write_encrypted_storage_state(state_path, state)
    finally:
        await _close_session(session)


async def cancel_login_session(session_id: str) -> None:
    session = _LOGIN_SESSIONS.pop(session_id, None)
    if session is not None:
        await _close_session(session)


def _reached_navigation_target(current_url: str, target_url: str) -> bool:
    current = urlparse(str(current_url or ""))
    target = urlparse(str(target_url or ""))
    if not current.scheme or not current.netloc or (current.scheme, current.netloc) != (target.scheme, target.netloc):
        return False
    current_path = current.path.rstrip("/") or "/"
    target_path = target.path.rstrip("/") or "/"
    return current_path == target_path or current_path.startswith(f"{target_path}/")


async def navigate_authenticated_target(page: Any, page_url: str):
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError

    try:
        response = await page.goto(page_url, wait_until="domcontentloaded", timeout=60_000)
    except PlaywrightTimeoutError:
        if not _reached_navigation_target(str(page.url or ""), page_url):
            raise
        response = None
    await wait_for_page_ready(page)
    return response


async def _open_authenticated_page(profile: dict[str, Any], state_path: Path, page_url: str):
    ensure_playwright_event_loop()
    from playwright.async_api import async_playwright

    state = read_encrypted_storage_state(state_path)
    playwright = await async_playwright().start()
    try:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(storage_state=state)
        page = await context.new_page()
        response = await navigate_authenticated_target(page, page_url)
        return playwright, browser, context, page, response
    except Exception:
        await playwright.stop()
        raise


async def _assert_authenticated(profile: dict[str, Any], page: Any, response: Any) -> None:
    if response is not None and response.status in {401, 403}:
        raise UiAuthExpiredError(f"登录状态已失效（HTTP {response.status}）")
    final_url = page.url
    if _looks_like_login_redirect(final_url, str(_profile_value(profile, "login_url")), str(_profile_value(profile, "target_url"))):
        raise UiAuthExpiredError("页面已跳转到登录地址，请重新登录")
    selector = str(_profile_value(profile, "success_selector"))
    if selector and not await page.locator(selector).first.is_visible(timeout=3_000):
        raise UiAuthExpiredError("未检测到登录成功标识，请重新登录")


async def verify_auth_profile(profile: dict[str, Any], state_path: Path) -> dict[str, Any]:
    target_url = str(_profile_value(profile, "target_url") or _profile_value(profile, "login_url"))
    if not target_url:
        return {"valid": False, "reason": "未配置验证地址", "final_url": ""}
    playwright = browser = context = None
    try:
        playwright, browser, context, page, response = await _open_authenticated_page(profile, state_path, target_url)
        await _assert_authenticated(profile, page, response)
        return {"valid": True, "reason": "", "final_url": page.url}
    except UiAuthExpiredError as exc:
        return {"valid": False, "reason": str(exc), "final_url": ""}
    finally:
        if context is not None:
            await context.close()
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()


async def capture_authenticated_page(profile: dict[str, Any], state_path: Path, page_url: str) -> dict[str, Any]:
    playwright = browser = context = None
    try:
        playwright, browser, context, page, response = await _open_authenticated_page(profile, state_path, page_url)
        await _assert_authenticated(profile, page, response)
        return {
            "html": await page.content(),
            "screenshot": await page.screenshot(full_page=True, type="png"),
            "final_url": page.url,
            "title": await page.title(),
        }
    finally:
        if context is not None:
            await context.close()
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()
