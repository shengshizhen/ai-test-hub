import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useProject } from "../context/ProjectContext.jsx";

// TeamCycle 无可见项目时阻断项目级页面，并允许重新同步只读项目列表。
export default function EmptyProjectGuide({ error = null }) {
  const { projects, refresh } = useProject();
  const navigate = useNavigate();
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState("");
  const visibleError =
    syncError || (error ? "TeamCycle 项目同步失败，请稍后重试" : "");

  async function retrySync() {
    setSyncing(true);
    setSyncError("");
    try {
      await refresh();
    } catch {
      setSyncError("TeamCycle 项目同步失败，请稍后重试");
    } finally {
      setSyncing(false);
    }
  }

  return (
    <div className="page" style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "60vh" }}>
      <div className="card" style={{ maxWidth: 460, width: "100%" }}>
        {visibleError && (
          <div className="retry-state" role="alert">
            <span>{visibleError}</span>
          </div>
        )}
        {projects.length > 0 ? (
          <>
            <h2 style={{ marginTop: 0 }}>请选择 TeamCycle 项目</h2>
            <p className="hint" style={{ marginTop: -4, marginBottom: 16 }}>
              此页面需要当前项目。请先从项目列表选择一个您有权访问的项目。
            </p>
            <div className="toolbar">
              {visibleError && (
                <button
                  type="button"
                  className="btn"
                  disabled={syncing}
                  onClick={retrySync}
                >
                  {syncing ? "同步中…" : "重新同步"}
                </button>
              )}
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => navigate("/projects")}
              >
                前往项目列表
              </button>
            </div>
          </>
        ) : (
          <>
            <h2 style={{ marginTop: 0 }}>暂无可见的 TeamCycle 项目</h2>
            <p className="hint" style={{ marginTop: -4, marginBottom: 16 }}>
              项目由 TeamCycle 统一管理。请确认当前账号已获得项目访问权限，然后重新同步。
            </p>
            <div className="toolbar">
              <button
                type="button"
                className="btn btn-primary"
                disabled={syncing}
                onClick={retrySync}
              >
                {syncing ? "同步中…" : "重新同步"}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
