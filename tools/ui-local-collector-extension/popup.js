const fields = {
  serverUrl: document.querySelector("#serverUrl"), projectId: document.querySelector("#projectId"),
  collectorId: document.querySelector("#collectorId"), collectorToken: document.querySelector("#collectorToken"),
  pageName: document.querySelector("#pageName"),
};
const onlineBadge = document.querySelector("#onlineBadge");
const currentPage = document.querySelector("#currentPage");
const message = document.querySelector("#message");
const saveButton = document.querySelector("#saveConfig");
const captureButton = document.querySelector("#capturePage");
const startPickerButton = document.querySelector("#startPicker");
const stopPickerButton = document.querySelector("#stopPicker");
const pickerStatus = document.querySelector("#pickerStatus");
let activeTab = null;

function normalizeServerUrl(value) { return String(value || "").trim().replace(/\/+$/, ""); }
function showMessage(text, type = "") { message.textContent = text; message.className = ("message " + type).trim(); }
function setOnline(online) { onlineBadge.textContent = online ? "在线" : "离线"; onlineBadge.className = "badge " + (online ? "online" : "offline"); }

async function loadConfig() {
  const stored = await chrome.storage.local.get({ server_url: "", project_id: "", collector_id: "", collector_token: "", page_name: "", last_picked_element: null });
  fields.serverUrl.value = stored.server_url; fields.projectId.value = stored.project_id; fields.collectorId.value = stored.collector_id;
  fields.collectorToken.value = stored.collector_token; fields.pageName.value = stored.page_name;
  if (stored.last_picked_element) {
    pickerStatus.textContent = "上次保存：" + stored.last_picked_element.name + "（待审核）";
  }
}

function currentConfig() {
  return { server_url: normalizeServerUrl(fields.serverUrl.value), project_id: fields.projectId.value.trim(), collector_id: fields.collectorId.value.trim(), collector_token: fields.collectorToken.value.trim(), page_name: fields.pageName.value.trim() };
}

function validateConfig(config) {
  if (!config.server_url || !/^https?:\/\//i.test(config.server_url)) throw new Error("请输入正确的平台地址");
  if (!config.project_id) throw new Error("请输入项目 ID");
  if (!config.collector_id) throw new Error("请输入采集器 ID");
  if (!config.collector_token) throw new Error("请输入采集器令牌");
}

async function refreshActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  activeTab = tabs[0] || null;
  if (!activeTab) { currentPage.textContent = "未找到当前标签页"; return; }
  currentPage.textContent = activeTab.title ? activeTab.title + " · " + (activeTab.url || "") : activeTab.url || "当前标签页";
  if (!fields.pageName.value) fields.pageName.value = activeTab.title || "当前页面";
}

async function heartbeat() {
  const result = await chrome.runtime.sendMessage({ type: "collector-heartbeat" });
  setOnline(Boolean(result && result.ok));
  if (result && !result.ok && !result.skipped) throw new Error(result.message || "连接失败");
  return result;
}

async function saveConfig() {
  const config = currentConfig(); validateConfig(config); saveButton.disabled = true;
  try { await chrome.storage.local.set(config); await heartbeat(); showMessage("连接成功，采集器已在线", "success"); }
  catch (error) { setOnline(false); showMessage(error.message || "连接失败", "error"); }
  finally { saveButton.disabled = false; }
}

async function collectDocument(tabId) {
  const results = await chrome.scripting.executeScript({ target: { tabId }, func: () => ({ html: "<!doctype html>\n" + document.documentElement.outerHTML, title: document.title || "", url: location.href }) });
  return results[0] && results[0].result;
}

async function captureCurrentPage() {
  const config = currentConfig(); validateConfig(config);
  if (!activeTab || !activeTab.id) throw new Error("未找到当前标签页");
  if (!/^https?:/i.test(activeTab.url || "")) throw new Error("仅支持采集 HTTP/HTTPS 页面");
  captureButton.disabled = true; showMessage("正在读取当前页面并上传…");
  try {
    await chrome.storage.local.set(config);
    const documentData = await collectDocument(activeTab.id);
    if (!documentData || !documentData.html) throw new Error("无法读取当前页面 DOM");
    const screenshotDataUrl = await chrome.tabs.captureVisibleTab(activeTab.windowId, { format: "png" });
    const screenshotBlob = await (await fetch(screenshotDataUrl)).blob();
    const formData = new FormData();
    formData.append("page_name", config.page_name || documentData.title || "当前页面");
    formData.append("page_url", documentData.url || activeTab.url || "");
    formData.append("page_title", documentData.title || activeTab.title || "");
    formData.append("html_file", new Blob([documentData.html], { type: "text/html;charset=utf-8" }), "page.html");
    formData.append("screenshot_file", screenshotBlob, "page.png");
    const url = config.server_url + "/api/projects/" + config.project_id + "/automation/ui/local-collectors/" + config.collector_id + "/captures";
    const response = await fetch(url, { method: "POST", headers: { "X-Collector-Token": config.collector_token }, body: formData });
    if (!response.ok) { const text = await response.text(); throw new Error(text || "上传失败（" + response.status + "）"); }
    const task = await response.json(); setOnline(true);
    showMessage("采集成功，解析任务 #" + task.id + " 已创建，可在平台‘上传记录’查看结果。", "success");
  } catch (error) { showMessage(error.message || "页面采集失败", "error"); }
  finally { captureButton.disabled = false; }
}

async function startPicker() {
  const config = currentConfig(); validateConfig(config);
  if (!activeTab || !activeTab.id) throw new Error("未找到当前标签页");
  if (!/^https?:/i.test(activeTab.url || "")) throw new Error("仅支持 HTTP/HTTPS 页面点选");
  startPickerButton.disabled = true;
  try {
    await chrome.storage.local.set(config);
    const result = await chrome.runtime.sendMessage({ type: "start-picker", tabId: activeTab.id });
    if (!result || !result.ok) throw new Error((result && result.message) || "启动点选模式失败");
    pickerStatus.textContent = "点选模式已开启：回到页面点击目标元素，按 Esc 可退出";
    showMessage("点选模式已开启，请回到页面点击目标元素。", "success");
  } finally {
    startPickerButton.disabled = false;
  }
}

async function stopPicker() {
  if (!activeTab || !activeTab.id) throw new Error("未找到当前标签页");
  await chrome.scripting.executeScript({
    target: { tabId: activeTab.id },
    func: () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })),
  });
  pickerStatus.textContent = "点选模式已停止";
}

saveButton.addEventListener("click", saveConfig);
captureButton.addEventListener("click", () => captureCurrentPage().catch((error) => showMessage(error.message, "error")));
startPickerButton.addEventListener("click", () => startPicker().catch((error) => showMessage(error.message, "error")));
stopPickerButton.addEventListener("click", () => stopPicker().catch((error) => showMessage(error.message, "error")));
Promise.all([loadConfig(), refreshActiveTab()]).then(() => heartbeat().catch(() => setOnline(false))).catch((error) => showMessage(error.message || "初始化失败", "error"));
