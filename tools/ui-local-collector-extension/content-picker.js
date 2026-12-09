(() => {
  if (window.__aiTestHubPickerActive) return;
  window.__aiTestHubPickerActive = true;
  let saving = false;
  let savedCount = 0;
  let toastTimer = null;

  const overlay = document.createElement("div");
  overlay.id = "ai-test-hub-picker-overlay";
  overlay.style.cssText = [
    "position:fixed",
    "z-index:2147483646",
    "pointer-events:none",
    "border:2px solid #2563eb",
    "background:rgba(37,99,235,.08)",
    "border-radius:4px",
    "display:none",
  ].join(";");

  const toast = document.createElement("div");
  toast.id = "ai-test-hub-picker-toast";
  toast.textContent = "";
  toast.style.cssText = [
    "position:fixed",
    "top:12px",
    "right:12px",
    "z-index:2147483647",
    "max-width:min(300px,calc(100vw - 24px))",
    "pointer-events:none",
    "display:none",
    "padding:9px 12px",
    "border-radius:8px",
    "background:#0f172a",
    "color:#fff",
    "font:13px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif",
    "box-shadow:0 8px 24px rgba(15,23,42,.22)",
  ].join(";");

  document.documentElement.appendChild(overlay);
  document.documentElement.appendChild(toast);

  function showToast(message, duration = 2400) {
    if (toastTimer) clearTimeout(toastTimer);
    toast.textContent = message;
    toast.style.display = "block";
    toastTimer = duration > 0 ? setTimeout(() => {
      toast.style.display = "none";
      toastTimer = null;
    }, duration) : null;
  }

  showToast("AI Test Hub 点选模式：点击元素保存，按 Esc 退出", 2400);

  function cleanText(value, limit = 120) {
    return String(value || "").replace(/\s+/g, " ").trim().slice(0, limit);
  }

  function cssEscape(value) {
    if (window.CSS && typeof window.CSS.escape === "function") return window.CSS.escape(value);
    return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
  }

  function cssString(value) {
    return String(value).replace(/\\/g, "\\\\").replace(/'/g, "\\'");
  }

  function xpathString(value) {
    const text = String(value);
    if (!text.includes("'")) return "'" + text + "'";
    if (!text.includes('"')) return '"' + text + '"';
    return "concat('" + text.replace(/'/g, "',\"'\",'") + "')";
  }

  function playwrightString(value) {
    return "'" + String(value || "").replace(/\\/g, "\\\\").replace(/'/g, "\\'") + "'";
  }

  function attrSelector(name, value) {
    return "[" + name + "='" + cssString(value) + "']";
  }

  function uniqueCss(selector) {
    try {
      return document.querySelectorAll(selector).length === 1;
    } catch {
      return false;
    }
  }

  function cssPath(element) {
    for (const attr of ["data-testid", "data-test", "data-cy", "aria-label", "name"]) {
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
    if (element.id) return "//*[@id=" + xpathString(element.id) + "]";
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

  function roleFor(element, semantic) {
    const tag = element.tagName.toLowerCase();
    const type = String(element.getAttribute("type") || "").toLowerCase();
    const role = String(element.getAttribute("role") || "").toLowerCase();
    if (role) return role;
    if (tag === "button" || type === "button" || type === "submit" || semantic.type === "BUTTON") return "button";
    if (tag === "a") return "link";
    if (tag === "input" && type === "checkbox") return "checkbox";
    if (tag === "input" && type === "radio") return "radio";
    if (tag === "input" || tag === "textarea") return "textbox";
    if (tag === "select") return "combobox";
    return "";
  }

  function addCandidate(candidates, value, score, source) {
    if (!value || candidates.some((item) => item.value === value)) return;
    candidates.push({ strategy: "playwright", value, score, source });
  }

  function locatorCandidates(element) {
    const candidates = [];
    const semantic = normalizedType(element);
    const name = accessibleName(element);
    const role = roleFor(element, semantic);
    const visibleText = cleanText(element.innerText || element.textContent || "", 80);
    if (role && name) {
      addCandidate(candidates, "page.getByRole(" + playwrightString(role) + ", { name: " + playwrightString(name) + ", exact: true })", 100, "role");
    }
    if (element.getAttribute("placeholder")) {
      addCandidate(candidates, "page.getByPlaceholder(" + playwrightString(element.getAttribute("placeholder")) + ")", 94, "placeholder");
    }
    if (element.getAttribute("aria-label") && !role) {
      addCandidate(candidates, "page.getByLabel(" + playwrightString(element.getAttribute("aria-label")) + ")", 92, "aria-label");
    }
    for (const attr of ["data-testid", "data-test", "data-cy"]) {
      const value = element.getAttribute(attr);
      if (value) addCandidate(candidates, "page.getByTestId(" + playwrightString(value) + ")", 90, attr);
    }
    if (visibleText) {
      addCandidate(candidates, "page.getByText(" + playwrightString(visibleText) + ", { exact: true })", 82, "text");
    }
    const nameAttr = element.getAttribute("name");
    if (nameAttr) addCandidate(candidates, "page.locator(" + playwrightString(attrSelector("name", nameAttr)) + ")", 76, "name");
    addCandidate(candidates, "page.locator(" + playwrightString(cssPath(element)) + ")", 72, "css-path");
    addCandidate(candidates, "page.locator(" + playwrightString("xpath=" + xPath(element)) + ")", 68, "xpath");
    return candidates;
  }

  function safeAttributes(element) {
    const attributes = {};
    const blocked = /cookie|token|authorization|password|passwd|secret|session|mfa/i;
    for (const attr of element.getAttributeNames()) {
      if (blocked.test(attr)) continue;
      if (!/^(id|class|name|type|placeholder|aria-|title|alt|href|data-|role$)/i.test(attr)) continue;
      attributes[attr] = cleanText(element.getAttribute(attr), 240);
    }
    return attributes;
  }

  function payloadFor(element) {
    const rect = element.getBoundingClientRect();
    const semantic = normalizedType(element);
    const candidates = locatorCandidates(element);
    const primary = candidates[0] || { strategy: "css", value: cssPath(element), score: 70, source: "fallback" };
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
        rect: {
          x: Math.round(rect.x),
          y: Math.round(rect.y),
          width: Math.round(rect.width),
          height: Math.round(rect.height),
        },
      },
      raw_attributes: safeAttributes(element),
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
    if (toastTimer) clearTimeout(toastTimer);
    toast.style.display = "block";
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
    if (saving) return;
    const target = event.target;
    saving = true;
    showToast("正在保存点选元素…", 0);
    try {
      const response = await chrome.runtime.sendMessage({ type: "collector-picked-element", payload: payloadFor(target) });
      if (!response || !response.ok) throw new Error((response && response.message) || "保存点选元素失败");
      savedCount += 1;
      showToast(`已保存 ${response.element.name}，本次共 ${savedCount} 个；可继续选择，按 Esc 退出`, 2200);
      moveOverlay(target);
    } catch (error) {
      showToast((error.message || "保存点选元素失败") + "；可继续选择，按 Esc 退出", 3600);
    } finally {
      saving = false;
    }
  }

  function onKeyDown(event) {
    if (event.key === "Escape") shutdown("AI Test Hub 点选模式已退出");
  }

  window.addEventListener("mousemove", onMouseMove, true);
  window.addEventListener("click", onClick, true);
  window.addEventListener("keydown", onKeyDown, true);
})();
