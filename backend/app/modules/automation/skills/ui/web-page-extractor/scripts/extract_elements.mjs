/**
 * Web Page Element Extractor
 *
 * Usage:
 *   const { extractElements } = await import("<skill-root>/scripts/extract_elements.mjs");
 *   const elements = await extractElements(tab, { deduplicate: true, maxDepth: 10 });
 *
 * This script is designed to be used within the Codex in-app browser runtime.
 * `tab` is the Playwright page object obtained via `browser.tabs.create()` or `browser.tabs.current()`.
 */

/**
 * Recursively extract all visible DOM elements from a page.
 * @param {object} tab - Playwright tab object from browser-client
 * @param {object} options
 * @param {boolean} options.deduplicate - Remove duplicate entries (default: true)
 * @param {number} options.maxDepth - Max DOM traversal depth (default: 10)
 * @returns {Promise<Array<object>>} - Array of element info objects
 */
export async function extractElements(tab, { deduplicate = true, maxDepth = 10 } = {}) {
  const rawElements = await tab.playwright.evaluate((depthLimit) => {
    const seenKeys = new Set();
    const items = [];

    function getInfo(el, depth) {
      if (depth > depthLimit) return null;
      if (el.nodeType !== Node.ELEMENT_NODE) return null;
      const tag = el.tagName ? el.tagName.toLowerCase() : '';
      if (tag === "script" || tag === "style" || tag === "noscript") return null;

      const rect = el.getBoundingClientRect?.();
      const isVisible = rect
        && rect.width > 0 && rect.height > 0
        && rect.top >= 0 && rect.left >= 0
        && rect.top <= (window.innerHeight || document.documentElement.clientHeight)
        && rect.left <= (window.innerWidth || document.documentElement.clientWidth);

      if (!isVisible) return null;

      const contentEditable = el.getAttribute("contenteditable") || "";
      const isContentEditable = el.isContentEditable === true || contentEditable.toLowerCase() === "true";
      const editableSelector = "textarea, input:not([type='hidden']), [contenteditable='true'], [role='textbox']";
      const editableDescendants = isContentEditable ? [] : Array.from(el.querySelectorAll(editableSelector));
      const editableNode = editableDescendants.find(node => {
        const nodeRect = node.getBoundingClientRect?.();
        return nodeRect && nodeRect.width > 0 && nodeRect.height > 0;
      }) || editableDescendants[0] || null;
      const editableDescendant = editableNode ? {
        tag: editableNode.tagName ? editableNode.tagName.toLowerCase() : "",
        id: editableNode.id || "",
        className: (editableNode.className && typeof editableNode.className === "string") ? editableNode.className.trim() : "",
        text: (editableNode.textContent || "").trim().substring(0, 200),
        placeholder: editableNode.getAttribute("placeholder") || "",
        type: editableNode.getAttribute("type") || "",
        name: editableNode.getAttribute("name") || "",
        role: editableNode.getAttribute("role") || "",
        ariaLabel: editableNode.getAttribute("aria-label") || "",
        dataTestid: editableNode.getAttribute("data-testid") || "",
        contentEditable: editableNode.getAttribute("contenteditable") || "",
        isContentEditable: editableNode.isContentEditable === true || editableNode.getAttribute("contenteditable") === "true",
        readOnly: editableNode.hasAttribute("readonly"),
        disabled: editableNode.hasAttribute("disabled"),
        inputMode: editableNode.getAttribute("inputmode") || "",
        ariaReadOnly: editableNode.getAttribute("aria-readonly") || "",
      } : null;

      const info = {
        tag,
        id: el.id || "",
        className: (el.className && typeof el.className === "string") ? el.className.trim() : "",
        text: (el.textContent || "").trim().substring(0, 200),
        placeholder: el.getAttribute("placeholder") || "",
        href: el.getAttribute("href") || "",
        type: el.getAttribute("type") || "",
        name: el.getAttribute("name") || "",
        role: el.getAttribute("role") || "",
        ariaLabel: el.getAttribute("aria-label") || "",
        value: el.getAttribute("value") || "",
        src: el.getAttribute("src") || "",
        alt: el.getAttribute("alt") || "",
        dataTestid: el.getAttribute("data-testid") || "",
        contentEditable,
        isContentEditable,
        readOnly: el.hasAttribute("readonly"),
        disabled: el.hasAttribute("disabled"),
        inputMode: el.getAttribute("inputmode") || "",
        ariaReadOnly: el.getAttribute("aria-readonly") || "",
        isEditorContainer: !isContentEditable && Boolean(editableDescendant),
        editableDescendantCount: editableDescendants.length,
        editableDescendant,
        depth,
      };

      const hasContent = info.id || info.className || info.text || info.placeholder
        || info.href || info.type || info.name || info.role
        || info.ariaLabel || info.src || info.alt || info.dataTestid
        || info.isContentEditable || info.isEditorContainer;

      return hasContent ? info : null;
    }

    function walk(node, depth) {
      const info = getInfo(node, depth);
      if (info) {
        const key = `${info.tag}:${info.id}:${info.className}:${info.text.substring(0, 50)}:${info.href}:${info.contentEditable}:${info.role}`;
        if (!seenKeys.has(key)) {
          seenKeys.add(key);
          items.push(info);
        }
      }
      if (node.children && depth < depthLimit) {
        for (const child of node.children) {
          walk(child, depth + 1);
        }
      }
    }

    walk(document.body, 0);
    return items;
  }, maxDepth);

  return rawElements;
}

/**
 * Extract page metadata and structural information.
 * @param {object} tab - Playwright tab object
 * @returns {Promise<object>} - Page analysis result
 */
export async function analyzePage(tab) {
  const analysis = await tab.playwright.evaluate(() => {
    const result = {
      title: document.title || "",
      url: window.location.href,
      baseUrl: window.location.origin + window.location.pathname,
      metaDescription: "",
      metaKeywords: "",
      headings: { h1: [], h2: [], h3: [] },
      forms: [],
      links: { total: 0, internal: 0, external: 0 },
      buttons: [],
      inputs: [],
      images: [],
      hasSearch: false,
      hasLoginForm: false,
      hasNavigation: false,
      hasTable: false,
      hasList: false,
      hasIframe: false,
      hasDialog: false,
      hasPagination: false,
      hasUpload: false,
      hasChart: false,
      hasEditor: false,
    };

    const metaDesc = document.querySelector("meta[name=\"description\"]");
    if (metaDesc) result.metaDescription = metaDesc.getAttribute("content") || "";
    const metaKw = document.querySelector("meta[name=\"keywords\"]");
    if (metaKw) result.metaKeywords = metaKw.getAttribute("content") || "";

    document.querySelectorAll("h1, h2, h3").forEach(h => {
      const text = (h.textContent || "").trim().substring(0, 100);
      if (text) result.headings[h.tagName.toLowerCase()].push(text);
    });

    document.querySelectorAll("form").forEach(f => {
      result.forms.push({
        id: f.id || "",
        action: f.getAttribute("action") || "",
        method: (f.getAttribute("method") || "get").toUpperCase(),
        inputs: f.querySelectorAll("input, select, textarea").length,
        submitBtn: !!f.querySelector("button[type=\"submit\"], input[type=\"submit\"]"),
      });
    });

    const allLinks = document.querySelectorAll("a[href]");
    result.links.total = allLinks.length;
    allLinks.forEach(a => {
      const href = a.getAttribute("href") || "";
      if (href.startsWith("http") && !href.includes(window.location.host)) {
        result.links.external++;
      } else if (href && !href.startsWith("#") && !href.startsWith("javascript:")) {
        result.links.internal++;
      }
    });

    document.querySelectorAll("button, [role=\"button\"], input[type=\"submit\"], input[type=\"button\"]").forEach(b => {
      const text = (b.textContent || b.getAttribute("value") || "").trim().substring(0, 80);
      if (text || b.id) {
        result.buttons.push({
          id: b.id || "",
          text: text,
          type: b.getAttribute("type") || "",
          class: (b.className && typeof b.className === "string") ? b.className.trim().substring(0, 60) : "",
        });
      }
    });

    document.querySelectorAll("input:not([type=\"hidden\"]), select, textarea").forEach(el => {
      const type = el.getAttribute("type") || (el.tagName === "SELECT" ? "select" : el.tagName === "TEXTAREA" ? "textarea" : "text");
      const info = { type, name: el.getAttribute("name") || "", id: el.id || "", placeholder: el.getAttribute("placeholder") || "", required: el.hasAttribute("required") };
      result.inputs.push(info);
      if (type === "file") result.hasUpload = true;
    });

    document.querySelectorAll("img").forEach(img => {
      const rect = img.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        result.images.push({ src: img.getAttribute("src") || "", alt: img.getAttribute("alt") || "", width: Math.round(rect.width), height: Math.round(rect.height) });
      }
    });

    result.hasSearch = !!document.querySelector("input[type=\"search\"], [role=\"search\"], form:has(input[placeholder*=\"搜索\" i], input[placeholder*=\"search\" i])");
    result.hasLoginForm = !!document.querySelector("input[type=\"password\"], [autocomplete=\"current-password\"]");
    result.hasNavigation = !!document.querySelector("nav, [role=\"navigation\"], header nav");
    result.hasTable = !!document.querySelector("table, [role=\"table\"], [role=\"grid\"]");
    result.hasList = !!document.querySelector("ul, ol, [role=\"list\"]");
    result.hasIframe = !!document.querySelector("iframe");
    result.hasDialog = !!document.querySelector("[role=\"dialog\"], dialog, .modal, [class*=\"modal\"]");
    result.hasPagination = !!document.querySelector("[aria-label*=\"pagination\" i], [class*=\"pagination\" i], nav a[rel=\"next\"], nav a[rel=\"prev\"]");
    result.hasChart = !!document.querySelector("canvas, svg.chart, [class*=\"chart\" i], [class*=\"graph\" i]");
    result.hasEditor = !!document.querySelector("[contenteditable=\"true\"], .ql-editor, .ProseMirror, .CodeMirror, [class*=\"editor\" i]");

    return result;
  });

  return analysis;
}

/**
 * Infer page type and purpose from page analysis.
 * @param {object} analysis - Result from analyzePage()
 * @returns {object} - { pageType, purpose, capabilities }
 */
export function inferPagePurpose(analysis) {
  const pageType = (() => {
    const a = analysis;
    if (a.hasLoginForm && a.forms.length <= 2 && a.buttons.length <= 3) return "login";
    if (a.hasEditor) return "editor";
    if (a.hasChart) return "dashboard";
    if (a.hasTable && a.hasPagination) return "data-table";
    if (a.hasTable) return "table-view";
    if (a.hasSearch && a.hasList) return "search-results";
    if (a.hasSearch) return "search";
    if (a.hasDialog && a.forms.length > 0) return "form-dialog";
    if (a.forms.length > 0 && a.buttons.length > 2) return "form";
    if (a.hasNavigation && a.links.total > 10) return "portal";
    if (a.buttons.length > 5) return "interactive-app";
    if (a.images.length > 5) return "gallery";
    if (a.hasIframe) return "embedded-content";
    return "content-page";
  })();

  const purpose = ({
    login: "用户身份认证，输入凭证登录系统",
    editor: "内容编辑与创作，支持富文本或代码编辑",
    dashboard: "数据可视化与监控总览",
    "data-table": "数据查询、筛选、分页浏览与管理",
    "table-view": "数据列表展示",
    "search-results": "搜索功能与结果展示",
    search: "站内搜索",
    "form-dialog": "弹窗表单填写与提交",
    form: "信息采集、配置或注册表单",
    portal: "门户导航，提供多入口链接",
    "interactive-app": "交互式应用，包含多个操作按钮",
    gallery: "图片浏览与展示",
    "embedded-content": "内嵌第三方内容",
  })[pageType] || "内容展示与信息浏览";

  const capabilities = [];
  if (pageType === "login") {
    capabilities.push("输入用户名/密码登录", "切换登录/注册/忘记密码", "可能包含验证码验证");
  } else if (pageType === "editor") {
    capabilities.push("编辑文本内容", "格式化排版", "保存/发布内容", "插入图片/链接");
  } else if (pageType === "dashboard") {
    capabilities.push("查看数据图表和指标", "筛选时间范围", "导出报表", "监控实时数据");
  } else if (pageType === "data-table" || pageType === "table-view") {
    capabilities.push("浏览数据列表", "搜索和筛选数据", "分页切换", "点击查看详情", "批量操作（如删除/导出）");
  } else if (pageType === "form") {
    capabilities.push("填写表单字段", "提交数据", "验证输入", "取消/返回");
  } else if (pageType === "portal") {
    capabilities.push("导航到不同功能模块", "快速访问常用入口", "查看通知或快捷面板");
  } else if (pageType === "search-results") {
    capabilities.push("输入搜索关键词", "浏览搜索结果列表", "筛选结果类型", "点击结果查看详情");
  } else if (pageType === "interactive-app") {
    capabilities.push("执行多种操作", "切换不同功能视图", "配置参数");
  } else if (pageType === "gallery") {
    capabilities.push("浏览图片", "点击查看大图", "切换图片");
  } else {
    capabilities.push("浏览内容", "点击链接跳转", "滚动阅读");
  }

  if (analysis.hasNavigation) capabilities.push("主导航菜单切换页面");
  if (analysis.hasSearch && !capabilities.some(c => c.includes("搜索"))) capabilities.push("搜索功能");
  if (analysis.hasPagination) capabilities.push("分页浏览");
  if (analysis.hasUpload) capabilities.push("文件上传");

  return { pageType, purpose, capabilities };
}

// ─── Locator generation ────────────────────────────────────────────────

/**
 * Escape special characters for CSS selector attribute values.
 */
function escapeAttr(val) {
  if (!val) return "";
  return val.replace(/"/g, "\\\"").replace(/\\/g, "\\\\");
}

/**
 * Escape a value for a CSS identifier selector.
 * Uses the browser's CSS.escape when available and falls back to a small local escape for Node-side calls.
 */
function escapeCssIdent(val) {
  if (!val) return "";
  if (globalThis.CSS && typeof globalThis.CSS.escape === "function") {
    return globalThis.CSS.escape(val);
  }
  return String(val).replace(/[^a-zA-Z0-9_-]/g, ch => `\\${ch}`);
}

/**
 * Generate the best Playwright locator string for an element.
 * Prioritizes stability: data-testid > id > aria-label > name > placeholder > text > href > class.
 * @param {object} el - Element info object from extractElements()
 * @returns {string} - Playwright-compatible locator string
 */
export function generateBestLocator(el) {
  if (el.dataTestid) return `[data-testid="${escapeAttr(el.dataTestid)}"]`;
  if (el.id) return `#${escapeCssIdent(el.id)}`;
  if (el.ariaLabel) return `[aria-label="${escapeAttr(el.ariaLabel)}"]`;
  if (el.role === "textbox" || el.role === "searchbox") return `[role="${escapeAttr(el.role)}"]`;
  if (el.isContentEditable || String(el.contentEditable || "").toLowerCase() === "true") return '[contenteditable="true"]';
  if (el.placeholder) return `[placeholder="${escapeAttr(el.placeholder)}"]`;
  if (el.name) return `[name="${escapeAttr(el.name)}"]`;
  if (el.tag === "a" && el.href) {
    const href = escapeAttr(el.href);
    return `a[href="${href}"]`;
  }
  if (el.text && (el.tag === "button" || el.tag === "a" || el.role === "button" || el.role === "menuitem" || el.role === "tab" || el.role === "link")) {
    const txt = escapeAttr(el.text.substring(0, 50));
    return `text="${txt}"`;
  }
  if (el.className) {
    const classes = el.className.split(/\s+/).filter(Boolean).map(c => {
      // Simple CSS escape for class selectors
      return c.replace(/\./g, "\\.").replace(/:/g, "\\:").replace(/\s/g, "\\ ");
    }).join(".");
    return `${el.tag}.${classes}`;
  }
  return el.tag;
}

/**
 * Generate all candidate locators for an element, ordered by reliability.
 * @param {object} el - Element info object
 * @returns {string[]} - Array of locator strings
 */
export function generateAllLocators(el) {
  const locators = [];
  if (el.dataTestid) locators.push(`[data-testid="${escapeAttr(el.dataTestid)}"]`);
  if (el.id) locators.push(`#${escapeCssIdent(el.id)}`);
  if (el.ariaLabel) locators.push(`[aria-label="${escapeAttr(el.ariaLabel)}"]`);
  if (el.role === "textbox" || el.role === "searchbox") locators.push(`[role="${escapeAttr(el.role)}"]`);
  if (el.isContentEditable || String(el.contentEditable || "").toLowerCase() === "true") locators.push('[contenteditable="true"]');
  if (el.placeholder) locators.push(`[placeholder="${escapeAttr(el.placeholder)}"]`);
  if (el.name) locators.push(`[name="${escapeAttr(el.name)}"]`);
  if (el.tag === "a" && el.href) locators.push(`a[href="${escapeAttr(el.href)}"]`);
  if (el.text && (el.tag === "button" || el.tag === "a" || el.role === "button" || el.role === "link")) {
    locators.push(`text="${escapeAttr(el.text.substring(0, 50))}"`);
    locators.push(`${el.tag}:has-text("${escapeAttr(el.text.substring(0, 30))}")`);
  }
  if (el.className) {
    const safe = el.className.split(/\s+/).filter(Boolean).map(c => c.replace(/\./g, "\\.").replace(/:/g, "\\:")).join(".");
    locators.push(`${el.tag}.${safe}`);
  }
  return locators;
}

// ─── Action classification ─────────────────────────────────────────────

/**
 * Classify the Playwright action applicable to an element based on tag, type, and role.
 * @param {object} el - Element info object
 * @returns {object} - { action: string, description: string, params: string[] }
 */
export function classifyAction(el) {
  const tag = el.tag;
  const type = el.type;
  const role = el.role;

  // Clickable elements
  if (tag === "a" || tag === "button" || role === "button" || role === "link" || role === "tab" || role === "menuitem" || role === "menuitemcheckbox" || role === "option" || role === "radio" || role === "switch") {
    return { action: "click", description: "点击元素", params: [] };
  }

  if (type === "submit" || type === "button" || type === "reset" || type === "image") {
    return { action: "click", description: "点击按钮", params: [] };
  }

  // Fillable elements
  if (el.isContentEditable || String(el.contentEditable || "").toLowerCase() === "true" || tag === "textarea" || (type === "text" || type === "email" || type === "password" || type === "tel" || type === "url" || type === "search" || type === "number")) {
    return { action: "fill", description: "输入文本", params: ["value"] };
  }

  // Checkbox
  if (type === "checkbox" || role === "checkbox") {
    return { action: "check", description: "勾选/取消勾选", params: ["checked=true|false"] };
  }

  // Radio
  if (type === "radio") {
    return { action: "check", description: "选中单选项", params: [] };
  }

  // Select
  if (tag === "select" || role === "listbox" || role === "combobox") {
    return { action: "selectOption", description: "选择下拉选项", params: ["optionLabel"] };
  }

  // File upload
  if (type === "file") {
    return { action: "setInputFiles", description: "上传文件", params: ["filePath"] };
  }

  // Date / time pickers
  if (type === "date" || type === "datetime-local" || type === "month" || type === "week" || type === "time" || type === "color" || type === "range") {
    return { action: "fill", description: "输入值", params: ["value"] };
  }

  // Content editable
  if (role === "textbox" || role === "searchbox") {
    return { action: "fill", description: "输入文本", params: ["value"] };
  }

  // Default: click
  return { action: "click", description: "点击元素（默认）", params: [] };
}

// ─── Enrichment ────────────────────────────────────────────────────────

/**
 * Enrich extracted elements with locator recommendation, uniqueness check, and action classification.
 * Calls the browser to verify each locator is unique.
 * @param {object} tab - Playwright tab object
 * @param {Array<object>} elements - Raw elements from extractElements()
 * @returns {Promise<Array<object>>} - Enriched elements with locator, action, uniqueness info
 */
export async function enrichElements(tab, elements) {
  const enriched = [];

  for (const el of elements) {
    const locator = generateBestLocator(el);
    let count = 0;
    let isUnique = false;
    try {
      count = await tab.playwright.locator(locator).count();
      isUnique = count === 1;
    } catch {
      // Locator might be invalid, fallback
      count = -1;
    }

    const action = classifyAction(el);
    const allLocators = generateAllLocators(el);

    enriched.push({
      index: enriched.length + 1,
      tag: el.tag,
      id: el.id,
      text: el.text,
      className: el.className,
      type: el.type,
      name: el.name,
      role: el.role,
      placeholder: el.placeholder,
      href: el.href,
      ariaLabel: el.ariaLabel,
      dataTestid: el.dataTestid,
      contentEditable: el.contentEditable,
      isContentEditable: el.isContentEditable,
      readOnly: el.readOnly,
      disabled: el.disabled,
      inputMode: el.inputMode,
      ariaReadOnly: el.ariaReadOnly,
      isEditorContainer: el.isEditorContainer,
      editableDescendantCount: el.editableDescendantCount,
      editableDescendant: el.editableDescendant,
      recommendedLocator: locator,
      isUnique,
      matchCount: count,
      action: action.action,
      actionDescription: action.description,
      actionParams: action.params,
      allLocators,
    });
  }

  return enriched;
}

// ─── Formatting ────────────────────────────────────────────────────────

/**
 * Format extracted elements into a human-readable table.
 * @param {Array<object>} elements
 * @returns {string} - Formatted text output
 */
export function formatElements(elements) {
  if (!elements || elements.length === 0) return "No visible elements found.";
  const lines = [];
  lines.push(`Found ${elements.length} visible elements:`);
  lines.push("");
  elements.forEach((el, i) => {
    const parts = [`#${i + 1} <${el.tag}>`];
    if (el.id) parts.push(`id="${el.id}"`);
    if (el.className) parts.push(`class="${el.className}"`);
    if (el.role) parts.push(`role="${el.role}"`);
    if (el.type) parts.push(`type="${el.type}"`);
    if (el.name) parts.push(`name="${el.name}"`);
    if (el.placeholder) parts.push(`placeholder="${el.placeholder}"`);
    if (el.href) parts.push(`href="${el.href}"`);
    if (el.src) parts.push(`src="${el.src}"`);
    if (el.alt) parts.push(`alt="${el.alt}"`);
    if (el.ariaLabel) parts.push(`aria-label="${el.ariaLabel}"`);
    if (el.dataTestid) parts.push(`data-testid="${el.dataTestid}"`);
    if (el.text) parts.push(`text="${el.text.substring(0, 120)}"`);
    lines.push(parts.join("  "));
  });
  return lines.join("\n");
}

/**
 * Format enriched elements for UI test automation usage.
 * Shows recommended locator, uniqueness, action, and alternatives.
 * @param {Array<object>} enriched - Enriched elements from enrichElements()
 * @returns {string} - Formatted test automation output
 */
export function formatTestableElements(enriched) {
  if (!enriched || enriched.length === 0) return "No testable elements found.";

  const lines = [];
  lines.push(`Found ${enriched.length} testable elements:\n`);

  // Group by action
  const byAction = {};
  for (const el of enriched) {
    if (!byAction[el.action]) byAction[el.action] = [];
    byAction[el.action].push(el);
  }

  for (const [action, els] of Object.entries(byAction)) {
    lines.push(`[${action.toUpperCase()}] — ${els.length} elements`);
    lines.push("-".repeat(60));
    for (const el of els) {
      const uniqueMark = el.isUnique ? "✅" : `⚠️ (匹配${el.matchCount}个)`;
      let desc = `  ${uniqueMark} <${el.tag}>`;
      if (el.text) desc += ` "${el.text.substring(0, 40)}"`;
      desc += `\n    推荐定位器: ${el.recommendedLocator}`;
      if (el.actionParams.length > 0) {
        desc += `\n    参数: ${el.actionParams.join(", ")}`;
      }
      lines.push(desc);
    }
    lines.push("");
  }

  // Uniqueness summary
  const uniqueCount = enriched.filter(e => e.isUnique).length;
  const nonUniqueCount = enriched.filter(e => !e.isUnique && e.matchCount > 0).length;
  const failedCount = enriched.filter(e => e.matchCount === -1).length;
  lines.push(`📊 定位器可靠性: ${uniqueCount} 个唯一 ✅ | ${nonUniqueCount} 个非唯一 ⚠️ | ${failedCount} 个失败 ❌`);

  return lines.join("\n");
}

/**
 * Format page analysis into human-readable text.
 * @param {object} analysis - Result from analyzePage()
 * @param {object} pageInfo - Result from inferPagePurpose()
 * @returns {string} - Formatted analysis text
 */
export function formatPageAnalysis(analysis, pageInfo) {
  const lines = [];
  lines.push(`📄 页面: ${analysis.title}`);
  lines.push(`🔗 URL: ${analysis.url}`);
  if (analysis.metaDescription) lines.push(`📝 描述: ${analysis.metaDescription}`);
  lines.push("");

  lines.push(`🏷️ 页面类型: ${pageInfo.pageType}`);
  lines.push(`🎯 用途: ${pageInfo.purpose}`);
  lines.push("");

  lines.push("✨ 可执行操作:");
  pageInfo.capabilities.forEach(c => lines.push(`  - ${c}`));
  lines.push("");

  const allHeadings = [...analysis.headings.h1, ...analysis.headings.h2, ...analysis.headings.h3];
  if (allHeadings.length > 0) {
    lines.push("📑 页面结构:");
    analysis.headings.h1.forEach(h => lines.push(`  # ${h}`));
    analysis.headings.h2.forEach(h => lines.push(`  ## ${h}`));
    analysis.headings.h3.forEach(h => lines.push(`  ### ${h}`));
    lines.push("");
  }

  lines.push("🖱️ 交互元素概览:");
  lines.push(`  - 表单: ${analysis.forms.length} 个`);
  lines.push(`  - 按钮: ${analysis.buttons.length} 个`);
  lines.push(`  - 输入框: ${analysis.inputs.length} 个`);
  lines.push(`  - 链接: ${analysis.links.total} 个 (内链 ${analysis.links.internal}, 外链 ${analysis.links.external})`);
  lines.push(`  - 图片: ${analysis.images.length} 个`);
  lines.push("");

  const features = [];
  if (analysis.hasSearch) features.push("站内搜索");
  if (analysis.hasLoginForm) features.push("登录表单");
  if (analysis.hasNavigation) features.push("主导航");
  if (analysis.hasTable) features.push("数据表格");
  if (analysis.hasList) features.push("列表");
  if (analysis.hasPagination) features.push("分页");
  if (analysis.hasUpload) features.push("文件上传");
  if (analysis.hasChart) features.push("图表");
  if (analysis.hasEditor) features.push("编辑器");
  if (analysis.hasDialog) features.push("弹窗/对话框");
  if (analysis.hasIframe) features.push("内嵌页面");
  if (features.length > 0) {
    lines.push("🔧 页面功能特性:");
    features.forEach(f => lines.push(`  - ${f}`));
  }

  return lines.join("\n");
}

/**
 * Build a stable JSON-compatible result for downstream UI automation tools.
 * @param {object} params
 * @param {string} params.url - Source URL
 * @param {object} params.analysis - Result from analyzePage()
 * @param {object} params.pageInfo - Result from inferPagePurpose()
 * @param {Array<object>} params.elements - Raw elements from extractElements()
 * @param {Array<object>} params.testable - Enriched elements from enrichElements()
 * @param {object} params.metadata - Optional caller metadata
 * @returns {object} - JSON-compatible page extraction result
 */
export function toJsonResult({ url = "", analysis = {}, pageInfo = {}, elements = [], testable = [], metadata = {} } = {}) {
  return {
    schemaVersion: "1.0.0",
    generatedAt: new Date().toISOString(),
    source: {
      url: url || analysis.url || "",
      title: analysis.title || "",
      baseUrl: analysis.baseUrl || "",
    },
    pageInfo: {
      pageType: pageInfo.pageType || "",
      purpose: pageInfo.purpose || "",
      capabilities: pageInfo.capabilities || [],
    },
    analysis,
    elements,
    testableElements: testable,
    summary: {
      elementCount: elements.length,
      testableElementCount: testable.length,
      uniqueLocatorCount: testable.filter(el => el.isUnique).length,
      nonUniqueLocatorCount: testable.filter(el => !el.isUnique && el.matchCount > 0).length,
      failedLocatorCount: testable.filter(el => el.matchCount === -1).length,
      actions: testable.reduce((acc, el) => {
        acc[el.action] = (acc[el.action] || 0) + 1;
        return acc;
      }, {}),
    },
    metadata,
  };
}

/**
 * Format a JSON result object as pretty JSON text.
 * @param {object} result - Result from toJsonResult()
 * @returns {string} - Pretty JSON string
 */
export function formatJsonResult(result) {
  return JSON.stringify(result, null, 2);
}

/**
 * Extract elements from a URL in one call (with full analysis).
 * @param {object} browser - Browser object from `agent.browsers.get("iab")`
 * @param {string} url - URL to navigate to
 * @param {object} options - Options for extraction
 * @returns {Promise<{tab: object, elements: Array<object>, analysis: object, pageInfo: object}>}
 */
export async function extractFromUrl(browser, url, options = {}) {
  const tab = await browser.tabs.create(url);
  await tab.playwright.waitForLoadState("networkidle");
  const [elements, analysis] = await Promise.all([
    extractElements(tab, options),
    analyzePage(tab),
  ]);
  const pageInfo = inferPagePurpose(analysis);
  return { tab, elements, analysis, pageInfo };
}
