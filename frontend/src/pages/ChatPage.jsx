import { useEffect, useRef, useState } from "react";
import { ApiError, api, streamChat } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";
import Markdown from "../components/Markdown.jsx";

const IMAGE_EXT = [".png", ".jpg", ".jpeg", ".gif", ".webp"];

export default function ChatPage() {
  const toast = useToast();
  const { projectId } = useProject();
  const [sessions, setSessions] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [images, setImages] = useState([]); // {path, name, url}
  const [docs, setDocs] = useState([]);     // {path, name}
  const [sending, setSending] = useState(false);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [skillSuggestions, setSkillSuggestions] = useState([]);
  const [selectedSuggestionIndex, setSelectedSuggestionIndex] = useState(-1);
  const [allSkills, setAllSkills] = useState([]);
  const fileInput = useRef(null);
  const scrollRef = useRef(null);
  const suggestionRef = useRef(null);

  // 加载会话列表
  const loadSessions = async () => {
    if (projectId == null) {
      setSessions([]);
      return [];
    }
    try {
      const list = await api.listSessions(projectId);
      setSessions(list);
      return list;
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载会话失败");
      return [];
    }
  };

  // projectId 变化时：清空当前会话/消息/附件，重新拉会话列表并选中第一个
  useEffect(() => {
    setCurrentId(null);
    setMessages([]);
    setImages((prev) => {
      prev.forEach((i) => URL.revokeObjectURL(i.url));
      return [];
    });
    setDocs([]);
    setInput("");
    if (projectId == null) {
      setSessions([]);
      return;
    }
    (async () => {
      const list = await loadSessions();
      if (list.length) await selectSession(list[0].id);
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  // 新消息时滚动到底
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // 加载可用技能
  useEffect(() => {
    if (!projectId) return;
    api.listSkills(projectId)
      .then((list) => {
        const names = (list || []).map((s) => (typeof s === "string" ? s : s?.name)).filter(Boolean);
        setAllSkills(names.sort());
      })
      .catch(() => {});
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

  const selectSession = async (id) => {
    setCurrentId(id);
    setLoadingMsgs(true);
    try {
      const msgs = await api.listMessages(projectId, id);
      setMessages(msgs.map((m) => ({ role: m.role, content: m.content, tools: [] })));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载消息失败");
      setMessages([]);
    } finally {
      setLoadingMsgs(false);
    }
  };

  const newSession = async () => {
    if (projectId == null) return;
    try {
      const s = await api.createSession(projectId);
      await loadSessions();
      await selectSession(s.id);
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "新建会话失败");
    }
  };

  const onFiles = async (fileList) => {
    if (!currentId) {
      toast.show("请先选择或新建会话");
      return;
    }
    for (const file of Array.from(fileList)) {
      try {
        const r = await api.uploadFile(projectId, currentId, file);
        const ext = file.name.toLowerCase().match(/\.[a-z0-9]+$/)?.[0] || "";
        if (r.kind === "image" || IMAGE_EXT.includes(ext)) {
          setImages((prev) => [...prev, { path: r.path, name: r.name, url: URL.createObjectURL(file) }]);
        } else {
          setDocs((prev) => [...prev, { path: r.path, name: r.name }]);
          // 文档需在消息里引用路径，模型才会 read 读取——上传后自动插入路径到输入框
          insertDocPath(r.path);
        }
      } catch (e) {
        toast.show(`${file.name} 上传失败：${e instanceof ApiError ? e.message : e.message}`);
      }
    }
  };

  const removeImage = (idx) => {
    setImages((prev) => {
      URL.revokeObjectURL(prev[idx].url);
      return prev.filter((_, i) => i !== idx);
    });
  };

  const insertDocPath = (path) => {
    setInput((prev) => (prev.trim() ? `${prev.trim()} ${path}` : path));
  };

  const send = async () => {
    const content = input.trim();
    if ((!content && images.length === 0) || sending || !currentId) return;

    const attachments = images.map((i) => i.path);
    setSending(true);
    setMessages((prev) => [
      ...prev,
      { role: "user", content, tools: [] },
      { role: "assistant", content: "", tools: [], streaming: true },
    ]);
    setInput("");
    setImages([]);
    setDocs([]);

    await streamChat(
      projectId,
      currentId,
      { content, attachments },
      {
        onToken: (delta) => {
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.role === "assistant") {
              next[next.length - 1] = { ...last, content: last.content + delta };
            }
            return next;
          });
        },
        onTool: (t) => {
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.role === "assistant") {
              next[next.length - 1] = { ...last, tools: [...last.tools, t] };
            }
            return next;
          });
        },
        onError: (e) => {
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.role === "assistant") {
              next[next.length - 1] = {
                ...last,
                streaming: false,
                error: true,
                content: (last.content ? last.content + "\n\n" : "") + `⚠ ${e.detail}`,
              };
            }
            return next;
          });
          toast.show(
            `${e.detail}${e.retryable === false ? "（请检查模型配置 / API Key）" : "（可重试）"}`,
          );
        },
        onDone: (data) => {
          setMessages((prev) => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last && last.role === "assistant") {
              const assistantText = data?.assistant_text || "";
              next[next.length - 1] = {
                ...last,
                content: last.content || assistantText,
                streaming: false,
              };
            }
            return next;
          });
        },
      },
    );
    setSending(false);
  };

  function selectSkill(skill) {
    setInput(`/${skill} `);
    setSkillSuggestions([]);
    setSelectedSuggestionIndex(-1);
  }

  function handleInputChange(e) {
    const val = e.target.value;
    setInput(val);

    // Skill 提示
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
  }

  const onKeyDown = (e) => {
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
      send();
    }
  };

  const isSkill = input.trim().startsWith("/");

  // 无项目占位（完整引导 5.5 做）
  if (projectId == null) {
    return (
      <div className="page">
        <p className="hint">请先选择或创建项目，再开始对话。</p>
      </div>
    );
  }

  return (
    <div className="chat">
      <aside className="chat-sidebar">
        <header>
          <button className="btn btn-primary" style={{ width: "100%" }} onClick={newSession}>
            + 新建会话
          </button>
        </header>
        <div className="session-list">
          {sessions.length === 0 && <p className="hint" style={{ padding: 8 }}>暂无会话</p>}
          {sessions.map((s) => (
            <div
              key={s.id}
              className={`session-item ${s.id === currentId ? "active" : ""}`}
              onClick={() => selectSession(s.id)}
            >
              <span className="title">{s.title}</span>
            </div>
          ))}
        </div>
      </aside>

      <section className="chat-main">
        {!currentId ? (
          <div className="chat-empty">
            <div>选择左侧会话，或点击「新建会话」开始</div>
          </div>
        ) : (
          <>
            <div className="messages" ref={scrollRef}>
              {loadingMsgs ? (
                <p className="hint">加载中…</p>
              ) : messages.length === 0 ? (
                <p className="hint">
                  开始对话。用 <span className="mono">/&lt;skill-name&gt;</span> 激活技能，例如
                  <span className="mono"> /generate-test-cases 读 specs/req.md</span>
                </p>
              ) : (
                messages.map((m, i) => (
                  <div key={i} className={`msg ${m.role}`}>
                    <div className="role">{m.role === "user" ? "我" : "助手"}</div>
                    {m.tools?.map((t, j) => (
                      <div key={j} className={`tool-event ${t.status === "error" ? "error" : ""}`}>
                        🛠 {t.name}({t.status})
                        {t.detail ? `：${t.detail}` : ""}
                      </div>
                    ))}
                    <div className="bubble">
                      {m.role === "assistant" ? (
                        m.content ? (
                          <Markdown>{m.content}</Markdown>
                        ) : m.streaming ? (
                          <span className="hint">思考中…</span>
                        ) : null
                      ) : (
                        m.content
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div
              className="composer"
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                onFiles(e.dataTransfer.files);
              }}
            >
              <div style={{ position: "relative" }}>
                <textarea
                  className={dragOver ? "drag-over" : ""}
                  value={input}
                  onChange={handleInputChange}
                  onKeyDown={onKeyDown}
                  placeholder={
                    "输入消息，Enter 发送，Shift+Enter 换行。输入 / 选择技能"
                  }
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
              {(images.length > 0 || docs.length > 0) && (
                <div className="row" style={{ justifyContent: "flex-start" }}>
                  <div className="left">
                    {images.map((img, i) => (
                      <span key={i} className="attach-chip">
                        <img src={img.url} alt={img.name} />
                        {img.name}
                        <button title="移除" onClick={() => removeImage(i)}>
                          ✕
                        </button>
                      </span>
                    ))}
                    {docs.map((d, i) => (
                      <span
                        key={i}
                        className="attach-chip"
                        title="点击再次把路径插入到输入框"
                        onClick={() => insertDocPath(d.path)}
                      >
                        📄 {d.path}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              <div className="row">
                <div className="left">
                  <button className="btn" onClick={() => fileInput.current?.click()}>
                    + 附件
                  </button>
                  <input
                    ref={fileInput}
                    type="file"
                    multiple
                    hidden
                    onChange={(e) => {
                      onFiles(e.target.files);
                      e.target.value = "";
                    }}
                  />
                  {docs.length > 0 && (
                    <span className="hint">文档路径已自动填入输入框（模型将 read 读取）；可点击上方路径再次插入。</span>
                  )}
                  {isSkill && <span className="badge badge-ok">技能手动激活</span>}
                </div>
                <button className="btn btn-primary" onClick={send} disabled={sending}>
                  {sending ? "发送中…" : "发送"}
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
