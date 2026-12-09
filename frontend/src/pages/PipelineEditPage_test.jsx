import { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { useProject } from "../context/ProjectContext.jsx";
import Breadcrumb from "../components/Breadcrumb";
import WorkflowDAG, { NODE_TYPES, START_NODE_DEF } from "../components/WorkflowDAG";
import NodePalette from "../components/NodePalette";
import PropertyPanel from "../components/PropertyPanel";
import StatusBadge from "../components/StatusBadge";
import { isConversationMode } from "../utils/pipelineMode";
import StageStartCard from "../components/StageStartCard";
import StageChat from "../components/StageChat";
import StageReviewPanel from "../components/StageReviewPanel";
import StageSummary from "../components/StageSummary";

let _nextId = 1;

/** 各阶段流水线 Start 节点默认变量 */
const DEFAULT_START_VARIABLES = {
  "分析流程": [
    { name: "input_requirement", value: "" },
  ],
  "设计流程": [
    { name: "analysis_result", value: "" },
  ],
  "执行流程": [
    { name: "design_plan", value: "" },
  ],
  "评估流程": [
    { name: "execution_report", value: "" },
  ],
  "归档流程": [
    { name: "evaluation_conclusion", value: "" },
  ],
};

function getDefaultStartVariables(pipelineType) {
  const vars = DEFAULT_START_VARIABLES[pipelineType];
  return vars ? JSON.parse(JSON.stringify(vars)) : [];
}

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

export default function PipelineEditPage() {
  const { id } = useParams();
  const { projectId } = useProject();
  const navigate = useNavigate();
  const isNew = !id || id === "new";

  const [nodes, setNodes] = useState(() => {
    if (isNew) {
      return [{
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
      }];
    }
    return [];
  });
  const [edges, setEdges] = useState([]);
  const [customTypes, setCustomTypes] = useState([]);
  const [name, setName] = useState("");
  const [pipelineType, setPipelineType] = useState("");
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [connectFrom, setConnectFrom] = useState(null);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [skills, setSkills] = useState([]);
  const [editingName, setEditingName] = useState(false);
  const nameInputRef = useRef(null);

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
        setPipelineType(pl.pipeline_type || "");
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

  // Sync start node default variables when pipeline type changes
  useEffect(() => {
    if (!pipelineType) return;
    const defaults = getDefaultStartVariables(pipelineType);
    setNodes((prev) =>
      prev.map((n) =>
        n.id === "start"
          ? { ...n, data: { ...n.data, variables: defaults } }
          : n,
      ),
    );
  }, [pipelineType]);

  useEffect(() => {
    if (!projectId) return;
    api.listSkills().then(setSkills).catch(() => {});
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
        data: {
          skill: "",
          label: typeDef?.name || typeId,
          description: "",
          timeout_minutes: null,
        },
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
    if (nid === "start") return;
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
    const graph = { nodes, edges };
    if (isNew) {
      return await api.createPipeline(projectId, {
        name: name.trim(),
        graph,
        pipeline_type: pipelineType || null,
      });
    } else {
      return await api.updatePipeline(projectId, Number(id), {
        name: name.trim(),
        graph,
        pipeline_type: pipelineType || null,
      });
    }
  }

  async function handleSave() {
    setSaving(true);
    try {
      const result = await performSave();
      if (result) navigate(`/pipelines/${result.id}`);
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
      finalConvMode = isConversationMode(result.graph || { nodes, edges });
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

/** 工作流执行对话组件 */
function WorkflowChat({ projectId, runId, nodes, edges, runPipelineName, stageName, initialMessages }) {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState(initialMessages || []);
  const [streaming, setStreaming] = useState(false);
  const [currentNode, setCurrentNode] = useState(null);
  const [attachments, setAttachments] = useState([]);
  const chatRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [messages, currentNode]);

  function triggerFileUpload(accept) {
    if (fileInputRef.current) {
      fileInputRef.current.accept = accept;
      fileInputRef.current.click();
    }
  }

  function handleFileSelected(e) {
    const file = e.target.files?.[0];
    if (file) {
      setAttachments((prev) => [...prev, { name: file.name, file }]);
    }
    e.target.value = "";
  }

  function promptUrlAttachment() {
    const url = window.prompt("输入 URL:");
    if (url && (url.startsWith("http://") || url.startsWith("https://"))) {
      setAttachments((prev) => [...prev, { name: url.trim(), url: url.trim() }]);
    }
  }

  function removeAttachment(i) {
    setAttachments((prev) => prev.filter((_, idx) => idx !== i));
  }

  async function handleSend() {
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    setStreaming(true);
    setCurrentNode(null);

    // 上传文件附件
    const uploadedPaths = [];
    for (const att of attachments) {
      if (att.url) {
        uploadedPaths.push(att.url);
      } else if (att.file) {
        try {
          const result = await api.uploadStageFile(projectId, runId, stageName, att.file);
          uploadedPaths.push(result?.path || att.name);
        } catch (_) {
          uploadedPaths.push(att.name);
        }
      }
    }
    setAttachments([]);

    const userContent = text + (uploadedPaths.length > 0 ? "\n附件: " + uploadedPaths.join(", ") : "");
    const userMsg = { role: "user", content: userContent };
    setMessages((prev) => [...prev, userMsg]);

    let fullOutput = "";
    let lastUserInput = userContent;

    await api.workflowExecute(projectId, runId, {
      content: text,
      nodes: nodes,
      edges: edges,
      attachments: uploadedPaths.length > 0 ? uploadedPaths : undefined,
    }, {
      onNodeStart: (data) => {
        setCurrentNode({ id: data.node_id, name: data.node_name });
        setMessages((prev) => [...prev, {
          role: "system",
          content: `▶ 执行节点: ${data.node_name}`,
          isProgress: true,
        }]);
      },
      onToken: (data) => {
        fullOutput += data.delta || "";
        setMessages((prev) => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last && last.role === "assistant") {
            next[next.length - 1] = { ...last, content: last.content + (data.delta || "") };
          } else {
            next.push({ role: "assistant", content: data.delta || "" });
          }
          return next;
        });
      },
      onNodeEnd: (data) => {
        setCurrentNode(null);
      },
      onTool: (data) => {
        setMessages((prev) => [...prev, {
          role: "tool",
          content: `🛠 ${data.tool_name}(${data.tool_status})${data.detail ? `: ${data.detail}` : ""}`,
          isProgress: true,
        }]);
      },
      onError: (data) => {
        setMessages((prev) => [...prev, { role: "system", content: `⚠ ${data.detail || "执行出错"}`, isError: true }]);
        setStreaming(false);
        setCurrentNode(null);
      },
      onDone: (data) => {
        setMessages((prev) => {
          const hasOutput = prev.some((m) => m.role === "assistant" && !m.isProgress);
          const finalOutput = (!hasOutput && data?.full_output) ? data.full_output : null;
          if (finalOutput) {
            const finalMsgs = [...prev, { role: "assistant", content: finalOutput }];
            // 保存完整消息到 localStorage
            try {
              const key = `wf_full_${projectId}_${runId}`;
              const saved = JSON.parse(localStorage.getItem(key) || "[]");
              saved.push({
                time: new Date().toLocaleString("zh-CN"),
                messages: finalMsgs,
              });
              localStorage.setItem(key, JSON.stringify(saved));
            } catch (_) {}
            return finalMsgs;
          }
          return prev;
        });
        setStreaming(false);
        setCurrentNode(null);
      },
    });

    if (streaming) setStreaming(false);
    setCurrentNode(null);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="stage-chat" style={{ minHeight: 0, height: "100%" }}>
      {/* 消息列表 */}
      <div ref={chatRef} className="stage-chat-messages">
        {messages.length === 0 && (
          <div className="hint" style={{ textAlign: "center", padding: 32 }}>
            {runPipelineName} — 输入消息执行工作流
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-bubble-${msg.role === "system" || msg.role === "tool" ? "tool" : msg.role}`}>
            <div className="chat-bubble-role">
              {msg.role === "user" ? "你" : msg.role === "assistant" ? "AI" : msg.role === "system" ? (msg.isError ? "错误" : "系统") : "工具"}
            </div>
            <div className="chat-bubble-content">{msg.content}</div>
          </div>
        ))}
        {currentNode && (
          <div className="chat-bubble chat-bubble-tool">
            <div className="chat-bubble-role">⏳</div>
            <div className="chat-bubble-content">正在执行: {currentNode.name}...</div>
          </div>
        )}
      </div>

      {/* 输入区域 */}
      <div className="stage-chat-input">
        {/* AttachmentBar */}
        <div className="attachment-bar">
          {attachments.map((att, i) => (
            <span key={i} className="attachment-tag">
              {att.name}
              <button className="attachment-remove" onClick={() => removeAttachment(i)}>x</button>
            </span>
          ))}
          <div className="attachment-type-buttons">
            <button onClick={() => triggerFileUpload(".md")} title="Markdown">📄MD</button>
            <button onClick={() => triggerFileUpload(".csv")} title="CSV">📊CSV</button>
            <button onClick={() => triggerFileUpload(".json")} title="JSON">📋JSON</button>
            <button onClick={() => triggerFileUpload(".xlsx,.xls")} title="Excel">📊Excel</button>
            <button onClick={promptUrlAttachment} title="URL">🔗URL</button>
            <input type="file" ref={fileInputRef} style={{ display: "none" }} onChange={handleFileSelected} />
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="输入消息，Enter 发送，Shift+Enter 换行。输入 / 选择技能"
            rows={2}
            disabled={streaming}
            style={{ flex: 1 }}
          />
          <button
            className="btn btn-primary"
            onClick={handleSend}
            disabled={streaming || !input.trim()}
          >
            {streaming ? "..." : "发送"}
          </button>
        </div>
      </div>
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
  return (
    <div>
      <div style={{ marginBottom: 12 }}><strong>{stage.stage_name}</strong></div>
      {stage.started_at && (
        <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>
          开始: {formatTime(stage.started_at)} | 耗时: {calcDuration(stage.started_at, stage.finished_at)}
        </div>
      )}
      {stage.log ? (
        <div className="drawer-pre" style={{ marginTop: 8 }}>{stage.log}</div>
      ) : (
        <p className="hint">等待执行结果...</p>
      )}
    </div>
  );
}

function handleBack() {
    if (isNew) {
      navigate("/pipelines");
    } else {
      navigate(`/pipelines/${id}`);
    }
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
                  { label: name || `流水线 #${id}`, path: `/pipelines/${id}` },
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

return null;
}
