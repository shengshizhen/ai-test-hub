import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, api, requirementsApi } from "../api.js";
import Breadcrumb from "../components/Breadcrumb.jsx";
import { useToast } from "../components/Toast.jsx";

export default function RequirementWorkflowBindingPage() {
  return <SingleWorkflowBinding />;
}

function SingleWorkflowBinding() {
  const { pid, rid } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [requirement, setRequirement] = useState(null);
  const [pipelines, setPipelines] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([requirementsApi.get(pid, rid), api.listPipelines(pid)])
      .then(([req, items]) => {
        setRequirement(req);
        setPipelines(items);
        setSelectedId(req.pipeline_id);
      })
      .catch((error) => toast.show(error instanceof ApiError ? error.message : "加载工作流绑定失败"))
      .finally(() => setLoading(false));
  }, [pid, rid, toast]);

  const save = async () => {
    if (!selectedId) return;
    setSaving(true);
    try {
      const updated = await requirementsApi.bindPipeline(pid, rid, selectedId);
      setRequirement(updated);
      toast.show("工作流绑定已保存");
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "保存绑定失败");
    } finally {
      setSaving(false);
    }
  };

  const enter = async () => {
    setSaving(true);
    try {
      if (selectedId !== requirement?.pipeline_id) {
        await requirementsApi.bindPipeline(pid, rid, selectedId);
      }
      const result = await requirementsApi.createWorkflowRun(pid, rid);
      navigate(`/projects/${pid}/requirements/${rid}/workflow-runs/${result.run_id}`);
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "启动工作流失败");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="page"><p className="hint">加载中…</p></div>;
  return (
    <div className="page">
      <Breadcrumb items={[
        { label: "需求管理", path: `/projects/${pid}/requirements` },
        { label: requirement?.title || `需求 ${rid}` },
        { label: "工作流绑定" },
      ]} />
      <div className="workflow-binding-heading">
        <div>
          <h2>绑定工作流</h2>
          <p className="hint">每个需求绑定一条完整工作流，执行时按节点顺序审核和传递报告。</p>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={() => navigate(`/projects/${pid}/requirements`)}>返回需求列表</button>
          <button className="btn" disabled={!selectedId || saving} onClick={save}>保存绑定</button>
          <button className="btn btn-primary" disabled={!selectedId || saving} onClick={enter}>进入工作流</button>
        </div>
      </div>
      <div className="project-table-container">
        <div className="project-table-header"><h3>项目工作流</h3></div>
        {pipelines.length === 0 ? (
          <div className="empty-state"><p>项目中还没有可绑定的工作流。</p></div>
        ) : (
          <div className="workflow-binding-list">
            {pipelines.map((pipeline) => (
              <label className={`workflow-binding-row ${selectedId === pipeline.id ? "is-selected" : ""}`} key={pipeline.id}>
                <input
                  type="radio"
                  name="bound-workflow"
                  checked={selectedId === pipeline.id}
                  onChange={() => setSelectedId(pipeline.id)}
                />
                <div>
                  <strong>{pipeline.name}</strong>
                  <span>{pipeline.node_count || 0} 个节点</span>
                  <span className="workflow-binding-node-names">
                    节点：{pipeline.node_names?.length ? pipeline.node_names.join(" → ") : "开始 → 结束"}
                  </span>
                </div>
                {requirement?.pipeline_id === pipeline.id && <span className="workflow-current-binding">当前绑定</span>}
              </label>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
