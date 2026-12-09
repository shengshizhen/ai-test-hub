import { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useProject } from "../context/ProjectContext.jsx";
import Breadcrumb from "../components/Breadcrumb";
import WorkflowDAG, { NODE_TYPES, START_NODE_DEF, END_NODE_DEF } from "../components/WorkflowDAG";
import NodePalette from "../components/NodePalette";
import AttachmentTypeButtons from "../components/AttachmentTypeButtons";
import {
  createNodeData,
  createPipelineGraph,
  getCustomNodeTypes,
} from "../utils/pipelineNodes";
import { openFilePicker } from "../utils/filePicker";
import PropertyPanel from "../components/PropertyPanel";
import StatusBadge from "../components/StatusBadge";
import { isConversationMode } from "../utils/pipelineMode";
import { useToast } from "../components/Toast.jsx";
import StageStartCard from "../components/StageStartCard";
import StageChat from "../components/StageChat";
import StageReviewPanel from "../components/StageReviewPanel";
import StageSummary from "../components/StageSummary";
import WorkflowChat from "../components/WorkflowChat";

let _nextId = 1;

function _initIdCounter(nodes) {
  const max = nodes.reduce((m, n) => {
    const num = parseInt((n.id || "").replace("n", ""), 10);
    return isNaN(num) ? m : Math.max(m, num);
  }, 0);
  _nextId = max + 1;
}

function freshNodeId() {
  return `n${_nextId++}`;
}

/* ── 常量与工具函数（模块级，避免内部组件重复创建导致 React 卸载重挂）── */
const STAGE_META = {
  analyze:  { label: "分析", icon: "🔍", color: "#06b6d4" },
  design:   { label: "设计", icon: "📐", color: "#3b82f6" },
  execute:  { label: "执行", icon: "▶", color: "#10b981" },
  evaluate: { label: "评估", icon: "📊", color: "#6366f1" },
  archive:  { label: "归档", icon: "📄", color: "#ef4444" },
};

const STATUS_DISPLAY = {
  pending:  { dot: "⚪", text: "等待中",   color: "#d1d5db" },
  active:   { dot: "🔵", text: "进行中",   color: "#3b82f6" },
  review:   { dot: "🟡", text: "审核中",   color: "#f59e0b" },
  running:  { dot: "🔵", text: "执行中...", color: "#3b82f6" },
  done:     { dot: "🟢", text: "已通过",   color: "#10b981" },
  failed:   { dot: "🔴", text: "失败",     color: "#ef4444" },
};

function formatTime(dateStr) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function calcDuration(start, end) {
  if (!start) return "—";
  const s = new Date(start);
  const e = end ? new Date(end) : new Date();
  const ms = e - s;
  const sec = Math.floor(ms / 1000);
  if (sec < 60) return `${sec}秒`;
  return `${Math.floor(sec / 60)}分${sec % 60}秒`;
}

export default function PipelineEditPage() {
  const { id } = useParams();
  const { projectId } = useProject();
  const navigate = useNavigate();
  const isNew = !id || id === "new";

  const [nodes, setNodes] = useState(() => {
    if (isNew) {
      return [
        {
          id: "start",
          type: "start",
          x: 40,
          y: 200,
          data: {
            skill: "",
            label: "Start",
            description: "",
            timeout_minutes: null,
            variables: [],
          },
        },
        {
          id: "end",
          type: "end",
          x: 800,
          y: 200,
          data: {
            skill: "",
            label: "End",
            description: "",
            timeout_minutes: null,
          },
        },
      ];
    }
    return [];
  });
  const [edges, setEdges] = useState([]);
  const [customTypes, setCustomTypes] = useState([]);
  const [name, setName] = useState("");
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [connectFrom, setConnectFrom] = useState(null);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [skills, setSkills] = useState([]);
  const [editingName, setEditingName] = useState(false);
  const nameInputRef = useRef(null);
  const toast = useToast();

  // 运行调试抽屉状态
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [chatKey, setChatKey] = useState(0);
  const [historyMessages, setHistoryMessages] = useState(null);
  const [runId, setRunId] = useState(null);
  const [runStatus, setRunStatus] = useState(null);
  const [pipelineIdSaved, setPipelineIdSaved] = useState(null);
  const [runStages, setRunStages] = useState([]);
  const [selectedStageIdx, setSelectedStageIdx] = useState(null);
  const [runError, setRunError] = useState(null);
  const [runPipelineName, setRunPipelineName] = useState("");
  const [runGraph, setRunGraph] = useState(null);
  const [runConversationMode, setRunConversationMode] = useState(false);
  const [stageRefreshKey, setStageRefreshKey] = useState(0);
  const [nodeStatus, setNodeStatus] = useState({}); // { nodeId: "waiting"|"running"|"done"|"error" }
  const [stageActionInFlight, setStageActionInFlight] = useState(false);
  const stagePollRef = useRef(null);
  const [searchParams, setSearchParams] = useSearchParams();

  // Load existing pipeline
  useEffect(() => {
    if (isNew || !projectId) return;
    setLoading(true);
    api
      .getPipeline(projectId, Number(id))
      .then((pl) => {
        setName(pl.name || "");
        setCustomTypes(getCustomNodeTypes(pl.graph));
        const rawNodes = pl.graph?.nodes || [];
        const rawEdges = pl.graph?.edges || [];
        // Auto-add start node for existing pipelines that don't have one
        const hasStartNode = rawNodes.some((n) => n.type === "start" || n.id === "start");
        if (!hasStartNode) {
          rawNodes.unshift({
            id: "start",
            type: "start",
            x: 40,
            y: 200,
            data: {
              skill: "",
              label: "Start",
              description: "",
              timeout_minutes: null,
              variables: [],
            },
          });
        }
        // Auto-add end node for existing pipelines that don't have one
        const hasEndNode = rawNodes.some((n) => n.type === "end" || n.id === "end");
        if (!hasEndNode) {
          rawNodes.push({
            id: "end",
            type: "end",
            x: 800,
            y: 200,
            data: {
              skill: "",
              label: "End",
              description: "",
              timeout_minutes: null,
            },
          });
        }
        // Initialize ID counter to avoid conflicts with loaded nodes
        _initIdCounter(rawNodes);
        // Normalize node positions
        setNodes(
          rawNodes.map((n) => ({
            ...n,
            x: n.x ?? n.position?.x ?? 80,
            y: n.y ?? n.position?.y ?? 60,
          })),
        );
        setEdges(
          rawEdges.map((e, i) => ({
            id: e.id || `e${i}`,
            source: e.source ?? e[0],
            target: e.target ?? e[1],
          })),
        );
      })
      .catch((e) => setError(e.message || "加载失败"))
      .finally(() => setLoading(false));
  }, [isNew, projectId, id]);

  useEffect(() => {
    if (!projectId) return;
    api.listSkills(projectId).then(setSkills).catch(() => {});
  }, [projectId]);

  // 编辑名称时自动聚焦
  useEffect(() => {
    if (editingName && nameInputRef.current) {
      nameInputRef.current.focus();
      nameInputRef.current.select();
    }
  }, [editingName]);

  // 运行调试 — stage 轮询（仅 evaluation 模式）
  useEffect(() => {
    if (!drawerOpen || !runId || runConversationMode) return;
    fetchDrawerStages();
    stagePollRef.current = setInterval(fetchDrawerStages, 5000);
    return () => {
      if (stagePollRef.current) {
        clearInterval(stagePollRef.current);
        stagePollRef.current = null;
      }
    };
  }, [drawerOpen, runId, runConversationMode, stageRefreshKey]);

  async function fetchDrawerStages() {
    if (!runId || !projectId) return;
    try {
      const resp = await api.getRunStages(projectId, runId);
      const list = resp?.stages || resp || [];
      setRunStages(list);
      // 更新 run 状态
      const run = await api.getRun(projectId, runId);
      setRunStatus(run.status);
      if (list.length > 0 && (selectedStageIdx === null || selectedStageIdx >= list.length)) {
        const firstActive = list.findIndex((s) => s.status !== "done" && s.status !== "failed");
        setSelectedStageIdx(firstActive >= 0 ? firstActive : 0);
      }
    } catch (e) {
      // 静默处理
    }
  }

  const selectedNode = nodes.find((n) => n.id === selectedNodeId) || null;
  const allNodeTypes = [...NODE_TYPES, ...customTypes];

  // ---- Node operations ----
  const handleCanvasDrop = useCallback((e) => {
    const typeId = e.dataTransfer.getData("text/plain");
    if (!typeId) return;
    const scrollEl = e.currentTarget;
    const rect = scrollEl.getBoundingClientRect();
    const x = Math.max(20, e.clientX - rect.left + scrollEl.scrollLeft - 75);
    const y = Math.max(20, e.clientY - rect.top + scrollEl.scrollTop - 20);
    const merged = [...NODE_TYPES, ...customTypes];
    const typeDef = merged.find((t) => t.id === typeId);
    setNodes((prev) => [
      ...prev,
      {
        id: freshNodeId(),
        type: typeId,
        x,
        y,
        data: createNodeData(typeDef || { id: typeId }),
      },
    ]);
  }, [customTypes]);

  const handleNodeClick = useCallback((nid) => {
    setSelectedNodeId(nid);
  }, []);

  const handleNodeDoubleClick = useCallback((nid, node) => {
    // 双击不再弹出 prompt；属性编辑统一走 PropertyPanel
  }, []);

  const handleNodeDrag = useCallback((nid, x, y) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nid ? { ...n, x, y } : n)),
    );
  }, []);

  const handleNodeUpdate = useCallback((nid, patch) => {
    setNodes((prev) =>
      prev.map((n) => (n.id === nid ? { ...n, ...patch, data: { ...n.data, ...patch.data } } : n)),
    );
  }, []);

  const handleNodeDelete = useCallback((nid) => {
    if (nid === "start" || nid === "end") return;
    setNodes((prev) => prev.filter((n) => n.id !== nid));
    setEdges((prev) => prev.filter((e) => e.source !== nid && e.target !== nid));
    if (selectedNodeId === nid) setSelectedNodeId(null);
  }, [selectedNodeId]);

  const handlePortClick = useCallback(
    (nid, port) => {
      // Click same port again → deselect
      if (connectFrom && connectFrom.nid === nid && connectFrom.port === port) {
        setConnectFrom(null);
        return;
      }
      // Second port click → create edge
      if (connectFrom) {
        const fromNid = connectFrom.port === "out" ? connectFrom.nid : nid;
        const toNid = connectFrom.port === "out" ? nid : connectFrom.nid;
        if (
          fromNid !== toNid &&
          !edges.some((e) => e.source === fromNid && e.target === toNid)
        ) {
          setEdges((prev) => [
            ...prev,
            { id: `e${Date.now()}`, source: fromNid, target: toNid },
          ]);
        }
        setConnectFrom(null);
        return;
      }
      // First port click → start connection
      setConnectFrom({ nid, port });
    },
    [connectFrom, edges],
  );

  const handleCanvasClick = useCallback(() => {
    setSelectedNodeId(null);
    setConnectFrom(null);
  }, []);

  // ---- Save ----
  async function performSave() {
    if (!name.trim()) {
      alert("请输入流水线名称");
      return null;
    }
    if (!projectId) return null;
    const graph = createPipelineGraph(nodes, edges, customTypes);
    if (isNew) {
      return await api.createPipeline(projectId, {
        name: name.trim(),
        graph,
        pipeline_type: null,
      });
    } else {
      return await api.updatePipeline(projectId, Number(id), {
        name: name.trim(),
        graph,
        pipeline_type: null,
      });
    }
  }

  async function handleSave() {
    setSaving(true);
    try {
      const result = await performSave();
      if (result) {
        toast.show("保存成功");
        navigate("/pipelines");
      }
    } catch (e) {
      alert(e.message || "保存失败");
    } finally {
      setSaving(false);
    }
  }

  // ---- 运行调试 ----
  async function handleRunDebug() {
    console.log("[RUN_DEBUG] 1 - button clicked");
    let finalRunId = null;
    let finalStages = [];
    let finalName = name || "流水线";
    let finalConvMode = false;
    let finalError = null;
    try {
      const result = await performSave();
      if (!result) { alert("保存失败"); return; }
      finalName = result.name || name;
      const savedGraph = result.graph || { nodes, edges };
      finalConvMode = isConversationMode(savedGraph);
      setRunGraph(savedGraph);
      const runResult = await api.triggerRun(projectId, { pipeline_id: result.id });
      finalRunId = runResult.run_id;
      const stagesResp = await api.getRunStages(projectId, runResult.run_id);
      const stagesList = stagesResp?.stages || stagesResp || [];
      if (stagesList.length > 0) {
        const firstStage = stagesList[0];
        if (finalConvMode && firstStage.status === "pending") {
          try {
            await api.startStageChat(projectId, runResult.run_id, firstStage.stage_name);
            const refreshed = await api.getRunStages(projectId, runResult.run_id);
            finalStages = refreshed?.stages || refreshed || [];
          } catch (_) { finalStages = stagesList; }
        } else {
          finalStages = stagesList;
        }
      } else {
        finalStages = stagesList;
      }
    } catch (e) {
      finalError = e?.message || "操作失败";
    }
    // 初始化节点执行状态（排除 start/end）
    const initStatus = {};
    for (const n of nodes) {
      if (n.type !== "start" && n.type !== "end") {
        initStatus[n.id] = "waiting";
      }
    }
    setNodeStatus(initStatus);
    // 全部就绪后一次性更新状态并打开抽屉
    setRunError(finalError);
    setRunPipelineName(finalName);
    setRunConversationMode(finalConvMode);
    setRunId(finalRunId);
    setRunStatus(finalRunId ? "pending" : null);
    setRunStages(finalStages);
    setSelectedStageIdx(finalStages.length > 0 ? 0 : null);
    setDrawerOpen(true);
  }

  function handleCloseDrawer() {
    setDrawerOpen(false);
    setRunId(null);
    setRunStatus(null);
    setRunStages([]);
    setSelectedStageIdx(null);
    setRunError(null);
    setRunGraph(null);
    setRunConversationMode(false);
    setStageRefreshKey(0);
    if (stagePollRef.current) {
      clearInterval(stagePollRef.current);
      stagePollRef.current = null;
    }
  }

  /** 历史记录侧边栏组件 */
function HistorySidebar({ projectId, runId, onSelect }) {
  const [records, setRecords] = useState([]);

  useEffect(() => {
    if (!projectId || !runId) return;
    loadRecords();
  }, [projectId, runId]);

  function storageKey() { return `wf_full_${projectId}_${runId}`; }

  function loadRecords() {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey()) || "[]");
      setRecords(saved);
    } catch (_) {}
  }

  function deleteRecord(idx, e) {
    e.stopPropagation();
    const updated = records.filter((_, i) => i !== idx);
    setRecords(updated);
    try { localStorage.setItem(storageKey(), JSON.stringify(updated)); } catch (_) {}
  }

  if (records.length === 0) {
    return <p className="hint" style={{ padding: 16, textAlign: "center" }}>暂无历史记录</p>;
  }

  return (
    <div style={{ flex: 1, overflowY: "auto", padding: 8 }}>
      {[...records].reverse().map((rec, ri) => {
        const firstUserMsg = rec.messages?.find((m) => m.role === "user");
        const title = firstUserMsg ? firstUserMsg.content.substring(0, 50) : "对话";
        const idx = records.length - 1 - ri;
        return (
          <div key={idx} onClick={() => onSelect?.(rec.messages || [])} style={{
            padding: "8px 10px", marginBottom: 6, borderRadius: 6, cursor: "pointer",
            background: "#f9fafb", border: "1px solid var(--border)", fontSize: 13,
          }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>
                {title}
              </span>
              <button onClick={(e) => deleteRecord(idx, e)} style={{
                background: "none", border: "none", cursor: "pointer",
                color: "#ef4444", fontSize: 14, padding: 0, lineHeight: 1, marginLeft: 4, flexShrink: 0,
              }} title="删除">×</button>
            </div>
            <div style={{ color: "var(--muted)", fontSize: 11, marginTop: 2 }}>{rec.time || ""}</div>
          </div>
        );
      })}
    </div>
  );
}

/** 抽屉内阶段详情组件 */
function StageDetailContent({ stage, conversationMode, projectId, runId, graph, onRefresh }) {
  if (!stage) return null;
  if (conversationMode) {
    if (stage.status === "pending") return (
      <StageStartCard stage={stage} graph={graph} onStart={async () => {
        try {
          await api.startStageChat(projectId, runId, stage.stage_name);
          onRefresh();
        } catch (e) { alert(e.message || "启动失败"); }
      }} />
    );
    if (stage.status === "active") return (
      <StageChat projectId={projectId} runId={runId} stage={stage} graph={graph} />
    );
    if (stage.status === "review") return (
      <StageReviewPanel stage={stage}
        onComplete={async (sn) => { try { await api.completeStage(projectId, runId, sn); onRefresh(); } catch (e) { alert(e.message || "操作失败"); } }}
        onReject={async (sn) => { try { await api.rejectStage(projectId, runId, sn); onRefresh(); } catch (e) { alert(e.message || "操作失败"); } }}
      />
    );
    if (stage.status === "done") return <StageSummary stage={stage} />;
    return <p className="hint">阶段状态: {stage.status}</p>;
  }
  // 非对话模式
  const statusMeta = STATUS_DISPLAY[stage.status] || { dot: "⚪", text: stage.status, color: "#6b7280" };
  return (
    <div style={{ marginBottom: 16, padding: 12, border: "1px solid var(--border)", borderRadius: 8, background: "#fafafa" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <strong style={{ fontSize: 14 }}>{stage.stage_name}</strong>
        <span style={{ fontSize: 12, color: statusMeta.color }}>
          {statusMeta.dot} {statusMeta.text}
        </span>
      </div>
      {stage.started_at && (
        <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 4 }}>
          开始: {formatTime(stage.started_at)} | 耗时: {calcDuration(stage.started_at, stage.finished_at)}
        </div>
      )}
      {stage.log ? (
        <div className="drawer-pre" style={{ marginTop: 8 }}>{stage.log}</div>
      ) : stage.status === "done" || stage.status === "failed" ? (
        <p className="hint" style={{ marginTop: 8 }}>暂无日志输出</p>
      ) : (
        <p className="hint" style={{ marginTop: 8 }}>等待执行结果...</p>
      )}
    </div>
  );
}

function handleBack() {
    navigate("/pipelines");
  }

  if (loading)
    return (
      <div className="content">
        <div className="page">
          <div className="hint">加载中...</div>
        </div>
      </div>
    );
  if (error)
    return (
      <div className="content">
        <div className="page">
          <div className="inline-error">{error}</div>
        </div>
      </div>
    );

  return (
    <div className="content" style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      {/* Top bar */}
      <div style={{ padding: "12px 24px", flexShrink: 0 }}>
        <Breadcrumb
          items={[
            { label: "首页", path: "/projects" },
            { label: "流程编排", path: "/pipelines" },
            ...(isNew
              ? [{ label: "新建流水线" }]
              : [
                  { label: name || `流水线 #${id}` },
                  { label: "编辑" },
                ]),
          ]}
        />
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8 }}>
          <button
            onClick={handleBack}
            style={{
              background: "none",
              border: "none",
              cursor: "pointer",
              fontSize: 18,
              lineHeight: 1,
              padding: "0 4px",
              color: "var(--muted, #6b7280)",
            }}
            title="返回"
          >
            ‹
          </button>
          {editingName ? (
            <input
              ref={nameInputRef}
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onBlur={() => setEditingName(false)}
              onKeyDown={(e) => {
                if (e.key === "Enter") setEditingName(false);
                if (e.key === "Escape") setEditingName(false);
              }}
              style={{
                fontSize: 14,
                padding: "4px 8px",
                border: "1px solid var(--border)",
                borderRadius: 4,
                outline: "none",
                width: 240,
              }}
              autoFocus
            />
          ) : (
            <span
              onClick={() => setEditingName(true)}
              style={{
                fontSize: 14,
                fontWeight: 600,
                cursor: "pointer",
                padding: "4px 6px",
                borderRadius: 4,
                border: "1px solid transparent",
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.borderColor = "var(--border, #e5e7eb)";
                e.currentTarget.style.background = "var(--surface, #f9fafb)";
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.borderColor = "transparent";
                e.currentTarget.style.background = "transparent";
              }}
              title="点击编辑名称"
            >
              {name || "未命名流水线"}
            </span>
          )}
          <div style={{ flex: 1 }} />
          <button
            onClick={handleRunDebug}
            style={{
              fontSize: 13,
              padding: "5px 14px",
              background: "transparent",
              color: "#10b981",
              border: "1px solid #10b981",
              borderRadius: 6,
              cursor: "pointer",
              whiteSpace: "nowrap",
              marginRight: 8,
            }}
          >
            ▶ 运行调试
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            style={{
              fontSize: 13,
              padding: "5px 14px",
              background: "#10b981",
              color: "#fff",
              border: "none",
              borderRadius: 6,
              cursor: "pointer",
              whiteSpace: "nowrap",
              opacity: saving ? 0.6 : 1,
            }}
          >
            {saving ? "保存中..." : "💾 保存"}
          </button>
        </div>
      </div>

      {/* Editor area: palette + canvas + property panel */}
      <div className="workflow-layout" style={{ flex: 1, minHeight: 0, borderTop: "1px solid var(--border)" }}>
        <NodePalette nodeTypes={allNodeTypes} onAddCustomType={(t) => setCustomTypes(prev => [...prev, t])} onDeleteCustomType={(id) => setCustomTypes(prev => prev.filter(t => t.id !== id))} />
        <div className="canvas-wrap">
          <WorkflowDAG
            nodes={nodes}
            edges={edges}
            readOnly={false}
            selectedNodeId={selectedNodeId}
            connectFrom={connectFrom}
            customTypes={customTypes}
            onNodeClick={handleNodeClick}
            onNodeDoubleClick={handleNodeDoubleClick}
            onNodeDrag={handleNodeDrag}
            onPortClick={handlePortClick}
            onEdgeDrag={(edgeId, pointIdx, x, y) => {
              setEdges((prev) =>
                prev.map((e) => {
                  const eid = e.id || `${e.source}-${e.target}`;
                  if (eid !== edgeId) return e;
                  const path = e.path ? [...e.path] : [];
                  path[pointIdx] = { x, y };
                  return { ...e, path };
                }),
              );
            }}
            onConnect={(fromNid, toNid) => {
              console.log("【onConnect】called:", fromNid, "→", toNid);
              setEdges(prev => {
                const updated = [...prev, { id: `e${Date.now()}`, source: fromNid, target: toNid }];
                console.log("【onConnect】edges updated:", updated.length, "items:", JSON.stringify(updated));
                return updated;
              });
            }}
            onNodeDelete={handleNodeDelete}
            onCanvasDrop={handleCanvasDrop}
            onCanvasClick={handleCanvasClick}
            emptyText="从左侧面板拖拽节点到画布"
          />
        </div>
        {selectedNode && (
          <PropertyPanel
            node={selectedNode}
            onUpdate={handleNodeUpdate}
            onDelete={handleNodeDelete}
            skills={skills}
          />
        )}
      </div>

      {/* 运行调试抽屉 */}
      {drawerOpen && (
        <div className="drawer-overlay" onClick={handleCloseDrawer}>
          <div className="drawer-panel drawer-panel-wide" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-head">
              <strong>{runPipelineName || "流水线"}</strong>
              {runStatus && <span style={{ fontSize: 12, color: "#666" }}>({runStatus})</span>}
              <div style={{ marginLeft: "auto", display: "flex", gap: 4 }}>
                <button
                  className="btn btn-sm"
                  onClick={() => setShowHistory((v) => !v)}
                  title="对话历史"
                  style={{ fontSize: 16, lineHeight: 1 }}
                >
                  🕐
                </button>
                <button className="btn btn-sm" onClick={handleCloseDrawer}>关闭</button>
              </div>
            </div>
            <div className="drawer-body" style={{ display: "flex", flexDirection: "row" }}>
              {runError && <div className="drawer-error" style={{ position: "absolute", top: 8, left: 16, right: 16, zIndex: 10 }}>{runError}</div>}
              {!runId ? (
                <p className="hint" style={{ padding: 24 }}>正在启动运行...</p>
              ) : (
                <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
                  {/* 节点执行状态条（仅对话模式，由 WorkflowChat SSE 回调驱动） */}
                  {runConversationMode && nodes.filter((n) => n.type !== "start" && n.type !== "end").length > 0 && (
                    <div style={{ display: "flex", gap: 0, marginBottom: 16, overflowX: "auto", paddingBottom: 8, flexWrap: "nowrap" }}>
                      {nodes.filter((n) => n.type !== "start" && n.type !== "end").map((node, i, arr) => {
                        const status = nodeStatus[node.id] || "waiting";
                        const NODE_STATUS_UI = {
                          waiting: { dot: "⚪", text: "等待中", color: "#d1d5db" },
                          running: { dot: "🔵", text: "执行中", color: "#3b82f6" },
                          done:    { dot: "🟢", text: "已完成", color: "#10b981" },
                          error:   { dot: "🔴", text: "失败",   color: "#ef4444" },
                        };
                        const sd = NODE_STATUS_UI[status] || NODE_STATUS_UI.waiting;
                        const label = node.data?.label || node.type;
                        const typeDef = [...NODE_TYPES, ...customTypes].find((t) => t.id === node.type);
                        const icon = typeDef?.icon || STAGE_META[node.type]?.icon || "🔧";
                        const typeColor = typeDef?.color || "#6b7280";
                        const bg =
                          status === "running" ? "#f0f5ff" :
                          status === "done" ? "#f2fcf5" :
                          status === "error" ? "#fef6f6" : "#fcfcfd";
                        const brd =
                          status === "running" ? typeColor :
                          status === "done" ? "#16a34a" :
                          status === "error" ? "#dc2626" : "#e5e7eb";
                        return (
                          <div key={node.id} style={{ display: "flex", alignItems: "center", gap: 0 }}>
                            <div style={{
                              width: 130, padding: "12px 8px", borderRadius: 8,
                              cursor: "default", textAlign: "center", fontSize: 12,
                              background: bg, border: `2px solid ${brd}`,
                            }}>
                              <div style={{ marginBottom: 2 }}>
                                <span style={{ fontSize: 18 }}>{icon}</span>
                              </div>
                              <div style={{ fontWeight: 600, fontSize: 11, marginBottom: 2 }}>{label}</div>
                              <div style={{ fontSize: 10, color: sd.color }}>{sd.dot} {sd.text}</div>
                            </div>
                            {i < arr.length - 1 && (
                              <div style={{ width: 24, height: 2, background: status === "done" ? "#16a34a" : "#d1d5db" }} />
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {/* 工作流执行对话 — 仅对话模式 */}
                  {runConversationMode ? (
                    <div style={{ flex: 1, minHeight: 0 }}>
                      <WorkflowChat
                        key={chatKey}
                        projectId={projectId}
                        runId={runId}
                        nodes={nodes}
                        edges={edges}
                        runPipelineName={runPipelineName}
                        stageName={runStages?.[0]?.stage_name || "workflow"}
                        initialMessages={historyMessages}
                        setNodeStatus={setNodeStatus}
                      />
                    </div>
                  ) : (
                    /* 非对话模式 — 展示阶段详情 */
                    <div style={{ flex: 1, minHeight: 0, overflowY: "auto" }}>
                      {runStages.length === 0 ? (
                        <p className="hint" style={{ padding: 24 }}>正在加载阶段...</p>
                      ) : (
                        runStages.map((stage, i) => (
                          <StageDetailContent
                            key={stage.stage_name || i}
                            stage={stage}
                            conversationMode={false}
                            projectId={projectId}
                            runId={runId}
                            graph={runGraph}
                            onRefresh={() => setStageRefreshKey((k) => k + 1)}
                          />
                        ))
                      )}
                    </div>
                  )}
                </div>
              )}
              {showHistory && (
                <div style={{
                  width: 260, flexShrink: 0, borderLeft: "1px solid var(--border)",
                  display: "flex", flexDirection: "column", overflow: "hidden",
                }}>
                  <div style={{
                    padding: "8px 12px", borderBottom: "1px solid var(--border)",
                    fontWeight: 600, fontSize: 13,
                    display: "flex", justifyContent: "space-between", alignItems: "center",
                  }}>
                    <span>🕐 历史记录</span>
                    <button onClick={() => setShowHistory(false)} style={{
                      background: "none", border: "none", cursor: "pointer", fontSize: 16, color: "var(--muted)",
                    }}>×</button>
                  </div>
                  <HistorySidebar
                    projectId={projectId}
                    runId={runId}
                    onSelect={(msgs) => {
                      setHistoryMessages(msgs);
                      setChatKey((k) => k + 1);
                      setShowHistory(false);
                    }}
                  />
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
