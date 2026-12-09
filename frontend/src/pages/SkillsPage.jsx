import { useEffect, useMemo, useState, useCallback } from "react";
import { ApiError, api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import StatsCard from "../components/StatsCard.jsx";
import { useProject } from "../context/ProjectContext.jsx";

export default function SkillsPage() {
  const toast = useToast();
  const { projectId } = useProject();
  const [skills, setSkills] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("all"); // all | enabled | disabled
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createTab, setCreateTab] = useState("upload"); // upload | chat

  // Chat creation state — real model conversation
  const [chatMessages, setChatMessages] = useState([]); // [{role:'ai'|'user', text}]
  const [chatInput, setChatInput] = useState("");
  const [chatSending, setChatSending] = useState(false);
  const [skillDraft, setSkillDraft] = useState(null); // {name, content} once model produces it
  const [creating, setCreating] = useState(false);

  // Upload state (ZIP or folder)
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadPreview, setUploadPreview] = useState(null);
  const [showPickModal, setShowPickModal] = useState(false);
  const [importResult, setImportResult] = useState(null); // {succeeded, skipped}

  // Search
  const [searchQuery, setSearchQuery] = useState("");

  // Pagination
  const PAGE_SIZE = 10;
  const [page, setPage] = useState(1);

  // View/edit detail modal state
  const [detailName, setDetailName] = useState(null); // open when non-null
  const [detailLoading, setDetailLoading] = useState(false);
  const [detail, setDetail] = useState(null); // {name, description, raw, valid, error, ...}
  const [editMode, setEditMode] = useState(false);
  const [editContent, setEditContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [updateRequest, setUpdateRequest] = useState(null);
  const [updatingFiles, setUpdatingFiles] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      if (!projectId) {
        setSkills([]);
        return;
      }
      setSkills(await api.listSkills(projectId));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载技能失败");
    } finally {
      setLoading(false);
    }
  }, [projectId, toast]);

  useEffect(() => {
    load();
  }, [load]);

  const filteredSkills = useMemo(() => {
    let result = skills;
    if (filter === "enabled") result = result.filter((s) => s.valid);
    if (filter === "disabled") result = result.filter((s) => !s.valid);
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      result = result.filter(s => s.name.toLowerCase().includes(q) || (s.description || "").toLowerCase().includes(q));
    }
    return result;
  }, [skills, filter, searchQuery]);

  const enabledCount = skills.filter((s) => s.valid).length;
  const disabledCount = skills.length - enabledCount;
  const totalPages = Math.max(1, Math.ceil(filteredSkills.length / PAGE_SIZE));
  const pagedSkills = filteredSkills.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  // ---- Create modal handlers ----

  function openCreateModal() {
    setShowCreateModal(true);
    setCreateTab("upload");
    resetChat();
    resetUpload();
  }

  function closeCreateModal() {
    setShowCreateModal(false);
    resetChat();
    resetUpload();
  }

  function switchCreateTab(tab) {
    setCreateTab(tab);
  }

  // -- Upload handler (ZIP or folder) --
  function resetUpload() {
    setUploadFile(null);
    setUploadPreview(null);
  }

  function handleUploadChange(e) {
    const input = e.target;
    const files = input.files;
    if (!files || files.length === 0) return;
    if (input.id === "zip-input" && files.length === 1) {
      // ZIP file
      setUploadFile({ type: "zip", file: files[0] });
      setUploadPreview({ type: "zip", name: files[0].name });
    } else if (input.id === "folder-input") {
      // Folder upload (webkitdirectory)
      if (!files[0].webkitRelativePath) {
        toast.show("请使用文件夹选择模式");
        return;
      }
      setUploadFile({ type: "folder", files: Array.from(files) });
      const firstPath = files[0].webkitRelativePath;
      const folderName = firstPath.split("/")[0];
      setUploadPreview({ type: "folder", name: folderName });
    }
  }

  // -- Chat creation (real model) --
  function resetChat() {
    setChatMessages([
      {
        role: "ai",
        text: "你好！说说你想创建一个什么技能吧——它要做什么、在什么场景下用？",
      },
    ]);
    setChatInput("");
    setChatSending(false);
    setSkillDraft(null);
  }

  async function sendChat() {
    const text = chatInput.trim();
    if (!text || chatSending) return;
    if (!projectId) {
      toast.show("请先在左上角选择一个项目（对话需使用该项目的默认模型）");
      return;
    }

    const nextMessages = [...chatMessages, { role: "user", text }];
    setChatMessages(nextMessages);
    setChatInput("");
    setChatSending(true);

    // 转成后端契约：ai -> assistant，user -> user
    const payload = nextMessages.map((m) => ({
      role: m.role === "ai" ? "assistant" : "user",
      content: typeof m.text === "string" ? m.text : "",
    }));

    try {
      const res = await api.assistSkill(projectId, payload);
      setChatMessages((prev) => [...prev, { role: "ai", text: res.reply }]);
      if (res.skill) setSkillDraft(res.skill);
    } catch (e) {
      setChatMessages((prev) => [
        ...prev,
        {
          role: "ai",
          text:
            e instanceof ApiError
              ? `出错了：${e.message}`
              : "对话失败，请稍后重试",
        },
      ]);
    } finally {
      setChatSending(false);
    }
  }

  // -- Create / Import skill --
  async function createSkill() {
    if (createTab === "upload") {
      if (!uploadFile) return;
      setCreating(true);
      try {
        if (uploadFile.type === "zip") {
          // ZIP 上传
          const result = await api.importSkills(projectId, "zip", uploadFile.file);
          if (result.skipped?.length > 0) {
            setImportResult(result);
          } else {
            toast.show(`✅ 成功导入 ${result.succeeded?.length || 0} 个技能`);
          }
          closeCreateModal();
          await load();
        } else if (uploadFile.type === "folder") {
          // 文件夹上传：发送所有文件到后端
          const fd = new FormData();
          fd.append("folder_name", uploadPreview?.name || "skill");
          for (const file of uploadFile.files) {
            fd.append("files", file, file.webkitRelativePath || file.name);
          }
          const resp = await fetch(`/api/skills/import-folder?project_id=${encodeURIComponent(projectId)}`, {
            method: "POST", body: fd, credentials: "include",
          });
          if (!resp.ok) {
            const errData = await resp.json().catch(() => ({}));
            throw new ApiError(errData.detail || "导入失败", resp.status);
          }
          const result = await resp.json();
          toast.show(`✅ 技能「${result.name}」已导入`);
          closeCreateModal();
          await load();
        }
      } catch (e) {
        toast.show(e instanceof ApiError ? e.message : "导入失败");
      } finally {
        setCreating(false);
      }
      return;
    }
    if (createTab === "chat" && skillDraft) {
      setCreating(true);
      try {
        await api.createSkill(projectId, skillDraft.name, skillDraft.content);
        toast.show(`✅ 技能「${skillDraft.name}」已创建`);
        closeCreateModal();
        await load();
      } catch (e) {
        toast.show(e instanceof ApiError ? e.message : "创建失败");
      } finally {
        setCreating(false);
      }
    }
  }

  // -- Toggle enable/disable --
  async function toggleSkill(name) {
    try {
      const result = await api.toggleSkill(projectId, name);
      toast.show(result.valid ? `✅ 技能「${name}」已启用` : `⏸️ 技能「${name}」已禁用`);
      await load();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "操作失败");
    }
  }

  // -- Delete skill --
  const [deleteConfirm, setDeleteConfirm] = useState(null);

  async function confirmDelete() {
    if (!deleteConfirm) return;
    try {
      await api.deleteSkill(projectId, deleteConfirm);
      toast.show(`🗑️ 技能「${deleteConfirm}」已删除`);
      setDeleteConfirm(null);
      await load();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "删除失败");
      setDeleteConfirm(null);
    }
  }

  // -- View / edit detail --
  async function openDetail(name) {
    setDetailName(name);
    setDetailLoading(true);
    setDetail(null);
    setEditMode(false);
    try {
      const d = await api.getSkill(projectId, name);
      setDetail(d);
      setEditContent(d.raw || "");
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载技能详情失败");
      setDetailName(null);
    } finally {
      setDetailLoading(false);
    }
  }

  function closeDetail() {
    setDetailName(null);
    setDetail(null);
    setEditMode(false);
    setEditContent("");
    setSaving(false);
  }

  function startEdit() {
    setEditContent(detail?.raw || "");
    setEditMode(true);
  }

  function cancelEdit() {
    setEditContent(detail?.raw || "");
    setEditMode(false);
  }

  async function saveEdit() {
    if (!detail || saving) return;
    setSaving(true);
    try {
      const updated = await api.updateSkill(projectId, detail.name, editContent);
      setDetail(updated);
      setEditContent(updated.raw || "");
      setEditMode(false);
      toast.show(`✅ 技能「${updated.name}」已保存`);
      // 同步列表里的 description / valid（正文改动可能影响这些）
      setSkills((prev) =>
        prev.map((s) =>
          s.name === updated.name
            ? { ...s, description: updated.description, valid: updated.valid, error: updated.error }
            : s,
        ),
      );
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function startUpdateFiles(targetName, fileList) {
    const files = Array.from(fileList || []);
    if (!targetName || files.length === 0) return;
    const firstPath = files[0].webkitRelativePath || files[0].name;
    const folderName = firstPath.includes("/") ? firstPath.split("/")[0] : targetName;
    setUpdateRequest({ targetName, folderName, files });
  }

  async function confirmUpdateFiles() {
    if (!updateRequest || updatingFiles) return;
    setUpdatingFiles(true);
    try {
      const updated = await api.updateSkillFiles(
        projectId,
        updateRequest.targetName,
        updateRequest.folderName,
        updateRequest.files,
      );
      if (detail?.name === updated.name) {
        setDetail(updated);
        setEditContent(updated.raw || "");
      }
      toast.show(`✅ 技能「${updated.name}」文件已更新`);
      setSkills((prev) =>
        prev.map((s) =>
          s.name === updated.name
            ? { ...s, description: updated.description, valid: updated.valid }
            : s,
        ),
      );
      setUpdateRequest(null);
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "更新失败");
    } finally {
      setUpdatingFiles(false);
    }
  }

  return (
    <div className="page">
      <h2>技能管理</h2>

      {/* Stats row — exactly matching demo: 4 cards */}
      {!loading && (
        <div className="stats-row">
          <StatsCard
            icon="📦"
            value={skills.length}
            label="技能总数"
            color="primary"
          />
          <StatsCard
            icon="✅"
            value={enabledCount}
            label="已启用"
            color="success"
          />
          <StatsCard
            icon="📞"
            value={"—"}
            label="调用"
            color="warning"
          />
          <StatsCard
            icon="⏱"
            value={"—"}
            label="平均耗时"
            color="warning"
          />
        </div>
      )}

      {loading ? (
        <p className="hint">加载中…</p>
      ) : skills.length === 0 ? (
        <div className="card">
          <p className="hint">未发现任何技能。</p>
          <p className="hint">
            请将{" "}
            <span className="mono">
              workspace/skills/&lt;skill-name&gt;/SKILL.md
            </span>{" "}
            放入后刷新。
          </p>
        </div>
      ) : (
        <div className="project-table-container">
          {/* Table header with filters + create button — matching demo */}
          <div className="project-table-row header-row">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h3 style={{ fontSize: 14, fontWeight: 600, margin: 0 }}>
                技能列表
              </h3>
            </div>
            <div style={{ display: "flex", gap: 8, gridColumn: "2 / -1", justifyContent: "flex-end", alignItems: "center" }}>
              <input
                className="form-input"
                type="text"
                placeholder="搜索技能名称/描述..."
                value={searchQuery}
                onChange={(e) => { setSearchQuery(e.target.value); setPage(1); }}
                style={{ width: 240, fontSize: 12, height: 30, padding: "4px 8px", marginRight: "auto" }}
              />
              <button
                className={
                  "btn btn-sm" +
                  (filter === "all" ? " btn-primary" : " btn-outline")
                }
                onClick={() => { setFilter("all"); setPage(1); }}
              >
                全部
              </button>
              <button
                className={
                  "btn btn-sm" +
                  (filter === "enabled" ? " btn-primary" : " btn-outline")
                }
                onClick={() => { setFilter("enabled"); setPage(1); }}
              >
                已启用
              </button>
              <button
                className={
                  "btn btn-sm" +
                  (filter === "disabled" ? " btn-primary" : " btn-outline")
                }
                onClick={() => setFilter("disabled")}
              >
                已禁用
              </button>
              <button
                className="btn btn-sm btn-primary"
                onClick={openCreateModal}
              >
                + 创建技能
              </button>
            </div>
          </div>



          <div style={{ height: 8 }} />
          {/* Column header row */}
          <div
            className="project-table-row header-row"
            style={{
              gridTemplateColumns: "1.2fr 1.5fr 100px 80px 80px 150px",
            }}
          >
            <div>技能名称</div>
            <div>描述</div>
            <div>类型</div>
            <div>调用</div>
            <div>状态</div>
            <div>操作</div>
          </div>

          {/* Data rows */}
          {pagedSkills.length === 0 ? (
            <div className="empty">
              <div className="icon">🧩</div>
              <h3>暂无技能</h3>
            </div>
          ) : (
            pagedSkills.map((s) => (
              <div
                key={s.name}
                className="project-table-row"
                style={{
                  gridTemplateColumns: "1.2fr 1.5fr 100px 80px 80px 150px",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                  }}
                >
                  <div
                    style={{
                      width: 32,
                      height: 32,
                      background: "var(--primary, #7c3aed)",
                      borderRadius: 8,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: 14,
                      color: "#fff",
                      flexShrink: 0,
                    }}
                  >
                    🧩
                  </div>
                  <strong
                    className="skill-name-link"
                    role="button"
                    tabIndex={0}
                    onClick={() => openDetail(s.name)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        openDetail(s.name);
                      }
                    }}
                  >
                    {s.name}
                  </strong>
                </div>
                <div style={{ color: "var(--muted)", fontSize: 12 }}>
                  {s.description || "—"}
                </div>
                <div>{"—"}</div>
                <div>{"—"}</div>
                <div>
                  <span
                    className={
                      "status" +
                      (s.valid ? " enabled" : " disabled")
                    }
                  >
                    <span className="status-dot" />
                    {s.valid ? "已启用" : "已禁用"}
                  </span>
                  {s.error && s.error !== "已禁用" && (
                    <div
                      style={{
                        fontSize: 10,
                        color: "var(--error, #ef4444)",
                        marginTop: 2,
                      }}
                    >
                      {s.error}
                    </div>
                  )}
                </div>
                <div style={{ display: "flex", gap: 4 }}>
                  <label
                    className="btn btn-ghost btn-sm"
                    style={{ cursor: "pointer" }}
                    onClick={(e) => e.stopPropagation()}
                  >
                    更新
                    <input
                      type="file"
                      webkitdirectory=""
                      directory=""
                      style={{ display: "none" }}
                      onChange={(e) => {
                        startUpdateFiles(s.name, e.target.files);
                        e.target.value = "";
                      }}
                    />
                  </label>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      toggleSkill(s.name);
                    }}
                  >
                    {s.valid ? "禁用" : "启用"}
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    style={{ color: "var(--error, #ef4444)" }}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteConfirm(s.name);
                    }}
                  >
                    删除
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {totalPages > 1 && (
        <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: 8, marginTop: 16, fontSize: 13 }}>
          <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => Math.max(1, p - 1))}>上一页</button>
          <span style={{ color: "var(--muted)" }}>第 {page} / {totalPages} 页（共 {filteredSkills.length} 个技能）</span>
          <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage(p => Math.min(totalPages, p + 1))}>下一页</button>
        </div>
      )}

      {/* ---- Create Skill Modal — matching demo ---- */}
      {showCreateModal && (
        <div className="modal-mask show" onClick={closeCreateModal}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>创建技能</h3>
              <button className="modal-close" onClick={closeCreateModal}>
                ×
              </button>
            </div>

            {/* Tabs */}
            <div className="skill-tabs">
              <div
                className={
                  "skill-tab" + (createTab === "upload" ? " active" : "")
                }
                onClick={() => switchCreateTab("upload")}
              >
                📦 上传
              </div>
              <div
                className={
                  "skill-tab" + (createTab === "chat" ? " active" : "")
                }
                onClick={() => switchCreateTab("chat")}
              >
                💬 对话创建
              </div>
            </div>

            <div className="modal-body">
              {/* Upload ZIP/Folder mode */}
              {createTab === "upload" && (
                <div>
                  <input
                    type="file"
                    id="zip-input"
                    accept=".zip"
                    style={{ display: "none" }}
                    onChange={handleUploadChange}
                  />
                  <input
                    type="file"
                    id="folder-input"
                    /* @ts-ignore */
                    webkitdirectory=""
                    directory=""
                    style={{ display: "none" }}
                    onChange={handleUploadChange}
                  />

                  {!uploadPreview && (
                    <div className="upload-zone" onClick={() => setShowPickModal(true)}>
                      <div className="icon" style={{ fontSize: 40 }}>📦</div>
                      <p className="hint" style={{ fontSize: 14, fontWeight: 500 }}>
                        点击上传 ZIP 或技能文件夹
                      </p>
                      <p style={{ color: "var(--muted)", fontSize: 13 }}>
                        支持 .zip 文件或包含 SKILL.md 的目录
                      </p>
                    </div>
                  )}

                  {/* 选择方式弹窗 */}
                  {showPickModal && (
                    <div className="modal-mask show" onClick={() => setShowPickModal(false)}>
                      <div className="pick-modal" onClick={(e) => e.stopPropagation()}
                        style={{ background: "#fff", borderRadius: 12, padding: 32, maxWidth: 420, margin: "auto", marginTop: "20vh", textAlign: "center" }}>
                        <h3 style={{ margin: "0 0 20px", fontSize: 16, fontWeight: 600 }}>选择上传方式</h3>
                        <div style={{ display: "flex", gap: 16, justifyContent: "center" }}>
                          <div className="pick-option"
                            onClick={() => { setShowPickModal(false); setTimeout(() => document.getElementById("zip-input").click(), 50); }}
                            style={{ flex: 1, padding: "24px 16px", border: "2px solid #e5e7eb", borderRadius: 12, cursor: "pointer", textAlign: "center" }}
                            onMouseOver={(e) => e.currentTarget.style.borderColor = "#7c3aed"}
                            onMouseOut={(e) => e.currentTarget.style.borderColor = "#e5e7eb"}>
                            <div style={{ fontSize: 40, marginBottom: 8 }}>📦</div>
                            <div style={{ fontSize: 14, fontWeight: 600 }}>ZIP 文件</div>
                            <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>上传 .zip 压缩包</div>
                          </div>
                          <div className="pick-option"
                            onClick={() => { setShowPickModal(false); setTimeout(() => document.getElementById("folder-input").click(), 50); }}
                            style={{ flex: 1, padding: "24px 16px", border: "2px solid #e5e7eb", borderRadius: 12, cursor: "pointer", textAlign: "center" }}
                            onMouseOver={(e) => e.currentTarget.style.borderColor = "#7c3aed"}
                            onMouseOut={(e) => e.currentTarget.style.borderColor = "#e5e7eb"}>
                            <div style={{ fontSize: 40, marginBottom: 8 }}>📁</div>
                            <div style={{ fontSize: 14, fontWeight: 600 }}>技能文件夹</div>
                            <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>选择包含 SKILL.md 的目录</div>
                          </div>
                        </div>
                        <button className="btn btn-outline btn-sm" style={{ marginTop: 20 }} onClick={() => setShowPickModal(false)}>取消</button>
                      </div>
                    </div>
                  )}

                  {uploadPreview && (
                    <div style={{ marginTop: 12, padding: 12, background: "#f0fdf4", borderRadius: 8, fontSize: 13 }}>
                      <strong>✅ 已识别</strong>
                      <br />
                      {uploadPreview.type === "zip" ? "📦" : "📁"} {uploadPreview.name}
                    </div>
                  )}
                </div>
              )}

              {/* Chat creation mode */}
              {createTab === "chat" && (
                <div>
                  {!projectId && (
                    <div
                      style={{
                        marginBottom: 10,
                        padding: 10,
                        background: "#fffbeb",
                        border: "1px solid #fde68a",
                        borderRadius: 8,
                        fontSize: 12,
                        color: "#92400e",
                      }}
                    >
                      ⚠️ 对话使用当前项目的默认模型，请先在左上角选择一个项目。
                    </div>
                  )}
                  <div className="chat-panel" id="chat-panel">
                    {chatMessages.map((msg, i) => (
                      <div
                        key={i}
                        className={"chat-msg" + (msg.role === "ai" ? " ai" : " user")}
                      >
                        <div className="chat-bubble">{msg.text}</div>
                      </div>
                    ))}
                    {chatSending && (
                      <div className="chat-msg ai">
                        <div className="chat-bubble">思考中…</div>
                      </div>
                    )}
                  </div>
                  {skillDraft && (
                    <div
                      style={{
                        margin: "10px 0",
                        padding: 12,
                        background: "#f0fdf4",
                        border: "1px solid #bbf7d0",
                        borderRadius: 8,
                        fontSize: 13,
                      }}
                    >
                      <strong>✅ 技能草稿已就绪</strong>
                      <br />
                      📝 名称：<b>{skillDraft.name}</b>
                      <details style={{ marginTop: 6 }}>
                        <summary style={{ cursor: "pointer", color: "var(--muted)" }}>
                          预览 SKILL.md
                        </summary>
                        <pre
                          style={{
                            marginTop: 6,
                            maxHeight: 200,
                            overflow: "auto",
                            whiteSpace: "pre-wrap",
                            fontSize: 11,
                            background: "#fff",
                            padding: 8,
                            borderRadius: 6,
                          }}
                        >
                          {skillDraft.content}
                        </pre>
                      </details>
                    </div>
                  )}
                  <div className="chat-input-row" style={{ display: "flex", gap: 8 }}>
                    <input
                      className="form-input"
                      style={{ flex: 1 }}
                      placeholder={projectId ? "输入回复..." : "请先选择项目"}
                      value={chatInput}
                      disabled={!projectId || chatSending}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") sendChat();
                      }}
                    />
                    <button
                      className="btn btn-primary"
                      onClick={sendChat}
                      disabled={!projectId || chatSending}
                    >
                      {chatSending ? "发送中…" : "发送"}
                    </button>
                  </div>
                </div>
              )}
            </div>

            <div className="modal-footer">
              <button className="btn btn-outline" onClick={closeCreateModal}>
                取消
              </button>
              <button
                className="btn btn-primary"
                disabled={
                  createTab === "upload"
                    ? !uploadPreview
                    : !skillDraft || creating
                }
                onClick={createSkill}
              >
                {creating ? "处理中…" : (createTab === "upload" ? "上传" : "创建")}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ---- Skill Detail / Edit Modal ---- */}
      {detailName && (
        <div className="modal-mask show" onClick={closeDetail}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
                🧩 {detailName}
                {detail && (
                  <span
                    className={"status" + (detail.valid ? " enabled" : " disabled")}
                    style={{ fontSize: 12 }}
                  >
                    <span className="status-dot" />
                    {detail.valid ? "已启用" : "已禁用"}
                  </span>
                )}
              </h3>
              <button className="modal-close" onClick={closeDetail}>
                ×
              </button>
            </div>

            <div className="modal-body">
              {detailLoading ? (
                <p className="hint">加载中…</p>
              ) : !detail ? (
                <p className="hint">加载失败。</p>
              ) : editMode ? (
                <div>
                  <p className="hint" style={{ marginBottom: 6 }}>
                    编辑 SKILL.md（含 frontmatter，需保留 <span className="mono">description</span>）
                  </p>
                  <textarea
                    className="form-input"
                    style={{
                      width: "100%",
                      minHeight: 320,
                      fontFamily: "monospace",
                      fontSize: 12,
                      lineHeight: 1.5,
                      resize: "vertical",
                    }}
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    spellCheck={false}
                  />
                </div>
              ) : (
                <div>
                  <div style={{ marginBottom: 10, fontSize: 13 }}>
                    <b>描述：</b>
                    {detail.description || "—"}
                  </div>
                  {detail.error && (
                    <div
                      style={{
                        marginBottom: 10,
                        padding: 8,
                        background: "#fef2f2",
                        border: "1px solid #fecaca",
                        borderRadius: 6,
                        fontSize: 12,
                        color: "#b91c1c",
                      }}
                    >
                      ⚠️ {detail.error}
                    </div>
                  )}
                  <p className="hint" style={{ margin: "0 0 6px" }}>
                    SKILL.md 原文
                  </p>
                  <pre
                    style={{
                      maxHeight: 360,
                      overflow: "auto",
                      whiteSpace: "pre-wrap",
                      fontSize: 12,
                      lineHeight: 1.5,
                      background: "#f8fafc",
                      padding: 12,
                      borderRadius: 8,
                      margin: 0,
                    }}
                  >
                    {detail.raw || detail.body || "（空）"}
                  </pre>
                  <p
                    className="hint"
                    style={{ marginTop: 8, fontSize: 11, wordBreak: "break-all" }}
                  >
                    路径：<span className="mono">{detail.source_path}</span>
                  </p>
                </div>
              )}
            </div>

            <div className="modal-footer">
              {editMode ? (
                <>
                  <button
                    className="btn btn-outline"
                    onClick={cancelEdit}
                    disabled={saving}
                  >
                    取消
                  </button>
                  <button
                    className="btn btn-primary"
                    onClick={saveEdit}
                    disabled={saving || !editContent.trim()}
                  >
                    {saving ? "保存中…" : "保存"}
                  </button>
                </>
              ) : (
                <>
                  <button className="btn btn-outline" onClick={closeDetail}>
                    关闭
                  </button>
                  <label className="btn btn-outline" style={{ position: "relative", cursor: "pointer" }}>
                    更新文件
                    <input
                      type="file"
                      webkitdirectory=""
                      directory=""
                      style={{ display: "none" }}
                      onChange={(e) => {
                        startUpdateFiles(detail?.name, e.target.files);
                        e.target.value = "";
                      }}
                    />
                  </label>
                  <button
                    className="btn btn-primary"
                    onClick={startEdit}
                    disabled={!detail}
                  >
                    编辑
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ---- Delete confirmation modal ---- */}
      {deleteConfirm && (
        <div className="modal-mask show" onClick={() => setDeleteConfirm(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 400 }}>
            <div className="modal-header">
              <h3>确认删除</h3>
              <button className="modal-close" onClick={() => setDeleteConfirm(null)}>×</button>
            </div>
            <div className="modal-body">
              <p>确定要永久删除技能「<b>{deleteConfirm}</b>」及其所有文件吗？此操作不可恢复。</p>
            </div>
            <div className="modal-footer">
              <button className="btn btn-outline" onClick={() => setDeleteConfirm(null)}>取消</button>
              <button className="btn btn-primary" style={{ background: '#ef4444', borderColor: '#ef4444' }} onClick={confirmDelete}>确认删除</button>
            </div>
          </div>
        </div>
      )}
      {/* ---- Update Files confirmation modal ---- */}
      {updateRequest && (
        <div className="modal-mask show" onClick={() => setUpdateRequest(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 400 }}>
            <div className="modal-header">
              <h3>确认更新文件</h3>
              <button className="modal-close" onClick={() => setUpdateRequest(null)}>×</button>
            </div>
            <div className="modal-body">
              <p>将使用上传目录「<b>{updateRequest.folderName}</b>」更新技能「<b>{updateRequest.targetName}</b>」的文件（共 <b>{updateRequest.files.length}</b> 个），保留目录结构。如果目录名或 SKILL.md 中 name 与当前技能名不一致，将无法更新。</p>
            </div>
            <div className="modal-footer">
              <button className="btn btn-outline" onClick={() => setUpdateRequest(null)}>取消</button>
              <button className="btn btn-primary" onClick={confirmUpdateFiles} disabled={updatingFiles}>
                {updatingFiles ? "更新中…" : "确认更新"}
              </button>
            </div>
          </div>
        </div>
      )}



      {/* ---- Import Result Modal ---- */}
      {importResult && (
        <div className="modal-mask show" onClick={() => setImportResult(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 480 }}>
            <div className="modal-header">
              <h3>导入结果</h3>
              <button className="modal-close" onClick={() => setImportResult(null)}>x</button>
            </div>
            <div className="modal-body" style={{ maxHeight: 360, overflowY: 'auto' }}>
              {importResult.succeeded?.length > 0 && (
                <div style={{ marginBottom: 12 }}>
                  <p style={{ fontWeight: 600, color: '#16a34a' }}>✓ 成功导入 {importResult.succeeded.length} 个技能：</p>
                  {importResult.succeeded.map(s => (
                    <p key={s.name} style={{ margin: '4px 0 4px 16px', fontSize: 13 }}>{s.name}</p>
                  ))}
                </div>
              )}
              {(() => {
                const duplicates = (importResult.skipped || []).filter(s => s.error?.includes('已存在'));
                const failures = (importResult.skipped || []).filter(s => !s.error?.includes('已存在'));
                return (
                  <>
                    {duplicates.length > 0 && (
                      <div style={{ marginBottom: 12 }}>
                        <p style={{ fontWeight: 600, color: '#d97706' }}>⏭ 重复跳过 {duplicates.length} 个：</p>
                        {duplicates.map(s => (
                          <p key={s.name} style={{ margin: '4px 0 4px 16px', fontSize: 13 }}>• {s.name}（已存在）</p>
                        ))}
                      </div>
                    )}
                    {failures.length > 0 && (
                      <div>
                        <p style={{ fontWeight: 600, color: '#dc2626' }}>✗ 导入失败 {failures.length} 个：</p>
                        {failures.map(s => (
                          <p key={s.name} style={{ margin: '4px 0 4px 16px', fontSize: 13 }}>• <b>{s.name}</b>：{s.error}</p>
                        ))}
                      </div>
                    )}
                    {importResult.skipped?.length === 0 && importResult.succeeded?.length === 0 && (
                      <p style={{ color: 'var(--muted)' }}>没有需要导入的技能。</p>
                    )}
                  </>
                );
              })()}
            </div>
            <div className="modal-footer">
              <button className="btn btn-primary" onClick={() => setImportResult(null)}>确定</button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
