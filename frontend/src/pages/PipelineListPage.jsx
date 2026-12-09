import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useProject } from "../context/ProjectContext.jsx";
import Breadcrumb from "../components/Breadcrumb";

export default function PipelineListPage() {
  const { projectId } = useProject();
  const navigate = useNavigate();
  const [pipelines, setPipelines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [creating, setCreating] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  const fetchPipelines = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const list = await api.listPipelines(projectId);
      setPipelines(list);
    } catch (e) {
      setError(e.message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchPipelines();
  }, [fetchPipelines]);

  // Stats
  function countRealNodes(p) {
    if (p.node_count !== undefined) return p.node_count;
    const nodes = p.graph?.nodes || p.nodes || [];
    return Array.isArray(nodes) ? nodes.filter((n) => n.type !== "start" && n.type !== "end").length : 0;
  }
  const totalNodes = pipelines.reduce((s, p) => s + countRealNodes(p), 0);
  const totalEdges = pipelines.reduce((s, p) => {
    const edges = p.graph?.edges || p.edges;
    return s + (Array.isArray(edges) ? edges.length : 0);
  }, 0);

  function formatDate(d) {
    if (!d) return "";
    const dt = new Date(d);
    return dt.toLocaleDateString("zh-CN", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    });
  }

  function getNodeCount(p) {
    // 优先使用后端返回的 node_count（已排除 start/end 节点）
    if (p.node_count !== undefined) return p.node_count;
    const nodes = p.graph?.nodes || p.nodes || [];
    return Array.isArray(nodes) ? nodes.filter((n) => n.type !== "start" && n.type !== "end").length : 0;
  }

  function openModal() {
    setNewName("");
    setNewDesc("");
    setShowModal(true);
  }

  function closeModal() {
    setShowModal(false);
  }

  async function handleCreate() {
    const name = newName.trim();
    if (!name) return;
    if (!projectId) return;
    setCreating(true);
    try {
      const result = await api.createPipeline(projectId, {
        name,
        pipeline_type: null,
        graph: { nodes: [], edges: [] },
      });
      closeModal();
      setPipelines((prev) => [result, ...prev]);
    } catch (e) {
      alert(e.message || "创建失败");
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(pipeline) {
    if (!window.confirm(`确定删除模版「${pipeline.name}」？此操作不可撤销。`)) return;
    if (!projectId) return;
    setDeletingId(pipeline.id);
    try {
      await api.deletePipeline(projectId, pipeline.id);
      setPipelines((prev) => prev.filter((p) => p.id !== pipeline.id));
    } catch (e) {
      alert(e.message || "删除失败");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="content">
      <div className="page">
        <Breadcrumb
          items={[
            { label: "首页", path: "/projects" },
            { label: "流程编排" },
          ]}
        />

        {/* Title row */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginTop: 12,
            marginBottom: 16,
          }}
        >
          <h2 style={{ margin: 0 }}>流程编排</h2>
          <button className="btn btn-primary" onClick={openModal}>
            + 新建模版
          </button>
        </div>

        {/* Stats */}
        <div className="stats-row">
          <div className="stat-card">
            <div className="label">模版总数</div>
            <div className="value">{pipelines.length}</div>
          </div>
          <div className="stat-card">
            <div className="label">总节点数</div>
            <div className="value">{totalNodes}</div>
          </div>
          <div className="stat-card">
            <div className="label">总连线数</div>
            <div className="value">{totalEdges}</div>
          </div>
        </div>

        {/* Loading / Error */}
        {loading && <div className="hint">加载中...</div>}
        {error && <div className="inline-error">{error}</div>}

        {/* Table */}
        {!loading && !error && (
          <div className="project-table-container">
            <div className="project-table-row header-row" style={{ gridTemplateColumns: "1.2fr 1fr 80px 100px 160px" }}>
              <div>模版名称</div>
              <div>描述</div>
              <div>节点数</div>
              <div>创建时间</div>
              <div>操作</div>
            </div>
            {pipelines.length === 0 ? (
              <div className="empty">
                <div className="icon">🔀</div>
                <h3>暂无模版</h3>
              </div>
            ) : (
              pipelines.map((p) => (
                <div
                  key={p.id}
                  className="project-table-row"
                  style={{ gridTemplateColumns: "1.2fr 1fr 80px 100px 160px", cursor: "pointer" }}
                  onClick={() => navigate(`/pipelines/${p.id}/edit`)}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <span style={{ fontSize: 18 }}>🔀</span>
                    <strong>{p.name}</strong>
                  </div>
                  <div style={{ color: "var(--muted)", fontSize: 12 }}>—</div>
                  <div>{getNodeCount(p)}</div>
                  <div style={{ color: "var(--muted)", fontSize: 12 }}>
                    {formatDate(p.updated_at)}
                  </div>
                  <div>
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={(e) => {
                        e.stopPropagation();
                        navigate(`/pipelines/${p.id}/edit`);
                      }}
                    >
                      ✏ 编辑
                    </button>{" "}
                    <button
                      className="btn btn-danger btn-sm"
                      disabled={deletingId === p.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(p);
                      }}
                    >
                      {deletingId === p.id ? "删除中…" : "删除"}
                    </button>{" "}
                    <button
                      className="btn btn-sm btn-outline"
                      onClick={(e) => {
                        e.stopPropagation();
                        navigate(`/pipelines/${p.id}`);
                      }}
                    >
                      查看
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* Create modal */}
      {showModal && (
        <div className="modal-mask show" onClick={closeModal}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>新建模版</h3>
              <button className="modal-close" onClick={closeModal}>
                ×
              </button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label>
                  模版名称 <span className="required">*</span>
                </label>
                <input
                  className="form-input"
                  placeholder="输入模版名称"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleCreate();
                  }}
                />
              </div>
              <div className="form-group">
                <label>描述</label>
                <input
                  className="form-input"
                  placeholder="模版描述（可选）"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleCreate();
                  }}
                />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-outline" onClick={closeModal}>
                取消
              </button>
              <button
                className="btn btn-primary"
                onClick={handleCreate}
                disabled={creating || !newName.trim()}
              >
                {creating ? "创建中..." : "创建"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
