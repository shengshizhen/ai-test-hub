import { useState, useEffect, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useProject } from "../context/ProjectContext.jsx";
import Breadcrumb from "../components/Breadcrumb";
import WorkflowDAG from "../components/WorkflowDAG";

export default function PipelineDetailPage() {
  const { id } = useParams();
  const { projectId } = useProject();
  const navigate = useNavigate();
  const [pipeline, setPipeline] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [running, setRunning] = useState(false);

  const fetchPipeline = useCallback(async () => {
    if (!projectId || !id) return;
    setLoading(true);
    setError(null);
    try {
      const pl = await api.getPipeline(projectId, Number(id));
      setPipeline(pl);
    } catch (e) {
      setError(e.message || "加载失败");
    } finally {
      setLoading(false);
    }
  }, [projectId, id]);

  useEffect(() => {
    fetchPipeline();
  }, [fetchPipeline]);

  const rawNodes = pipeline?.graph?.nodes || [];
  const nodes = (() => {
    const hasStart = rawNodes.some((n) => n.type === "start" || n.id === "start");
    const hasEnd = rawNodes.some((n) => n.type === "end" || n.id === "end");
    let list = rawNodes;
    if (!hasStart) {
      list = [{
        id: "start", type: "start", x: 40, y: 200,
        data: { skill: "", label: "Start", description: "", timeout_minutes: null, variables: [] },
      }, ...list];
    }
    if (!hasEnd) {
      list = [...list, {
        id: "end", type: "end", x: 800, y: 200,
        data: { skill: "", label: "End", description: "", timeout_minutes: null },
      }];
    }
    return list;
  })();
  const edges = normalizeEdges(pipeline?.graph?.edges || []);

  async function handleRun() {
    setRunning(true);
    try {
      const result = await api.triggerRun(projectId, { pipeline_id: pipeline.id });
      navigate(`/pipelines/${pipeline.id}/runs/${result.run_id}`);
    } catch (e) {
      alert(e.message || "启动运行失败");
      setRunning(false);
    }
  }

  function normalizeEdges(rawEdges) {
    return rawEdges.map((e) => ({
      id: e.id || `${e.source || e[0]}-${e.target || e[1]}`,
      source: e.source ?? e[0],
      target: e.target ?? e[1],
    }));
  }

  if (loading) {
    return (
      <div className="content">
        <div className="page">
          <div className="hint">加载中...</div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="content">
        <div className="page">
          <div className="inline-error">{error}</div>
        </div>
      </div>
    );
  }

  if (!pipeline) {
    return (
      <div className="content">
        <div className="page">
          <div className="hint">流水线不存在</div>
        </div>
      </div>
    );
  }

  return (
    <div className="content">
      <div className="page">
        <Breadcrumb
          items={[
            { label: "首页", path: "/projects" },
            { label: "流程编排", path: "/pipelines" },
            { label: pipeline.name || `流水线 #${pipeline.id}` },
          ]}
        />

        {/* Top row */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginTop: 12,
            marginBottom: 16,
          }}
        >
          <h2 style={{ margin: 0 }}>
            🔀 {pipeline.name} ({nodes.length}节点)
          </h2>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              className="btn btn-outline"
              onClick={() => navigate("/pipelines")}
            >
              ← 返回列表
            </button>
            <button
              className="btn btn-primary"
              onClick={() => navigate(`/pipelines/${pipeline.id}/edit`)}
            >
              ✏ 编辑
            </button>
            <button
              className="btn btn-primary"
              onClick={handleRun}
              disabled={running}
              style={{ background: "var(--success, #22c55e)" }}
            >
              {running ? "启动中..." : "▶ 运行"}
            </button>
          </div>
        </div>

        {/* Read-only DAG */}
        <div style={{ height: 400, marginBottom: 16 }}>
          <WorkflowDAG
            nodes={nodes}
            edges={edges}
            readOnly={true}
            emptyText="暂无节点"
          />
        </div>

        {/* Metadata */}
        <div style={{ color: "var(--muted)", fontSize: 13 }}>
          节点数：{nodes.length} &nbsp;|&nbsp; 连线数：{edges.length}
          {pipeline.pipeline_type && (
            <>
              {" "}|&nbsp; 类型：{pipeline.pipeline_type}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
