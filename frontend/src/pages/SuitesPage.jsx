import { useEffect, useMemo, useState } from "react";
import { ApiError, api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";
import StatsCard from "../components/StatsCard.jsx";

// matcher 枚举与后端 app.services.evaluator.MATCHERS 一一对应。
const MATCHERS = ["exact", "contains", "regex", "json_field", "numeric_range", "length"];

// 按 matcher 决定 matcher_params 形态（与 backend/app/services/evaluator.py 对齐）：
//   exact/contains/regex → 无 params
//   json_field           → { path: string, value?: string }
//   numeric_range/length → { min, max }
function emptyParamsFor(matcher) {
  if (matcher === "json_field") return { path: "", value: "" };
  if (matcher === "numeric_range" || matcher === "length") return { min: "", max: "" };
  return {};
}

// 逐条用例表单的初始空值。
function emptyCaseForm(matcher = "exact") {
  return {
    name: "",
    prompt: "",
    expected: "",
    matcher,
    matcher_params: emptyParamsFor(matcher),
  };
}

/**
 * 校验一条用例字段（逐条与批量共用）。
 * 返回 null 表示通过，否则返回错误消息字符串。
 */
function validateCase(c) {
  if (!c.name || !String(c.name).trim()) return "用例名必填";
  if (!c.prompt) return "提示词 必填";
  if (!c.expected && c.matcher !== "numeric_range" && c.matcher !== "length") {
    // numeric_range/length 可不依赖 expected（按 min/max 判定），但仍允许空 expected
    return "期望输出 必填";
  }
  if (!MATCHERS.includes(c.matcher)) return `匹配器 非法: ${c.matcher}`;
  const p = c.matcher_params || {};
  if (c.matcher === "json_field") {
    if (!p.path || !String(p.path).trim()) return "json_field 需要路径";
  }
  if (c.matcher === "numeric_range" || c.matcher === "length") {
    const min = p.min === "" || p.min === null || p.min === undefined ? NaN : Number(p.min);
    const max = p.max === "" || p.max === null || p.max === undefined ? NaN : Number(p.max);
    if (Number.isNaN(min) || Number.isNaN(max)) return "min/max 必须是数字";
    if (min > max) return "min 不能大于 max";
  }
  return null;
}

// 把表单态规整成提交给后端的 case 对象（matcher_params 清洗空值 / 转数字）。
function normalizeCaseForSubmit(form) {
  const m = form.matcher;
  let params = {};
  if (m === "json_field") {
    const path = (form.matcher_params.path || "").trim();
    const val = (form.matcher_params.value || "").trim();
    params = { path };
    if (val) params.value = val;
  } else if (m === "numeric_range" || m === "length") {
    params = { min: Number(form.matcher_params.min), max: Number(form.matcher_params.max) };
  }
  return {
    name: form.name.trim(),
    prompt: form.prompt,
    expected: form.expected,
    matcher: m,
    matcher_params: params,
  };
}

/**
 * 客户端 JSON 批量预校验：对齐后端 _parse_bulk_json 的语义（顶层必须是数组，
 * 每条含 name/prompt/expected/matcher，matcher 须在枚举内），但只做格式层校验，
 * 不做业务层断言——最终以服务端 400 为准。
 * 返回 null 表示通过，否则返回错误消息。
 */
function prevalidateBulkJson(text) {
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch (e) {
    return `JSON 格式非法：${e.message}`;
  }
  if (!Array.isArray(parsed)) return "JSON 顶层必须是数组";
  if (parsed.length === 0) return "数组为空，无可导入用例";
  for (let i = 0; i < parsed.length; i += 1) {
    const el = parsed[i];
    if (!el || typeof el !== "object" || Array.isArray(el)) {
      return `第 ${i + 1} 条不是对象`;
    }
    const missing = ["name", "prompt", "expected", "matcher"].filter((k) => el[k] === undefined);
    if (missing.length) return `第 ${i + 1} 条缺字段: ${missing.join(",")}`;
    if (!MATCHERS.includes(el.matcher)) return `第 ${i + 1} 条 matcher 非法: ${el.matcher}`;
  }
  return null;
}

/**
 * 客户端 CSV 批量预校验：首行表头须含 name,prompt,expected,matcher；
 * 后续每行四列非空。对齐后端 _parse_bulk_csv（CSV 不承载 matcher_params）。
 */
function prevalidateBulkCsv(text) {
  const raw = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const lines = raw.split("\n").filter((ln) => ln.trim() !== "");
  if (lines.length === 0) return "CSV 为空";
  const headers = lines[0].split(",").map((h) => h.trim());
  const required = ["name", "prompt", "expected", "matcher"];
  for (const r of required) {
    if (!headers.includes(r)) return `CSV 表头缺列，须包含: ${required.join(",")}`;
  }
  // 列数一致性：每行至少与表头列数相同（允许尾随空列被 trim 掉）
  const ncols = headers.length;
  for (let i = 1; i < lines.length; i += 1) {
    const cells = lines[i].split(",");
    if (cells.length !== ncols) {
      return `第 ${i} 行列数(${cells.length})与表头(${ncols})不一致`;
    }
    const row = {};
    headers.forEach((h, idx) => { row[h] = (cells[idx] || "").trim(); });
    for (const k of required) {
      if (!row[k]) return `第 ${i} 行缺 ${k}`;
    }
    if (!MATCHERS.includes(row.matcher)) return `第 ${i} 行 matcher 非法: ${row.matcher}`;
  }
  return null;
}

// matcher 选择控件 + 按 matcher 动态展示 matcher_params 输入。
function MatcherFields({ form, setForm }) {
  const onMatcherChange = (e) => {
    const matcher = e.target.value;
    setForm({ ...form, matcher, matcher_params: emptyParamsFor(matcher) });
  };

  let paramsInputs = null;
  if (form.matcher === "json_field") {
    paramsInputs = (
      <>
        <div className="form-field">
          <label>path（JSON 路径）</label>
          <input
            value={form.matcher_params.path || ""}
            onChange={(e) => setForm({
              ...form,
              matcher_params: { ...form.matcher_params, path: e.target.value },
            })}
            placeholder='如 data.result 或 a.b[0]'
          />
        </div>
        <div className="form-field">
          <label>value（可选，留空仅校验路径存在）</label>
          <input
            value={form.matcher_params.value || ""}
            onChange={(e) => setForm({
              ...form,
              matcher_params: { ...form.matcher_params, value: e.target.value },
            })}
            placeholder="留空表示只判存在性"
          />
        </div>
      </>
    );
  } else if (form.matcher === "numeric_range" || form.matcher === "length") {
    paramsInputs = (
      <>
        <div className="form-field">
          <label>min</label>
          <input
            type="number"
            value={form.matcher_params.min ?? ""}
            onChange={(e) => setForm({
              ...form,
              matcher_params: { ...form.matcher_params, min: e.target.value },
            })}
          />
        </div>
        <div className="form-field">
          <label>max</label>
          <input
            type="number"
            value={form.matcher_params.max ?? ""}
            onChange={(e) => setForm({
              ...form,
              matcher_params: { ...form.matcher_params, max: e.target.value },
            })}
          />
        </div>
      </>
    );
  }

  return (
    <>
      <div className="form-field">
        <label>matcher（匹配器）</label>
        <select value={form.matcher} onChange={onMatcherChange}>
          {MATCHERS.map((m) => (
            <option key={m} value={m}>{m}</option>
          ))}
        </select>
      </div>
      {paramsInputs}
    </>
  );
}

export default function SuitesPage() {
  const toast = useToast();
  const { projectId } = useProject();

  // —— 用例集列表 ——
  const [suites, setSuites] = useState([]);
  const [loadingSuites, setLoadingSuites] = useState(true);
  const [selectedSid, setSelectedSid] = useState(null);
  const [newSuiteName, setNewSuiteName] = useState("");
  const [creatingSuite, setCreatingSuite] = useState(false);

  // —— 选中 suite 的用例 ——
  const [cases, setCases] = useState([]);
  const [loadingCases, setLoadingCases] = useState(false);
  const [caseForm, setCaseForm] = useState(emptyCaseForm());
  const [addingCase, setAddingCase] = useState(false);
  // 行内编辑：cid -> 编辑态 form；null 表示未进入编辑
  const [editingCid, setEditingCid] = useState(null);
  const [editForm, setEditForm] = useState(null);
  const [savingEdit, setSavingEdit] = useState(false);

  // —— 批量粘贴 ——
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkFormat, setBulkFormat] = useState("json");
  const [bulkText, setBulkText] = useState("");
  const [bulkImporting, setBulkImporting] = useState(false);

  const loadSuites = async () => {
    if (projectId == null) {
      setSuites([]);
      setLoadingSuites(false);
      return;
    }
    setLoadingSuites(true);
    try {
      const list = await api.listSuites(projectId);
      setSuites(list);
      // 切换项目后清掉失效选中，保留有效选中
      if (selectedSid != null && !list.some((s) => s.id === selectedSid)) {
        setSelectedSid(null);
        setCases([]);
      }
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载用例集失败");
      setSuites([]);
    } finally {
      setLoadingSuites(false);
    }
  };

  const loadCases = async (sid) => {
    if (sid == null || projectId == null) {
      setCases([]);
      return;
    }
    setLoadingCases(true);
    try {
      setCases(await api.listCases(projectId, sid));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载用例失败");
      setCases([]);
    } finally {
      setLoadingCases(false);
    }
  };

  // 初次加载 + 项目切换重载
  useEffect(() => {
    loadSuites();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  // 选中 suite 变化时拉用例
  useEffect(() => {
    loadCases(selectedSid);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedSid, projectId]);

  const onCreateSuite = async (e) => {
    e.preventDefault();
    if (!newSuiteName.trim()) {
      toast.show("用例集名称必填");
      return;
    }
    setCreatingSuite(true);
    try {
      const created = await api.createSuite(projectId, newSuiteName.trim());
      setSuites((s) => [...s, created]);
      setNewSuiteName("");
      setSelectedSid(created.id);
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "创建用例集失败");
    } finally {
      setCreatingSuite(false);
    }
  };

  const onDeleteSuite = async (sid) => {
    // 级联删除由后端 ondelete=CASCADE 处理，前端只需二次确认。
    if (!window.confirm("删除该用例集将同时删除其下全部用例，确认？")) return;
    try {
      await api.deleteSuite(projectId, sid);
      setSuites((s) => s.filter((x) => x.id !== sid));
      if (selectedSid === sid) {
        setSelectedSid(null);
        setCases([]);
      }
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "删除用例集失败");
    }
  };

  const onAddCase = async (e) => {
    e.preventDefault();
    const err = validateCase(caseForm);
    if (err) {
      toast.show(err);
      return;
    }
    setAddingCase(true);
    try {
      const created = await api.addCase(projectId, selectedSid, normalizeCaseForSubmit(caseForm));
      setCases((c) => [...c, created]);
      setCaseForm(emptyCaseForm(caseForm.matcher));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "新增用例失败");
    } finally {
      setAddingCase(false);
    }
  };

  const startEdit = (c) => {
    // 进入行内编辑：用当前 case 字段初始化 form，params 复用后端返回值
    setEditingCid(c.id);
    setEditForm({
      name: c.name,
      prompt: c.prompt,
      expected: c.expected,
      matcher: c.matcher,
      matcher_params: { ...(c.matcher_params || emptyParamsFor(c.matcher)) },
    });
  };

  const cancelEdit = () => {
    setEditingCid(null);
    setEditForm(null);
  };

  const onSaveEdit = async (cid) => {
    const err = validateCase(editForm);
    if (err) {
      toast.show(err);
      return;
    }
    setSavingEdit(true);
    try {
      const updated = await api.updateCase(projectId, cid, normalizeCaseForSubmit(editForm));
      setCases((cs) => cs.map((c) => (c.id === cid ? updated : c)));
      cancelEdit();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "保存用例失败");
    } finally {
      setSavingEdit(false);
    }
  };

  const onDeleteCase = async (cid) => {
    if (!window.confirm("删除该用例？")) return;
    try {
      await api.deleteCase(projectId, cid);
      setCases((cs) => cs.filter((c) => c.id !== cid));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "删除用例失败");
    }
  };

  // 批量粘贴：客户端预校验通过才提交，失败以服务端 400 detail 为准。
  const bulkPrevalidateError = useMemo(() => {
    if (!bulkText.trim()) return null; // 空文本不显示错误，仅禁用导入按钮
    return bulkFormat === "json" ? prevalidateBulkJson(bulkText) : prevalidateBulkCsv(bulkText);
  }, [bulkFormat, bulkText]);

  const onBulkImport = async () => {
    if (bulkPrevalidateError) {
      toast.show(bulkPrevalidateError);
      return;
    }
    if (!bulkText.trim()) {
      toast.show("请先粘贴用例内容");
      return;
    }
    setBulkImporting(true);
    try {
      // 后端成功返回 {created:N}，失败 400 整体拒绝（不部分导入）
      const res = await api.bulkAddCases(projectId, selectedSid, bulkFormat, bulkText);
      toast.show(`已导入 ${res.created} 条用例`, { type: "success" });
      setBulkText("");
      setBulkOpen(false);
      await loadCases(selectedSid);
    } catch (e) {
      // 服务端整体拒绝：显示 detail（含「批量导入格式非法：」前缀）
      toast.show(e instanceof ApiError ? e.message : "批量导入失败");
    } finally {
      setBulkImporting(false);
    }
  };

  // 无项目占位（RequireProject 通常已阻断，这里兜底防直入）
  if (projectId == null) {
    return (
      <div className="page">
        <h2>用例集</h2>
        <p className="hint">请先选择或创建项目，再管理用例集。</p>
      </div>
    );
  }

  const selectedSuite = suites.find((s) => s.id === selectedSid) || null;

  return (
    <div className="page">
      <h2>用例集</h2>

      {/* StatsCard 行（Task 6） */}
      <div className="stats-row">
        <StatsCard icon="📋" value={suites.length} label="用例集总数" color="primary" />
        <StatsCard icon="🧪" value={cases.length} label="当前用例数" color="info" />
      </div>

      <div className="suites-layout">
        {/* 左侧：用例集列表 */}
        <aside className="suites-sidebar card">
          <form onSubmit={onCreateSuite} className="suite-create-form">
            <input
              value={newSuiteName}
              onChange={(e) => setNewSuiteName(e.target.value)}
              placeholder="新建用例集名称"
            />
            <button type="submit" className="btn btn-primary" disabled={creatingSuite}>
              {creatingSuite ? "创建中…" : "新建"}
            </button>
          </form>

          {loadingSuites ? (
            <p className="hint">加载中…</p>
          ) : suites.length === 0 ? (
            <p className="hint">还没有用例集，先创建一个。</p>
          ) : (
            <ul className="suite-list">
              {suites.map((s) => (
                <li
                  key={s.id}
                  className={s.id === selectedSid ? "suite-item active" : "suite-item"}
                >
                  <button className="suite-select" onClick={() => setSelectedSid(s.id)}>
                    <span className="suite-name">{s.name}</span>
                  </button>
                  <button
                    className="btn btn-danger btn-sm"
                    onClick={() => onDeleteSuite(s.id)}
                    title="删除用例集（级联删除用例）"
                  >
                    删除
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {/* 右侧：选中 suite 的用例管理 */}
        <section className="suites-main">
          {!selectedSuite ? (
            <div className="card">
              <p className="hint">从左侧选择一个用例集，或新建一个，开始管理用例。</p>
            </div>
          ) : (
            <>
              <div className="card">
                <h3 style={{ margin: "0 0 8px" }}>{selectedSuite.name}</h3>

                {/* 逐条新增 */}
                <form onSubmit={onAddCase} className="case-form">
                  <div className="form-field">
                    <label>用例名</label>
                    <input
                      value={caseForm.name}
                      onChange={(e) => setCaseForm({ ...caseForm, name: e.target.value })}
                      placeholder="用例标识"
                    />
                  </div>
                  <div className="form-field">
                    <label>提示词（发给模型的输入）</label>
                    <textarea
                      value={caseForm.prompt}
                      onChange={(e) => setCaseForm({ ...caseForm, prompt: e.target.value })}
                      rows={2}
                    />
                  </div>
                  <div className="form-field">
                    <label>期望输出</label>
                    <textarea
                      value={caseForm.expected}
                      onChange={(e) => setCaseForm({ ...caseForm, expected: e.target.value })}
                      rows={2}
                    />
                  </div>
                  <MatcherFields form={caseForm} setForm={setCaseForm} />
                  <div className="toolbar">
                    <button type="submit" className="btn btn-primary" disabled={addingCase}>
                      {addingCase ? "新增中…" : "新增用例"}
                    </button>
                  </div>
                </form>
              </div>

              {/* 批量粘贴 */}
              <div className="card">
                <button
                  type="button"
                  className="btn"
                  onClick={() => setBulkOpen((v) => !v)}
                  aria-expanded={bulkOpen}
                >
                  {bulkOpen ? "收起批量粘贴" : "批量粘贴导入（JSON / CSV）"}
                </button>
                {bulkOpen && (
                  <div className="bulk-pane">
                    <div className="form_row">
                      <div className="form-field">
                        <label>格式</label>
                        <select
                          value={bulkFormat}
                          onChange={(e) => setBulkFormat(e.target.value)}
                        >
                          <option value="json">JSON（数组）</option>
                          <option value="csv">CSV（首行表头）</option>
                        </select>
                      </div>
                    </div>
                    <textarea
                      value={bulkText}
                      onChange={(e) => setBulkText(e.target.value)}
                      rows={8}
                      placeholder={
                        bulkFormat === "json"
                          ? '[\n  {"name":"case1","prompt":"你好","expected":"你好！","matcher":"exact"}\n]'
                          : "name,prompt,expected,matcher\ncase1,你好,你好！,exact"
                      }
                      className="bulk-textarea"
                    />
                    {bulkPrevalidateError && (
                      <div className="inline-error" style={{ marginTop: 6 }}>
                        客户端预校验未通过：{bulkPrevalidateError}
                      </div>
                    )}
                    <div className="toolbar">
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={onBulkImport}
                        disabled={bulkImporting || !bulkText.trim() || !!bulkPrevalidateError}
                      >
                        {bulkImporting ? "导入中…" : "导入"}
                      </button>
                      <span className="hint">
                        格式非法将整体拒绝，不创建任何用例。CSV 不承载 matcher_params。
                      </span>
                    </div>
                  </div>
                )}
              </div>

              {/* 用例列表 */}
              <div className="card">
                <h3 style={{ fontSize: 16, margin: "0 0 8px" }}>用例列表</h3>
                {loadingCases ? (
                  <p className="hint">加载中…</p>
                ) : cases.length === 0 ? (
                  <p className="hint">还没有用例。</p>
                ) : (
                  <ul className="case-list">
                    {cases.map((c) => (
                      <li key={c.id} className="case-item">
                        {editingCid === c.id ? (
                          // 行内编辑态
                          <div className="case-edit">
                            <div className="form-field">
                              <label>用例名</label>
                              <input
                                value={editForm.name}
                                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                              />
                            </div>
                            <div className="form-field">
                              <label>提示词</label>
                              <textarea
                                value={editForm.prompt}
                                onChange={(e) => setEditForm({ ...editForm, prompt: e.target.value })}
                                rows={2}
                              />
                            </div>
                            <div className="form-field">
                              <label>期望输出</label>
                              <textarea
                                value={editForm.expected}
                                onChange={(e) => setEditForm({ ...editForm, expected: e.target.value })}
                                rows={2}
                              />
                            </div>
                            <MatcherFields form={editForm} setForm={setEditForm} />
                            <div className="toolbar">
                              <button
                                type="button"
                                className="btn btn-primary"
                                onClick={() => onSaveEdit(c.id)}
                                disabled={savingEdit}
                              >
                                {savingEdit ? "保存中…" : "保存"}
                              </button>
                              <button type="button" className="btn" onClick={cancelEdit}>
                                取消
                              </button>
                            </div>
                          </div>
                        ) : (
                          // 展示态
                          <div className="case-view">
                            <div className="meta">
                              <div className="title">{c.name}</div>
                              <div className="hint">
                                matcher：<span className="mono">{c.matcher}</span>
                                {Object.keys(c.matcher_params || {}).length > 0 && (
                                  <> · params：<span className="mono">{JSON.stringify(c.matcher_params)}</span></>
                                )}
                              </div>
                              <div className="case-text">
                                <span className="hint">提示词：</span>
                                <pre>{c.prompt}</pre>
                              </div>
                              <div className="case-text">
                                <span className="hint">期望输出：</span>
                                <pre>{c.expected}</pre>
                              </div>
                            </div>
                            <div className="actions">
                              <button className="btn" onClick={() => startEdit(c)}>编辑</button>
                              <button className="btn btn-danger" onClick={() => onDeleteCase(c.id)}>
                                删除
                              </button>
                            </div>
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
