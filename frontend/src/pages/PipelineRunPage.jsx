import { useState, useEffect, useRef, useCallback } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api.js";
import { useProject } from "../context/ProjectContext.jsx";
import StatusBadge from "../components/StatusBadge";
import { isConversationMode } from "../utils/pipelineMode";

import StageStartCard from "../components/StageStartCard";
import StageChat from "../components/StageChat";
import StageReviewPanel from "../components/StageReviewPanel";
import StageSummary from "../components/StageSummary";

const STAGE_META = {
  analyze: { label: "分析", icon: "🔍", color: "#06b6d4" },
  design: { label: "设计", icon: "📐", color: "#3b82f6" },
  execute: { label: "执行", icon: "▶", color: "#10b981" },
  evaluate: { label: "评估", icon: "📊", color: "#6366f1" },
  archive: { label: "归档", icon: "📄", color: "#ef4444" },
};

const STATUS_DISPLAY = {
  pending:  { dot: "⚪", text: "等待中",   color: "#d1d5db" },
  active:   { dot: "🔵", text: "进行中",   color: "#3b82f6" },
  review:   { dot: "🟡", text: "审核中",   color: "#f59e0b" },
  running:  { dot: "🔵", text: "执行中...", color: "#3b82f6" },
  done:     { dot: "🟢", text: "已通过",   color: "#10b981" },
  failed:   { dot: "🔴", text: "失败",     color: "#ef4444" },
};

function formatDate(d) {
  if (!d) return "-";
  const dt = new Date(d);
  return dt.toLocaleDateString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDuration(start, end) {
  if (!start) return "-";
  const s = new Date(start);
  const e = end ? new Date(end) : new Date();
  const ms = e - s;
  if (ms < 0) return "0s";
  const totalSec = Math.floor(ms / 1000);
  const h = Math.floor(totalSec / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const sec = totalSec % 60;
  if (h > 0) return `${h}h ${m}m ${sec}s`;
  if (m > 0) return `${m}m ${sec}s`;
  return `${sec}s`;
}

export default function PipelineRunPage() {
  const { id, runId } = useParams();
  const { projectId } = useProject();
  const [run, setRun] = useState(null);
  const [pipelineName, setPipelineName] = useState("");
  const [stages, setStages] = useState([]);
  const [selectedIdx, setSelectedIdx] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [conversationMode, setConversationMode] = useState(false);
  const [pipelineGraph, setPipelineGraph] = useState(null);
  const initialisedRef = useRef(false);
  const intervalRef = useRef(null);

  const fetchStages = useCallback(async () => {
    if (!projectId || !runId) return;
    try {
      const data = await api.getRunStages(projectId, Number(runId));
      const s = data.stages || [];
      setStages(s);
      if (!initialisedRef.current && s.length > 0) {
        const firstUncompleted = s.findIndex(
          (st) => st.status !== "done" && st.status !== "failed"
        );
        setSelectedIdx(firstUncompleted >= 0 ? firstUncompleted : 0);
        initialisedRef.current = true;
      }
    } catch {
      // Polling errors are silent
    }
  }, [projectId, runId]);

  const handleStageStart = useCallback(async (stageName) => {
    try {
      await api.startStageChat(projectId, Number(runId), stageName);
      fetchStages();
    } catch (e) {
      alert(e.message || "启动阶段失败");
    }
  }, [projectId, runId, fetchStages]);
  const handleSubmitReview = useCallback(async (stageName) => {
    try {
      await api.submitReview(projectId, Number(runId), stageName);
      fetchStages();
    } catch (e) {
      alert(e.message || "提交评审失败");
    }
  }, [projectId, runId, fetchStages]);
  const handleStageComplete = useCallback(async (stageName) => {
    try {
      await api.completeStage(projectId, Number(runId), stageName);
      fetchStages();
    } catch (e) {
      alert(e.message || "完成阶段失败");
    }
  }, [projectId, runId, fetchStages]);
  const handleStageReject = useCallback(async (stageName) => {
    try {
      await api.rejectStage(projectId, Number(runId), stageName);
      fetchStages();
    } catch (e) {
      alert(e.message || "打回阶段失败");
    }
  }, [projectId, runId, fetchStages]);

  // Fetch run details once on mount
  useEffect(() => {
    if (!projectId || !runId) return;
    let cancelled = false;
    async function loadRun() {
      setLoading(true);
      setError(null);
      try {
        const data = await api.getRun(projectId, Number(runId));
        if (cancelled) return;
        if (data.pipeline_id !== Number(id)) {
          if (!cancelled) setError("此运行记录不属于当前流水线");
          return;
        }
        setRun(data);
        if (data.pipeline_id) {
          try {
            const pipeline = await api.getPipeline(projectId, data.pipeline_id);
            if (!cancelled) {
              setPipelineName(pipeline.name);
              setPipelineGraph(pipeline.graph);
              setConversationMode(isConversationMode(pipeline.graph));
            }
          } catch {
            // pipeline name is non-critical
          }
        }
      } catch (e) {
        if (!cancelled) setError(e.message || "加载失败");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    loadRun();
    return () => {
      cancelled = true;
    };
  }, [projectId, runId, id]);

  useEffect(() => {
    initialisedRef.current = false;
    fetchStages();
    if (!conversationMode) {
      intervalRef.current = setInterval(fetchStages, 5000);
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [fetchStages, conversationMode]);

  if (loading) {
    return (
      <div className="content">
        <div className="page">
          <div className="hint">加载中...</div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="content">
        <div className="page">
          <div className="inline-error">{error}</div>
        </div>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="content">
        <div className="page">
          <div className="hint">运行记录不存在</div>
        </div>
      </div>
    );
  }

  const selectedStage = stages[selectedIdx] || null;

  return (
    <div className="content">
      <div className="page" style={{ maxWidth: 1100 }}>
        {/* ===== Top summary bar ===== */}
        <div className="run-summary">
          <div className="run-summary-row">
            <div className="run-summary-item">
              <span className="run-summary-label">流水线</span>
              <strong>{pipelineName || (run.pipeline_id ? `#${run.pipeline_id}` : "-")}</strong>
            </div>
            <div className="run-summary-item">
              <span className="run-summary-label">运行编号</span>
              <strong className="mono">#{run.id}</strong>
            </div>
            <div className="run-summary-item">
              <span className="run-summary-label">触发时间</span>
              <strong>{formatDate(run.started_at)}</strong>
            </div>
            <div className="run-summary-item">
              <span className="run-summary-label">总耗时</span>
              <strong>{formatDuration(run.started_at, run.finished_at)}</strong>
            </div>
            <div className="run-summary-item">
              <span className="run-summary-label">状态</span>
              <StatusBadge status={run.status} />
            </div>
            {conversationMode && (
              <div className="run-summary-item">
                <span className="run-summary-label">类型</span>
                <strong>对话型</strong>
              </div>
            )}
          </div>
        </div>

        {/* ===== Horizontal stage bar ===== */}
        <div
          className="pipeline-exec-bar"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 0,
            marginBottom: 20,
            overflowX: "auto",
            paddingBottom: 8,
          }}
        >
          {stages.length === 0 ? (
            <div className="hint" style={{ padding: 12 }}>暂无阶段数据</div>
          ) : (
            stages.map((stage, i) => {
              const meta = STAGE_META[stage.stage_name] || {
                label: stage.stage_name,
                icon: "❓",
                color: "#6b7280",
              };
              const sd = STATUS_DISPLAY[stage.status] || STATUS_DISPLAY.pending;
              const isLast = i === stages.length - 1;
              const isSelected = i === selectedIdx;

              const bg =
                stage.status === "active"
                  ? "#eff6ff"
                  : stage.status === "review"
                    ? "#fefce8"
                    : stage.status === "running"
                      ? "#eff6ff"
                      : stage.status === "done"
                        ? "#f0fdf4"
                        : stage.status === "failed"
                          ? "#fef2f2"
                          : "#f9fafb";
              const border =
                stage.status === "active"
                  ? "#3b82f6"
                  : stage.status === "review"
                    ? "#f59e0b"
                    : stage.status === "running"
                      ? "#3b82f6"
                      : stage.status === "done"
                        ? "#10b981"
                        : stage.status === "failed"
                          ? "#ef4444"
                          : "#e5e7eb";
              const selShadow = isSelected
                ? "box-shadow: 0 0 0 3px rgba(124,58,237,0.3)"
                : "";

              return (
                <div key={stage.id || i} style={{ display: "flex", alignItems: "center", gap: 0 }}>
                  <div
                    style={{
                      width: 130,
                      padding: "12px 8px",
                      background: bg,
                      border: `2px solid ${border}`,
                      borderRadius: 8,
                      textAlign: "center",
                      cursor: "pointer",
                      ...(isSelected ? { boxShadow: "0 0 0 3px rgba(124,58,237,0.3)" } : {}),
                    }}
                    onClick={() => setSelectedIdx(i)}
                  >
                    <div style={{ fontSize: 18 }}>{meta.icon}</div>
                    <div style={{ fontWeight: 600, fontSize: 11 }}>{meta.label}</div>
                    <div style={{ fontSize: 10 }}>{sd.dot}</div>
                  </div>
                  {!isLast && (
                    <div
                      style={{
                        width: 24,
                        height: 2,
                        background: stage.status === "done" ? "#10b981" : "#d1d5db",
                      }}
                    />
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* ===== Stage detail area ===== */}
        <div className="pipeline-exec-detail">
          {!selectedStage ? (
            <div className="hint" style={{ padding: "32px 0", textAlign: "center" }}>
              点击上方阶段查看详情
            </div>
          ) : conversationMode ? (
            /* ---- 对话模式：四态条件渲染 ---- */
            <>
              {selectedStage.status === "pending" && (
                <StageStartCard
                  stage={selectedStage}
                  graph={pipelineGraph}
                  onStart={handleStageStart}
                />
              )}
              {selectedStage.status === "active" && (
                <StageChat
                  projectId={projectId}
                  runId={Number(runId)}
                  stage={selectedStage}
                  graph={pipelineGraph}
                  onReviewRequest={handleSubmitReview}
                />
              )}
              {selectedStage.status === "review" && (
                <StageReviewPanel
                  stage={selectedStage}
                  onComplete={handleStageComplete}
                  onReject={handleStageReject}
                />
              )}
              {selectedStage.status === "done" && (
                <StageSummary stage={selectedStage} />
              )}
            </>
          ) : (
            /* ---- 评测模式：保持现有 StageDetail ---- */
            <>
              <div style={{ marginBottom: 12 }}>
                <strong>
                  {(() => {
                    const meta = STAGE_META[selectedStage.stage_name] || {};
                    return `${meta.icon || "❓"} ${meta.label || selectedStage.stage_name}`;
                  })()}
                </strong>{" "}
                <span style={{ fontSize: 12 }}>
                  {(STATUS_DISPLAY[selectedStage.status] || STATUS_DISPLAY.pending).dot}{" "}
                  {(STATUS_DISPLAY[selectedStage.status] || STATUS_DISPLAY.pending).text}
                </span>
              </div>

              {/* Duration */}
              <div className="run-meta" style={{ marginBottom: 16, fontSize: 12, color: "var(--muted)" }}>
                <span>开始：{formatDate(selectedStage.started_at)}</span>
                {" | "}
                <span>结束：{formatDate(selectedStage.finished_at)}</span>
                {" | "}
                <span>耗时：{formatDuration(selectedStage.started_at, selectedStage.finished_at)}</span>
              </div>

              {/* Artifacts */}
              {selectedStage.artifacts && Object.keys(selectedStage.artifacts).length > 0 && (
                <div className="card" style={{ marginBottom: 16 }}>
                  <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 10 }}>产物</div>
                  <ul style={{ margin: 0, paddingLeft: 20 }}>
                    {Object.entries(selectedStage.artifacts).map(([key, value]) => (
                      <li key={key} style={{ marginBottom: 6 }}>
                        <span className="hint">{key}：</span>
                        {typeof value === "string" && /^https?:\/\//.test(value) ? (
                          <a href={value} target="_blank" rel="noopener noreferrer">
                            {value}
                          </a>
                        ) : (
                          <span>{String(value)}</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Stage Log */}
              {selectedStage.log ? (
                <div className="card">
                  <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 10 }}>日志</div>
                  <pre className="stage-log">{selectedStage.log}</pre>
                </div>
              ) : (
                <div className="hint" style={{ padding: "16px 0", textAlign: "center" }}>
                  {selectedStage.status === "pending"
                    ? "⏸ 等待执行"
                    : selectedStage.status === "running"
                      ? "▶ 执行中..."
                      : "暂无详细内容"}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
