import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../../../../api.js";
import { regressionApi } from "../../../../api/regression.js";
import { useToast } from "../../../../components/Toast.jsx";
import { useProject } from "../../../../context/ProjectContext.jsx";
import RegressionPageShell from "../shared/RegressionPageShell.jsx";
import RegressionTrendPanel from "./RegressionTrendPanel.jsx";

export default function RegressionOverviewPage() {
  const { projectId } = useProject();
  const toast = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!projectId) return undefined;
    const controller = new AbortController();
    setLoading(true);
    regressionApi.overview(projectId, { signal: controller.signal })
      .then((result) => setData(result))
      .catch((error) => {
        if (error?.name !== "AbortError") {
          toast.show(error instanceof ApiError ? error.message : "加载失败");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [projectId, toast]);

  const stats = useMemo(() => data
    ? [
        { label: "回归环境数", value: data.statistics.total_environments },
        { label: "启用回归数据数", value: data.statistics.enabled_data },
        { label: "回归数据总数", value: data.statistics.total_data },
        { label: "回归任务数", value: data.statistics.total_tasks, sub: `通过 ${data.statistics.passed_tasks}` },
      ]
    : [
        { label: "回归环境数", value: loading ? "..." : 0 },
        { label: "启用回归数据数", value: loading ? "..." : 0 },
        { label: "回归数据总数", value: loading ? "..." : 0 },
        { label: "回归任务数", value: loading ? "..." : 0 },
      ], [data, loading]);

  const failureTypes = Object.entries(data?.failure_distribution || {});

  return (
    <RegressionPageShell
      title="回归概览"
      description="百工回归测试：环境 / 数据 / 任务 / 报告全链路（任务由后台 Worker 执行）"
      stats={stats}
      actions={(
        <>
          <Link className="btn btn-primary" to="/workspace/regression/environments">环境管理</Link>
          <Link className="btn" to="/workspace/regression/data">数据管理</Link>
          <Link className="btn" to="/workspace/regression/tasks">任务管理</Link>
          <Link className="btn" to="/workspace/regression/operations">回归运维</Link>
        </>
      )}
    >
      <div className="automation-card">
        <p>请先维护<b>回归环境</b>，再录入<b>回归数据</b>并执行单条调试；可创建<b>回归任务</b>由 Worker 并发执行，任务结束后自动生成<b>回归报告</b>。</p>
      </div>

      <RegressionTrendPanel trend={data?.trend || []} />

      {failureTypes.length > 0 && (
        <div className="automation-card">
          <div className="automation-page-header"><div><h3>失败分类分布（近 7 天）</h3></div></div>
          <div className="regression-failure-list">
            {failureTypes.map(([type, count]) => (
              <span key={type} className="regression-failure-tag"><b>{type}</b> × {count}</span>
            ))}
          </div>
        </div>
      )}
    </RegressionPageShell>
  );
}
