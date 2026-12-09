import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api } from "../api.js";
import SearchBox from "../components/SearchBox.jsx";
import { useToast } from "../components/Toast.jsx";
import { useProject } from "../context/ProjectContext.jsx";

const EMPTY_VALUE = "—";

function gitStatusLabel(status) {
  if (status === "configured") return "Git 已配置";
  if (status === "unconfigured") return "Git 未配置";
  if (status === "error") return "Git 配置状态未知";
  return "Git 配置加载中…";
}

export default function ProjectsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { projects, projectId, setCurrent, refresh, loading, error } =
    useProject();
  const [searchQuery, setSearchQuery] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState("");
  const [gitDialogProject, setGitDialogProject] = useState(null);
  const [gitForm, setGitForm] = useState({
    repository_url: "",
    base_branch: "main",
  });
  const [gitLoading, setGitLoading] = useState(false);
  const [gitSaving, setGitSaving] = useState(false);
  const [gitError, setGitError] = useState("");
  const [gitLoadFailed, setGitLoadFailed] = useState(false);
  const [gitStatuses, setGitStatuses] = useState({});
  const [gitLoadedProjectId, setGitLoadedProjectId] = useState(null);
  const gitDialogTriggerRef = useRef(null);
  const gitDialogRef = useRef(null);
  const gitDialogRequestRef = useRef(0);
  const gitStatusRequestRef = useRef(0);
  const gitProjectRequestVersionsRef = useRef(new Map());
  const shouldRestoreGitFocusRef = useRef(false);
  const repositoryInputRef = useRef(null);

  const nextProjectGitRequest = (projectId) => {
    const next =
      (gitProjectRequestVersionsRef.current.get(projectId) || 0) + 1;
    gitProjectRequestVersionsRef.current.set(projectId, next);
    return next;
  };

  const isLatestProjectGitRequest = (projectId, requestId) =>
    gitProjectRequestVersionsRef.current.get(projectId) === requestId;

  const filteredProjects = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return projects;
    return projects.filter((project) =>
      [
        project.name,
        project.project_key,
        project.manager,
        project.create_name,
        project.business,
      ].some((value) => String(value || "").toLowerCase().includes(query))
    );
  }, [projects, searchQuery]);

  const refreshProjects = async () => {
    setRefreshing(true);
    setRefreshError("");
    try {
      await refresh();
    } catch {
      setRefreshError("项目刷新失败，请稍后重试");
    } finally {
      setRefreshing(false);
    }
  };

  const enterRequirements = (project) => {
    setCurrent(project.id);
    navigate(`/projects/${project.id}/requirements`);
  };

  const enterPipelines = (project) => {
    setCurrent(project.id);
    navigate("/pipelines");
  };

  const closeGitDialog = () => {
    if (gitLoading || gitSaving) return;
    gitDialogRequestRef.current += 1;
    shouldRestoreGitFocusRef.current = true;
    setGitDialogProject(null);
    setGitLoadedProjectId(null);
    setGitError("");
    setGitLoadFailed(false);
  };

  const loadGitConfig = async (project) => {
    const requestId = ++gitDialogRequestRef.current;
    const projectRequestId = nextProjectGitRequest(project.id);
    setGitLoading(true);
    setGitLoadedProjectId(null);
    setGitError("");
    setGitLoadFailed(false);
    try {
      const config = await api.getProjectGitConfig(project.id);
      if (
        requestId !== gitDialogRequestRef.current ||
        !isLatestProjectGitRequest(project.id, projectRequestId)
      ) {
        return;
      }
      setGitForm({
        repository_url: config.repository_url || "",
        base_branch: config.base_branch || "main",
      });
      setGitLoadedProjectId(project.id);
      setGitStatuses((current) => ({
        ...current,
        [project.id]: config.repository_url ? "configured" : "unconfigured",
      }));
    } catch (loadError) {
      const message =
        loadError instanceof ApiError
          ? loadError.message
          : "Git 配置加载失败，请稍后重试";
      if (
        requestId !== gitDialogRequestRef.current ||
        !isLatestProjectGitRequest(project.id, projectRequestId)
      ) {
        return;
      }
      setGitError(message);
      setGitLoadFailed(true);
      toast.show(message);
    } finally {
      if (
        requestId === gitDialogRequestRef.current &&
        isLatestProjectGitRequest(project.id, projectRequestId)
      ) {
        setGitLoading(false);
      }
    }
  };

  const openGitDialog = (project, trigger) => {
    gitDialogTriggerRef.current = trigger;
    setGitDialogProject(project);
    setGitLoadedProjectId(null);
    setGitForm({ repository_url: "", base_branch: "main" });
    setGitLoadFailed(false);
    void loadGitConfig(project);
  };

  const saveGitConfig = async (event) => {
    event.preventDefault();
    if (
      !gitDialogProject ||
      gitLoadedProjectId !== gitDialogProject.id ||
      gitLoading ||
      gitSaving
    ) {
      return;
    }

    const project = gitDialogProject;
    const config = {
      repository_url: gitForm.repository_url.trim(),
      base_branch: gitForm.base_branch.trim(),
    };
    setGitSaving(true);
    setGitError("");
    setGitLoadFailed(false);
    try {
      const updated = await api.updateProjectGitConfig(
        project.id,
        config,
      );
      nextProjectGitRequest(project.id);
      setGitStatuses((current) => ({
        ...current,
        [project.id]: updated.repository_url
          ? "configured"
          : "unconfigured",
      }));
      gitDialogRequestRef.current += 1;
      shouldRestoreGitFocusRef.current = true;
      setGitDialogProject(null);
      setGitLoadedProjectId(null);
      toast.show("项目 Git 配置已保存", { type: "success" });
    } catch (saveError) {
      const message =
        saveError instanceof ApiError
          ? saveError.message
          : "Git 配置保存失败，请稍后重试";
      setGitError(message);
      setGitLoadFailed(false);
      toast.show(message);
    } finally {
      setGitSaving(false);
    }
  };

  useEffect(() => {
    const requestId = ++gitStatusRequestRef.current;
    let active = true;
    const projectIds = new Set(projects.map((project) => project.id));
    setGitStatuses((current) => {
      const next = {};
      for (const project of projects) {
        next[project.id] = current[project.id] || "loading";
      }
      return next;
    });

    for (const project of projects) {
      const projectRequestId = nextProjectGitRequest(project.id);
      api.getProjectGitConfig(project.id)
        .then((config) => {
          if (
            !active ||
            requestId !== gitStatusRequestRef.current ||
            !isLatestProjectGitRequest(project.id, projectRequestId) ||
            !projectIds.has(project.id)
          ) {
            return;
          }
          setGitStatuses((current) => ({
            ...current,
            [project.id]: config.repository_url
              ? "configured"
              : "unconfigured",
          }));
        })
        .catch(() => {
          if (
            !active ||
            requestId !== gitStatusRequestRef.current ||
            !isLatestProjectGitRequest(project.id, projectRequestId) ||
            !projectIds.has(project.id)
          ) {
            return;
          }
          setGitStatuses((current) => ({
            ...current,
            [project.id]: "error",
          }));
        });
    }

    return () => {
      active = false;
    };
  }, [projects]);

  useEffect(() => {
    if (gitDialogProject) {
      gitDialogRef.current?.focus();
    } else if (shouldRestoreGitFocusRef.current) {
      shouldRestoreGitFocusRef.current = false;
      gitDialogTriggerRef.current?.focus();
    }
  }, [gitDialogProject]);

  useEffect(() => {
    if (gitDialogProject && !gitLoading && !gitError) {
      repositoryInputRef.current?.focus();
    }
  }, [gitDialogProject, gitError, gitLoading]);

  useEffect(() => {
    if (!gitDialogProject) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !gitLoading && !gitSaving) {
        closeGitDialog();
        return;
      }
      if (event.key !== "Tab") return;

      const focusable = Array.from(
        gitDialogRef.current?.querySelectorAll(
          'button:not(:disabled), input:not(:disabled), [tabindex]:not([tabindex="-1"])',
        ) || [],
      );
      if (focusable.length === 0) {
        event.preventDefault();
        gitDialogRef.current?.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (
        event.shiftKey &&
        (document.activeElement === first ||
          document.activeElement === gitDialogRef.current)
      ) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [gitDialogProject, gitLoading, gitSaving]);

  return (
    <div className="page">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <div>
          <h2 style={{ margin: 0 }}>TeamCycle 项目</h2>
          <p className="hint" style={{ marginTop: 4, marginBottom: 0 }}>
            项目信息由 TeamCycle 同步，本系统内仅供查看和工作流使用。
          </p>
        </div>
        <button className="btn" disabled={refreshing} onClick={refreshProjects}>
          {refreshing ? "刷新中…" : "刷新"}
        </button>
      </div>

      {(refreshError || (error && projects.length === 0)) && (
        <div className="retry-state" role="alert">
          <span>
            {refreshError ||
              (projects.length === 0
                ? "项目加载失败，请稍后重试"
                : "项目刷新失败，请稍后重试")}
          </span>
          <button className="btn" disabled={refreshing} onClick={refreshProjects}>
            重试
          </button>
        </div>
      )}

      <div style={{ marginBottom: 16 }}>
        <SearchBox
          placeholder="搜索项目名称、Key、负责人..."
          onSearch={setSearchQuery}
        />
      </div>

      {loading && projects.length === 0 ? (
        <p className="hint">加载中…</p>
      ) : error && projects.length === 0 ? null : projects.length === 0 ? (
        <div className="empty-state">
          <p>暂无可见的 TeamCycle 项目。</p>
        </div>
      ) : filteredProjects.length === 0 ? (
        <div className="empty-state">
          <p>没有符合搜索条件的项目。</p>
        </div>
      ) : (
        <div className="project-grid">
          {filteredProjects.map((project) => (
            <article className="project-card" key={project.id}>
              <div className="project-card-header">
                <div
                  className="proj-icon"
                  style={{ background: project.color || "var(--primary)" }}
                  aria-hidden="true"
                >
                  📁
                </div>
                <div style={{ minWidth: 0, flex: 1 }}>
                  <h3 className="project-card-name" style={{ margin: 0 }}>
                    {project.name}
                  </h3>
                  <div className="project-card-sub">
                    TeamCycle ID{" "}
                    <span className="mono">
                      {project.teamcycle_project_id ?? EMPTY_VALUE}
                    </span>
                    {projectId === project.id && (
                      <span className="badge badge-ok" style={{ marginLeft: 8 }}>
                        当前
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <dl className="teamcycle-metadata-grid">
                <div>
                  <dt>项目 Key</dt>
                  <dd className="mono">{project.project_key || EMPTY_VALUE}</dd>
                </div>
                <div>
                  <dt>负责人</dt>
                  <dd>{project.manager || EMPTY_VALUE}</dd>
                </div>
                <div>
                  <dt>创建人</dt>
                  <dd>{project.create_name || EMPTY_VALUE}</dd>
                </div>
                <div>
                  <dt>业务线</dt>
                  <dd>{project.business || EMPTY_VALUE}</dd>
                </div>
                <div className="teamcycle-metadata-wide">
                  <dt>创建时间</dt>
                  <dd>{project.create_time || EMPTY_VALUE}</dd>
                </div>
              </dl>

              <div className="project-git-config-state">
                <span
                  className={`badge ${
                    gitStatuses[project.id] === "configured"
                      ? "badge-ok"
                      : "badge-muted"
                  }`}
                >
                  {gitStatusLabel(gitStatuses[project.id])}
                </span>
              </div>

              <div className="project-card-actions">
                {projectId !== project.id && (
                  <button className="btn" onClick={() => setCurrent(project.id)}>
                    设为当前
                  </button>
                )}
                <button className="btn" onClick={() => enterPipelines(project)}>
                  工作流
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={Boolean(gitDialogProject)}
                  onClick={(event) =>
                    openGitDialog(project, event.currentTarget)
                  }
                >
                  配置 Git
                </button>
                <button
                  className="btn btn-primary"
                  onClick={() => enterRequirements(project)}
                >
                  进入需求
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {gitDialogProject && (
        <div
          className="modal-mask"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeGitDialog();
          }}
        >
          <form
            ref={gitDialogRef}
            className="modal project-git-config-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="project-git-config-title"
            aria-busy={gitLoading || gitSaving}
            tabIndex={-1}
            onSubmit={saveGitConfig}
          >
            <header className="modal-header">
              <div>
                <h3 id="project-git-config-title">配置项目 Git</h3>
                <p className="hint">{gitDialogProject.name}</p>
              </div>
              <button
                type="button"
                className="modal-close"
                aria-label="关闭"
                disabled={gitLoading || gitSaving}
                onClick={closeGitDialog}
              >
                ×
              </button>
            </header>

            <div className="modal-body">
              {gitLoading ? (
                <p className="hint" aria-live="polite">
                  正在加载项目 Git 配置…
                </p>
              ) : gitLoadFailed ? (
                <div className="retry-state" role="alert">
                  <span>{gitError}</span>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => loadGitConfig(gitDialogProject)}
                  >
                    重试
                  </button>
                </div>
              ) : (
                <>
                  {gitError && (
                    <div className="project-git-config-error" role="alert">
                      {gitError}
                    </div>
                  )}
                  <div className="form-group">
                    <label htmlFor="project-git-repository">
                      Git 仓库地址
                    </label>
                    <input
                      ref={repositoryInputRef}
                      id="project-git-repository"
                      className="form-input"
                      type="url"
                      inputMode="url"
                      autoComplete="url"
                      value={gitForm.repository_url}
                      disabled={gitSaving}
                      required
                      placeholder="https://git.example.com/team/repository.git"
                      onChange={(event) =>
                        setGitForm((current) => ({
                          ...current,
                          repository_url: event.target.value,
                        }))
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="project-git-base-branch">
                      基准分支
                    </label>
                    <input
                      id="project-git-base-branch"
                      className="form-input"
                      value={gitForm.base_branch}
                      disabled={gitSaving}
                      required
                      onChange={(event) =>
                        setGitForm((current) => ({
                          ...current,
                          base_branch: event.target.value,
                        }))
                      }
                    />
                  </div>
                </>
              )}
            </div>

            <footer className="modal-footer">
              <button
                type="button"
                className="btn"
                disabled={gitLoading || gitSaving}
                onClick={closeGitDialog}
              >
                取消
              </button>
              {gitLoading ? (
                <button type="button" className="btn btn-primary" disabled>
                  加载中…
                </button>
              ) : (
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={gitSaving || gitLoadFailed}
                >
                  {gitSaving ? "保存中…" : "保存配置"}
                </button>
              )}
            </footer>
          </form>
        </div>
      )}
    </div>
  );
}
