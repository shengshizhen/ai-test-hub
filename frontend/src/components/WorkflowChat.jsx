import { useState, useEffect, useRef } from "react";
import { api } from "../api.js";
import { openFilePicker } from "../utils/filePicker";
import AttachmentTypeButtons from "../components/AttachmentTypeButtons";
import MarkdownReport from "./MarkdownReport.jsx";

/**
 * 工作流执行对话组件 — 用于运行调试抽屉内的消息对话。
 *
 * 必须定义在模块级别（非父组件内部），否则父组件每次重渲染
 * 都会创建新函数引用，导致 React 卸载重挂此组件、丢失所有状态。
 */
export default function WorkflowChat({ projectId, runId, nodes, edges, runPipelineName, stageName, initialMessages, setNodeStatus }) {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState(initialMessages || []);
  const [streaming, setStreaming] = useState(false);
  const [currentNode, setCurrentNode] = useState(null);
  const [attachments, setAttachments] = useState([]);
  const [logCollapsed, setLogCollapsed] = useState(true);
  const chatRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    if (chatRef.current) {
      chatRef.current.scrollTop = chatRef.current.scrollHeight;
    }
  }, [messages, currentNode]);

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
    if (url && (url.startsWith("http://") || url.startsWith("https://"))) {
      setAttachments((prev) => [...prev, { name: url.trim(), url: url.trim() }]);
    }
  }

  function removeAttachment(i) {
    setAttachments((prev) => prev.filter((_, idx) => idx !== i));
  }

  async function handleSend() {
    const text = input.trim();
    console.log("[SEND] text:", text, "streaming:", streaming, "attachments:", attachments.length);
    if (!text || streaming) return;
    setInput("");
    setStreaming(true);
    setCurrentNode(null);

    // 上传文件附件
    const uploadedPaths = [];
    for (const att of attachments) {
      if (att.url) {
        console.log("[SEND] URL attachment:", att.url);
        uploadedPaths.push(att.url);
      } else if (att.file) {
        try {
          console.log("[SEND] uploading file:", att.file.name);
          const result = await api.uploadStageFile(projectId, runId, stageName, att.file);
          console.log("[SEND] upload result:", result);
          uploadedPaths.push(result?.path || att.name);
        } catch (e) {
          console.warn("[SEND] upload error:", e);
          uploadedPaths.push(att.name);
        }
      }
    }
    setAttachments([]);

    const userContent = text + (uploadedPaths.length > 0 ? "\n附件: " + uploadedPaths.join(", ") : "");
    console.log("[SEND] userContent:", userContent.substring(0, 100));
    const userMsg = { role: "user", content: userContent };
    setMessages((prev) => [...prev, userMsg]);

    console.log("[SEND] calling workflowExecute with", nodes.length, "nodes,", edges.length, "edges");
    let fullOutput = "";

    await api.workflowExecute(projectId, runId, {
      content: text,
      nodes: nodes,
      edges: edges,
      attachments: uploadedPaths.length > 0 ? uploadedPaths : undefined,
    }, {
      onNodeStart: (data) => {
        console.log("[WF] node_start:", data.node_name, data.node_id);
        setCurrentNode({ id: data.node_id, name: data.node_name });
        setNodeStatus?.((prev) => ({ ...prev, [data.node_id]: "running" }));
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
        console.log("[WF] node_end:", data.node_id);
        setNodeStatus?.((prev) => ({ ...prev, [data.node_id]: "done" }));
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
        console.log("[WF] error:", data.detail);
        setMessages((prev) => [...prev, { role: "system", content: `⚠ ${data.detail || "执行出错"}`, isError: true }]);
        setCurrentNode((prev) => {
          if (prev?.id) setNodeStatus?.((s) => ({ ...s, [prev.id]: "error" }));
          return null;
        });
        setStreaming(false);
      },
      onDone: (data) => {
        setMessages((prev) => {
          const hasOutput = prev.some((m) => m.role === "assistant" && !m.isProgress);
          const finalOutput = (!hasOutput && data?.full_output) ? data.full_output : null;
          if (finalOutput) {
            const finalMsgs = [...prev, { role: "assistant", content: finalOutput }];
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

  console.log("[WFC] render msgs:", messages.length, "str:", streaming);
  return (
    <div className="stage-chat" style={{ minHeight: 0, height: "100%" }}>
      {/* 消息列表 */}
      <div ref={chatRef} className="stage-chat-messages">
        {messages.length === 0 && (
          <div className="hint" style={{ textAlign: "center", padding: 32 }}>
            {runPipelineName} — 输入消息执行工作流
          </div>
        )}
        {(() => {
          const logMsgs = [];
          const mainMsgs = [];
          for (const m of messages) {
            if (m.role === "system" || m.role === "tool") {
              logMsgs.push(m);
            } else {
              mainMsgs.push(m);
            }
          }
          const hasLogs = logMsgs.length > 0;
          const hasError = logMsgs.some((m) => m.isError);
          const nonErrorLogs = logMsgs.filter((m) => !m.isError);
          const lastError = logMsgs.filter((m) => m.isError).pop();
          return (
            <>
              {mainMsgs.map((msg, i) => (
                <div key={i} className={`chat-bubble chat-bubble-${msg.role}`}>
                  <div className="chat-bubble-role">{msg.role === "user" ? "你" : "AI"}</div>
                  {msg.role === "assistant"
                    ? <MarkdownReport content={msg.content} />
                    : <div className="chat-bubble-content">{msg.content}</div>}
                </div>
              ))}
              {hasLogs && !hasError && (
                <div style={{ margin: "4px 0" }}>
                  <div onClick={() => setLogCollapsed((v) => !v)} style={{
                    fontSize: 11, color: "var(--muted)", cursor: "pointer",
                    padding: "4px 8px", userSelect: "none", display: "flex", alignItems: "center", gap: 4,
                  }}>
                    <span style={{ fontSize: 10 }}>{logCollapsed ? "▶" : "▼"}</span>
                    {logCollapsed ? `展开 ${logMsgs.length} 条日志` : "收起日志"}
                  </div>
                  {!logCollapsed && logMsgs.map((msg, i) => (
                    <div key={i} className="chat-bubble chat-bubble-tool" style={{ fontSize: 12 }}>
                      <div className="chat-bubble-role">{msg.role === "system" ? "系统" : "工具"}</div>
                      <div className="chat-bubble-content">{msg.content}</div>
                    </div>
                  ))}
                </div>
              )}
              {hasLogs && hasError && (
                <div style={{ margin: "4px 0" }}>
                  {nonErrorLogs.length > 0 && (
                    <div onClick={() => setLogCollapsed((v) => !v)} style={{
                      fontSize: 11, color: "var(--muted)", cursor: "pointer",
                      padding: "4px 8px", userSelect: "none", display: "flex", alignItems: "center", gap: 4,
                    }}>
                      <span style={{ fontSize: 10 }}>{logCollapsed ? "▶" : "▼"}</span>
                      {logCollapsed ? `展开 ${nonErrorLogs.length} 条日志` : "收起日志"}
                    </div>
                  )}
                  {!logCollapsed && nonErrorLogs.map((msg, i) => (
                    <div key={i} className="chat-bubble chat-bubble-tool" style={{ fontSize: 12 }}>
                      <div className="chat-bubble-role">{msg.role === "system" ? "系统" : "工具"}</div>
                      <div className="chat-bubble-content">{msg.content}</div>
                    </div>
                  ))}
                  {lastError && (
                    <div className="chat-bubble chat-bubble-tool" style={{ borderLeft: "3px solid #ef4444", marginTop: 4 }}>
                      <div className="chat-bubble-role">⚠ 错误</div>
                      <div className="chat-bubble-content">{lastError.content}</div>
                    </div>
                  )}
                </div>
              )}
              {currentNode && (
                <div className="chat-bubble chat-bubble-tool">
                  <div className="chat-bubble-role">⏳</div>
                  <div className="chat-bubble-content">正在执行: {currentNode.name}...</div>
                </div>
              )}
            </>
          );
        })()}
      </div>

      {/* 输入区域 */}
      <div className="stage-chat-input">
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
