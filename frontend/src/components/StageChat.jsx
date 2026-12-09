import { useState, useEffect, useRef, useCallback } from "react";
import { api, stageChat } from "../api.js";
import AttachmentTypeButtons from "./AttachmentTypeButtons";
import { openFilePicker } from "../utils/filePicker";
import MarkdownReport from "./MarkdownReport.jsx";

/**
 * 从 graph 中提取属于当前 stage 的子步骤节点。
 * 对话型节点 type 与 stage_name 的映射：
 *   analyze   → requirement-analysis, code-analysis
 *   design    → plan-design, case-design
 *   execute   → test-execution, regression-test
 *   evaluate  → defect-submit
 *   archive   → report-gen
 */
const STAGE_NODE_MAP = {
  analyze:  ["requirement-analysis", "code-analysis"],
  design:   ["plan-design", "case-design"],
  execute:  ["test-execution", "regression-test"],
  evaluate: ["defect-submit"],
  archive:  ["report-gen"],
};

function getStageSubSteps(graph, stageName) {
  if (!graph?.nodes) return [];
  const types = STAGE_NODE_MAP[stageName] || [];
  return graph.nodes.filter((n) => types.includes(n.type));
}

/** 按 edges 拓扑排序 nodes（Kahn's algorithm 简化版） */
function topologicalSort(nodes, edges) {
  if (!nodes.length) return [];
  const nodeIds = new Set(nodes.map((n) => n.id));
  const inDegree = {};
  const adj = {};
  for (const n of nodes) {
    inDegree[n.id] = 0;
    adj[n.id] = [];
  }
  for (const e of (edges || [])) {
    const src = e.source || e[0];
    const tgt = e.target || e[1];
    if (nodeIds.has(src) && nodeIds.has(tgt)) {
      adj[src].push(tgt);
      inDegree[tgt] = (inDegree[tgt] || 0) + 1;
    }
  }
  const queue = nodes.filter((n) => inDegree[n.id] === 0);
  const result = [];
  while (queue.length) {
    const cur = queue.shift();
    result.push(cur);
    for (const next of adj[cur.id]) {
      inDegree[next]--;
      if (inDegree[next] === 0) queue.push(nodes.find((n) => n.id === next));
    }
  }
  return result.length === nodes.length ? result : nodes; // fallback if cycle
}

function SubStepTabs({ nodes, edges, activeNodeId, onSelect }) {
  const sorted = topologicalSort(nodes, edges);
  // 计算每个节点的"解锁"状态：其所有前置节点是否都已访问
  const unlocked = new Set();
  for (const n of sorted) {
    const prereqs = (edges || [])
      .filter((e) => (e.target || e[1]) === n.id)
      .map((e) => e.source || e[0]);
    if (prereqs.length === 0 || prereqs.every((p) => unlocked.has(p))) {
      unlocked.add(n.id);
    }
  }

  function handleClick(node) {
    if (!unlocked.has(node.id)) {
      alert("建议按顺序完成前置步骤，但你仍可跳过");
    }
    onSelect(node.id);
  }

  return (
    <div className="substep-tabs">
      {sorted.map((node, i) => (
        <button
          key={node.id}
          className={`substep-tab ${node.id === activeNodeId ? "active" : ""} ${!unlocked.has(node.id) ? "locked" : ""}`}
          onClick={() => handleClick(node)}
        >
          <span className="substep-tab-index">{i + 1}</span>
          <span>{node.data?.label || node.type}</span>
        </button>
      ))}
    </div>
  );
}

/**
 * 阶段对话组件 — SSE streaming + Markdown 渲染 + 消息气泡。
 * 复用 ChatPage 的 SSE 消费模式（fetch + ReadableStream 手解）。
 */
export default function StageChat({ projectId, runId, stage, graph, onReviewRequest }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [streamText, setStreamText] = useState("");
  const [activeNodeId, setActiveNodeId] = useState(null);
  const [attachments, setAttachments] = useState([]);
  const [showUrlPrompt, setShowUrlPrompt] = useState(false);
  const [pendingUrl, setPendingUrl] = useState("");
  const [skillSuggestions, setSkillSuggestions] = useState([]);
  const [selectedSuggestionIndex, setSelectedSuggestionIndex] = useState(-1);
  const chatEndRef = useRef(null);
  const fileInputRef = useRef(null);
  const suggestionRef = useRef(null);

  const stageName = stage.stage_name;

  // 可用 skill 列表 — 同步提取 graph/stage + 异步 API 补充
  const [allSkills, setAllSkills] = useState(() => {
    const skills = new Set();
    if (stage?.skill_used) skills.add(stage.skill_used);
    if (graph?.nodes && Array.isArray(graph.nodes)) {
      for (const n of graph.nodes) {
        if (n?.data?.skill && typeof n.data.skill === "string" && n.data.skill.trim()) {
          skills.add(n.data.skill.trim());
        }
      }
    }
    return [...skills].sort();
  });
  useEffect(() => {
    if (!projectId) return;
    api.listSkills(projectId)
      .then((list) => {
        const names = (list || []).map((s) => (typeof s === "string" ? s : s?.name)).filter(Boolean);
        setAllSkills((prev) => [...new Set([...prev, ...names])].sort());
      })
      .catch((err) => console.warn("[StageChat] listSkills failed:", err));
  }, [projectId]);

  // 点击外部关闭技能提示
  useEffect(() => {
    function handleClickOutside(e) {
      if (suggestionRef.current && !suggestionRef.current.contains(e.target)) {
        setSkillSuggestions([]);
        setSelectedSuggestionIndex(-1);
      }
    }
    if (skillSuggestions.length > 0) {
      document.addEventListener("mousedown", handleClickOutside);
      return () => document.removeEventListener("mousedown", handleClickOutside);
    }
  }, [skillSuggestions]);

  // 加载历史消息
  useEffect(() => {
    if (!projectId || !runId || !stage.session_id) return;
    let cancelled = false;
    const params = activeNodeId ? `?node_id=${activeNodeId}` : "";
    // GET /api/projects/{pid}/runs/{rid}/stages/{stage_name}/messages{?node_id=}
    // 先复用现有 listMessages；API 实现后切换
    api.listMessages(projectId, stage.session_id).then((data) => {
      if (!cancelled) setMessages(data || []);
    }).catch(() => {});
    return () => { cancelled = true; };
  }, [projectId, runId, stage.session_id, activeNodeId]);

  // 自动滚动到底部
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamText]);

  // 附件操作
  function removeAttachment(i) {
    setAttachments((prev) => prev.filter((_, idx) => idx !== i));
  }

  function triggerFileUpload(accept) {
    openFilePicker(fileInputRef.current, accept);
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
    if (url && URL.canParse(url.trim()) && (url.startsWith("http://") || url.startsWith("https://"))) {
      setAttachments((prev) => [...prev, { name: url.trim(), url: url.trim() }]);
    }
  }

  // URL 粘贴识别 + Skill 输入提示
  function handleInputChange(e) {
    const val = e.target.value;
    setInput(val);

    // Skill 提示：输入 / 后匹配可用 skill（仅当输入以 / 开头且无空格时触发）
    const slashMatch = val.startsWith("/") && !val.includes(" ");
    if (slashMatch) {
      const query = val.slice(1).toLowerCase();
      const matched = allSkills.filter((s) => s.toLowerCase().includes(query));
      setSkillSuggestions(matched);
      setSelectedSuggestionIndex(matched.length > 0 ? 0 : -1);
    } else {
      setSkillSuggestions([]);
      setSelectedSuggestionIndex(-1);
    }

    // URL 粘贴识别
    const urlRe = /https?:\/\/\S+/;
    const urlMatch = val.match(urlRe);
    if (urlMatch && !showUrlPrompt) {
      setPendingUrl(urlMatch[0]);
      setShowUrlPrompt(true);
    }
    if (!urlMatch && showUrlPrompt) {
      setShowUrlPrompt(false);
    }
  }

  // 选择 skill 建议
  function selectSkill(skill) {
    setInput(`/${skill} `);
    setSkillSuggestions([]);
    setSelectedSuggestionIndex(-1);
  }

  function confirmUrlAttachment() {
    setAttachments((prev) => [...prev, { name: pendingUrl, url: pendingUrl }]);
    setShowUrlPrompt(false);
  }

  // 发送消息
  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    setStreaming(true);
    setStreamText("");

    // 上传文件附件，收集路径
    console.log("[UPLOAD] attachments count:", attachments.length);
    const uploadedPaths = [];
    for (const att of attachments) {
      if (att.url) {
        console.log("[UPLOAD] URL attachment:", att.url);
        uploadedPaths.push(att.url);
      } else if (att.file) {
        console.log("[UPLOAD] file attachment:", att.file.name, "size:", att.file.size);
        try {
          const result = await api.uploadStageFile(projectId, runId, stageName, att.file);
          console.log("[UPLOAD] upload result:", result);
          uploadedPaths.push(result?.path || att.name);
        } catch (e) {
          console.warn("[UPLOAD] upload error:", e);
          uploadedPaths.push(att.name);
        }
      }
    }
    console.log("[UPLOAD] final paths:", uploadedPaths);

    // 添加用户消息到本地
    const userMsg = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);

    let assistantText = "";

    await stageChat(projectId, runId, stageName, {
      content: text,
      node_id: activeNodeId || undefined,
      attachments: uploadedPaths,
    }, {
      onToken: (delta) => {
        assistantText += delta;
        setStreamText(assistantText);
      },
      onTool: (payload) => {
        // 工具调用事件可忽略或展示
      },
      onError: (payload) => {
        assistantText += `\n[错误] ${payload.message || ""}`;
        setStreamText(assistantText);
      },
      onDone: () => {
        // done — 流结束
      },
    });

    // SSE 结束 — 添加 assistant 消息
    setMessages((prev) => [...prev, { role: "assistant", content: assistantText }]);
    setAttachments([]);
    setStreaming(false);
    setStreamText("");
  }, [input, streaming, projectId, runId, stageName, attachments, activeNodeId]);

  const handleKeyDown = (e) => {
    if (skillSuggestions.length > 0) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedSuggestionIndex((prev) =>
          prev < skillSuggestions.length - 1 ? prev + 1 : 0,
        );
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedSuggestionIndex((prev) =>
          prev > 0 ? prev - 1 : skillSuggestions.length - 1,
        );
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        if (selectedSuggestionIndex >= 0 && selectedSuggestionIndex < skillSuggestions.length) {
          selectSkill(skillSuggestions[selectedSuggestionIndex]);
        }
        return;
      }
      if (e.key === "Escape") {
        setSkillSuggestions([]);
        setSelectedSuggestionIndex(-1);
        return;
      }
    }
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="stage-chat">
      {/* SkillBadge + SubStepTabs header */}
      <div className="stage-chat-header">
        {stage.skill_used && (
          <div className="skill-badge">
            <span className="skill-badge-icon">🧩</span>
            <span className="skill-badge-name">{stage.skill_used}</span>
          </div>
        )}
        {getStageSubSteps(graph, stageName).length > 0 && (
          <SubStepTabs
            nodes={getStageSubSteps(graph, stageName)}
            edges={graph?.edges || []}
            activeNodeId={activeNodeId}
            onSelect={setActiveNodeId}
          />
        )}
      </div>

      {/* 消息列表 */}
      <div className="stage-chat-messages">
        {messages.length === 0 && !streamText && (
          <div className="hint" style={{ textAlign: "center", padding: 32 }}>
            开始对话以推进此阶段
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-bubble-${msg.role}`}>
            <div className="chat-bubble-role">
              {msg.role === "user" ? "你" : msg.role === "assistant" ? "AI" : "工具"}
            </div>
            {msg.role === "assistant"
              ? <MarkdownReport content={msg.content} />
              : <div className="chat-bubble-content">{msg.content}</div>}
          </div>
        ))}
        {streamText && (
          <div className="chat-bubble chat-bubble-assistant">
            <div className="chat-bubble-role">AI</div>
            <MarkdownReport content={streamText} />
          </div>
        )}
        <div ref={chatEndRef} />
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
            <AttachmentTypeButtons
              onFileType={triggerFileUpload}
              onUrl={promptUrlAttachment}
            />
          </div>
          <input
            type="file"
            ref={fileInputRef}
            style={{ display: "none" }}
            onChange={handleFileSelected}
          />
        </div>

        <div style={{ position: "relative" }}>
          <textarea
            value={input}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="输入消息，Enter 发送，Shift+Enter 换行。输入 / 选择技能"
            rows={2}
            disabled={streaming}
            style={{ width: "100%", boxSizing: "border-box" }}
          />
          {skillSuggestions.length > 0 && (
            <div
              ref={suggestionRef}
              className="skill-suggestions"
              style={{
                position: "absolute",
                bottom: "100%",
                left: 0,
                right: 0,
              }}
            >
              {skillSuggestions.map((skill, i) => (
                <div
                  key={skill}
                  className={`skill-suggestion-item${i === selectedSuggestionIndex ? " active" : ""}`}
                  onClick={() => selectSkill(skill)}
                  onMouseEnter={() => setSelectedSuggestionIndex(i)}
                >
                  🧩 {skill}
                </div>
              ))}
            </div>
          )}
          {input.startsWith("/") && !input.includes(" ") && allSkills.length === 0 && (
            <div
              className="skill-suggestions"
              style={{
                position: "absolute",
                bottom: "100%",
                left: 0,
                right: 0,
              }}
            >
              <div className="skill-suggestion-item" style={{ color: "var(--muted, #9ca3af)", cursor: "default" }}>
                暂无可用技能
              </div>
            </div>
          )}
          </div>
        {showUrlPrompt && (
          <div className="url-prompt">
            检测到 URL，<button onClick={confirmUrlAttachment}>添加为 URL 附件</button>
            <button onClick={() => setShowUrlPrompt(false)}>忽略</button>
          </div>
        )}
        <div className="stage-chat-input-actions">
          <button
            className="btn btn-outline"
            onClick={() => onReviewRequest?.(stageName)}
            disabled={streaming}
          >
            提交审核
          </button>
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
