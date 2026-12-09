import { useCallback, useEffect, useState } from "react";
import { CloudUpload, Download } from "lucide-react";
import { ApiError } from "../../../../api.js";
import { downloadImportTemplate, regressionApi } from "../../../../api/regression.js";
import PaginationControls from "../../../../components/Pagination.jsx";
import { useToast } from "../../../../components/Toast.jsx";
import { useProject } from "../../../../context/ProjectContext.jsx";
import useRegressionList, { sortRegressionItemsByCreatedAtDesc } from "../hooks/useRegressionList.js";
import DebugResultDrawer from "../shared/RegressionDebugResultDrawer.jsx";
import FilterBar from "../shared/RegressionFilters.jsx";
import PageShell from "../shared/RegressionPageShell.jsx";
import { RegressionDrawer as Drawer, RegressionFormRow as FormRow } from "../shared/RegressionPrimitives.jsx";
import StatusPill from "../shared/RegressionStatus.jsx";
import DataTable from "../shared/RegressionTable.jsx";
import RegressionQuestionAnswerEditor from "../shared/RegressionQuestionAnswerEditor.jsx";
import { formatRegressionTime as formatTime } from "../shared/regressionFormat.js";
import { useRegressionConfirm } from "../shared/useRegressionConfirm.jsx";

const DATA_EMPTY = {
  environment_id: "",
  data_type: "agent",
  verification_method: "query_input",
  file_format: "",
  agent: "",
  workflow_name: "",
  username: "",
  robot_id: "",
  robot_key: "",
  robot_token: "",
  questions: [],
  expected_answers: [],
  flow_uuid: "",
  is_enabled: true,
  share_link: "",
};

// 分享页链接参数解析：id -> robot_id、token -> robot_token、key -> robot_key、
// docTitle -> agent。key 在页面 URL 中为双重 URL 编码，需循环解码到不再含 %XX。
function decodeParams(value) {
  let out = value || "";
  for (let i = 0; i < 3 && /%[0-9A-Fa-f]{2}/.test(out); i += 1) {
    try {
      out = decodeURIComponent(out);
    } catch {
      break;
    }
  }
  return out;
}

function parseShareLink(url) {
  try {
    const parsed = new URL(url);
    return {
      robot_id: parsed.searchParams.get("id") || "",
      robot_token: parsed.searchParams.get("token") || "",
      robot_key: decodeParams(parsed.searchParams.get("key") || ""),
      agent: decodeParams(parsed.searchParams.get("docTitle") || ""),
    };
  } catch {
    return null;
  }
}

export default function RegressionDataPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [environments, setEnvironments] = useState([]);
  const [filters, setFilters] = useState({ environment: "" });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const [editing, setEditing] = useState(null); // null | {row} | "new"
  const [form, setForm] = useState({ ...DATA_EMPTY });
  const [saving, setSaving] = useState(false);

  const [debugLoading, setDebugLoading] = useState(false);
  const [debugResult, setDebugResult] = useState(null);
  const [debugOpen, setDebugOpen] = useState(false);
  const [debugRow, setDebugRow] = useState(null);
  const [pendingDebug, setPendingDebug] = useState({});

  const [importOpen, setImportOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [imports, setImports] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [importDetail, setImportDetail] = useState(null);
  const { node: confirmNode, request: requestConfirm, close: closeConfirm } = useRegressionConfirm();

  useEffect(() => {
    if (!projectId) return;
    regressionApi.environments.list(projectId, { page_size: 100 })
      .then((data) => setEnvironments(data.results || []))
      .catch(() => { /* 环境列表加载失败不阻塞数据页 */ });
  }, [projectId]);

  const { items, count, loading, refresh } = useRegressionList(
    ({ signal }) => regressionApi.data.list(projectId, { ...filters, page, page_size: pageSize }, { signal }),
    [projectId, filters, page, pageSize],
    { onError: (error) => toast.show(error instanceof ApiError ? error.message : "加载失败"), sortItems: sortRegressionItemsByCreatedAtDesc },
  );

  const envName = useCallback((id) => {
    const env = environments.find((item) => item.id === id);
    return env ? env.name : "";
  }, [environments]);

  function openCreate() {
    setEditing("new");
    setForm({ ...DATA_EMPTY, environment_id: filters.environment || (environments[0]?.id ?? "") });
  }
  function openEdit(row) {
    setEditing(row);
    setForm({
      environment_id: row.environment_id,
      data_type: row.data_type,
      verification_method: row.verification_method,
      file_format: row.file_format || "",
      agent: row.agent,
      workflow_name: row.workflow_name || "",
      username: row.username || "",
      robot_id: row.robot_id || "",
      robot_key: "",
      robot_token: "",
      questions: [...(row.questions || [])],
      expected_answers: [...(row.expected_answers || [])],
      flow_uuid: row.flow_uuid || "",
      is_enabled: row.is_enabled,
      share_link: row.share_link || "",
    });
  }

  async function onShareLinkChange(value) {
    const parsed = parseShareLink(value);
    setForm((f) => ({ ...f, share_link: value, ...(parsed || {}) }));
    if (!parsed || !parsed.robot_id || !parsed.robot_key || !parsed.robot_token) return;
    // agent 以接口返回的机器人名称为准（而非链接 docTitle）
    try {
      const info = await regressionApi.data.parseShareLink(projectId, { share_link: value });
      setForm((f) => ({ ...f, agent: info.agent || f.agent, robot_id: info.robot_id || f.robot_id }));
    } catch {
      // 后端解析失败（链接/凭据问题）：保留链接 docTitle 作为兜底
    }
  }

  // 问题/期望答案归一化：trim 每条；问题为空(或纯空白)的整行丢弃，
  // 其对应的期望答案一并移除，保证两个数组始终对齐（空答案行保留为合法占位）。
  function normalizeQa(questions, expectedAnswers) {
    const qs = Array.isArray(questions) ? questions : [];
    const eas = Array.isArray(expectedAnswers) ? expectedAnswers : [];
    const nextQuestions = [];
    const nextAnswers = [];
    const count = Math.max(qs.length, eas.length);
    for (let i = 0; i < count; i += 1) {
      const q = (qs[i] ?? "").trim();
      const a = (eas[i] ?? "").trim();
      if (!q) continue; // 无问题行：答案(若有)一并丢弃，避免错位
      nextQuestions.push(q);
      nextAnswers.push(a); // 空串 = 该题不做内容断言，占位保留
    }
    return { questions: nextQuestions, expected_answers: nextAnswers };
  }

  function payloadFromForm() {
    return {
      environment_id: Number(form.environment_id),
      data_type: form.data_type,
      verification_method: form.verification_method,
      file_format: form.verification_method === "upload_image" ? form.file_format : "",
      agent: form.agent,
      workflow_name: form.workflow_name || "",
      username: form.username || "",
      robot_id: form.robot_id || "",
      robot_key: form.robot_key || "",
      robot_token: form.robot_token || "",
      ...normalizeQa(form.questions, form.expected_answers),
      flow_uuid: form.flow_uuid || "",
      is_enabled: form.is_enabled,
    };
  }

  async function save() {
    if (!Number(form.environment_id)) { toast.show("请选择环境"); return; }
    if (!form.agent.trim()) { toast.show(form.data_type === "share_page" ? "分享页标题必填" : "智能体必填"); return; }
    if (form.data_type === "share_page" && !form.robot_id.trim()) {
      toast.show(editing === "new" ? "请粘贴有效的分享链接（需包含 id / token / key 参数）" : "分享页数据缺少分享页 ID");
      return;
    }
    if (form.data_type === "workflow" && !form.flow_uuid.trim()) { toast.show("对话流数据必须配置 Flow UUID"); return; }
    if (form.verification_method === "upload_image" && !form.file_format) { toast.show("上传文件验证必须配置文件格式"); return; }
    if (form.verification_method === "query_input" && !(form.questions || []).some((q) => (q || "").trim())) { toast.show("query输入至少需要一条问题"); return; }
    setSaving(true);
    try {
      if (editing === "new") {
        await regressionApi.data.create(projectId, payloadFromForm());
        toast.show("创建成功", { type: "success" });
      } else {
        await regressionApi.data.update(projectId, editing.id, payloadFromForm());
        toast.show("保存成功", { type: "success" });
      }
      setEditing(null);
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function toggle(row) {
    try {
      if (row.is_enabled) {
        await regressionApi.data.disable(projectId, row.id);
      } else {
        await regressionApi.data.enable(projectId, row.id);
      }
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "操作失败");
    }
  }

  async function clone(row) {
    try {
      await regressionApi.data.clone(projectId, row.id);
      toast.show("已克隆", { type: "success" });
      refresh();
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "克隆失败");
    }
  }

  function remove(row) {
    requestConfirm({
      title: "删除回归数据",
      message: `确认删除回归数据「${row.agent}」？删除后不可恢复。`,
      danger: true,
      confirmText: "删除",
      onConfirm: async () => {
        try {
          await regressionApi.data.remove(projectId, row.id);
          toast.show("已删除", { type: "success" });
          closeConfirm();
          refresh();
        } catch (error) {
          toast.show(error instanceof ApiError ? error.message : "删除失败");
        }
      },
    });
  }

  async function runDebug(row) {
    // 不弹抽屉：乐观置为执行中，完成后刷新列表展示通过/失败
    setPendingDebug((cur) => ({ ...cur, [row.id]: true }));
    try {
      await regressionApi.data.debug(projectId, row.id);
      toast.show("调试完成", { type: "success" });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "调试失败");
    } finally {
      setPendingDebug((cur) => { const next = { ...cur }; delete next[row.id]; return next; });
      refresh();
    }
  }

  async function viewDebugResult(row) {
    setDebugOpen(true);
    setDebugLoading(true);
    setDebugResult(null);
    setDebugRow(row);
    try {
      const data = await regressionApi.data.debugResult(projectId, row.id);
      setDebugResult({
        status: data.debug_status || "",
        debugged_at: data.debugged_at,
        ...(data.debug_result || {}),
      });
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载调试结果失败");
      setDebugOpen(false);
    } finally {
      setDebugLoading(false);
    }
  }

  function handleSaveAsExpected(step) {
    // 提取 answer 文本
    const answer = step.response?.data?.answer || step.response?.answer || "";
    if (!answer) {
      toast.show("无法提取回答内容");
      return;
    }
    // 直接保存期望答案到数据行，不打开编辑表单
    setDebugOpen(false);
    if (debugRow) {
      const dataId = debugRow.id;
      if (!dataId) { toast.show("找不到数据 ID"); return; }
      // 构建与 questions 等长的 expected_answers 数组
      const questionCount = (debugRow.questions || []).length;
      const idx = (step.questionIndex || 1) - 1;
      const answers = new Array(questionCount).fill("");
      if (idx >= 0 && idx < questionCount) answers[idx] = answer;
      regressionApi.data.update(projectId, dataId, {
        expected_answers: answers,
      })
        .then(() => {
          toast.show("期望断言已保存", { type: "success" });
          refresh();
        })
        .catch((error) => {
          toast.show(error instanceof ApiError ? error.message : "保存失败");
        });
    }
  }

  function openHistory() {
    setHistoryOpen(true);
    setImports([]);
    regressionApi.data.imports(projectId, { page_size: 50 })
      .then((data) => setImports(data.results || []))
      .catch((error) => toast.show(error instanceof ApiError ? error.message : "加载导入历史失败"));
  }

  async function viewImport(record) {
    if (importDetail?.id === record.id) {
      setImportDetail(null);
      return;
    }
    try {
      setImportDetail(await regressionApi.data.importDetail(projectId, record.id));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "加载导入明细失败");
    }
  }

  async function uploadExcel(file) {
    if (!file) {
      toast.show("请选择要上传的 Excel 文件");
      return;
    }
    const formData = new FormData();
    formData.append("file", file);
    setUploading(true);
    try {
      const result = await regressionApi.data.importExcel(projectId, formData);
      toast.show(`导入完成：成功 ${result.success_count}，失败 ${result.failed_count}，跳过 ${result.skipped_count}`, { type: result.failed_count ? "warning" : "success" });
      setImportOpen(false);
      setSelectedFile(null);
      setImportDetail(result);
      setHistoryOpen(true);
      refresh();
      regressionApi.data.imports(projectId, { page_size: 50 })
        .then((data) => setImports(data.results || []))
        .catch((error) => toast.show(error instanceof ApiError ? error.message : "加载导入历史失败"));
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "导入失败");
    } finally {
      setUploading(false);
    }
  }

  function closeImport() {
    if (uploading) return;
    setImportOpen(false);
    setSelectedFile(null);
  }

  const columns = [
    { key: "environment_name", title: "环境", render: (row) => row.environment_name || envName(row.environment_id) || "-" },
    { key: "agent", title: "智能体", render: (row) => <b title={row.name}>{row.agent}</b> },
    { key: "data_type_display", title: "类型", render: (row) => row.data_type_display },
    { key: "workflow_name", title: "对话流", render: (row) => (row.data_type === "workflow" ? (row.workflow_name || "-") : "--") },
    { key: "verification_method_display", title: "验证方式", render: (row) => row.verification_method_display },
    { key: "debug_status", title: "最近调试", render: (row) => (pendingDebug[row.id] ? <StatusPill status="running" /> : (row.debug_status ? <StatusPill status={row.debug_status} /> : "-")) },
    {
      key: "actions", title: "操作",
      render: (row) => (
        <div className="automation-table-actions">
          <button type="button" className="btn btn-sm" onClick={() => runDebug(row)}>调试</button>
          <button type="button" className="btn btn-sm" disabled={!row.debug_status} title={row.debug_status ? "" : "尚未调试"} onClick={() => viewDebugResult(row)}>调试结果</button>
          <button type="button" className="btn btn-sm" onClick={() => openEdit(row)}>编辑</button>
          <button type="button" className="btn btn-sm" onClick={() => toggle(row)}>{row.is_enabled ? "停用" : "启用"}</button>
          <button type="button" className="btn btn-sm" onClick={() => clone(row)}>克隆</button>
          <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(row)}>删除</button>
        </div>
      ),
    },
  ];

  return (
    <PageShell
      title="回归数据"
      description="录入 Agent / Workflow 回归验证数据，支持单条调试、克隆与 Excel 批量导入"
      actions={
        <>
          <button type="button" className="btn" onClick={openHistory}>导入历史</button>
          <button type="button" className="btn" onClick={() => setImportOpen(true)}>批量导入</button>
          <button type="button" className="btn btn-primary" onClick={openCreate}>新建数据</button>
        </>
      }
    >
      <div className="automation-table-card regression-table-card">
        <FilterBar>
          <select className="form-select" value={filters.environment} onChange={(e) => { setFilters({ ...filters, environment: e.target.value }); setPage(1); }}>
            <option value="">全部环境</option>
            {environments.map((env) => <option key={env.id} value={env.id}>{env.name}</option>)}
          </select>
        </FilterBar>
        <DataTable columns={columns} rows={items} loading={loading} tableClassName="regression-data-table" />
        <PaginationControls total={count} page={page} pageSize={pageSize}
          onPageChange={setPage}
          onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />
      </div>

      <Drawer title={editing === "new" ? "新建回归数据" : "编辑回归数据"} open={editing !== null} onClose={() => setEditing(null)} size="compact">
        <FormRow label="环境" required full>
          <select className="form-select" value={form.environment_id} onChange={(e) => setForm({ ...form, environment_id: e.target.value })}>
            <option value="">请选择环境</option>
            {environments.map((env) => <option key={env.id} value={env.id}>{env.name}</option>)}
          </select>
        </FormRow>
        <FormRow label="类型" full>
          <select className="form-select" value={form.data_type} onChange={(e) => setForm({ ...form, data_type: e.target.value })}>
            <option value="agent">智能体</option>
            <option value="workflow">对话流</option>
            <option value="share_page">分享页</option>
          </select>
        </FormRow>
        <FormRow label="验证方式" full>
          <select className="form-select" value={form.verification_method} onChange={(e) => setForm({ ...form, verification_method: e.target.value })}>
            <option value="query_input">query输入</option>
            <option value="upload_image">上传文件</option>
          </select>
        </FormRow>
        {form.verification_method === "upload_image" && (
          <FormRow label="文件格式" required full>
            <select className="form-select" value={form.file_format} onChange={(e) => setForm({ ...form, file_format: e.target.value })}>
              <option value="">请选择</option>
              <option value="image">图片</option>
              <option value="audio">音频</option>
            </select>
          </FormRow>
        )}
        {form.data_type === "share_page" ? (
          <>
            <FormRow label="分享链接" required full>
              <input
                className="form-input"
                placeholder="粘贴 botWeb 分享链接，如 https://www.cybotstar.cn/botWeb?id=..&token=..&key=..&docTitle=.."
                value={form.share_link}
                onChange={(event) => onShareLinkChange(event.target.value)}
              />
            </FormRow>
            <FormRow label="分享页标题" full>
              <input className="form-input" placeholder="自动从链接解析，可修改" value={form.agent} onChange={(e) => setForm({ ...form, agent: e.target.value })} />
            </FormRow>
            {editing !== "new" && editing?.robot_id ? (
              <p className="hint">当前分享页 ID：{editing.robot_id}；留空链接则保持现有凭据不变。</p>
            ) : null}
          </>
        ) : (
          <>
            <FormRow label="智能体" required full><input className="form-input" value={form.agent} onChange={(e) => setForm({ ...form, agent: e.target.value })} /></FormRow>
            <FormRow label="对话流名称" full><input className="form-input" value={form.workflow_name} onChange={(e) => setForm({ ...form, workflow_name: e.target.value })} /></FormRow>
            {form.data_type === "workflow" && (<FormRow label="Flow UUID" required full><input className="form-input" value={form.flow_uuid} onChange={(e) => setForm({ ...form, flow_uuid: e.target.value })} /></FormRow>)}
            <FormRow label="用户名" full><input className="form-input" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} /></FormRow>
            <FormRow label="Robot ID" full><input className="form-input" value={form.robot_id} onChange={(e) => setForm({ ...form, robot_id: e.target.value })} /></FormRow>
            <FormRow label="Robot Key" full><input className="form-input" type="text" placeholder={editing !== "new" && editing?.has_robot_key ? "已配置，留空则不修改" : ""} value={form.robot_key} onChange={(e) => setForm({ ...form, robot_key: e.target.value })} /></FormRow>
            <FormRow label="Robot Token" full><input className="form-input" type="text" placeholder={editing !== "new" && editing?.has_robot_token ? "已配置，留空则不修改" : ""} value={form.robot_token} onChange={(e) => setForm({ ...form, robot_token: e.target.value })} /></FormRow>
          </>
        )}
        <FormRow label="问题与期望答案" full>
          <RegressionQuestionAnswerEditor
            questions={form.questions}
            expectedAnswers={form.expected_answers}
            disabled={saving}
            onChange={(next) => setForm((f) => ({ ...f, questions: next.questions, expected_answers: next.expectedAnswers }))}
          />
        </FormRow>
        <div className="automation-drawer-footer">
          <button type="button" className="btn" onClick={() => setEditing(null)}>取消</button>
          <button type="button" className="btn btn-primary" disabled={saving} onClick={save}>{saving ? "保存中..." : "保存"}</button>
        </div>
      </Drawer>

      <DebugResultDrawer open={debugOpen} onClose={() => setDebugOpen(false)} loading={debugLoading} result={debugResult} onSaveAsExpected={handleSaveAsExpected} />

      <Drawer title="上传导入" open={importOpen} onClose={closeImport} size="compact" footer={<><button type="button" className="btn" onClick={closeImport} disabled={uploading}>取消</button><button type="button" className="btn btn-primary" onClick={() => uploadExcel(selectedFile)} disabled={!selectedFile || uploading}>{uploading ? "导入中..." : "确认"}</button></>}>
        <div className="regression-import-upload-drawer">
          <label className="regression-import-dropzone">
            <CloudUpload aria-hidden="true" size={52} strokeWidth={1.5} />
            <span className="regression-import-upload-link">{selectedFile ? selectedFile.name : "点击上传"}</span>
            <span className="regression-import-upload-limit">最多支持1000行</span>
            <input type="file" accept=".xlsx,.xls" disabled={uploading} onChange={(event) => setSelectedFile(event.target.files?.[0] || null)} />
          </label>
          <button type="button" className="regression-import-download-button" onClick={() => downloadImportTemplate(projectId)} disabled={uploading}><Download aria-hidden="true" size={17} />点击下载导入模板</button>
        </div>
      </Drawer>

      <Drawer title="导入历史" open={historyOpen} onClose={() => setHistoryOpen(false)} size="compact">
        <div className="regression-import-history-drawer">
          <div className="regression-import-history-header">
            <div><strong>导入记录</strong><span>查看每次导入的处理结果和失败原因。</span></div>
            <span className="regression-import-history-count">共 {imports.length} 次</span>
          </div>
          <DataTable
            columns={[
              { key: "file_name", title: "文件名", width: "42%", render: (row) => <b className="regression-import-file-name" title={row.file_name}>{row.file_name}</b> },
              { key: "summary", title: "导入结果", render: (row) => <span>{row.total_count} 条 · <span className="text-success">成功 {row.success_count}</span> · <span className="text-error">失败 {row.failed_count}</span></span> },
              { key: "created_at", title: "时间", render: (row) => formatTime(row.created_at) },
              { key: "actions", title: "操作", render: (row) => <button type="button" className="btn btn-sm" onClick={() => viewImport(row)}>{importDetail?.id === row.id ? "关闭明细" : "查看明细"}</button> },
            ]}
            rows={imports}
            loading={false}
            empty="暂无导入记录"
          />
        </div>
        {importDetail && (
          <div className="regression-import-detail">
            <div className="regression-import-detail-header"><div><h3>本次导入：{importDetail.file_name}</h3><span>共 {importDetail.total_count} 条，成功 {importDetail.success_count} 条，失败 {importDetail.failed_count} 条，跳过 {importDetail.skipped_count} 条</span></div></div>
            {(() => {
              const failedDetails = (importDetail.details || []).filter((row) => row.status === "failed");
              return (
                <>
                  <div className={"regression-import-result-banner" + (failedDetails.length ? " has-failures" : "")}>
                    <strong>{failedDetails.length ? "失败明细（" + failedDetails.length + "）" : "本次导入全部成功"}</strong>
                    <span>{failedDetails.length ? "请根据行号和失败原因修正 Excel 后重新导入。" : "未发现需要处理的失败数据。"}</span>
                  </div>
                  <DataTable
                    columns={[
                      { key: "row", title: "Excel 行号", render: (row) => row.row },
                      { key: "agent", title: "智能体", render: (row) => row.agent || "-" },
                      { key: "message", title: "失败原因", render: (row) => <span className="regression-import-error-message">{row.message || "-"}</span> },
                    ]}
                    rows={failedDetails}
                    loading={false}
                    empty="无失败明细"
                  />
                </>
              );
            })()}
          </div>
        )}
      </Drawer>
      {confirmNode}
    </PageShell>
  );
}
