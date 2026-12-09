import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";
import StatsCard from "../components/StatsCard.jsx";
import StatusBadge from "../components/StatusBadge.jsx";

// 轮询间隔：与 Design Doc §10 一致（~1.5s）。pending/running 持续拉，done 停。
const POLL_INTERVAL_MS = 1500;
// 格内 output 截断阈值（抽屉显示全文）。
const CELL_OUTPUT_LIMIT = 200;

// 状态色：pass 绿 / fail 红 / error 橙（brief 指定，与任务定位「灰」不一致时以 brief 为准）。
const STATUS_LABEL = { pass: "通过", fail: "失败", error: "错误" };

function statusClass(s) {
  if (s === "pass") return "cell-pass";
  if (s === "fail") return "cell-fail";
  if (s === "error") return "cell-error";
  return "cell-pending";
}

function fmtTime(t) {
  if (!t) return "—";
  try {
    return new Date(t).toLocaleString();
  } catch {
    return String(t);
  }
}

function fmtStatus(s) {
  if (s === "pending") return "排队中";
  if (s === "running") return "运行中";
  if (s === "done") return "已完成";
  return s || "—";
}

/**
 * 把一维 results（每项含 case_name + model_label + status）重组成二维矩阵。
 * 行 = case_name（首次出现保序去重），列 = model_label（首次出现保序去重）。
 * 返回 { caseNames, modelLabels, matrix }，matrix[caseName][modelLabel] = ResultOut | undefined。
 */
function buildMatrix(results) {
  const caseNames = [];
  const modelLabels = [];
  const seenCase = new Set();
  const seenModel = new Set();
  const matrix = {};
  for (const r of results || []) {
    if (!seenCase.has(r.case_name)) {
      seenCase.add(r.case_name);
      caseNames.push(r.case_name);
      matrix[r.case_name] = {};
    }
    if (!seenModel.has(r.model_label)) {
      seenModel.add(r.model_label);
      modelLabels.push(r.model_label);
    }
    matrix[r.case_name][r.model_label] = r;
  }
  return { caseNames, modelLabels, matrix };
}

function truncate(s, n) {
  if (!s) return "";
  return s.length > n ? s.slice(0, n) + "…" : s;
}

export default function RunsPage() {
  const toast = useToast();
  const { projectId } = useProject();
  const [params, setParams] = useSearchParams();

  // rid 来自 ?rid=xxx（brief 指定 query 形态）。null = 显示列表视图。
  const ridParam = params.get("rid");
  const selectedRid = ridParam ? Number(ridParam) : null;

  // —— 列表 ——
  const [runs, setRuns] = useState([]);
  const [loadingRuns, setLoadingRuns] = useState(true);

  // —— 详情 ——
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [drawerCell, setDrawerCell] = useState(null); // 选中的 ResultOut

  // 轮询 timer 引用：useRef 保证 effect 闭包能清理到最新 timer。
  const timerRef = useRef(null);

  const loadRuns = async () => {
    if (projectId == null) {
      setRuns([]);
      setLoadingRuns(false);
      return;
    }
    setLoadingRuns(true);
    try {
      setRuns(await api.listRuns(projectId));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载运行列表失败");
      setRuns([]);
    } finally {
      setLoadingRuns(false);
    }
  };

  // 拉详情：done 后返回 true 表示应停止轮询。
  const loadDetail = async (rid) => {
    if (rid == null || projectId == null) return true;
    try {
      const d = await api.getRun(projectId, rid);
      setDetail(d);
      return d.status === "done";
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载运行详情失败");
      setDetail(null);
      return true; // 出错停止轮询，避免持续报错刷屏
    }
  };

  // 列表初次加载 + 项目切换重载
  useEffect(() => {
    loadRuns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  // 详情 + 轮询：选中 rid 变化时拉一次，非 done 则起 setInterval，done 或卸载清理。
  useEffect(() => {
    // 清掉上一轮残留 timer（rid 切换或卸载）
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (selectedRid == null || projectId == null) {
      setDetail(null);
      setDrawerCell(null);
      return () => {
        if (timerRef.current) clearInterval(timerRef.current);
        timerRef.current = null;
      };
    }
    setLoadingDetail(true);
    let cancelled = false;
    loadDetail(selectedRid).then((stop) => {
      if (cancelled) return;
      setLoadingDetail(false);
      if (!stop) {
        timerRef.current = setInterval(async () => {
          const shouldStop = await loadDetail(selectedRid);
          if (shouldStop && timerRef.current) {
            clearInterval(timerRef.current);
            timerRef.current = null;
          }
        }, POLL_INTERVAL_MS);
      }
    });
    return () => {
      cancelled = true;
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedRid, projectId]);

  const selectRun = (rid) => {
    setParams({ rid: String(rid) });
    setDrawerCell(null);
  };
  const backToList = () => {
    setParams({});
    setDetail(null);
    setDrawerCell(null);
  };

  const matrix = useMemo(
    () => buildMatrix(detail ? detail.results : []),
    [detail],
  );
  const perModel = useMemo(() => {
    const pm = (detail && detail.summary && detail.summary.per_model) || {};
    // 保序：按矩阵列顺序，缺则追加
    const ordered = [];
    const seen = new Set();
    for (const label of matrix.modelLabels) {
      if (!seen.has(label) && pm[label]) {
        seen.add(label);
        ordered.push([label, pm[label]]);
      }
    }
    Object.keys(pm).forEach((label) => {
      if (!seen.has(label)) {
        seen.add(label);
        ordered.push([label, pm[label]]);
      }
    });
    return ordered;
  }, [detail, matrix.modelLabels]);

  // 无项目兜底（RequireProject 通常已阻断，防御性兜底）
  if (projectId == null) {
    return (
      <div className="page">
        <h2>运行</h2>
        <p className="hint">请先选择或创建项目，再查看运行结果。</p>
      </div>
    );
  }

  // —— 列表视图 ——
  if (selectedRid == null) {
    return (
      <div className="page">
        <h2>运行</h2>

        {/* StatsCard 行（Task 6） */}
        <div className="stats-row">
          <StatsCard icon="📊" value={runs.length} label="运行总数" color="primary" />
          <StatsCard icon="⏳" value={runs.filter((r) => r.status === "pending").length} label="排队中" color="pending" />
          <StatsCard icon="🔄" value={runs.filter((r) => r.status === "running").length} label="运行中" color="info" />
          <StatsCard icon="✅" value={runs.filter((r) => r.status === "done").length} label="已完成" color="success" />
        </div>

        <div className="card">
          <div className="toolbar" style={{ justifyContent: "space-between" }}>
            <h3 style={{ margin: 0, fontSize: 16 }}>运行列表</h3>
            <button className="btn" onClick={loadRuns}>刷新</button>
          </div>
          {loadingRuns ? (
            <p className="hint">加载中…</p>
          ) : runs.length === 0 ? (
            <p className="hint">还没有运行记录。在画布触发执行后，结果会出现在这里。</p>
          ) : (
            <table className="run-list-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>状态</th>
                  <th>开始时间</th>
                  <th>结束时间</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">#{r.id}</td>
                    <td>
                      <StatusBadge status={r.status} />
                    </td>
                    <td>{fmtTime(r.started_at)}</td>
                    <td>{fmtTime(r.finished_at)}</td>
                    <td>
                      <button className="btn btn-sm" onClick={() => selectRun(r.id)}>
                        查看结果
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    );
  }

  // —— 详情视图 ——
  return (
    <div className="page">
      <div className="toolbar" style={{ justifyContent: "space-between", marginBottom: 12 }}>
        <h2 style={{ margin: 0 }}>运行 #{selectedRid}</h2>
        <button className="btn" onClick={backToList}>← 返回列表</button>
      </div>

      {loadingDetail && !detail ? (
        <div className="card"><p className="hint">加载中…</p></div>
      ) : !detail ? (
        <div className="card"><p className="hint">未找到该运行记录。</p></div>
      ) : (
        <>
          <div className="card">
            <div className="run-meta">
              <span>
                <span className="hint">状态：</span>
                <StatusBadge status={detail.status} />
              </span>
              <span><span className="hint">开始：</span>{fmtTime(detail.started_at)}</span>
              <span><span className="hint">结束：</span>{fmtTime(detail.finished_at)}</span>
              {detail.status !== "done" && (
                <span className="hint">（运行中自动刷新…）</span>
              )}
            </div>
          </div>

          {/* 通过率汇总（按模型） */}
          <div className="card">
            <h3 style={{ margin: "0 0 8px", fontSize: 16 }}>通过率（按模型）</h3>
            {perModel.length === 0 ? (
              <p className="hint">暂无汇总数据（运行尚未产出结果）。</p>
            ) : (
              <ul className="pass-rate-list">
                {perModel.map(([label, m]) => {
                  const rate = typeof m.pass_rate === "number" ? m.pass_rate : 0;
                  const pct = Math.round(rate * 100);
                  return (
                    <li key={label} className="pass-rate-row">
                      <div className="pass-rate-head">
                        <span className="pass-rate-label mono">{label}</span>
                        <span className="pass-rate-counts">
                          <span className="cell-pass-text">通过 {m.pass ?? 0}</span>
                          <span className="cell-fail-text">失败 {m.fail ?? 0}</span>
                          <span className="cell-error-text">错误 {m.error ?? 0}</span>
                          <span className="hint">共 {m.total ?? 0}</span>
                          <strong>{pct}%</strong>
                        </span>
                      </div>
                      <div className="pass-rate-bar" aria-label={`${label} 通过率 ${pct}%`}>
                        <div className="pass-rate-fill" style={{ width: `${pct}%` }} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {/* 结果矩阵：行=用例，列=模型 */}
          <div className="card">
            <h3 style={{ margin: "0 0 8px", fontSize: 16 }}>结果矩阵</h3>
            {matrix.caseNames.length === 0 ? (
              <p className="hint">
                {detail.status === "done" ? "无结果数据。" : "等待结果产出…"}
              </p>
            ) : (
              <div className="matrix-scroll">
                <table className="matrix-table">
                  <thead>
                    <tr>
                      <th className="matrix-corner">用例 ＼ 模型</th>
                      {matrix.modelLabels.map((label) => (
                        <th key={label} className="matrix-col-head">
                          <span className="mono">{label}</span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {matrix.caseNames.map((cn) => (
                      <tr key={cn}>
                        <th className="matrix-row-head" scope="row">{cn}</th>
                        {matrix.modelLabels.map((ml) => {
                          const cell = matrix.matrix[cn][ml];
                          if (!cell) {
                            return (
                              <td key={ml}>
                                <span className="matrix-cell cell-pending" title="等待结果">·</span>
                              </td>
                            );
                          }
                          return (
                            <td key={ml}>
                              <button
                                type="button"
                                className={`matrix-cell ${statusClass(cell.status)}`}
                                title={`${STATUS_LABEL[cell.status] || cell.status} · ${cell.duration_ms ?? 0}ms`}
                                onClick={() => setDrawerCell(cell)}
                              >
                                {STATUS_LABEL[cell.status] || cell.status}
                              </button>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {/* 格详情抽屉 */}
      {drawerCell && (
        <div className="drawer-overlay" onClick={() => setDrawerCell(null)}>
          <div
            className="drawer-panel"
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="drawer-head">
              <strong>
                {drawerCell.case_name} ／ <span className="mono">{drawerCell.model_label}</span>
              </strong>
              <button className="btn btn-sm" onClick={() => setDrawerCell(null)}>关闭</button>
            </div>
            <div className="drawer-body">
              <div className="drawer-row">
                <span className="hint">状态：</span>
                <StatusBadge status={drawerCell.status} />
                <span className="hint">耗时：{drawerCell.duration_ms ?? 0} ms</span>
              </div>

              <div className="drawer-section">
                <div className="drawer-section-title hint">提示词</div>
                <pre className="drawer-pre">{drawerCell.prompt || "（空）"}</pre>
              </div>
              <div className="drawer-section">
                <div className="drawer-section-title hint">期望输出</div>
                <pre className="drawer-pre">{drawerCell.expected || "（空）"}</pre>
              </div>
              <div className="drawer-row">
                <span className="hint">matcher：</span>
                <span className="mono">{drawerCell.matcher}</span>
                {Object.keys(drawerCell.matcher_params || {}).length > 0 && (
                  <>
                    <span className="hint"> · params：</span>
                    <span className="mono">{JSON.stringify(drawerCell.matcher_params)}</span>
                  </>
                )}
              </div>

              {drawerCell.status === "error" && drawerCell.error && (
                <div className="drawer-section">
                  <div className="drawer-section-title cell-error-text">错误</div>
                  <pre className="drawer-pre drawer-error">{drawerCell.error}</pre>
                </div>
              )}

              <div className="drawer-section">
                <div className="drawer-section-title hint">输出</div>
                <pre className="drawer-pre">{drawerCell.output || "（空）"}</pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
