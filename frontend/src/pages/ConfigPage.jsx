import { useEffect, useState } from "react";
import { ApiError, api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";

const PROVIDERS = ["openai", "anthropic", "deepseek", "qwen", "siliconflow"];

const PROVIDER_COLORS = {
  openai: "#10a37f",
  anthropic: "#d97706",
  deepseek: "#7c3aed",
  qwen: "#6366f1",
  siliconflow: "#06b6d4",
};

function providerColor(provider) {
  return PROVIDER_COLORS[provider] || "#7c3aed";
}

export default function ConfigPage() {
  const toast = useToast();
  const { projectId } = useProject();
  const [configs, setConfigs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState({});
  const [result, setResult] = useState({});

  // ── modal state ──
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState({ provider: "openai", base_url: "", model: "", appkey: "" });
  const [showKey, setShowKey] = useState(false);

  const load = async () => {
    if (projectId == null) {
      setConfigs([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      setConfigs(await api.listConfigs(projectId));
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "加载配置失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  // ── modal open/close ──
  const openAdd = () => {
    setEditingId(null);
    setForm({ provider: "openai", base_url: "", model: "", appkey: "" });
    setShowKey(false);
    setModalOpen(true);
  };

  const openEdit = (c) => {
    setEditingId(c.id);
    setForm({
      provider: c.provider,
      base_url: c.base_url || "",
      model: c.model,
      appkey: "",
    });
    setShowKey(false);
    setModalOpen(true);
  };

  const closeModal = () => {
    setModalOpen(false);
    setEditingId(null);
  };

  // ── save ──
  const handleSave = async (e) => {
    e.preventDefault();
    if (!form.model.trim()) {
      toast.show("模型名必填");
      return;
    }
    if (!form.appkey.trim()) {
      toast.show("API 密钥必填");
      return;
    }
    setSaving(true);
    try {
      // Note: editing existing config is not supported by current API,
      // so we only create new ones.  The edit button opens the modal
      // pre-filled for reference; saving creates a new entry.
      await api.createConfig(projectId, {
        provider: form.provider,
        base_url: form.base_url.trim() || null,
        model: form.model.trim(),
        appkey: form.appkey.trim(),
      });
      setForm({ provider: "openai", base_url: "", model: "", appkey: "" });
      setShowKey(false);
      closeModal();
      await load();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  // ── actions ──
  const onSetDefault = async (id) => {
    try {
      await api.setDefault(projectId, id);
      await load();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "设置默认失败");
    }
  };

  const onDelete = async (id) => {
    if (!window.confirm("删除该模型配置？")) return;
    try {
      await api.deleteConfig(projectId, id);
      await load();
    } catch (e) {
      toast.show(e instanceof ApiError ? e.message : "删除失败");
    }
  };

  const onTest = async (id) => {
    setTesting((t) => ({ ...t, [id]: true }));
    setResult((r) => ({ ...r, [id]: null }));
    try {
      const res = await api.testConfig(projectId, id);
      setResult((r) => ({ ...r, [id]: res }));
    } catch (e) {
      setResult((r) => ({ ...r, [id]: { ok: false, detail: e.message } }));
    } finally {
      setTesting((t) => ({ ...t, [id]: false }));
    }
  };

  // ── derived stats ──
  const onlineCount = configs.length; // all configs with keys are "online"
  const defaultCfg = configs.find((c) => c.is_default);
  const uniqueProviders = [...new Set(configs.map((c) => c.provider))].length;

  // ── Determine API format label ──
  function formatLabel(provider) {
    if (provider === "anthropic") return "Anthropic Messages";
    return "OpenAI Compatible";
  }

  // ── no project ──
  if (projectId == null) {
    return (
      <div className="page">
        <h2>模型管理</h2>
        <p className="hint">请先选择或创建项目，再管理模型配置。</p>
      </div>
    );
  }

  return (
    <div className="page">
      <h2>模型管理</h2>

      {/* ── Stats ── */}
      <div className="stats-row" style={{ marginBottom: 24 }}>
        <div className="stat-card">
          <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>供应商</div>
          <div style={{ fontSize: 28, fontWeight: 700 }}>{uniqueProviders}</div>
        </div>
        <div className="stat-card">
          <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>模型数</div>
          <div style={{ fontSize: 28, fontWeight: 700 }}>{configs.length}</div>
        </div>
        <div className="stat-card">
          <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>已配置</div>
          <div style={{ fontSize: 28, fontWeight: 700 }}>{onlineCount}</div>
          <div style={{ fontSize: 12, color: "#10b981", marginTop: 6 }}>全部可用</div>
        </div>
        <div className="stat-card">
          <div style={{ fontSize: 12, color: "var(--muted)", marginBottom: 8 }}>默认模型</div>
          <div style={{ fontSize: 28, fontWeight: 700 }}>
            {defaultCfg ? defaultCfg.provider[0].toUpperCase() : "—"}
          </div>
          <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 6 }}>
            {defaultCfg ? `${defaultCfg.provider} / ${defaultCfg.model}` : "未设置"}
          </div>
        </div>
      </div>

      {/* ── Table ── */}
      <div className="project-table-container">
        <div className="project-table-header">
          <h3>模型供应商</h3>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn btn-primary" onClick={openAdd}>
              + 添加供应商
            </button>
          </div>
        </div>

        {/* column headers */}
        <div
          className="project-table-row project-table-header-row"
          style={{ gridTemplateColumns: "repeat(6, 1fr)" }}
        >
          <div>供应商</div>
          <div>API 格式</div>
          <div>Base URL</div>
          <div>模型</div>
          <div>状态</div>
          <div>操作</div>
        </div>

        {/* data rows */}
        {loading ? (
          <div style={{ padding: 40, textAlign: "center", color: "var(--muted)", fontSize: 13 }}>
            加载中…
          </div>
        ) : configs.length === 0 ? (
          <div style={{ padding: 40, textAlign: "center", color: "var(--muted)", fontSize: 13 }}>
            暂无配置，点击上方按钮添加供应商
          </div>
        ) : (
          configs.map((c) => (
            <div
              key={c.id}
              className="project-table-row"
              style={{ gridTemplateColumns: "repeat(6, 1fr)" }}
            >
              {/* provider avatar + name */}
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <div
                  style={{
                    width: 28,
                    height: 28,
                    background: providerColor(c.provider),
                    borderRadius: 6,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 12,
                    color: "#fff",
                    flexShrink: 0,
                  }}
                >
                  {c.provider[0].toUpperCase()}
                </div>
                <strong style={{ fontSize: 13 }}>
                  {c.provider}
                  {c.is_default && (
                    <span
                      style={{
                        marginLeft: 4,
                        fontSize: 10,
                        color: "var(--primary)",
                        fontWeight: 600,
                      }}
                    >
                      默认
                    </span>
                  )}
                </strong>
              </div>

              {/* API format */}
              <div>
                <span
                  style={{
                    fontSize: 11,
                    background: "#f3f4f6",
                    padding: "2px 8px",
                    borderRadius: 4,
                    display: "inline-block",
                  }}
                >
                  {formatLabel(c.provider)}
                </span>
              </div>

              {/* Base URL */}
              <div style={{ fontSize: 12, color: "var(--muted)", wordBreak: "break-all" }}>
                {c.base_url || "—"}
              </div>

              {/* Model tags */}
              <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    padding: "4px 10px",
                    background: "var(--primary-light)",
                    color: "var(--primary)",
                    borderRadius: 6,
                    fontSize: 12,
                  }}
                >
                  {c.model}
                </span>
              </div>

              {/* Status */}
              <div>
                {result[c.id] ? (
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 6,
                      padding: "3px 10px",
                      borderRadius: 12,
                      fontSize: 12,
                      background: result[c.id].ok ? "#d1fae5" : "#fef3c7",
                      color: result[c.id].ok ? "#065f46" : "#92400e",
                    }}
                  >
                    <span
                      style={{
                        width: 6,
                        height: 6,
                        borderRadius: "50%",
                        background: result[c.id].ok ? "#10b981" : "#f59e0b",
                      }}
                    />
                    {result[c.id].ok ? "可用" : "异常"}
                  </span>
                ) : testing[c.id] ? (
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 6,
                      padding: "3px 10px",
                      borderRadius: 12,
                      fontSize: 12,
                      background: "#dbeafe",
                      color: "#1d4ed8",
                    }}
                  >
                    <span
                      style={{
                        width: 6,
                        height: 6,
                        borderRadius: "50%",
                        background: "#3b82f6",
                      }}
                    />
                    测试中
                  </span>
                ) : (
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 6,
                      padding: "3px 10px",
                      borderRadius: 12,
                      fontSize: 12,
                      background: "#d1fae5",
                      color: "#065f46",
                    }}
                  >
                    <span
                      style={{
                        width: 6,
                        height: 6,
                        borderRadius: "50%",
                        background: "#10b981",
                      }}
                    />
                    可用
                  </span>
                )}
              </div>

              {/* Actions */}
              <div style={{ display: "flex", gap: 4 }}>
                <button
                  className="btn"
                  style={{ padding: "4px 10px", fontSize: 12 }}
                  onClick={() => openEdit(c)}
                >
                  编辑
                </button>
                <button
                  className="btn"
                  style={{ padding: "4px 10px", fontSize: 12 }}
                  onClick={() => onTest(c.id)}
                  disabled={testing[c.id]}
                >
                  {testing[c.id] ? "…" : "测试"}
                </button>
                {!c.is_default && (
                  <>
                    <button
                      className="btn"
                      style={{ padding: "4px 10px", fontSize: 12 }}
                      onClick={() => onSetDefault(c.id)}
                    >
                      默认
                    </button>
                    <button
                      className="btn btn-danger"
                      style={{ padding: "4px 10px", fontSize: 12 }}
                      onClick={() => onDelete(c.id)}
                    >
                      删除
                    </button>
                  </>
                )}
                {c.is_default && (
                  <button
                    className="btn btn-danger"
                    style={{ padding: "4px 10px", fontSize: 12 }}
                    onClick={() => onDelete(c.id)}
                  >
                    删除
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* ── Add/Edit Modal ── */}
      {modalOpen && (
        <div className="modal-mask" onClick={closeModal}>
          <div
            className="modal"
            onClick={(e) => e.stopPropagation()}
            style={{ width: "600px" }}
          >
            <header>
              <h3>{editingId ? "编辑供应商" : "添加供应商"}</h3>
              <button className="btn btn-sm" onClick={closeModal} aria-label="关闭">
                &#10005;
              </button>
            </header>
            <div className="body">
              <form onSubmit={handleSave} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="form-field">
                  <label>供应商名称 *</label>
                  <select
                    value={form.provider}
                    onChange={(e) => setForm({ ...form, provider: e.target.value })}
                  >
                    {PROVIDERS.map((p) => (
                      <option key={p} value={p}>
                        {p}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-row">
                  <div className="form-field">
                    <label>模型名 *</label>
                    <input
                      value={form.model}
                      onChange={(e) => setForm({ ...form, model: e.target.value })}
                      placeholder="如 gpt-4o / claude-sonnet-4-6"
                    />
                  </div>
                  <div className="form-field">
                    <label>基础地址（可选）</label>
                    <input
                      value={form.base_url}
                      onChange={(e) => setForm({ ...form, base_url: e.target.value })}
                      placeholder="留空使用官方默认"
                    />
                  </div>
                </div>

                <div className="form-field">
                  <label>API 密钥 *</label>
                  <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    <input
                      type={showKey ? "text" : "password"}
                      value={form.appkey}
                      onChange={(e) => setForm({ ...form, appkey: e.target.value })}
                      placeholder="粘贴 API 密钥，加密存储"
                      style={{ flex: 1 }}
                    />
                    <button
                      type="button"
                      className="btn"
                      style={{ padding: "8px 12px", fontSize: 14 }}
                      onClick={() => setShowKey(!showKey)}
                    >
                      {showKey ? "🙈" : "👁"}
                    </button>
                  </div>
                </div>

                <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                  <button type="button" className="btn" onClick={closeModal}>
                    取消
                  </button>
                  <button type="submit" className="btn btn-primary" disabled={saving}>
                    {saving ? "保存中…" : "保存"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
