// 接口中心（API Center）前端 API 客户端。统一走 /api/apicenter。
import { request, queryString, ApiError } from "../api.js";

const B = "/apicenter";

export const apicenter = {
  // 项目
  listProjects: () => request("GET", `${B}/projects`),
  createProject: (p) => request("POST", `${B}/projects`, { body: p }),
  getProject: (pid) => request("GET", `${B}/projects/${pid}`),
  updateProject: (pid, p) => request("PUT", `${B}/projects/${pid}`, { body: p }),
  deleteProject: (pid) => request("DELETE", `${B}/projects/${pid}`),

  // 接口契约
  listOperations: (pid, q = {}) => request("GET", `${B}/projects/${pid}/operations` + queryString(q)),
  createOperation: (pid, o) => request("POST", `${B}/projects/${pid}/operations`, { body: o }),
  getOperation: (pid, oid) => request("GET", `${B}/projects/${pid}/operations/${oid}`),
  updateOperation: (pid, oid, o) => request("PUT", `${B}/projects/${pid}/operations/${oid}`, { body: o }),
  deleteOperation: (pid, oid) => request("DELETE", `${B}/projects/${pid}/operations/${oid}`),
  executeOperation: (pid, oid, p) => request("POST", `${B}/projects/${pid}/operations/${oid}/execute`, { body: p }),
  operationRuns: (pid, oid) => request("GET", `${B}/projects/${pid}/operations/${oid}/runs`),
  operationScenarios: (pid, oid) => request("GET", `${B}/projects/${pid}/operations/${oid}/scenarios`),
  batchDeleteOperations: (pid, ids) => request("POST", `${B}/projects/${pid}/operations/batch-delete`, { body: { ids } }),
  batchExecuteOperations: (pid, ids, env, vs) =>
    request("POST", `${B}/projects/${pid}/operations/batch-execute`, { body: { ids, environment_id: env, variable_set_id: vs } }),
  domains: (pid) => request("GET", `${B}/projects/${pid}/domains`),
  digest: (pid) => request("GET", `${B}/projects/${pid}/contract/digest`),
  ingestSpec: (pid, file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", `${B}/projects/${pid}/ingestion/specs`, { body: fd });
  },

  // 场景
  listScenarios: (pid) => request("GET", `${B}/projects/${pid}/scenarios`),
  createScenario: (pid, s) => request("POST", `${B}/projects/${pid}/scenarios`, { body: s }),
  getScenario: (pid, sid, q = {}) => request("GET", `${B}/projects/${pid}/scenarios/${sid}` + queryString(q)),
  getStep: (pid, sid, order) => request("GET", `${B}/projects/${pid}/scenarios/${sid}/steps/${order}`),
  updateScenario: (pid, sid, s) => request("PUT", `${B}/projects/${pid}/scenarios/${sid}`, { body: s }),
  deleteScenario: (pid, sid) => request("DELETE", `${B}/projects/${pid}/scenarios/${sid}`),
  batchDeleteScenarios: (pid, ids) => request("POST", `${B}/projects/${pid}/scenarios/batch-delete`, { body: { ids } }),
  reviewScenario: (pid, sid) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/review`),
  activateScenario: (pid, sid) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/activate`),
  revertScenario: (pid, sid) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/revert`),
  copyScenario: (pid, sid, target) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/copy`, { body: { target_project_id: target } }),
  runScenario: (pid, sid, p) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/run`, { body: p }),
  dryRunScenario: (pid, sid, p) => request("POST", `${B}/projects/${pid}/scenarios/${sid}/dry-run`, { body: p }),
  scenarioVariables: (pid, sid) => request("GET", `${B}/projects/${pid}/scenarios/${sid}/variables`),
  generateSkeleton: (pid, domain) => request("POST", `${B}/projects/${pid}/generation/skeleton`, { body: { domain } }),
  exportScenarios: (pid, ids) => request("GET", `${B}/projects/${pid}/scenarios/export?ids=${ids.join(",")}`),
  importScenarios: (pid, bundle, apply) => request("POST", `${B}/projects/${pid}/scenarios/import`, { body: { bundle, apply } }),

  // 环境
  listEnvironments: (pid) => request("GET", `${B}/projects/${pid}/environments`),
  createEnvironment: (pid, e) => request("POST", `${B}/projects/${pid}/environments`, { body: e }),
  getEnvironment: (pid, eid) => request("GET", `${B}/projects/${pid}/environments/${eid}`),
  updateEnvironment: (pid, eid, e) => request("PUT", `${B}/projects/${pid}/environments/${eid}`, { body: e }),
  deleteEnvironment: (pid, eid) => request("DELETE", `${B}/projects/${pid}/environments/${eid}`),
  batchDeleteEnvironments: (pid, ids) => request("POST", `${B}/projects/${pid}/environments/batch-delete`, { body: { ids } }),

  // 变量集
  listVariableSets: (pid) => request("GET", `${B}/projects/${pid}/variable-sets`),
  createVariableSet: (pid, v) => request("POST", `${B}/projects/${pid}/variable-sets`, { body: v }),
  getVariableSet: (pid, vid) => request("GET", `${B}/projects/${pid}/variable-sets/${vid}`),
  updateVariableSet: (pid, vid, v) => request("PUT", `${B}/projects/${pid}/variable-sets/${vid}`, { body: v }),
  deleteVariableSet: (pid, vid) => request("DELETE", `${B}/projects/${pid}/variable-sets/${vid}`),
  putEntry: (pid, vid, name, value, vt) => request("PUT", `${B}/projects/${pid}/variable-sets/${vid}/entries/${encodeURIComponent(name)}`, { body: { value, value_type: vt } }),
  deleteEntry: (pid, vid, name) => request("DELETE", `${B}/projects/${pid}/variable-sets/${vid}/entries/${encodeURIComponent(name)}`),

  // 数据集
  listDatasets: (pid) => request("GET", `${B}/projects/${pid}/datasets`),
  createDataset: (pid, d) => request("POST", `${B}/projects/${pid}/datasets`, { body: d }),
  getDataset: (pid, did) => request("GET", `${B}/projects/${pid}/datasets/${did}`),
  updateDataset: (pid, did, d) => request("PUT", `${B}/projects/${pid}/datasets/${did}`, { body: d }),
  deleteDataset: (pid, did) => request("DELETE", `${B}/projects/${pid}/datasets/${did}`),
  appendRow: (pid, did, row) => request("POST", `${B}/projects/${pid}/datasets/${did}/rows`, { body: { row } }),
  updateRow: (pid, did, idx, row) => request("PUT", `${B}/projects/${pid}/datasets/${did}/rows/${idx}`, { body: { row } }),
  deleteRow: (pid, did, idx) => request("DELETE", `${B}/projects/${pid}/datasets/${did}/rows/${idx}`),
  importCsv: (pid, did, file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("POST", `${B}/projects/${pid}/datasets/${did}/import`, { body: fd });
  },
  exportCsv: (pid, did) => `${B}/projects/${pid}/datasets/${did}/export.csv`,

  // 夹具
  listFixtures: (pid) => request("GET", `${B}/projects/${pid}/fixtures`),
  uploadFixture: (pid, file, name) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    return request("POST", `${B}/projects/${pid}/fixtures`, { body: fd });
  },
  deleteFixture: (pid, fid) => request("DELETE", `${B}/projects/${pid}/fixtures/${fid}`),
  fixtureContent: (pid, fid) => `${B}/projects/${pid}/fixtures/${fid}/content`,

  // 执行记录
  listRuns: (pid, q = {}) => request("GET", `${B}/projects/${pid}/runs` + queryString(q)),
  getRun: (pid, eid) => request("GET", `${B}/projects/${pid}/runs/${eid}`),
  deleteRun: (pid, eid) => request("DELETE", `${B}/projects/${pid}/runs/${eid}`),

  // 任务
  listTasks: (pid) => request("GET", `${B}/projects/${pid}/tasks`),
  createTask: (pid, t) => request("POST", `${B}/projects/${pid}/tasks`, { body: t }),
  getTask: (pid, tid) => request("GET", `${B}/projects/${pid}/tasks/${tid}`),
  deleteTask: (pid, tid) => request("DELETE", `${B}/projects/${pid}/tasks/${tid}`),
  runTask: (pid, tid) => request("POST", `${B}/projects/${pid}/tasks/${tid}/run`),
  rerunTask: (pid, tid) => request("POST", `${B}/projects/${pid}/tasks/${tid}/rerun`),
  abortTask: (pid, tid) => request("POST", `${B}/projects/${pid}/tasks/${tid}/abort`),
  taskReport: (pid, tid) => request("GET", `${B}/projects/${pid}/tasks/${tid}/report`),

  // 覆盖率
  coverage: (pid) => request("GET", `${B}/projects/${pid}/coverage`),
};

export { ApiError };
