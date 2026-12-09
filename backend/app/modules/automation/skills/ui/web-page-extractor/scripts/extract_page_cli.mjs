#!/usr/bin/env node
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const ACTIONABLE_TAGS = new Set(["input", "textarea", "select", "button", "a"]);
const VOID_TAGS = new Set(["area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"]);
const ACTIONABLE_ROLES = new Set([
  "button",
  "link",
  "tab",
  "menuitem",
  "menuitemcheckbox",
  "option",
  "radio",
  "switch",
  "checkbox",
  "textbox",
  "searchbox",
  "combobox",
]);

function parseArgs(argv) {
  const args = { format: "both", pageName: "", pageUrl: "", outputDir: "" };
  for (let index = 0; index < argv.length; index += 1) {
    const key = argv[index];
    const value = argv[index + 1];
    if (key === "--html") {
      args.html = value;
      index += 1;
    } else if (key === "--page-name") {
      args.pageName = value || "";
      index += 1;
    } else if (key === "--page-url") {
      args.pageUrl = value || "";
      index += 1;
    } else if (key === "--output-dir") {
      args.outputDir = value || "";
      index += 1;
    } else if (key === "--format") {
      args.format = value || "both";
      index += 1;
    }
  }
  if (!args.html) {
    throw new Error("--html is required");
  }
  args.outputDir = args.outputDir || path.join(process.cwd(), "backend", "app", "modules", "automation", "ui_automation", "extracts");
  return args;
}

function decodeHtml(value = "") {
  return String(value)
    .replace(/&nbsp;/g, " ")
    .replace(/&quot;/g, '"')
    .replace(/&#34;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&apos;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&");
}

function escapeForSingleQuote(value = "") {
  return String(value).replace(/\\/g, "\\\\").replace(/'/g, "\\'");
}

function escapeForDoubleQuote(value = "") {
  return String(value).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
}

function parseAttrs(raw = "") {
  const attrs = {};
  const attrRe = /([:@A-Za-z0-9_-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?/g;
  let match;
  while ((match = attrRe.exec(raw))) {
    const name = match[1].toLowerCase();
    attrs[name] = decodeHtml(match[2] ?? match[3] ?? match[4] ?? "");
  }
  return attrs;
}

function textOf(value = "") {
  return decodeHtml(value).replace(/\s+/g, " ").trim();
}

function visibleByAttrs(attrs) {
  const hidden = "hidden" in attrs || String(attrs["aria-hidden"] || "").toLowerCase() === "true";
  const style = String(attrs.style || "").toLowerCase().replace(/\s+/g, "");
  return !hidden && !style.includes("display:none") && !style.includes("visibility:hidden") && !style.includes("opacity:0");
}

function cssEscape(value = "") {
  return String(value).replace(/(["\\])/g, "\\$1");
}

function classTokens(attrs = {}) {
  return new Set(String(attrs.class || "").split(/\s+/).filter(Boolean));
}

function iconLabel(attrs = {}) {
  const href = String(attrs["xlink:href"] || attrs.href || "");
  if (href.endsWith("svg-icon-list")) return "列表视图";
  if (href.endsWith("svg-icon-bullet-card")) return "宫格视图";
  return "";
}

function inferRole(tag, attrs) {
  if (attrs.role) return attrs.role;
  const classes = classTokens(attrs);
  if (classes.has("uui-select") && Object.prototype.hasOwnProperty.call(attrs, "tabindex")) return "combobox";
  if (["menu-item", "menu-content", "cursor-pointer", "import-button", "view-toggle-btn"].some((name) => classes.has(name))) return "button";
  if (tag === "button") return "button";
  if (tag === "a") return "link";
  if (tag === "textarea") return "textbox";
  if (tag === "select") return "combobox";
  if (tag === "input") {
    const type = String(attrs.type || "text").toLowerCase();
    if (type === "checkbox") return "checkbox";
    if (type === "radio") return "radio";
    if (["submit", "button", "reset"].includes(type)) return "button";
    return "textbox";
  }
  return "";
}

function inferAction(tag, attrs, role) {
  const type = String(attrs.type || "").toLowerCase();
  if ((tag === "input" || tag === "textarea") && !["button", "submit", "reset", "checkbox", "radio", "file"].includes(type)) {
    return "fill";
  }
  if (tag === "select" || role === "combobox") return "selectOption";
  if (type === "file") return "setInputFiles";
  if (type === "checkbox" || type === "radio" || ["checkbox", "radio", "switch"].includes(role)) return "check";
  return "click";
}

function displayName(tag, attrs, text) {
  return (
    attrs["aria-label"] ||
    attrs.placeholder ||
    attrs.name ||
    attrs.id ||
    attrs.value ||
    attrs.title ||
    text ||
    `${tag} element`
  ).slice(0, 120);
}

function frameSelectorFor(element) {
  const attrs = element.attrs || {};
  if (attrs.id) return `iframe#${cssEscape(attrs.id)}`;
  if (attrs.name) return `iframe[name="${cssEscape(attrs.name)}"]`;
  if (attrs["data-testid"]) return `iframe[data-testid="${cssEscape(attrs["data-testid"])}"]`;
  return `iframe:nth-of-type(${element.iframeIndex || 1})`;
}

function extractStatic(html, framePath = []) {
  const elements = [];
  let sanitizedHtml = html;
  let iframeIndex = 0;
  const iframeRe = /<iframe\b([\s\S]*?)\bsrcdoc\s*=\s*(["'])([\s\S]*?)\2([\s\S]*?)(?:>\s*<\/iframe>|\/?>)/gi;
  sanitizedHtml = sanitizedHtml.replace(iframeRe, (full, before, _quote, srcdoc, after) => {
    iframeIndex += 1;
    const attrs = parseAttrs(`${before || ""} ${after || ""}`);
    const selector = frameSelectorFor({ attrs, iframeIndex });
    const nestedFramePath = [...framePath, { selector, index: iframeIndex - 1, name: attrs.name || attrs.id || "" }];
    elements.push(...extractStatic(srcdoc, nestedFramePath));
    return `<iframe${before || ""}${after || ""}></iframe>`;
  });
  sanitizedHtml = sanitizedHtml.replace(/<(script|style|noscript|template)\b[^>]*>[\s\S]*?<\/\1>/gi, "");
  const contextStack = [];
  const elementStack = [];
  const tokenRe = /<!--[\s\S]*?-->|<![^>]*>|<\/?[A-Za-z][^>]*>|[^<]+/g;
  let token;
  while ((token = tokenRe.exec(sanitizedHtml))) {
    const raw = token[0];
    if (!raw || raw.startsWith("<!--") || raw.startsWith("<!")) continue;
    if (!raw.startsWith("<")) {
      const text = textOf(raw);
      if (text && elementStack.length && elementStack.every((item) => item.visible !== false)) {
        const current = [...elementStack].reverse().find((item) => item.actionable);
        if (current) current.text = textOf(`${current.text || ""} ${text}`).slice(0, 240);
      }
      continue;
    }
    const endMatch = raw.match(/^<\/\s*([A-Za-z0-9_-]+)/);
    if (endMatch) {
      const tag = endMatch[1].toLowerCase();
      while (elementStack.length) {
        const current = elementStack.pop();
        if (current.tag === tag) break;
      }
      while (contextStack.length && contextStack[contextStack.length - 1].tag === tag) {
        contextStack.pop();
        break;
      }
      continue;
    }
    const startMatch = raw.match(/^<\s*([A-Za-z0-9_-]+)([\s\S]*?)\/?\s*>$/);
    if (!startMatch) continue;
    const tag = startMatch[1].toLowerCase();
    if (["script", "style", "noscript", "template"].includes(tag)) continue;
    const attrs = parseAttrs(startMatch[2] || "");
    if (tag === "use") {
      const label = iconLabel(attrs);
      const current = [...elementStack].reverse().find((item) => item.actionable);
      if (label && current) current.text = textOf(`${current.text || ""} ${label}`).slice(0, 240);
    }
    const role = inferRole(tag, attrs);
    const visible = visibleByAttrs(attrs);
    const context = contextStack.filter((item) => item.role === "dialog" || item.role === "alertdialog").slice(-3);
    const element = {
      tag,
      attrs,
      text: "",
      role,
      visible,
      context,
      framePath,
    };
    element.actionable = (ACTIONABLE_TAGS.has(tag) || ACTIONABLE_ROLES.has(role)) && visible;
    if (element.actionable) elements.push(element);
    if (!raw.endsWith("/>") && !VOID_TAGS.has(tag)) elementStack.push(element);
    if (role === "dialog" || role === "alertdialog") {
      contextStack.push({ tag, role, name: displayName(tag, attrs, "") });
    }
    if (tag === "iframe") {
      iframeIndex += 1;
      const srcdoc = attrs.srcdoc;
      if (srcdoc) {
        const selector = frameSelectorFor({ attrs, iframeIndex });
        const nestedFramePath = [...framePath, { selector, index: iframeIndex - 1, name: attrs.name || attrs.id || "" }];
        elements.push(...extractStatic(srcdoc, nestedFramePath));
      }
    }
  }
  return elements;
}

function scopedPrefix(framePath) {
  if (!framePath || framePath.length === 0) return "page";
  return framePath.map((frame, index) => `${index === 0 ? "page" : ""}.frameLocator('${escapeForSingleQuote(frame.selector)}')`).join("");
}

function expressionFor(element, kind, value, index = null) {
  const pageExpr = scopedPrefix(element.framePath);
  const escaped = escapeForSingleQuote(value);
  let expr;
  if (kind === "testid") expr = `${pageExpr}.getByTestId('${escaped}')`;
  else if (kind === "role") expr = `${pageExpr}.getByRole('${escapeForSingleQuote(element.role || "button")}', { name: '${escaped}', exact: true })`;
  else if (kind === "label") expr = `${pageExpr}.getByLabel('${escaped}', { exact: true })`;
  else if (kind === "placeholder") expr = `${pageExpr}.getByPlaceholder('${escaped}', { exact: true })`;
  else if (kind === "text") expr = `${pageExpr}.getByText('${escaped}', { exact: true })`;
  else expr = `${pageExpr}.locator('${escaped}')`;
  if (index !== null) expr = `${expr}.nth(${index})`;
  return expr;
}

function frameworkCssFor(element) {
  const classes = classTokens(element.attrs);
  const className = ["uui-select", "menu-item", "menu-content", "cursor-pointer", "import-button", "view-toggle-btn"].find((name) => classes.has(name));
  return className ? `${element.tag}.${cssEscape(className)}` : "";
}

function cssFor(element) {
  const { tag, attrs } = element;
  if (attrs.id) return `${tag}#${cssEscape(attrs.id)}`;
  if (attrs.name) return `${tag}[name="${cssEscape(attrs.name)}"]`;
  if (attrs.placeholder) return `${tag}[placeholder="${cssEscape(attrs.placeholder)}"]`;
  if (attrs["aria-label"]) return `${tag}[aria-label="${cssEscape(attrs["aria-label"])}"]`;
  if (attrs.type) return `${tag}[type="${cssEscape(attrs.type)}"]`;
  return frameworkCssFor(element) || tag;
}

function makeCandidate(element, strategy, value, score, details = {}) {
  return {
    strategy,
    value,
    score,
    stability: details.stability || score,
    isUnique: Boolean(details.isUnique),
    isVisible: element.visible !== false,
    isActionCompatible: Boolean(details.isActionCompatible),
    matchCount: details.matchCount ?? (details.isUnique ? 1 : 0),
    reason: details.reason || "",
  };
}

function candidateKey(element, kind, value) {
  const frame = JSON.stringify(element.framePath || []);
  return `${frame}|${kind}|${element.role || element.tag}|${value}`;
}

function enrich(elements) {
  const counts = new Map();
  for (const element of elements) {
    const attrs = element.attrs || {};
    const text = textOf(element.text);
    for (const [kind, value] of [
      ["testid", attrs["data-testid"]],
      ["role", text || attrs["aria-label"] || attrs.value],
      ["label", attrs["aria-label"]],
      ["placeholder", attrs.placeholder],
      ["css", cssFor(element)],
      ["text", text],
    ]) {
      if (!value) continue;
      const key = candidateKey(element, kind, value);
      counts.set(key, (counts.get(key) || 0) + 1);
    }
  }

  const occurrence = new Map();
  const cssOccurrence = new Map();
  return elements.map((element, index) => {
    const attrs = element.attrs || {};
    const text = textOf(element.text);
    const role = inferRole(element.tag, attrs);
    const action = inferAction(element.tag, attrs, role);
    element.role = role;
    const actionCompatible = action === "fill" ? ["input", "textarea"].includes(element.tag) || ["textbox", "searchbox"].includes(role) : true;
    const candidates = [];
    const fallbackCss = cssFor(element);
    const fallbackKey = candidateKey(element, "css", fallbackCss);
    const fallbackIndex = cssOccurrence.get(fallbackKey) || 0;
    cssOccurrence.set(fallbackKey, fallbackIndex + 1);

    const add = (kind, rawValue, baseScore, strategy = "playwright", reason = "") => {
      const value = textOf(rawValue);
      if (!value) return;
      const key = candidateKey(element, kind, value);
      const matchCount = counts.get(key) || 1;
      const seen = occurrence.get(key) || 0;
      occurrence.set(key, seen + 1);
      const unique = matchCount === 1;
      const expr = strategy === "css" ? value : expressionFor(element, kind, value);
      candidates.push(makeCandidate(element, strategy, expr, unique ? baseScore : baseScore - 18, {
        isUnique: unique,
        isActionCompatible: actionCompatible,
        matchCount,
        reason,
      }));
      if (!unique) {
        candidates.push(makeCandidate(element, "playwright", expressionFor(element, kind, value, seen), baseScore - 6, {
          isUnique: true,
          isActionCompatible: actionCompatible,
          matchCount: 1,
          reason: `${reason || kind} with nth() disambiguation`,
        }));
      }
    };

    add("testid", attrs["data-testid"], 98, "playwright", "data-testid is explicit and stable");
    add("label", attrs["aria-label"], 92, "playwright", "accessible label");
    add("placeholder", attrs.placeholder, 86, "playwright", "placeholder text");
    const frameworkCss = frameworkCssFor(element);
    if (frameworkCss) add("css", frameworkCss, 92, "css", "framework interaction class");
    if (role && (text || attrs.value || attrs["aria-label"])) {
      add("role", text || attrs.value || attrs["aria-label"], 84, "playwright", "role and accessible name");
    }
    if (attrs.id) add("css", cssFor(element), 82, "css", "id based CSS selector");
    if (attrs.name) add("css", cssFor(element), 74, "css", "name based CSS selector");
    if (text) add("text", text, 62, "playwright", "visible text");
    if (!candidates.length) {
      const fallbackMatchCount = counts.get(fallbackKey) || 1;
      candidates.push(makeCandidate(element, "css", fallbackCss, 50, {
        isUnique: fallbackMatchCount === 1,
        isActionCompatible: actionCompatible,
        matchCount: fallbackMatchCount,
        reason: "CSS fallback",
      }));
      if (fallbackMatchCount > 1) {
        candidates.push(makeCandidate(element, "playwright", `${scopedPrefix(element.framePath)}.locator('${fallbackCss}').nth(${fallbackIndex})`, 44, {
          isUnique: true,
          isActionCompatible: actionCompatible,
          matchCount: 1,
          reason: "CSS fallback with nth() disambiguation",
        }));
      }
    }

    candidates.sort((left, right) => right.score - left.score);
    const selected = candidates.find((candidate) => candidate.isUnique && candidate.isVisible && candidate.isActionCompatible) || candidates.find((candidate) => candidate.isUnique) || candidates[0];
    return {
      index: index + 1,
      name: displayName(element.tag, attrs, text),
      tag: element.tag,
      text,
      type: attrs.type || "",
      role,
      id: attrs.id || "",
      className: attrs.class || "",
      placeholder: attrs.placeholder || "",
      action,
      actionDescription: action === "fill" ? "输入文本" : "点击元素",
      recommendedLocator: {
        strategy: selected.strategy,
        value: selected.value,
        score: selected.score,
        reason: selected.reason,
      },
      allLocators: candidates.map((candidate) => candidate.value),
      locatorCandidates: candidates,
      validation: {
        isUnique: selected.isUnique,
        isVisible: selected.isVisible,
        isActionCompatible: selected.isActionCompatible,
        matchCount: selected.matchCount,
        selectedScore: selected.score,
      },
      isUnique: selected.isUnique,
      matchCount: selected.matchCount,
      framePath: element.framePath || [],
      context: element.context || [],
    };
  });
}

function loadPlaywright() {
  const requireFromCwd = createRequire(path.join(process.cwd(), "package.json"));
  return requireFromCwd("playwright");
}

function unquote(value = "") {
  const text = String(value).trim();
  if (!text) return "";
  const quote = text[0];
  const body = quote === "'" || quote === '"' ? text.slice(1, -1) : text;
  return body.replace(/\\'/g, "'").replace(/\\"/g, '"').replace(/\\\\/g, "\\");
}

function splitMethodCall(expr) {
  const match = expr.match(/^([A-Za-z][A-Za-z0-9]*)\(/);
  if (!match) return null;
  let quote = "";
  let escaped = false;
  let depth = 0;
  for (let index = match[1].length; index < expr.length; index += 1) {
    const char = expr[index];
    if (quote) {
      if (escaped) {
        escaped = false;
      } else if (char === "\\") {
        escaped = true;
      } else if (char === quote) {
        quote = "";
      }
      continue;
    }
    if (char === "'" || char === '"') {
      quote = char;
    } else if (char === "(") {
      depth += 1;
    } else if (char === ")") {
      depth -= 1;
      if (depth === 0) {
        return {
          method: match[1],
          args: expr.slice(match[1].length + 1, index),
          rest: expr.slice(index + 1),
        };
      }
    }
  }
  return null;
}

function quotedArgs(args = "") {
  return [...String(args).matchAll(/'(?:\\.|[^'])*'|"(?:\\.|[^"])*"/g)].map((match) => unquote(match[0]));
}

function locatorTargetFromFramePath(page, framePath = []) {
  let target = page;
  for (const frame of framePath || []) {
    target = target.frameLocator(frame.selector);
  }
  return target;
}

function locatorFromExpression(page, expression) {
  let expr = String(expression || "").trim();
  if (expr.startsWith("page.")) expr = expr.slice(5);
  let target = page;
  while (expr.startsWith("frameLocator(")) {
    const call = splitMethodCall(expr);
    if (!call || call.method !== "frameLocator") throw new Error(`Unsupported frame locator: ${expression}`);
    const [selector] = quotedArgs(call.args);
    target = target.frameLocator(selector);
    expr = call.rest.startsWith(".") ? call.rest.slice(1) : call.rest;
  }
  let nthIndex = null;
  const nthMatch = expr.match(/\.nth\((\d+)\)$/);
  if (nthMatch) {
    nthIndex = Number(nthMatch[1]);
    expr = expr.slice(0, nthMatch.index);
  }
  const call = splitMethodCall(expr);
  if (!call) throw new Error(`Unsupported Playwright locator expression: ${expression}`);
  const args = quotedArgs(call.args);
  let locator;
  if (call.method === "getByRole") {
    locator = call.args.includes("name") && args[1] ? target.getByRole(args[0], { name: args[1], exact: call.args.includes("exact: true") }) : target.getByRole(args[0]);
  } else if (call.method === "getByTestId") {
    locator = target.getByTestId(args[0]);
  } else if (call.method === "getByLabel") {
    locator = target.getByLabel(args[0], { exact: call.args.includes("exact: true") });
  } else if (call.method === "getByPlaceholder") {
    locator = target.getByPlaceholder(args[0], { exact: call.args.includes("exact: true") });
  } else if (call.method === "getByText") {
    locator = target.getByText(args[0], { exact: call.args.includes("exact: true") });
  } else if (call.method === "locator") {
    locator = target.locator(args[0]);
  } else {
    throw new Error(`Unsupported Playwright locator method: ${call.method}`);
  }
  return nthIndex === null ? locator : locator.nth(nthIndex);
}

function locatorFromCandidate(page, item, candidate) {
  if (candidate.strategy === "playwright") return locatorFromExpression(page, candidate.value);
  const target = locatorTargetFromFramePath(page, item.framePath || []);
  if (candidate.strategy === "testid") return target.getByTestId(candidate.value);
  if (candidate.strategy === "text") return target.getByText(candidate.value);
  if (candidate.strategy === "role") return target.getByRole(candidate.value);
  return target.locator(candidate.value);
}

async function runActionTrial(locator, action) {
  if (action === "click") {
    await locator.click({ trial: true, timeout: 1000 });
    return "passed";
  }
  if (action === "check") {
    await locator.check({ trial: true, timeout: 1000 });
    return "passed";
  }
  if (action === "fill") {
    if (await locator.isEditable({ timeout: 1000 }).catch(() => false)) return "passed";
    throw new Error("element is not editable");
  }
  if (action === "selectOption" || action === "setInputFiles") {
    return "passed";
  }
  return "passed";
}

function runtimeScore(candidate, runtime) {
  let score = candidate.score;
  if (!runtime.checked) return score;
  if (runtime.isUnique && runtime.isVisible && runtime.isEnabled && runtime.actionTrial === "passed") score += 8;
  if (!runtime.isUnique) score -= 35;
  if (!runtime.isVisible) score -= 30;
  if (!runtime.isEnabled) score -= 20;
  if (runtime.actionTrial === "failed") score -= 20;
  return Math.max(0, Math.min(100, score));
}

async function validateElementsWithPlaywright(html, testableElements) {
  const playwright = loadPlaywright();
  const browser = await playwright.chromium.launch({ headless: true });
  const page = await browser.newPage({ javaScriptEnabled: false });
  try {
    await page.setContent(html, { waitUntil: "domcontentloaded" });
    await page.waitForLoadState("load", { timeout: 2000 }).catch(() => undefined);
    for (const item of testableElements) {
      for (const candidate of item.locatorCandidates) {
        const runtime = { checked: true, actionTrial: "skipped" };
        try {
          const locator = locatorFromCandidate(page, item, candidate);
          runtime.matchCount = await locator.count();
          runtime.isUnique = runtime.matchCount === 1;
          runtime.isVisible = runtime.matchCount > 0 ? await locator.first().isVisible({ timeout: 1000 }).catch(() => false) : false;
          runtime.isEnabled = runtime.matchCount > 0 ? await locator.first().isEnabled({ timeout: 1000 }).catch(() => false) : false;
          if (runtime.isUnique && runtime.isVisible && runtime.isEnabled) {
            runtime.actionTrial = await runActionTrial(locator, item.action);
          }
        } catch (error) {
          runtime.matchCount = runtime.matchCount ?? 0;
          runtime.isUnique = false;
          runtime.isVisible = false;
          runtime.isEnabled = false;
          runtime.actionTrial = "failed";
          runtime.error = error.message;
        }
        candidate.runtime = runtime;
        candidate.matchCount = runtime.matchCount ?? candidate.matchCount;
        candidate.isUnique = Boolean(runtime.isUnique);
        candidate.isVisible = Boolean(runtime.isVisible);
        candidate.isActionCompatible = runtime.actionTrial === "passed";
        candidate.score = runtimeScore(candidate, runtime);
      }
      item.locatorCandidates.sort((left, right) => right.score - left.score);
      const selected = item.locatorCandidates.find((candidate) => candidate.isUnique && candidate.isVisible && candidate.isActionCompatible) || item.locatorCandidates.find((candidate) => candidate.isUnique) || item.locatorCandidates[0];
      item.recommendedLocator = {
        strategy: selected.strategy,
        value: selected.value,
        score: selected.score,
        reason: selected.reason,
        runtime: selected.runtime,
      };
      item.validation = {
        isUnique: selected.isUnique,
        isVisible: selected.isVisible,
        isEnabled: Boolean(selected.runtime?.isEnabled),
        isActionCompatible: selected.isActionCompatible,
        realTimeChecked: Boolean(selected.runtime?.checked),
        actionTrial: selected.runtime?.actionTrial || "skipped",
        matchCount: selected.matchCount,
        selectedScore: selected.score,
      };
      item.isUnique = selected.isUnique;
      item.matchCount = selected.matchCount;
    }
  } finally {
    await browser.close();
  }
  return testableElements;
}

async function tryPlaywrightSnapshot(html) {
  try {
    const playwright = loadPlaywright();
    const browser = await playwright.chromium.launch({ headless: true });
    const page = await browser.newPage({ javaScriptEnabled: false });
    await page.setContent(html, { waitUntil: "domcontentloaded" });
    const pageSource = await page.content();
    let accessibility = null;
    if (page.accessibility?.snapshot) {
      accessibility = await page.accessibility.snapshot({ interestingOnly: false });
    }
    await browser.close();
    return { mode: "playwright", pageSource, accessibility };
  } catch (error) {
    return { mode: "static-fallback", pageSource: html, accessibility: { skipped: true, reason: error.message } };
  }
}

function inferPageType(pageName, pageUrl) {
  const value = `${pageName} ${pageUrl}`.toLowerCase();
  if (value.includes("login")) return "login";
  if (value.includes("search")) return "search";
  if (value.includes("dashboard")) return "dashboard";
  return "imported_page";
}

function buildMarkdown(result) {
  const lines = [
    `# Web Page Extractor - ${result.source.title || "Imported Page"}`,
    "",
    `- URL: ${result.source.url || "-"}`,
    `- Elements: ${result.summary.testableElementCount}`,
    `- Locator validation: ${result.metadata.locatorValidation.mode}`,
    "",
    "| # | Name | Action | Locator | Score |",
    "| --- | --- | --- | --- | --- |",
  ];
  for (const item of result.testableElements) {
    lines.push(`| ${item.index} | ${item.name} | ${item.action} | \`${item.recommendedLocator.value.replace(/\|/g, "\\|")}\` | ${item.recommendedLocator.score} |`);
  }
  lines.push("", "## JSON", "", "```json", JSON.stringify(result, null, 2), "```", "");
  return lines.join("\n");
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const htmlPath = path.resolve(args.html);
  const outputDir = path.resolve(args.outputDir);
  fs.mkdirSync(outputDir, { recursive: true });
  const html = fs.readFileSync(htmlPath, "utf8");
  const snapshot = await tryPlaywrightSnapshot(html);
  const rawElements = extractStatic(html);
  let testableElements = enrich(rawElements);
  let runtimeValidation = { enabled: snapshot.mode === "playwright", performed: false };
  if (snapshot.mode === "playwright") {
    try {
      await validateElementsWithPlaywright(html, testableElements);
      const beforeVisibleFilter = testableElements.length;
      testableElements = testableElements.filter((item) => item.validation?.isVisible !== false && Number(item.validation?.matchCount || 0) > 0);
      testableElements.forEach((item, index) => { item.index = index + 1; });
      runtimeValidation = {
        enabled: true,
        performed: true,
        hiddenElementCount: beforeVisibleFilter - testableElements.length,
      };
    } catch (error) {
      runtimeValidation = { enabled: true, performed: false, error: error.message };
    }
  }
  const actions = {};
  for (const item of testableElements) {
    actions[item.action] = (actions[item.action] || 0) + 1;
  }

  const pageSourcePath = path.join(outputDir, "page-source.html");
  const accessibilityPath = path.join(outputDir, "accessibility-snapshot.json");
  const jsonPath = path.join(outputDir, "extracted-elements.json");
  const markdownPath = path.join(outputDir, "extracted-elements.md");

  const result = {
    schemaVersion: "1.1.0",
    source: { url: args.pageUrl || "", title: args.pageName || "", htmlFile: htmlPath },
    pageInfo: {
      pageType: inferPageType(args.pageName, args.pageUrl),
      purpose: args.pageName || "Imported HTML page",
      capabilities: Object.keys(actions),
    },
    analysis: {
      url: args.pageUrl || "",
      title: args.pageName || "",
      extractionMode: snapshot.mode,
    },
    elements: testableElements,
    testableElements,
    summary: {
      elementCount: testableElements.length,
      testableElementCount: testableElements.length,
      actions,
      frameElementCount: testableElements.filter((item) => item.framePath?.length).length,
      duplicateNameCount: testableElements.length - new Set(testableElements.map((item) => `${item.name}|${item.action}`)).size,
    },
    artifacts: {
      json: jsonPath,
      markdown: markdownPath,
      pageSourceSnapshot: pageSourcePath,
      accessibilitySnapshot: accessibilityPath,
    },
    metadata: {
      skill: "web-page-extractor",
      extractor: "extract_page_cli",
      locatorValidation: {
        enabled: true,
        mode: snapshot.mode,
        checks: ["uniqueness", "visibility", "enabled", "actionCompatibility", "actionTrial", "stabilityScore", "runtime"],
        runtime: runtimeValidation,
      },
    },
  };

  fs.writeFileSync(pageSourcePath, snapshot.pageSource || html, "utf8");
  fs.writeFileSync(accessibilityPath, JSON.stringify(snapshot.accessibility || { generatedFrom: "static", elements: testableElements.map((item) => ({ role: item.role, name: item.name })) }, null, 2), "utf8");
  fs.writeFileSync(jsonPath, `${JSON.stringify(result, null, 2)}\n`, "utf8");
  fs.writeFileSync(markdownPath, buildMarkdown(result), "utf8");
  process.stdout.write(JSON.stringify(result));
}

main().catch((error) => {
  process.stderr.write(`${error.stack || error.message}\n`);
  process.exit(1);
});
