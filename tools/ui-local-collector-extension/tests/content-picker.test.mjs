import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";

const pickerSource = fs.readFileSync(new URL("../content-picker.js", import.meta.url), "utf8");

class FakeElement {
  constructor(tagName = "button", attributes = {}) {
    this.tagName = tagName.toUpperCase();
    this.nodeType = 1;
    this.attributes = { ...attributes };
    this.children = [];
    this.parentElement = null;
    this.previousElementSibling = null;
    this.innerText = attributes.text || "保存";
    this.textContent = this.innerText;
    this.id = attributes.id || "";
    this.style = {};
    this.removed = false;
  }

  getAttribute(name) {
    return this.attributes[name] ?? null;
  }

  getAttributeNames() {
    return Object.keys(this.attributes);
  }

  getBoundingClientRect() {
    return { x: 10, y: 20, left: 10, top: 20, width: 120, height: 32 };
  }

  remove() {
    this.removed = true;
  }
}

function createHarness(sendMessage) {
  const listeners = new Map();
  const timers = [];
  const root = new FakeElement("html");
  root.appendChild = (child) => {
    child.parentElement = root;
    root.children.push(child);
  };
  const document = {
    title: "测试页",
    documentElement: root,
    createElement: (tagName) => new FakeElement(tagName),
    querySelectorAll: () => [],
  };
  const window = {
    CSS: { escape: (value) => String(value) },
    addEventListener: (type, handler) => listeners.set(type, handler),
    removeEventListener: (type, handler) => {
      if (listeners.get(type) === handler) listeners.delete(type);
    },
  };
  const context = vm.createContext({
    chrome: { runtime: { sendMessage } },
    console,
    document,
    location: { href: "https://example.test/page" },
    Node: { ELEMENT_NODE: 1 },
    setTimeout: (handler) => { timers.push(handler); return timers.length; },
    clearTimeout: () => {},
    window,
  });
  vm.runInContext(pickerSource, context, { filename: "content-picker.js" });
  const target = new FakeElement("button", { role: "button", text: "保存" });
  const click = async () => {
    const handler = listeners.get("click");
    if (!handler) return false;
    await handler({
      target,
      preventDefault() {},
      stopPropagation() {},
      stopImmediatePropagation() {},
    });
    return true;
  };
  const escape = () => listeners.get("keydown")?.({ key: "Escape" });
  const runTimers = () => { while (timers.length) timers.shift()(); };
  const toast = () => root.children.find((item) => item.id === "ai-test-hub-picker-toast");
  return { click, escape, listeners, runTimers, toast, window };
}

test("保存成功后保持点选模式并可连续保存", async () => {
  const messages = [];
  const harness = createHarness(async (message) => {
    messages.push(message);
    return { ok: true, element: { name: `元素${messages.length}` } };
  });

  assert.equal(await harness.click(), true);
  assert.equal(await harness.click(), true);

  assert.equal(messages.length, 2);
  assert.equal(messages[0].payload.selector_type, "playwright");
  assert.match(messages[0].payload.selector, /page\.getByRole\(/);
  assert.equal(messages[0].payload.locator_candidates[0].source, "role");
  assert.equal(harness.window.__aiTestHubPickerActive, true);
  assert.equal(harness.listeners.has("click"), true);
});

test("上传未结束时忽略重复点击，结束后恢复选择", async () => {
  let resolveUpload;
  const messages = [];
  const firstUpload = new Promise((resolve) => { resolveUpload = resolve; });
  const harness = createHarness((message) => {
    messages.push(message);
    if (messages.length === 1) return firstUpload;
    return Promise.resolve({ ok: true, element: { name: "第二个元素" } });
  });

  const firstClick = harness.click();
  await Promise.resolve();
  await harness.click();
  assert.equal(messages.length, 1);

  resolveUpload({ ok: true, element: { name: "第一个元素" } });
  await firstClick;
  await harness.click();
  assert.equal(messages.length, 2);
});

test("按 Escape 才退出点选模式并释放监听器", () => {
  const harness = createHarness(async () => ({ ok: true, element: { name: "元素" } }));

  harness.escape();

  assert.equal(harness.window.__aiTestHubPickerActive, false);
  assert.equal(harness.listeners.has("click"), false);
  assert.equal(harness.listeners.has("mousemove"), false);
  assert.equal(harness.listeners.has("keydown"), false);
});
test("状态提示自动隐藏但保持连续点选模式", async () => {
  const harness = createHarness(async () => ({ ok: true, element: { name: "保存按钮" } }));

  await harness.click();
  assert.equal(harness.toast().style.display, "block");

  harness.runTimers();

  assert.equal(harness.toast().style.display, "none");
  assert.equal(harness.window.__aiTestHubPickerActive, true);
  assert.equal(harness.listeners.has("click"), true);
});