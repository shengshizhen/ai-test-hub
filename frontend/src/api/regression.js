// 回归测试模块 API 封装（Phase 1）
import { request, queryString } from "../api";

const BASE = "/api";
const PREFIX = (pid) => `/projects/${pid}/automation/regression`;
const requestWithOptions = (method, path, options = {}) =>
  Object.keys(options).length > 0 ? request(method, path, options) : request(method, path);

export const regressionApi = {
  overview: (pid, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/overview`, options),

  environments: {
    list: (pid, filters = {}, options = {}) =>
      requestWithOptions("GET", `${PREFIX(pid)}/environments${queryString(filters)}`, options),
    get: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/environments/${id}`, options),
    create: (pid, body) => request("POST", `${PREFIX(pid)}/environments`, { body }),
    update: (pid, id, body) =>
      request("PATCH", `${PREFIX(pid)}/environments/${id}`, { body }),
    remove: (pid, id) => request("DELETE", `${PREFIX(pid)}/environments/${id}`),
    check: (pid, id) => request("POST", `${PREFIX(pid)}/environments/${id}/check`),
    references: (pid, id) =>
      request("GET", `${PREFIX(pid)}/environments/${id}/references`),
  },

  tasks: {
    list: (pid, filters = {}, options = {}) =>
      requestWithOptions("GET", `${PREFIX(pid)}/tasks${queryString(filters)}`, options),
    get: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/tasks/${id}`, options),
    create: (pid, body) => request("POST", `${PREFIX(pid)}/tasks`, { body }),
    remove: (pid, id) => request("DELETE", `${PREFIX(pid)}/tasks/${id}`),
    cancel: (pid, id) => request("POST", `${PREFIX(pid)}/tasks/${id}/cancel`),
    retry: (pid, id) => request("POST", `${PREFIX(pid)}/tasks/${id}/retry`),
    items: (pid, id, filters = {}, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/tasks/${id}/items${queryString(filters)}`, options),
    item: (pid, taskId, itemId, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/tasks/${taskId}/items/${itemId}`, options),
    debugItem: (pid, taskId, itemId) => request("POST", `${PREFIX(pid)}/tasks/${taskId}/items/${itemId}/debug`),
    progress: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/tasks/${id}/progress`, options),
    generateReport: (pid, id) => request("POST", `${PREFIX(pid)}/tasks/${id}/generate-report`),
  },

  reports: {
    list: (pid, filters = {}, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/reports${queryString(filters)}`, options),
    get: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/reports/${id}`, options),
    remove: (pid, id) => request("DELETE", `${PREFIX(pid)}/reports/${id}`),
    downloadUrl: (pid, id) => `${BASE}${PREFIX(pid)}/reports/${id}/download?format=md`,
  },

  worker: {
    status: (pid) => request("GET", `${PREFIX(pid)}/worker/status`),
  },

  schedules: {
    list: (pid) => request("GET", `${PREFIX(pid)}/schedules`),
    create: (pid, body) => request("POST", `${PREFIX(pid)}/schedules`, { body }),
    update: (pid, id, body) => request("PATCH", `${PREFIX(pid)}/schedules/${id}`, { body }),
    remove: (pid, id) => request("DELETE", `${PREFIX(pid)}/schedules/${id}`),
  },

  alerts: {
    list: (pid, filters = {}, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/alerts${queryString(filters)}`, options),
    read: (pid, id) => request("POST", `${PREFIX(pid)}/alerts/${id}/read`),
  },

  data: {
    list: (pid, filters = {}, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/data${queryString(filters)}`, options),
    get: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/data/${id}`, options),
    create: (pid, body) => request("POST", `${PREFIX(pid)}/data`, { body }),
    update: (pid, id, body) => request("PATCH", `${PREFIX(pid)}/data/${id}`, { body }),
    remove: (pid, id) => request("DELETE", `${PREFIX(pid)}/data/${id}`),
    debug: (pid, id) => request("POST", `${PREFIX(pid)}/data/${id}/debug`),
    debugResult: (pid, id) => request("GET", `${PREFIX(pid)}/data/${id}/debug`),
    enable: (pid, id) => request("POST", `${PREFIX(pid)}/data/${id}/enable`),
    disable: (pid, id) => request("POST", `${PREFIX(pid)}/data/${id}/disable`),
    clone: (pid, id) => request("POST", `${PREFIX(pid)}/data/${id}/clone`),
    batch: (pid, body) => request("POST", `${PREFIX(pid)}/data/batch`, { body }),
    parseShareLink: (pid, body) => request("POST", `${PREFIX(pid)}/data/parse-share-link`, { body }),
    importExcel: (pid, formData, options = {}) =>
      request("POST", `${PREFIX(pid)}/data/import`, { ...options, body: formData }),
    imports: (pid, filters = {}, options = {}) =>
      requestWithOptions("GET", `${PREFIX(pid)}/data/imports${queryString(filters)}`, options),
    importDetail: (pid, id, options = {}) => requestWithOptions("GET", `${PREFIX(pid)}/data/imports/${id}`, options),
  },
};

// 下载导入模板（xlsx 二进制，走独立 fetch）
export async function downloadImportTemplate(pid, { signal } = {}) {
  const resp = await fetch(
    `${BASE}${PREFIX(pid)}/data/import-template`,
    { credentials: "include", signal },
  );
  if (!resp.ok) {
    throw new Error("模板下载失败，请稍后重试");
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "regression_data_import_template.xlsx";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
