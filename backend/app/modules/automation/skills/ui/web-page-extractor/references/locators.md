# Element Locator Strategies

After extracting elements from a page, use these strategies to locate and interact with them.

## Priority Order (most reliable first)

| Priority | Strategy | Example | Best for |
|----------|----------|---------|----------|
| 1 | `data-testid` | `[data-testid="submit-btn"]` | Most stable, dev-defined |
| 2 | `id` | `#username` | Unique, but may be dynamic |
| 3 | `aria-label` / `role` | `[aria-label="Search"]` | Accessibility-friendly |
| 4 | `name` | `input[name="email"]` | Form elements |
| 5 | `placeholder` | `[placeholder="请输入密码"]` | Input fields |
| 6 | `text` + `tag` | `button:has-text("登录")` | Buttons, links |
| 7 | `className` + `tag` | `div.login-btn` | Fallback |
| 8 | `href` + `tag` | `a[href="/login"]` | Navigation links |
| 9 | `type` + `tag` | `input[type="submit"]` | Form controls |
| 10 | `src` + `alt` | `img[alt="logo"]` | Images |

## Element Action Classification

Each element maps to a Playwright action based on its tag, type, and role:

| Element | Action | Playwright Method | Example |
|---------|--------|-------------------|---------|
| `<button>` / `<a>` / `role="button"` | click | `.click()` | 点击按钮/链接 |
| `role="tab"` / `role="menuitem"` | click | `.click()` | 切换标签/选择菜单 |
| `role="radio"` / `role="switch"` | click | `.click()` | 选中选项 |
| `input[type="text"]` / `textarea` | fill | `.fill("value")` | 输入文本 |
| `input[type="email"]` | fill | `.fill("email")` | 输入邮箱 |
| `input[type="password"]` | fill | `.fill("pwd")` | 输入密码 |
| `input[type="search"]` | fill | `.fill("keyword")` | 搜索输入 |
| `input[type="checkbox"]` | check | `.check()` / `.uncheck()` | 勾选/取消 |
| `input[type="radio"]` | check | `.check()` | 选中单选项 |
| `<select>` / `role="listbox"` | selectOption | `.selectOption("label")` | 选择下拉选项 |
| `input[type="file"]` | setInputFiles | `.setInputFiles("path")` | 上传文件 |
| `input[type="date"]` / `input[type="color"]` / `input[type="range"]` | fill | `.fill("value")` | 输入日期/颜色/范围值 |
| `[contenteditable="true"]` | fill | `.fill("text")` | 富文本编辑 |

## 定位器唯一性校验

推荐的定位器需要在页面上唯一匹配，否则会定位到非目标元素。

**唯一性判断规则**：
- `data-testid` — 通常唯一，开发人员显式定义
- `id` — 标准 HTML 要求唯一，但动态 id 可能变化
- `aria-label` — 同一页面可能多个相同标签，需结合 tag
- `placeholder` — 同一表单内通常唯一
- `name` — 表单提交 key，通常唯一
- `text` — 按钮文本，同一页面可能有多个"确定"/"取消"

**校验方法**（脚本已内置）：
```js
const count = await tab.playwright.locator(locator).count();
const isUnique = count === 1;
```

## 公共方法封装建议

### 基础交互方法 (推荐封装)

```js
// 点击元素
async function clickElement(locator) {
  await tab.playwright.locator(locator).waitFor({ state: "visible" });
  await tab.playwright.locator(locator).click();
}

// 输入文本
async function fillInput(locator, value) {
  await tab.playwright.locator(locator).waitFor({ state: "visible" });
  await tab.playwright.locator(locator).fill(value);
}

// 选择下拉
async function selectOption(locator, label) {
  await tab.playwright.locator(locator).waitFor({ state: "visible" });
  await tab.playwright.locator(locator).selectOption({ label });
}

// 勾选/取消
async function setCheckbox(locator, checked) {
  if (checked) {
    await tab.playwright.locator(locator).check();
  } else {
    await tab.playwright.locator(locator).uncheck();
  }
}

// 上传文件
async function uploadFile(locator, filePath) {
  await tab.playwright.locator(locator).setInputFiles(filePath);
}

// 获取文本
async function getText(locator) {
  return await tab.playwright.locator(locator).textContent();
}

// 等待元素出现
async function waitForElement(locator, timeout = 5000) {
  await tab.playwright.locator(locator).waitFor({ state: "visible", timeout });
}
```

### 定位器选择策略代码

```js
function pickBestLocator(el) {
  if (el.dataTestid) return `[data-testid="${el.dataTestid}"]`;
  if (el.id) return `#${el.id}`;
  if (el.ariaLabel) return `[aria-label="${el.ariaLabel}"]`;
  if (el.placeholder) return `[placeholder="${el.placeholder}"]`;
  if (el.name) return `[name="${el.name}"]`;
  if (el.tag === "a" && el.href) return `a[href="${el.href}"]`;
  if (el.text && (el.tag === "button" || el.tag === "a")) return `text="${el.text.substring(0, 50)}"`;
  if (el.className) return `${el.tag}.${el.className.split(/\s+/).join(".")}`;
  return el.tag;
}
```

## Playwright Locator Examples

```js
// By data-testid (most reliable)
tab.playwright.locator("[data-testid=\"submit-btn\"]").click();

// By id
tab.playwright.locator("#username").fill("admin");

// By role + text
tab.playwright.locator("button", { hasText: "登录" }).click();
tab.playwright.locator("[role=\"dialog\"]").waitFor();

// By placeholder
tab.playwright.locator("[placeholder=\"请输入密码\"]").fill("mypassword");

// By aria-label
tab.playwright.locator("[aria-label=\"关闭\"]").click();

// By text content
tab.playwright.locator("text=提交").click();

// By name attribute
tab.playwright.locator("input[name=\"email\"]").fill("user@example.com");

// By CSS class
tab.playwright.locator("button.submit-btn").click();
```

## CSS Selector Examples

```css
[data-testid="login-button"]
#email-input
div.container > form.login-form
input[type="text"][name="username"]
a[href="/api/login"]
```

## XPath Examples

```xpath
//button[contains(text(),"登录")]
//input[@placeholder="请输入密码"]
//*[@aria-label="关闭"]
//div[contains(@class,"login-btn")]
```

## Notes

- `data-testid` is the most stable locator because it is explicitly added for testing and rarely changes.
- `id` is reliable but may contain dynamic segments (e.g. `user_abc123`), making it fragile.
- `className` may change with CSS refactoring, use as last resort.
- `text` is useful for user-facing elements like buttons, but may break with i18n changes.
- When extracting from a Chinese-language page, prefer Chinese text for `hasText` / `text=` locators.
- Combine multiple attributes for precision: `input[name="email"][placeholder="邮箱"]`.
- **Always verify locator uniqueness** before using it in test scripts: `locator.count() === 1`.
