import {
  ArrowLeft,
  BookOpen,
  Eye,
  FileText,
  Folder,
  Paperclip,
  Plus,
  Puzzle,
  Send,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { requirementsApi, streamRequirementChat } from "../api.js";
import MarkdownReport from "../components/MarkdownReport.jsx";

function formatTime(value) {
  if (!value) return "时间未知";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("zh-CN", {
    dateStyle: "short",
    timeStyle: "short",
  }).format(date);
}

function errorMessage(error, fallback) {
  return error instanceof Error && error.message ? error.message : fallback;
}

function sourceTree(items, marker) {
  const root = { directories: new Map(), files: [] };
  for (const item of items) {
    let relative = item.path.replace(/^kb\//, "");
    if (marker === "skill") {
      const taskPath = item.path.split("/tasks/", 2)[1] || item.path;
      relative = taskPath.split("/").slice(1).join("/");
    } else if (marker && item.path.includes(marker)) {
      relative = item.path.split(marker, 2)[1];
    }
    const parts = relative.split("/").filter(Boolean);
    let node = root;
    for (const directory of parts.slice(0, -1)) {
      if (!node.directories.has(directory)) {
        node.directories.set(directory, { directories: new Map(), files: [] });
      }
      node = node.directories.get(directory);
    }
    node.files.push(item);
  }
  return root;
}

function SourceTree({ node, references, onToggle, onPreview }) {
  return (
    <div className="requirement-chat-source-tree">
      {[...node.directories.entries()].map(([name, child]) => (
        <details key={name} open role="group" aria-label={name}>
          <summary>
            <Folder size={15} aria-hidden="true" />
            {name}
          </summary>
          <SourceTree
            node={child}
            references={references}
            onToggle={onToggle}
            onPreview={onPreview}
          />
        </details>
      ))}
      {node.files.map((source) => (
        <label key={source.path}>
          <FileText size={15} aria-hidden="true" />
          <span>{source.name}</span>
          <button
            type="button"
            className="requirement-chat-source-preview-button"
            aria-label={`查看 ${source.name}`}
            title="查看文件"
            onClick={(event) => {
              event.preventDefault();
              event.stopPropagation();
              onPreview(source);
            }}
          >
            <Eye size={14} aria-hidden="true" />
            查看
          </button>
          <input
            type="checkbox"
            aria-label={source.name}
            checked={references.some((item) => item.path === source.path)}
            onChange={() => onToggle(source)}
          />
        </label>
      ))}
    </div>
  );
}

export default function RequirementChatPage() {
  const { pid, rid } = useParams();
  const navigate = useNavigate();
  const [requirement, setRequirement] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [loadingRequirement, setLoadingRequirement] = useState(true);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [sending, setSending] = useState(false);
  const [requirementError, setRequirementError] = useState("");
  const [historyError, setHistoryError] = useState("");
  const [sendError, setSendError] = useState("");
  const [references, setReferences] = useState([]);
  const [sources, setSources] = useState({ knowledge: [], artifacts: [] });
  const [sourcePickerOpen, setSourcePickerOpen] = useState(false);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [sourcesError, setSourcesError] = useState("");
  const [sourcePreview, setSourcePreview] = useState(null);
  const [sourcePreviewLoading, setSourcePreviewLoading] = useState(false);
  const [sourcePreviewError, setSourcePreviewError] = useState("");
  const [uploading, setUploading] = useState(false);
  const requestIdRef = useRef(0);
  const messagesContainerRef = useRef(null);
  const messagesEndRef = useRef(null);
  const shouldAutoScrollRef = useRef(true);

  useEffect(() => {
    const requestId = ++requestIdRef.current;
    setRequirement(null);
    setMessages([]);
    setDraft("");
    setRequirementError("");
    setHistoryError("");
    setSendError("");
    setReferences([]);
    setSourcePickerOpen(false);
    setSourcePreview(null);
    setSending(false);
    shouldAutoScrollRef.current = true;
    setLoadingRequirement(true);
    setLoadingHistory(true);

    requirementsApi
      .get(pid, rid)
      .then((detail) => {
        if (requestId === requestIdRef.current) setRequirement(detail);
      })
      .catch((error) => {
        if (requestId === requestIdRef.current) {
          setRequirementError(
            errorMessage(error, "需求详情加载失败，请稍后重试"),
          );
        }
      })
      .finally(() => {
        if (requestId === requestIdRef.current) {
          setLoadingRequirement(false);
        }
      });

    requirementsApi
      .listChatMessages(pid, rid)
      .then((history) => {
        if (requestId === requestIdRef.current) setMessages(history);
      })
      .catch((error) => {
        if (requestId === requestIdRef.current) {
          setHistoryError(
            errorMessage(error, "对话历史加载失败，请稍后重试"),
          );
        }
      })
      .finally(() => {
        if (requestId === requestIdRef.current) setLoadingHistory(false);
      });

    return () => {
      requestIdRef.current += 1;
    };
  }, [pid, rid]);

  const latestMessageContent = messages[messages.length - 1]?.content;

  useEffect(() => {
    if (loadingHistory || messages.length === 0) return;
    if (!shouldAutoScrollRef.current) return;
    messagesEndRef.current?.scrollIntoView?.({ block: "end" });
  }, [loadingHistory, messages.length, latestMessageContent]);

  const sendMessage = async () => {
    const content = draft.trim();
    if (!content || sending || loadingHistory) return;
    const requestId = requestIdRef.current;
    const submittedReferences = references.map((item) => item.path);
    const temporaryUserId = `pending-user-${Date.now()}`;
    const temporaryAssistantId = `pending-assistant-${Date.now()}`;
    const createdAt = new Date().toISOString();

    setSending(true);
    shouldAutoScrollRef.current = true;
    setSendError("");
    setDraft("");
    setReferences([]);
    setMessages((current) => [
      ...current,
      {
        id: temporaryUserId,
        role: "user",
        user_id: null,
        content,
        references: submittedReferences,
        created_at: createdAt,
      },
      {
        id: temporaryAssistantId,
        role: "assistant",
        user_id: null,
        content: "",
        skill_key: null,
        created_at: createdAt,
      },
    ]);
    try {
      await streamRequirementChat(
        pid,
        rid,
        { content, references: submittedReferences },
        {
          onToken: (delta) => {
            if (requestId !== requestIdRef.current) return;
            setMessages((current) =>
              current.map((item) =>
                item.id === temporaryAssistantId
                  ? { ...item, content: `${item.content}${delta}` }
                  : item,
              ),
            );
          },
          onSkill: (skillKey) => {
            if (requestId !== requestIdRef.current) return;
            setMessages((current) =>
              current.map((item) =>
                item.id === temporaryAssistantId
                  ? { ...item, skill_key: skillKey }
                  : item,
              ),
            );
          },
          onError: (error) => {
            if (requestId === requestIdRef.current) {
              setSendError(error?.detail || "消息发送失败，请稍后重试");
              setDraft(content);
              setReferences(references);
              setMessages((current) =>
                current.filter(
                  (item) =>
                    item.id !== temporaryUserId &&
                    item.id !== temporaryAssistantId,
                ),
              );
            }
          },
          onDone: (result) => {
            if (requestId !== requestIdRef.current) return;
            setMessages((current) =>
              current.flatMap((item) => {
                if (item.id === temporaryUserId) {
                  return result.user_message ? [result.user_message] : [item];
                }
                if (item.id === temporaryAssistantId) {
                  return result.assistant_message
                    ? [result.assistant_message]
                    : [item];
                }
                return [item];
              }),
            );
          },
        },
      );
    } catch (error) {
      if (requestId === requestIdRef.current) {
        setSendError(errorMessage(error, "消息发送失败，请稍后重试"));
        setDraft(content);
        setReferences(references);
        setMessages((current) =>
          current.filter(
            (item) =>
              item.id !== temporaryUserId &&
              item.id !== temporaryAssistantId,
          ),
        );
      }
    } finally {
      if (requestId === requestIdRef.current) setSending(false);
    }
  };

  const openSourcePicker = async () => {
    setSourcePickerOpen(true);
    setSourcesLoading(true);
    setSourcesError("");
    try {
      setSources(await requirementsApi.listChatSources(pid, rid));
    } catch (error) {
      setSourcesError(errorMessage(error, "引用内容加载失败，请稍后重试"));
    } finally {
      setSourcesLoading(false);
    }
  };

  const toggleReference = (source) => {
    setReferences((current) =>
      current.some((item) => item.path === source.path)
        ? current.filter((item) => item.path !== source.path)
        : [...current, source],
    );
  };

  const previewSource = async (source) => {
    setSourcePreview({
      name: source.name,
      path: source.path,
      content: "",
    });
    setSourcePreviewLoading(true);
    setSourcePreviewError("");
    try {
      setSourcePreview(
        await requirementsApi.previewChatSource(pid, rid, source.path),
      );
    } catch (error) {
      setSourcePreviewError(errorMessage(error, "文件内容加载失败，请稍后重试"));
    } finally {
      setSourcePreviewLoading(false);
    }
  };

  const uploadFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true);
    setSendError("");
    try {
      const uploaded = await requirementsApi.uploadChatFile(pid, rid, file);
      setReferences((current) =>
        current.some((item) => item.path === uploaded.path)
          ? current
          : [...current, { ...uploaded, type: "upload" }],
      );
    } catch (error) {
      setSendError(errorMessage(error, "文件上传失败，请稍后重试"));
    } finally {
      setUploading(false);
    }
  };

  const onSubmit = (event) => {
    event.preventDefault();
    void sendMessage();
  };

  const onComposerKeyDown = (event) => {
    if (
      event.key !== "Enter" ||
      event.shiftKey ||
      event.isComposing ||
      event.nativeEvent?.isComposing ||
      event.keyCode === 229 ||
      event.nativeEvent?.keyCode === 229
    ) {
      return;
    }
    event.preventDefault();
    void sendMessage();
  };

  const displayId =
    requirement?.teamcycle_requirement_id ?? requirement?.display_id ?? rid;
  const status =
    requirement?.status_name || requirement?.status || "未命名状态";
  const testManager =
    requirement?.test_manager || requirement?.manager || "未指定";

  return (
    <section className="requirement-chat-page" aria-labelledby="chat-page-title">
      <header className="requirement-chat-page-header">
        <button
          type="button"
          className="btn requirement-chat-page-back"
          aria-label="返回需求列表"
          onClick={() => navigate(`/projects/${pid}/requirements`)}
        >
          <ArrowLeft size={16} aria-hidden="true" />
          <span>返回需求列表</span>
        </button>
        <div className="requirement-chat-page-heading">
          {loadingRequirement && !requirement ? (
            <p className="hint">需求详情加载中…</p>
          ) : (
            <>
              <div className="requirement-chat-page-title-row">
                <span className="mono requirement-chat-page-id">
                  {displayId}
                </span>
                <h1 id="chat-page-title">
                  {requirement?.title || `需求 ${rid}`}
                </h1>
              </div>
              <dl className="requirement-chat-page-meta">
                <div>
                  <dt>状态</dt>
                  <dd>
                    <span className="status-badge status-badge-fallback">
                      {status}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>测试负责人</dt>
                  <dd>{testManager}</dd>
                </div>
              </dl>
              {requirementError && (
                <div className="inline-error" role="alert">
                  {requirementError}
                </div>
              )}
            </>
          )}
        </div>
      </header>

      <div className="requirement-chat-page-conversation">
        <div
          ref={messagesContainerRef}
          className="requirement-chat-page-messages"
          aria-live="polite"
          aria-busy={loadingHistory}
          onScroll={() => {
            const container = messagesContainerRef.current;
            if (!container) return;
            const distanceFromBottom =
              container.scrollHeight -
              container.scrollTop -
              container.clientHeight;
            shouldAutoScrollRef.current = distanceFromBottom <= 48;
          }}
        >
          {historyError && (
            <div
              className="inline-error requirement-chat-page-state"
              role="alert"
            >
              {historyError}
            </div>
          )}
          {loadingHistory ? (
            <p className="hint requirement-chat-page-state">
              对话历史加载中…
            </p>
          ) : messages.length === 0 && !historyError ? (
            <div className="requirement-chat-page-state">
              <strong>从这里开始讨论需求</strong>
              <p className="hint">对话由项目成员共享，发送消息开始协作。</p>
            </div>
          ) : messages.length > 0 ? (
            messages.map((item) => (
              <article
                key={item.id}
                className={`requirement-chat-page-message is-${item.role}`}
              >
                <div className="requirement-chat-page-message-meta">
                  <strong>
                    {item.role === "user"
                      ? item.user_id == null
                        ? "成员"
                        : `成员 #${item.user_id}`
                      : "助手"}
                  </strong>
                  <time dateTime={item.created_at}>
                    {formatTime(item.created_at)}
                  </time>
                </div>
                <div className="requirement-chat-page-message-content">
                  {item.role === "assistant" && item.content ? (
                    <MarkdownReport content={item.content} />
                  ) : (
                    item.content
                  )}
                </div>
                {item.references?.length > 0 && (
                  <div className="requirement-chat-page-message-references">
                    {item.references.map((reference) => (
                      <span key={reference}>{reference}</span>
                    ))}
                  </div>
                )}
                {item.skill_key && (
                  <span className="skill-badge">
                    <Puzzle
                      className="skill-badge-icon"
                      size={13}
                      aria-hidden="true"
                    />
                    <span className="skill-badge-name">{item.skill_key}</span>
                  </span>
                )}
              </article>
            ))
          ) : null}
          <div ref={messagesEndRef} aria-hidden="true" />
        </div>

        <form className="requirement-chat-page-composer" onSubmit={onSubmit}>
          <div className="requirement-chat-page-composer-inner">
            {sendError && (
              <div className="inline-error" role="alert">
                {sendError}
              </div>
            )}
            <label htmlFor="requirement-chat-page-draft">消息内容</label>
            {references.length > 0 && (
              <div className="requirement-chat-page-selected-references">
                {references.map((reference) => (
                  <article key={reference.path}>
                    <FileText size={16} aria-hidden="true" />
                    <span>
                      <strong>{reference.name || reference.path}</strong>
                      <small>{reference.path}</small>
                    </span>
                    <button
                      type="button"
                      aria-label={`移除 ${reference.name || reference.path}`}
                      title="移除引用"
                      onClick={() => toggleReference(reference)}
                    >
                      <X size={14} aria-hidden="true" />
                    </button>
                  </article>
                ))}
              </div>
            )}
            <div className="requirement-chat-page-input-row">
              <div className="requirement-chat-page-input-shell">
                <textarea
                  id="requirement-chat-page-draft"
                  value={draft}
                  rows={3}
                  maxLength={20_000}
                  disabled={sending}
                  placeholder="输入要讨论的需求内容…"
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={onComposerKeyDown}
                />
                <div className="requirement-chat-page-input-tools">
                  <label>
                    <Plus size={14} aria-hidden="true" />
                    <span>{uploading ? "上传中…" : "上传文件"}</span>
                    <input
                      type="file"
                      aria-label="上传文件"
                      disabled={sending || uploading}
                      onChange={uploadFile}
                    />
                  </label>
                  <button
                    type="button"
                    aria-label="引用资料"
                    disabled={sending}
                    onClick={openSourcePicker}
                  >
                    <BookOpen size={14} aria-hidden="true" />
                    引用资料
                    {references.length > 0 && <em>{references.length}</em>}
                  </button>
                </div>
              </div>
              <button
                type="submit"
                className="btn btn-primary requirement-chat-page-send"
                disabled={sending || loadingHistory || !draft.trim()}
              >
                <Send size={16} aria-hidden="true" />
                <span>{sending ? "发送中…" : "发送"}</span>
              </button>
            </div>
            <p className="hint requirement-chat-page-shortcut">
              Enter 发送，Shift+Enter 换行
            </p>
          </div>
        </form>
      </div>
      {sourcePickerOpen && (
        <div
          className="modal-mask"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setSourcePickerOpen(false);
          }}
        >
          <section
            className="modal requirement-chat-source-picker"
            role="dialog"
            aria-modal="true"
            aria-labelledby="requirement-chat-source-title"
          >
            <header>
              <h3 id="requirement-chat-source-title">选择引用资料</h3>
              <button
                type="button"
                className="btn btn-icon requirement-chat-source-close"
                aria-label="关闭引用选择"
                onClick={() => setSourcePickerOpen(false)}
              >
                <X size={16} aria-hidden="true" />
              </button>
            </header>
            <div className="body requirement-chat-source-groups">
              {sourcesError && <div className="inline-error">{sourcesError}</div>}
              {sourcesLoading ? (
                <p className="hint">引用内容加载中…</p>
              ) : (
                [
                  ["知识库", sources.knowledge || [], ""],
                  ["Skill 执行产物", sources.artifacts || [], "skill"],
                ].map(([title, items, marker]) => (
                  <section key={title}>
                    <h4>{title}</h4>
                    {items.length === 0 ? (
                      <div className="requirement-chat-source-empty">
                        <Folder size={22} aria-hidden="true" />
                        <p>{title}暂无可引用文件</p>
                      </div>
                    ) : (
                      <SourceTree
                        node={sourceTree(items, marker)}
                        references={references}
                        onToggle={toggleReference}
                        onPreview={previewSource}
                      />
                    )}
                  </section>
                ))
              )}
            </div>
            <footer>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setSourcePickerOpen(false)}
              >
                完成引用
              </button>
            </footer>
          </section>
        </div>
      )}
      {sourcePreview && (
        <div className="modal-mask requirement-chat-preview-mask">
          <section
            className="modal requirement-chat-source-preview"
            role="dialog"
            aria-modal="true"
            aria-labelledby="requirement-chat-preview-title"
          >
            <header>
              <div>
                <h3 id="requirement-chat-preview-title">文件预览</h3>
                <p className="hint">{sourcePreview.path}</p>
              </div>
              <button
                type="button"
                className="modal-close requirement-chat-source-close"
                aria-label="关闭文件预览"
                onClick={() => setSourcePreview(null)}
              >
                <X size={18} aria-hidden="true" />
              </button>
            </header>
            <div className="body requirement-chat-source-preview-body">
              {sourcePreviewLoading ? (
                <p className="hint">文件内容加载中…</p>
              ) : sourcePreviewError ? (
                <div className="inline-error">{sourcePreviewError}</div>
              ) : (
                <MarkdownReport content={sourcePreview.content} />
              )}
            </div>
          </section>
        </div>
      )}
    </section>
  );
}
