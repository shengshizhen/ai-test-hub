# UI Element Picker Extension Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the existing Chrome/Edge local collector so users can click one page element and save it into Element Management as a pending-review element for later PageObject and script generation.

**Architecture:** Reuse the existing project-scoped local collector token flow and extension directory. Add a token-authenticated backend endpoint for single picked elements, then add a Manifest V3 content script that highlights hovered elements, intercepts the selected click, generates locator candidates, and posts the element to the backend through the service worker. Keep the existing full-page capture path intact.

**Tech Stack:** FastAPI, SQLAlchemy async ORM, Pydantic, React, Vitest, Pytest, Chrome Extension Manifest V3, WebExtension APIs.

## Global Constraints

- Reuse `tools/ui-local-collector-extension`; do not create a second extension.
- Picked elements must be saved with `review_status=pending_review`.
- Picked elements must use `source_kind=local_picker`.
- PageObject and script generation must consume only `review_status=accepted` elements.
- Do not upload Cookie, LocalStorage, SessionStorage, Authorization headers, passwords, or MFA secrets.
- Do not automatically scan the full page for all elements.
- Do not change the existing full-page local collector capture behavior.
- Do not commit changes unless the user explicitly asks.

---

## File Structure

- `backend/app/modules/automation/ui_router.py`
  - Owns collector token authentication, request schemas, and the new picked-element endpoint.
- `backend/tests/test_ui_local_collector.py`
  - Covers collector-token save, pending-review behavior, invalid token, cross-project isolation, and accept-to-official-list behavior.
- `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
  - Updates Element Management local collector drawer copy so users know the extension supports point-pick mode and pending review.
- `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
  - Covers local collector drawer instructions for point-pick mode.
- `tools/ui-local-collector-extension/manifest.json`
  - Registers the new `content-picker.js` file as a web-accessible script if needed and keeps required permissions.
- `tools/ui-local-collector-extension/service-worker.js`
  - Owns config loading, heartbeat, and picked-element upload.
- `tools/ui-local-collector-extension/popup.html`
  - Adds start/stop picker controls and last-picked status.
- `tools/ui-local-collector-extension/popup.css`
  - Styles picker controls and status.
- `tools/ui-local-collector-extension/popup.js`
  - Starts/stops point-pick mode in the active tab and shows results.
- `tools/ui-local-collector-extension/content-picker.js`
  - New injected content script for hover highlighting, click interception, selector generation, XPath generation, and element payload extraction.
- `tools/ui-local-collector-extension/README.md`
  - Documents installation and point-pick workflow.

---

### Task 1: Backend Picked Element Endpoint

**Files:**
- Modify: `backend/app/modules/automation/ui_router.py`
- Modify: `backend/tests/test_ui_local_collector.py`

**Interfaces:**
- Consumes: `_verify_local_collector_token(db, pid, collector_id, token) -> AutomationUiLocalCollector`
- Consumes: `element_out(element: AutomationUiElement) -> dict`
- Consumes: `ui_imports.sync_project_elements_file(db, project_id)` from existing review flow only
- Produces: `POST /api/projects/{pid}/automation/ui/local-collectors/{collector_id}/picked-elements`
- Produces request model `PickedElementIn`
- Produces helper `_picked_element_confidence(locator_candidates: list[dict[str, Any]]) -> int`

- [ ] **Step 1: Add failing backend test for saving a picked element**

Add this test to `backend/tests/test_ui_local_collector.py` after `test_local_collector_capture_reuses_element_import_pipeline`:

```python
@pytest.mark.asyncio
async def test_local_collector_picked_element_enters_pending_review_and_accepts(client):
    project_id = await _create_project(client, "colpicker")
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Chrome 点选器"},
    )
    assert created.status_code == 201, created.text
    collector = created.json()

    payload = {
        "page_name": "登录页",
        "page_url": "https://example.test/login",
        "page_title": "登录页",
        "name": "登录按钮",
        "selector": "[data-testid='login-submit']",
        "selector_type": "css",
        "description": "button 登录 登录按钮",
        "locator_candidates": [
            {"strategy": "css", "value": "[data-testid='login-submit']", "score": 100, "source": "data-testid"},
            {"strategy": "xpath", "value": "//*[@data-testid='login-submit']", "score": 88, "source": "xpath"},
        ],
        "semantic_evidence": {
            "tag": "button",
            "role": "button",
            "visible_text": "登录",
            "accessible_name": "登录",
            "normalized_type": "BUTTON",
            "normalized_action": "click",
            "rect": {"x": 12, "y": 24, "width": 88, "height": 32},
        },
        "raw_attributes": {"data-testid": "login-submit", "class": "primary"},
    }

    response = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )

    assert response.status_code == 201, response.text
    element = response.json()
    assert element["name"] == "登录按钮"
    assert element["page_name"] == "登录页"
    assert element["page_url"] == "https://example.test/login"
    assert element["selector"] == "[data-testid='login-submit']"
    assert element["selector_type"] == "css"
    assert element["source_kind"] == "local_picker"
    assert element["review_status"] == "pending_review"
    assert element["confidence_score"] == 100
    assert element["confidence_details"]["source"] == "local_picker"
    assert element["confidence_details"]["collector_id"] == collector["id"]
    assert element["confidence_details"]["locator_candidates"][0]["source"] == "data-testid"
    assert element["confidence_details"]["semantic_evidence"]["normalized_action"] == "click"

    official = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert official.status_code == 200
    assert all(item["id"] != element["id"] for item in official.json())

    reviews = await client.get(f"/api/projects/{project_id}/automation/ui/element-reviews")
    assert reviews.status_code == 200
    assert any(item["id"] == element["id"] for item in reviews.json())

    accepted = await client.post(
        f"/api/projects/{project_id}/automation/ui/elements/{element['id']}/review",
        json={"action": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["review_status"] == "accepted"

    official_after_accept = await client.get(f"/api/projects/{project_id}/automation/ui/elements")
    assert any(item["id"] == element["id"] for item in official_after_accept.json())

    collectors = await client.get(f"/api/projects/{project_id}/automation/ui/local-collectors")
    assert collectors.json()[0]["last_capture_at"] is not None
```

- [ ] **Step 2: Add failing backend test for token and project isolation**

Add this test to `backend/tests/test_ui_local_collector.py`:

```python
@pytest.mark.asyncio
async def test_local_collector_picked_element_rejects_invalid_token_and_cross_project(client):
    project_id = await _create_project(client, "colpickerinvalid")
    other_project = await client.post("/api/projects", json={"name": "Other Picker Project"})
    assert other_project.status_code == 201, other_project.text
    other_project_id = other_project.json()["id"]
    created = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors",
        json={"name": "Picker"},
    )
    collector = created.json()
    payload = {
        "page_name": "首页",
        "page_url": "https://example.test/home",
        "name": "搜索按钮",
        "selector": "#search",
        "selector_type": "css",
    }

    invalid = await client.post(
        f"/api/projects/{project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": "invalid"},
        json=payload,
    )
    assert invalid.status_code == 403

    cross_project = await client.post(
        f"/api/projects/{other_project_id}/automation/ui/local-collectors/{collector['id']}/picked-elements",
        headers={"X-Collector-Token": collector["token"]},
        json=payload,
    )
    assert cross_project.status_code == 403
```

- [ ] **Step 3: Run backend tests to verify they fail**

Run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest --basetemp ..\temp\pytest-picker-red tests\test_ui_local_collector.py::test_local_collector_picked_element_enters_pending_review_and_accepts tests\test_ui_local_collector.py::test_local_collector_picked_element_rejects_invalid_token_and_cross_project -q
```

Expected: FAIL with 404 for `/picked-elements`.

- [ ] **Step 4: Add request models and confidence helper**

In `backend/app/modules/automation/ui_router.py`, add after `class CollectorHeartbeatIn` or near collector schemas:

```python
class PickedElementIn(BaseModel):
    page_name: str = Field(default="", max_length=160)
    page_url: str = Field(default="", max_length=512)
    page_title: str = Field(default="", max_length=512)
    name: str = Field(min_length=1, max_length=160)
    selector: str = Field(min_length=1, max_length=512)
    selector_type: str = Field(default="css", max_length=32)
    description: str = ""
    locator_candidates: list[dict[str, Any]] = Field(default_factory=list)
    semantic_evidence: dict[str, Any] = Field(default_factory=dict)
    raw_attributes: dict[str, Any] = Field(default_factory=dict)
```

Add helper near collector helpers:

```python
def _picked_element_confidence(locator_candidates: list[dict[str, Any]]) -> int:
    scores = []
    for item in locator_candidates or []:
        try:
            scores.append(int(item.get("score", 0)))
        except (TypeError, ValueError):
            continue
    if scores:
        return max(1, min(max(scores), 100))
    return 70
```

- [ ] **Step 5: Add picked-elements endpoint**

In `backend/app/modules/automation/ui_router.py`, add this route after `upload_local_collector_capture`:

```python
@router.post("/local-collectors/{collector_id}/picked-elements", status_code=201)
async def create_local_collector_picked_element(
    pid: int,
    collector_id: int,
    payload: PickedElementIn,
    collector_token: str = Header(default="", alias="X-Collector-Token"),
    db: AsyncSession = Depends(get_session),
):
    collector = await _verify_local_collector_token(db, pid, collector_id, collector_token)
    page_name = (payload.page_name or payload.page_title or payload.page_url or "").strip()
    confidence_details = {
        "score": _picked_element_confidence(payload.locator_candidates),
        "risk_level": "low" if payload.locator_candidates else "medium",
        "source": "local_picker",
        "collector_id": collector.id,
        "collector_name": collector.name,
        "page_title": payload.page_title.strip(),
        "locator_candidates": payload.locator_candidates,
        "semantic_evidence": payload.semantic_evidence,
        "raw_attributes": payload.raw_attributes,
    }
    element = AutomationUiElement(
        project_id=pid,
        name=payload.name.strip(),
        page_name=page_name[:160],
        page_url=payload.page_url.strip(),
        selector=payload.selector.strip(),
        selector_type=(payload.selector_type or "css").strip() or "css",
        description=payload.description.strip(),
        source_kind="local_picker",
        confidence_score=confidence_details["score"],
        confidence_details=confidence_details,
        review_status="pending_review",
    )
    db.add(element)
    collector.last_capture_at = _collector_now()
    collector.last_seen_at = _collector_now()
    await db.commit()
    await db.refresh(element)
    return element_out(element)
```

- [ ] **Step 6: Run backend tests to verify pass**

Run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest --basetemp ..\temp\pytest-picker-green tests\test_ui_local_collector.py::test_local_collector_picked_element_enters_pending_review_and_accepts tests\test_ui_local_collector.py::test_local_collector_picked_element_rejects_invalid_token_and_cross_project -q
```

Expected: PASS.

---

### Task 2: Extension Point-Pick Content Script

**Files:**
- Modify: `tools/ui-local-collector-extension/manifest.json`
- Modify: `tools/ui-local-collector-extension/service-worker.js`
- Create: `tools/ui-local-collector-extension/content-picker.js`

**Interfaces:**
- Consumes: storage config keys `server_url`, `project_id`, `collector_id`, `collector_token`, `page_name`
- Produces content script message `collector-picked-element`
- Produces service worker message `start-picker`
- Produces service worker message `stop-picker`
- Produces backend call `POST /api/projects/{project_id}/automation/ui/local-collectors/{collector_id}/picked-elements`

- [ ] **Step 1: Add extension syntax smoke test**

Create or update a small verification command in the plan execution notes; no repo test harness is required. The execution command is:

```powershell
node --check tools/ui-local-collector-extension/service-worker.js
node --check tools/ui-local-collector-extension/popup.js
node --check tools/ui-local-collector-extension/content-picker.js
```

Expected before implementation: FAIL because `content-picker.js` does not exist.

- [ ] **Step 2: Update manifest metadata**

Modify `tools/ui-local-collector-extension/manifest.json`:

```json
{
  "manifest_version": 3,
  "name": "AI Test Hub UI 本地采集器",
  "version": "0.2.0",
  "description": "采集当前 Chrome/Edge 已登录标签页的 DOM、截图，或点选单个元素并保存到 AI Test Hub。",
  "permissions": [
    "activeTab",
    "scripting",
    "storage",
    "alarms"
  ],
  "host_permissions": [
    "http://*/*",
    "https://*/*"
  ],
  "background": {
    "service_worker": "service-worker.js"
  },
  "action": {
    "default_title": "AI Test Hub UI 采集器",
    "default_popup": "popup.html"
  }
}
```

- [ ] **Step 3: Add picked-element upload to service worker**

Modify `tools/ui-local-collector-extension/service-worker.js` by adding these functions after `heartbeatUrl`:

```javascript
function pickedElementUrl(config) {
  return normalizeServerUrl(config.server_url) + "/api/projects/" + config.project_id + "/automation/ui/local-collectors/" + config.collector_id + "/picked-elements";
}

function validateConfig(config) {
  if (!config.server_url || !/^https?:\/\//i.test(config.server_url)) throw new Error("请先配置平台地址");
  if (!config.project_id) throw new Error("请先配置项目 ID");
  if (!config.collector_id) throw new Error("请先配置采集器 ID");
  if (!config.collector_token) throw new Error("请先配置采集器令牌");
}

async function uploadPickedElement(elementPayload) {
  const config = await loadConfig();
  validateConfig(config);
  const response = await fetch(pickedElementUrl(config), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Collector-Token": config.collector_token,
    },
    body: JSON.stringify({
      ...elementPayload,
      page_name: elementPayload.page_name || config.page_name || elementPayload.page_title || "",
    }),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "保存点选元素失败：" + response.status);
  }
  return response.json();
}
```

Extend the `chrome.runtime.onMessage.addListener` branch to handle:

```javascript
if (message && message.type === "collector-picked-element") {
  uploadPickedElement(message.payload)
    .then((element) => sendResponse({ ok: true, element }))
    .catch((error) => sendResponse({ ok: false, message: error.message }));
  return true;
}
return false;
```

Keep the existing `collector-heartbeat` behavior unchanged.

- [ ] **Step 4: Add content-picker.js**

Create `tools/ui-local-collector-extension/content-picker.js`:

```javascript
(() => {
  if (window.__aiTestHubPickerActive) return;
  window.__aiTestHubPickerActive = true;

  const overlay = document.createElement("div");
  overlay.id = "ai-test-hub-picker-overlay";
  overlay.style.cssText = "position:fixed;z-index:2147483646;pointer-events:none;border:2px solid #2563eb;background:rgba(37,99,235,.08);border-radius:4px;display:none;";

  const toast = document.createElement("div");
  toast.id = "ai-test-hub-picker-toast";
  toast.textContent = "AI Test Hub 点选模式：点击元素保存，按 Esc 退出";
  toast.style.cssText = "position:fixed;top:12px;right:12px;z-index:2147483647;padding:9px 12px;border-radius:8px;background:#0f172a;color:#fff;font:13px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;box-shadow:0 8px 24px rgba(15,23,42,.22);";

  document.documentElement.appendChild(overlay);
  document.documentElement.appendChild(toast);

  function cleanText(value, limit = 120) {
    return String(value || "").replace(/\s+/g, " ").trim().slice(0, limit);
  }

  function cssEscape(value) {
    if (window.CSS && typeof window.CSS.escape === "function") return window.CSS.escape(value);
    return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
  }

  function attrSelector(name, value) {
    return "[" + name + "='" + String(value).replace(/'/g, "\\'") + "']";
  }

  function uniqueCss(selector) {
    try {
      return document.querySelectorAll(selector).length === 1;
    } catch {
      return false;
    }
  }

  function cssPath(element) {
    const stableAttrs = ["data-testid", "data-test", "data-cy", "aria-label", "name"];
    for (const attr of stableAttrs) {
      const value = element.getAttribute(attr);
      if (value) {
        const selector = attrSelector(attr, value);
        if (uniqueCss(selector)) return selector;
      }
    }
    if (element.id) {
      const selector = "#" + cssEscape(element.id);
      if (uniqueCss(selector)) return selector;
    }
    const parts = [];
    let current = element;
    while (current && current.nodeType === Node.ELEMENT_NODE && current !== document.documentElement) {
      let part = current.tagName.toLowerCase();
      if (current.id) {
        part += "#" + cssEscape(current.id);
        parts.unshift(part);
        break;
      }
      const parent = current.parentElement;
      if (parent) {
        const siblings = Array.from(parent.children).filter((item) => item.tagName === current.tagName);
        if (siblings.length > 1) part += ":nth-of-type(" + (siblings.indexOf(current) + 1) + ")";
      }
      parts.unshift(part);
      current = parent;
    }
    return parts.join(" > ");
  }

  function xPath(element) {
    if (element.id) return "//*[@id='" + element.id.replace(/'/g, "\\'") + "']";
    const parts = [];
    let current = element;
    while (current && current.nodeType === Node.ELEMENT_NODE) {
      let index = 1;
      let sibling = current.previousElementSibling;
      while (sibling) {
        if (sibling.tagName === current.tagName) index += 1;
        sibling = sibling.previousElementSibling;
      }
      parts.unshift(current.tagName.toLowerCase() + "[" + index + "]");
      current = current.parentElement;
    }
    return "/" + parts.join("/");
  }

  function accessibleName(element) {
    return cleanText(
      element.getAttribute("aria-label") ||
      element.getAttribute("placeholder") ||
      element.getAttribute("title") ||
      element.getAttribute("alt") ||
      element.innerText ||
      element.textContent ||
      element.getAttribute("name") ||
      element.id ||
      element.tagName.toLowerCase()
    );
  }

  function normalizedType(element) {
    const tag = element.tagName.toLowerCase();
    const type = String(element.getAttribute("type") || "").toLowerCase();
    const role = String(element.getAttribute("role") || "").toLowerCase();
    if (tag === "input" && type === "checkbox") return { type: "CHECKBOX", action: "check" };
    if (tag === "input" || tag === "textarea" || tag === "select") return { type: "INPUT", action: "fill" };
    if (tag === "img") return { type: "IMAGE", action: "screenshot" };
    if (tag === "button" || role === "button" || type === "button" || type === "submit") return { type: "BUTTON", action: "click" };
    if (tag === "a") return { type: "LINK", action: "click" };
    return { type: "ELEMENT", action: "click" };
  }

  function locatorCandidates(element) {
    const candidates = [];
    for (const attr of ["data-testid", "data-test", "data-cy"]) {
      const value = element.getAttribute(attr);
      if (value) candidates.push({ strategy: "css", value: attrSelector(attr, value), score: 100, source: attr });
    }
    if (element.id) candidates.push({ strategy: "css", value: "#" + cssEscape(element.id), score: 95, source: "id" });
    const aria = element.getAttribute("aria-label");
    if (aria) candidates.push({ strategy: "css", value: attrSelector("aria-label", aria), score: 90, source: "aria-label" });
    const name = element.getAttribute("name");
    if (name) candidates.push({ strategy: "css", value: attrSelector("name", name), score: 86, source: "name" });
    candidates.push({ strategy: "css", value: cssPath(element), score: 72, source: "css-path" });
    candidates.push({ strategy: "xpath", value: xPath(element), score: 68, source: "xpath" });
    return candidates.filter((item, index, list) => item.value && list.findIndex((other) => other.strategy === item.strategy && other.value === item.value) === index);
  }

  function payloadFor(element) {
    const rect = element.getBoundingClientRect();
    const semantic = normalizedType(element);
    const candidates = locatorCandidates(element);
    const primary = candidates[0] || { strategy: "css", value: cssPath(element), score: 70, source: "fallback" };
    const attributes = {};
    for (const attr of ["id", "class", "name", "type", "placeholder", "aria-label", "title", "alt", "href", "data-testid", "data-test", "data-cy", "role"]) {
      const value = element.getAttribute(attr);
      if (value) attributes[attr] = cleanText(value, 240);
    }
    const name = accessibleName(element);
    return {
      page_name: document.title || location.href,
      page_url: location.href,
      page_title: document.title || "",
      name,
      selector: primary.value,
      selector_type: primary.strategy,
      description: [element.tagName.toLowerCase(), semantic.type, name].filter(Boolean).join(" "),
      locator_candidates: candidates,
      semantic_evidence: {
        tag: element.tagName.toLowerCase(),
        role: element.getAttribute("role") || "",
        input_type: element.getAttribute("type") || "",
        visible_text: cleanText(element.innerText || element.textContent || "", 200),
        accessible_name: name,
        normalized_type: semantic.type,
        normalized_action: semantic.action,
        rect: { x: Math.round(rect.x), y: Math.round(rect.y), width: Math.round(rect.width), height: Math.round(rect.height) },
      },
      raw_attributes: attributes,
    };
  }

  function moveOverlay(element) {
    if (!element || element === overlay || element === toast) return;
    const rect = element.getBoundingClientRect();
    overlay.style.display = "block";
    overlay.style.left = Math.max(0, rect.left) + "px";
    overlay.style.top = Math.max(0, rect.top) + "px";
    overlay.style.width = Math.max(0, rect.width) + "px";
    overlay.style.height = Math.max(0, rect.height) + "px";
  }

  function shutdown(message) {
    window.__aiTestHubPickerActive = false;
    window.removeEventListener("mousemove", onMouseMove, true);
    window.removeEventListener("click", onClick, true);
    window.removeEventListener("keydown", onKeyDown, true);
    overlay.remove();
    toast.textContent = message || "AI Test Hub 点选模式已退出";
    setTimeout(() => toast.remove(), 1200);
  }

  function onMouseMove(event) {
    moveOverlay(event.target);
  }

  async function onClick(event) {
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
    const target = event.target;
    toast.textContent = "正在保存点选元素...";
    const response = await chrome.runtime.sendMessage({ type: "collector-picked-element", payload: payloadFor(target) });
    if (!response || !response.ok) {
      toast.textContent = (response && response.message) || "保存点选元素失败";
      return;
    }
    shutdown("已保存到元素管理待审核：" + response.element.name);
  }

  function onKeyDown(event) {
    if (event.key === "Escape") shutdown("AI Test Hub 点选模式已退出");
  }

  window.addEventListener("mousemove", onMouseMove, true);
  window.addEventListener("click", onClick, true);
  window.addEventListener("keydown", onKeyDown, true);
})();
```

- [ ] **Step 5: Add service-worker start/stop injection handlers**

In `tools/ui-local-collector-extension/service-worker.js`, add a message branch before the heartbeat branch:

```javascript
if (message && message.type === "start-picker") {
  chrome.scripting.executeScript({
    target: { tabId: message.tabId },
    files: ["content-picker.js"],
  }).then(() => sendResponse({ ok: true })).catch((error) => sendResponse({ ok: false, message: error.message }));
  return true;
}
```

For minimal version, `stop-picker` can be handled by page `Esc`; popup stop support is added in Task 3 by injecting a small script to dispatch Escape.

- [ ] **Step 6: Run extension syntax checks**

Run:

```powershell
node --check tools/ui-local-collector-extension/service-worker.js
node --check tools/ui-local-collector-extension/content-picker.js
```

Expected: PASS.

---

### Task 3: Extension Popup Controls

**Files:**
- Modify: `tools/ui-local-collector-extension/popup.html`
- Modify: `tools/ui-local-collector-extension/popup.css`
- Modify: `tools/ui-local-collector-extension/popup.js`
- Modify: `tools/ui-local-collector-extension/README.md`

**Interfaces:**
- Consumes service worker message `{ type: "start-picker", tabId: number }`
- Produces popup controls `#startPicker`, `#stopPicker`, `#pickerStatus`

- [ ] **Step 1: Add popup controls**

Modify `tools/ui-local-collector-extension/popup.html` by adding this block after the existing capture panel:

```html
<section class="panel picker-panel">
  <div>
    <strong>点选元素</strong>
    <p>开启后在页面中悬浮高亮元素，点击目标元素后保存到平台待审核。</p>
  </div>
  <div class="picker-actions">
    <button id="startPicker" class="primary" type="button">开始点选元素</button>
    <button id="stopPicker" class="secondary" type="button">停止点选</button>
  </div>
  <div id="pickerStatus" class="current-page">未开启点选模式</div>
</section>
```

- [ ] **Step 2: Add popup styles**

Append to `tools/ui-local-collector-extension/popup.css`:

```css
.picker-panel strong {
  color: #0f172a;
  font-size: 13px;
}

.picker-panel p {
  margin: 4px 0 0;
  color: #64748b;
  font-size: 12px;
  line-height: 1.5;
}

.picker-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
```

- [ ] **Step 3: Wire popup buttons**

Modify `tools/ui-local-collector-extension/popup.js`:

Add selectors:

```javascript
const startPickerButton = document.querySelector("#startPicker");
const stopPickerButton = document.querySelector("#stopPicker");
const pickerStatus = document.querySelector("#pickerStatus");
```

Add functions:

```javascript
async function startPicker() {
  const config = currentConfig();
  validateConfig(config);
  if (!activeTab || !activeTab.id) throw new Error("未找到当前标签页");
  if (!/^https?:/i.test(activeTab.url || "")) throw new Error("仅支持 HTTP/HTTPS 页面点选");
  await chrome.storage.local.set(config);
  const result = await chrome.runtime.sendMessage({ type: "start-picker", tabId: activeTab.id });
  if (!result || !result.ok) throw new Error((result && result.message) || "启动点选模式失败");
  pickerStatus.textContent = "点选模式已开启：请在页面中点击目标元素，按 Esc 可退出";
  showMessage("点选模式已开启，请回到页面点击目标元素", "success");
}

async function stopPicker() {
  if (!activeTab || !activeTab.id) return;
  await chrome.scripting.executeScript({
    target: { tabId: activeTab.id },
    func: () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })),
  });
  pickerStatus.textContent = "点选模式已停止";
}
```

Add listeners:

```javascript
startPickerButton.addEventListener("click", () => startPicker().catch((error) => showMessage(error.message, "error")));
stopPickerButton.addEventListener("click", () => stopPicker().catch((error) => showMessage(error.message, "error")));
```

- [ ] **Step 4: Update README workflow**

Append to `tools/ui-local-collector-extension/README.md`:

```markdown
## 点选单个元素

1. 在 AI Test Hub 元素管理中创建本地采集器，并将连接信息填入扩展。
2. 打开目标业务页面并完成登录。
3. 点击扩展中的“开始点选元素”。
4. 回到业务页面，鼠标悬浮时会看到蓝色高亮框。
5. 点击目标元素，本次点击不会触发业务操作，而是保存元素信息。
6. 回到 AI Test Hub 元素管理，打开“待审核”。
7. 确认元素名称、页面和定位器后点击“采纳”。

点选元素会先进入待审核；只有采纳后的元素才会参与 PageObject 封装和 UI 自动化脚本生成。
```

- [ ] **Step 5: Run extension syntax checks**

Run:

```powershell
node --check tools/ui-local-collector-extension/popup.js
node --check tools/ui-local-collector-extension/service-worker.js
node --check tools/ui-local-collector-extension/content-picker.js
```

Expected: PASS.

---

### Task 4: Element Management Copy and Review Visibility

**Files:**
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`
- Modify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`

**Interfaces:**
- Consumes: existing `UiElementPage`
- Produces: local collector drawer text that mentions point-pick mode and pending review

- [ ] **Step 1: Add failing frontend test for picker guidance**

Modify the existing test `manages local collectors and shows the one-time connection token` in `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx` by adding these assertions after the drawer opens:

```javascript
expect(drawer.getByText(/点选元素/)).toBeInTheDocument();
expect(drawer.getByText(/待审核/)).toBeInTheDocument();
expect(drawer.getByText(/PageObject/)).toBeInTheDocument();
```

- [ ] **Step 2: Run frontend test to verify it fails**

Run:

```powershell
cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "manages local collectors"
```

Expected: FAIL because the drawer does not mention point-pick mode yet.

- [ ] **Step 3: Update collector drawer instructions**

In `frontend/src/pages/workspace/AutomationWorkbenchPages.jsx`, find the local collector drawer copy around the `Drawer title="本地采集器"` block. Replace the short description with:

```jsx
<div>
  <b>项目本地采集器</b>
  <span>采集当前 Chrome/Edge 已登录标签页的 DOM 和可见截图，也可开启点选元素模式，将点击的单个元素保存到待审核。</span>
</div>
```

Update the notice text to include:

```jsx
<div className="automation-collector-notice">
  采集器仅在用户主动点击时读取当前标签页，不会上传 Cookie、账号密码、LocalStorage 或 MFA 信息。点选元素会先进入待审核，采纳后才参与 PageObject 封装和脚本生成。所属项目：{currentProject?.name || projectId}
</div>
```

- [ ] **Step 4: Run frontend test to verify pass**

Run:

```powershell
cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx -t "manages local collectors"
```

Expected: PASS.

---

### Task 5: Final Verification

**Files:**
- Verify: `backend/tests/test_ui_local_collector.py`
- Verify: `frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx`
- Verify: `tools/ui-local-collector-extension/*.js`
- Verify: `tools/ui-local-collector-extension/manifest.json`

- [ ] **Step 1: Run backend collector tests**

Run:

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest --basetemp ..\temp\pytest-picker-final tests\test_ui_local_collector.py -q
```

Expected: PASS.

- [ ] **Step 2: Run frontend workspace tests**

Run:

```powershell
cd frontend
npm test -- --run src/pages/workspace/AutomationWorkbenchPages.test.jsx
```

Expected: PASS.

- [ ] **Step 3: Run frontend production build**

Run:

```powershell
cd frontend
npm run build
```

Expected: PASS. Vite may still warn about large chunks; this is existing behavior unless new errors appear.

- [ ] **Step 4: Validate extension files**

Run:

```powershell
node --check tools/ui-local-collector-extension/service-worker.js
node --check tools/ui-local-collector-extension/popup.js
node --check tools/ui-local-collector-extension/content-picker.js
node -e "JSON.parse(require('fs').readFileSync('tools/ui-local-collector-extension/manifest.json','utf8')); console.log('manifest ok')"
```

Expected: all commands exit 0 and print `manifest ok`.

- [ ] **Step 5: Inspect diff**

Run:

```powershell
git diff --check -- backend/app/modules/automation/ui_router.py backend/tests/test_ui_local_collector.py frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx tools/ui-local-collector-extension/manifest.json tools/ui-local-collector-extension/service-worker.js tools/ui-local-collector-extension/popup.html tools/ui-local-collector-extension/popup.css tools/ui-local-collector-extension/popup.js tools/ui-local-collector-extension/content-picker.js tools/ui-local-collector-extension/README.md
git status --short -- backend/app/modules/automation/ui_router.py backend/tests/test_ui_local_collector.py frontend/src/pages/workspace/AutomationWorkbenchPages.jsx frontend/src/pages/workspace/AutomationWorkbenchPages.test.jsx tools/ui-local-collector-extension docs/superpowers/specs/2026-08-03-ui-element-picker-extension-design.md docs/superpowers/plans/2026-08-03-ui-element-picker-extension.md
```

Expected: `git diff --check` has no whitespace errors. `git status` shows only intentional files plus any pre-existing unrelated workspace changes.
