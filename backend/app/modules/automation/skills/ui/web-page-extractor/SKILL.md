---
name: web-page-extractor
description: "Extract all visible DOM elements from any web page URL using the Codex in-app browser. Returns structured element info (tag, id, className, text, href, placeholder, type, role, aria attributes, data-testid, etc.). Use when Codex needs to inspect, analyze, or scrape visible page content from a URL, such as (1) extracting all form fields and buttons from a login page, (2) getting all interactive elements from a SPA, (3) analyzing page structure for testing or automation, (4) capturing element selectors for UI testing. Do NOT use for server-side scraping, file downloads, or extracting non-visible/hidden DOM content."
---

# Web Page Element Extractor

Extract all visible DOM elements from any web page using the Codex in-app browser. This skill provides a reusable script and workflow for page element analysis.

## Workflow

### 0. Import uploaded HTML with locator validation

For Intelligent UI imports, use the CLI first. It accepts an uploaded HTML file and writes machine-readable artifacts:

```bash
node scripts/extract_page_cli.mjs --html page.html --page-name "Login" --page-url "https://example.test/login" --output-dir ./extract --format both
```

Artifacts:

- `extracted-elements.json` - canonical extractor result.
- `extracted-elements.md` - Markdown report with a fenced JSON payload for PageObject generation.
- `page-source.html` - page source snapshot used for extraction.
- `accessibility-snapshot.json` - Playwright accessibility snapshot when Playwright is available, otherwise a static fallback note.

The CLI attempts Playwright live-page validation first. If Playwright is unavailable, it keeps the same schema and marks `metadata.locatorValidation.mode` as `static-fallback`. Locators must be scored and selected by this order of evidence: Playwright runtime validation, uniqueness, visibility, enabled state, action trial compatibility, stability, then readability. Preserve iframe context in `framePath`, keep duplicate same-name elements distinct with indexed locators, and prefer Playwright-style expressions such as `page.getByRole(...)`, `page.getByTestId(...)`, and `page.frameLocator(...).locator(...)`.

When `metadata.locatorValidation.mode` is `playwright`, every candidate locator must include `runtime` validation:

```json
{
  "runtime": {
    "checked": true,
    "matchCount": 1,
    "isUnique": true,
    "isVisible": true,
    "isEnabled": true,
    "actionTrial": "passed"
  }
}
```

The selected element `validation` must include `realTimeChecked`, `isEnabled`, `actionTrial`, and `selectedScore`. A locator is suitable for automation only when it is unique, visible, enabled, action-compatible, and has the highest score after runtime validation.

### 1. Initialize the in-app browser

```js
const { setupBrowserRuntime } = await import("<plugin-root>/scripts/browser-client.mjs");
await setupBrowserRuntime({ globals: globalThis });
const browser = await agent.browsers.get("iab");
```

Replace `<plugin-root>` with the absolute path of the browser plugin.

### 2. Full page analysis (recommended)

Extract elements, page metadata, and semantic analysis in one call:

```js
const { extractFromUrl, formatPageAnalysis, formatElements } = await import("<skill-root>/scripts/extract_elements.mjs");
const { tab, elements, analysis, pageInfo } = await extractFromUrl(browser, "https://example.com");

// Show page-level analysis first
console.log(formatPageAnalysis(analysis, pageInfo));

// Then show detailed element list
console.log(formatElements(elements));
```

### 3. Extract elements from an existing tab

If the user already has a tab open (e.g. after login), use the current tab:

```js
const { extractElements, analyzePage, inferPagePurpose, formatPageAnalysis, formatElements } = await import("<skill-root>/scripts/extract_elements.mjs");
const tab = await browser.tabs.current();

// Page analysis
const analysis = await analyzePage(tab);
const pageInfo = inferPagePurpose(analysis);
console.log(formatPageAnalysis(analysis, pageInfo));

// Element extraction
const elements = await extractElements(tab, { maxDepth: 8 });
console.log(formatElements(elements));
```

### 4. Generate testable elements with locators and actions (for UI automation)

After extracting elements, enrich them with best locator, uniqueness check, and action classification:

```js
const { enrichElements, formatTestableElements } = await import("<skill-root>/scripts/extract_elements.mjs");

// Enrich elements with locator + action info
const testable = await enrichElements(tab, elements);

// View testable elements summary
console.log(formatTestableElements(testable));
```

### 5. Generate JSON output

For downstream UI automation platforms, build a stable JSON-compatible result:

```js
const { toJsonResult, formatJsonResult } = await import("<skill-root>/scripts/extract_elements.mjs");

const jsonResult = toJsonResult({
  url: analysis.url,
  analysis,
  pageInfo,
  elements,
  testable,
  metadata: {
    source: "web-page-extractor",
  },
});

console.log(formatJsonResult(jsonResult));
```

The JSON result includes `schemaVersion`, `source`, `pageInfo`, `analysis`, `elements`, `testableElements`, `summary`, and optional `metadata`.

### 6. Present results to the user

Always present results in this order:

1. **Page overview** - title, URL, page type, purpose
2. **What can be done** - list of possible operations on this page
3. **Page structure** - headings (h1/h2/h3) showing content hierarchy
4. **Interactive elements summary** - counts of forms, buttons, inputs, links, images
5. **Page features** - search, navigation, pagination, upload, chart, editor, etc.
6. **Testable elements** - enriched with recommended locator, uniqueness status, action type, and alternative locators
7. **JSON output** - provide or save the structured JSON result when requested
8. **Detailed element list** - all visible elements with their attributes
9. **Locator strategies** - see `references/locators.md` for how to target elements

## Scripts

- `scripts/extract_elements.mjs` - Core extraction, analysis, enrichment, and formatting functions
  - `extractElements(tab, options)` - Extract visible DOM elements from a Playwright tab
  - `analyzePage(tab)` - Extract page metadata, structure, and feature detection
  - `inferPagePurpose(analysis)` - Infer page type, purpose, and capabilities
  - `extractFromUrl(browser, url, options)` - Navigate, extract, and analyze in one call
  - `enrichElements(tab, elements)` - Enrich with best locator, uniqueness check, and action classification
  - `generateBestLocator(el)` - Generate the most stable Playwright locator for an element
  - `generateAllLocators(el)` - Generate all candidate locators ordered by reliability
  - `classifyAction(el)` - Determine the Playwright action for an element (click/fill/check/selectOption/upload)
  - `toJsonResult({ url, analysis, pageInfo, elements, testable, metadata })` - Build a stable JSON-compatible result for downstream tools
  - `formatJsonResult(result)` - Format the JSON result as pretty JSON text
  - `formatElements(elements)` - Format element list to human-readable output
  - `formatPageAnalysis(analysis, pageInfo)` - Format page analysis to human-readable output
  - `formatTestableElements(enriched)` - Format testable elements with locator, action, and uniqueness info
- `scripts/extract_page_cli.mjs` - HTML import CLI for Intelligent UI. Produces JSON + Markdown + page source/accessibility snapshots and validated locator candidates for iframes, dialogs, and duplicate visible names.

## References

- `references/locators.md` - Element locator priority guide, action classification, and public method patterns

## Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `deduplicate` | boolean | `true` | Remove duplicate elements by composite key |
| `maxDepth` | number | `10` | Max DOM traversal depth (reduce for speed) |

## Page Types

| Type | Description | Example |
|------|-------------|---------|
| `login` | 登录/认证页面 | 输入用户名密码登录系统 |
| `form` | 表单填写页面 | 注册、配置、提交信息 |
| `dashboard` | 数据仪表盘 | 图表、指标、监控总览 |
| `data-table` | 数据表格页面 | 列表、分页、筛选、批量操作 |
| `editor` | 编辑器页面 | 富文本编辑、代码编辑 |
| `search-results` | 搜索结果显示 | 关键词搜索、结果列表 |
| `portal` | 门户导航页面 | 多入口、主导航菜单 |
| `interactive-app` | 交互式应用 | 多操作按钮、功能切换 |
| `gallery` | 图片展示页面 | 图片浏览、切换 |
| `content-page` | 内容展示页面 | 文章、文档、信息浏览 |

## Element Action Reference

| Element | Action | Playwright Method |
|---------|--------|-------------------|
| `<button>` / `<a>` / `role="button"` | click | `.click()` |
| `role="tab"` / `role="menuitem"` | click | `.click()` |
| `input[type="text"]` / `textarea` | fill | `.fill("value")` |
| `input[type="email"]` / `input[type="password"]` | fill | `.fill("value")` |
| `input[type="checkbox"]` | check | `.check()` / `.uncheck()` |
| `input[type="radio"]` | check | `.check()` |
| `<select>` / `role="listbox"` | selectOption | `.selectOption("label")` |
| `input[type="file"]` | setInputFiles | `.setInputFiles("path")` |

## Locator Priority

| Priority | Strategy | Stability |
|----------|----------|-----------|
| 1 | `data-testid` | 最高 - 开发显式定义 |
| 2 | `id` | 高 - 唯一但可能动态 |
| 3 | `aria-label` | 高 - 可访问性属性 |
| 4 | `name` | 中 - 表单提交 key |
| 5 | `placeholder` | 中 - 输入提示文本 |
| 6 | `text` | 中 - 用户可见文本 |
| 7 | `className` | 低 - CSS 重构易变 |
| 8 | `href` | 低 - 导航链接专用 |

## Notes

- Only visible elements are extracted (elements with non-zero bounding rect within viewport).
- Hidden elements (`script`, `style`, `noscript`) are skipped.
- Text content is truncated to 200 chars per element.
- The `tab` object is persistent across calls - do not close/reload it unless needed.
- For pages requiring authentication, ask the user to log in first in the in-app browser, then use `browser.tabs.current()` to get the active tab.
- If the browser client is already initialized, reuse the existing `browser` and `tab` bindings.
- **Always verify locator uniqueness** via `enrichElements()` before using in test scripts.
