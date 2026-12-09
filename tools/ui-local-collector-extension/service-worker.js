const ALARM_NAME = "ai-test-hub-collector-heartbeat";

function normalizeServerUrl(value) {
  return String(value || "").trim().replace(/\/+$/, "");
}

async function loadConfig() {
  return chrome.storage.local.get({ server_url: "", project_id: "", collector_id: "", collector_token: "" });
}

function heartbeatUrl(config) {
  return normalizeServerUrl(config.server_url) + "/api/projects/" + config.project_id + "/automation/ui/local-collectors/" + config.collector_id + "/heartbeat";
}

function pickedElementUrl(config) {
  return normalizeServerUrl(config.server_url) + "/api/projects/" + config.project_id + "/automation/ui/local-collectors/" + config.collector_id + "/picked-elements";
}

async function sendHeartbeat() {
  const config = await loadConfig();
  if (!config.server_url || !config.project_id || !config.collector_id || !config.collector_token) {
    return { ok: false, skipped: true, message: "采集器尚未配置" };
  }
  const response = await fetch(heartbeatUrl(config), {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Collector-Token": config.collector_token },
    body: JSON.stringify({
      platform: navigator.platform || "",
      browser: navigator.userAgent || "",
      version: chrome.runtime.getManifest().version,
      capabilities: { dom: true, visible_screenshot: true, active_tab: true, local_picker: true },
    }),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "心跳失败（" + response.status + "）");
  }
  return { ok: true, data: await response.json() };
}

async function uploadPickedElement(payload) {
  const config = await loadConfig();
  if (!config.server_url || !config.project_id || !config.collector_id || !config.collector_token) {
    throw new Error("采集器尚未配置");
  }
  const response = await fetch(pickedElementUrl(config), {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Collector-Token": config.collector_token },
    body: JSON.stringify(payload || {}),
  });
  if (!response.ok) {
    const text = await response.text();
    if (response.status === 404) {
      throw new Error("后端未找到点选接口，请重启 AI Test Hub 后端并重新加载扩展");
    }
    throw new Error(text || "保存点选元素失败（" + response.status + "）");
  }
  const element = await response.json();
  await chrome.storage.local.set({
    last_picked_element: {
      id: element.id,
      name: element.name,
      page_name: element.page_name,
      selector: element.selector,
      review_status: element.review_status,
      saved_at: new Date().toISOString(),
    },
  });
  return element;
}

async function ensureHeartbeatAlarm() {
  await chrome.alarms.create(ALARM_NAME, { periodInMinutes: 0.5 });
}

chrome.runtime.onInstalled.addListener(() => { ensureHeartbeatAlarm(); sendHeartbeat().catch(() => {}); });
chrome.runtime.onStartup.addListener(() => { ensureHeartbeatAlarm(); sendHeartbeat().catch(() => {}); });
chrome.alarms.onAlarm.addListener((alarm) => { if (alarm.name === ALARM_NAME) sendHeartbeat().catch(() => {}); });
chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message && message.type === "start-picker") {
    chrome.scripting.executeScript({
      target: { tabId: message.tabId },
      files: ["content-picker.js"],
    }).then(() => sendResponse({ ok: true })).catch((error) => sendResponse({ ok: false, message: error.message }));
    return true;
  }
  if (message && message.type === "collector-picked-element") {
    uploadPickedElement(message.payload)
      .then((element) => sendResponse({ ok: true, element }))
      .catch((error) => sendResponse({ ok: false, message: error.message }));
    return true;
  }
  if (message && message.type === "collector-heartbeat") {
    sendHeartbeat().then(sendResponse).catch((error) => sendResponse({ ok: false, message: error.message }));
    return true;
  }
  return false;
});
