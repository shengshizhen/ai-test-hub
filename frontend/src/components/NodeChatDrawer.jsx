import { useCallback, useEffect, useState } from "react";
import MarkdownReport from "./MarkdownReport.jsx";
import NodeMessageActions from "./NodeMessageActions.jsx";

function normalizeMessages(payload) {
  return Array.isArray(payload) ? payload : payload?.messages || [];
}

function formatEventTime(value) {
  if (!value) return "";
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  }).format(new Date(value));
}

async function copyText(content) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(content);
    return true;
  }
  const textarea = document.createElement("textarea");
  textarea.value = content;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand?.("copy") === true;
  textarea.remove();
  return copied;
}

export default function NodeChatDrawer({ open, node, busy, onClose, onLoad, onSend, onAccept, onRegenerate, onNotify }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [regenerationAfterId, setRegenerationAfterId] = useState(null);

  const loadMessages = useCallback(async () => {
    if (!node) return;
    setLoading(true);
    try {
      const loaded = normalizeMessages(await onLoad(node));
      setMessages(loaded);
      if (regenerationAfterId !== null && loaded.some((item) => item.role === "assistant" && item.id > regenerationAfterId)) {
        setRegenerationAfterId(null);
      }
    } finally {
      setLoading(false);
    }
  }, [node, onLoad, regenerationAfterId]);

  useEffect(() => {
    if (!open) return undefined;
    loadMessages();
    return undefined;
  }, [open, loadMessages]);

  useEffect(() => {
    if (!open || (node?.status !== "running" && regenerationAfterId === null)) return undefined;
    const timer = window.setInterval(loadMessages, 1500);
    return () => window.clearInterval(timer);
  }, [open, node?.status, regenerationAfterId, loadMessages]);

  const submit = async (event) => {
    event.preventDefault();
    const content = input.trim();
    if (!content || sending || busy) return;
    setSending(true);
    const userDraft = { id: `user-${Date.now()}`, role: "user", content };
    const assistantDraft = { id: `assistant-${Date.now()}`, role: "assistant", content: "", streaming: true };
    setMessages((current) => [...current, userDraft, assistantDraft]);
    setInput("");
    try {
      let completedMessages = null;
      let streamError = null;
      await onSend(node, content, {
        onToken: (delta) => setMessages((current) => current.map((message) => (
          message.id === assistantDraft.id
            ? { ...message, content: message.content + delta }
            : message
        ))),
        onDone: (data) => { completedMessages = normalizeMessages(data); },
        onError: (error) => { streamError = error; },
      });
      if (streamError) throw new Error(streamError.detail || "节点对话生成失败");
      if (completedMessages?.length) setMessages(completedMessages);
      else await loadMessages();
    } catch (error) {
      setMessages((current) => current.filter((message) => (
        message.id !== userDraft.id && message.id !== assistantDraft.id
      )));
      setInput(content);
      throw error;
    } finally {
      setSending(false);
    }
  };

  const copyMessage = async (message) => {
    try {
      if (!await copyText(message.content)) throw new Error("copy failed");
      onNotify?.("已复制当前报告");
    } catch {
      onNotify?.("复制失败，请检查浏览器权限");
    }
  };

  const regenerateMessage = async (message) => {
    const succeeded = await onRegenerate(node, message);
    if (succeeded) {
      setRegenerationAfterId(Math.max(message.id || 0, ...messages.map((item) => item.id || 0)));
      await loadMessages();
    }
  };

  if (!open || !node) return null;
  const visibleMessages = messages.filter((message) => message.role !== "tool");
  const messageActionsDisabled = busy || node.status !== "review";
  const composerDisabled = sending || busy || node.status !== "review";
  return (
    <div className="drawer-overlay workflow-chat-overlay" onClick={onClose}>
      <aside className="drawer-panel workflow-chat-drawer" aria-label={`${node.node_name}智能助手`} onClick={(event) => event.stopPropagation()}>
        <header className="drawer-head workflow-chat-head">
          <div className="workflow-chat-head-main">
            <span className="workflow-chat-avatar" aria-hidden="true">AI</span>
            <div><strong>{node.node_name}</strong><div className="hint">节点智能助手</div></div>
          </div>
          <button type="button" className="workflow-chat-close" onClick={onClose} aria-label="关闭">&#10005;</button>
        </header>
        <div className="drawer-body workflow-chat-messages">
          {loading && visibleMessages.length === 0 && <p className="hint">加载对话中…</p>}
          {!loading && visibleMessages.length === 0 && <p className="hint">暂未生成候选报告。</p>}
          {visibleMessages.map((message) => message.role === "system" ? (
            <div className="workflow-skill-event" key={message.id || `${message.content}-${message.created_at}`}>
              <time dateTime={message.created_at}>{formatEventTime(message.created_at)}</time>
              <span aria-hidden="true" />
              <strong>{message.content}</strong>
            </div>
          ) : (
            <article className={`workflow-chat-message is-${message.role}`} key={message.id || `${message.role}-${message.created_at}-${message.content}`}>
              <div className={`workflow-chat-message-head ${message.role === "assistant" ? "is-sticky" : ""}`}>
                <strong>{message.role === "user" ? "你" : "智能助手"}</strong>
                {message.role === "assistant" && (
                  <NodeMessageActions
                    message={message}
                    accepted={node.accepted_message_id === message.id}
                    disabled={messageActionsDisabled}
                    onCopy={copyMessage}
                    onRegenerate={regenerateMessage}
                    onAccept={(item) => onAccept(node, item)}
                  />
                )}
              </div>
              {message.role === "assistant"
                ? <MarkdownReport content={message.content} />
                : <div className="workflow-chat-message-content">{message.content}</div>}
            </article>
          ))}
          {node.status === "running" && <p className="hint">正在生成回复…</p>}
        </div>
        <form className="workflow-chat-composer" onSubmit={submit}>
          <textarea value={input} onChange={(event) => setInput(event.target.value)} disabled={composerDisabled} placeholder="描述你希望如何调整这份报告…" aria-label="对话内容" />
          <button type="submit" className="workflow-chat-send" aria-label="发送" disabled={!input.trim() || composerDisabled}>{sending ? "…" : "发送"}</button>
        </form>
      </aside>
    </div>
  );
}
