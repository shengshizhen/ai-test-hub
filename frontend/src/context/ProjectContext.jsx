import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { api } from "../api.js";

const LS_KEY = "aitesthub.projectId";
const Ctx = createContext(null);

async function loadPersistedLocalProject(persistedId) {
  const numericId = Number(persistedId);
  if (!Number.isInteger(numericId) || numericId <= 0) return null;
  const project = await api.getProject(numericId);
  if (
    project?.source === "local" &&
    String(project.id) === persistedId
  ) {
    return project;
  }
  return null;
}

function isDefinitiveSelectionError(error) {
  return error?.status >= 400 && error.status < 500;
}

export function ProjectProvider({ user, children }) {
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(() => localStorage.getItem(LS_KEY));
  const [selectedProject, setSelectedProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const requestIdRef = useRef(0);
  const hasSnapshotRef = useRef(false);

  const refresh = useCallback(async () => {
    const requestId = ++requestIdRef.current;
    const persistedIdAtStart = localStorage.getItem(LS_KEY);
    if (!hasSnapshotRef.current) setLoading(true);
    setError(null);
    try {
      let list;
      try {
        list = await api.listProjects();
      } catch (listError) {
        if (requestId !== requestIdRef.current) return;
        if (localStorage.getItem(LS_KEY) !== persistedIdAtStart) {
          throw listError;
        }

        if (persistedIdAtStart) {
          try {
            const localProject = await loadPersistedLocalProject(
              persistedIdAtStart,
            );
            if (requestId !== requestIdRef.current) return;
            if (localStorage.getItem(LS_KEY) !== persistedIdAtStart) {
              throw listError;
            }
            if (localProject) {
              setProjectId(Number(persistedIdAtStart));
              setSelectedProject(localProject);
            } else {
              localStorage.removeItem(LS_KEY);
              setProjectId(null);
              setSelectedProject(null);
            }
          } catch (detailError) {
            if (requestId !== requestIdRef.current) return;
            if (localStorage.getItem(LS_KEY) !== persistedIdAtStart) {
              throw listError;
            }
            if (isDefinitiveSelectionError(detailError)) {
              localStorage.removeItem(LS_KEY);
              setProjectId(null);
              setSelectedProject(null);
            }
          }
        }
        throw listError;
      }
      if (requestId !== requestIdRef.current) return;
      setProjects(list);
      hasSnapshotRef.current = true;

      // TeamCycle 列表不是历史本地项目的全集。仅当持久化 ID 不在该列表时，
      // 通过单项目接口验证它仍是当前用户可访问的本地项目。
      let cur = localStorage.getItem(LS_KEY);
      let validatedProject =
        cur && list.find((project) => String(project.id) === cur);
      let validationError = null;
      if (cur && !validatedProject) {
        try {
          const localProject = await loadPersistedLocalProject(cur);
          if (requestId !== requestIdRef.current) return;
          if (localProject) validatedProject = localProject;
        } catch (detailError) {
          if (!isDefinitiveSelectionError(detailError)) {
            validationError = detailError;
          }
        }
      }
      if (requestId !== requestIdRef.current) return;
      // 用户可能在本地项目详情请求期间选择了新的 TeamCycle 项目。
      if (localStorage.getItem(LS_KEY) !== cur) return;
      if (validationError) {
        setProjectId(Number(cur));
        setError(validationError);
        throw validationError;
      }
      if (cur && !validatedProject) {
        localStorage.removeItem(LS_KEY);
        cur = null;
      }

      setProjectId(cur ? Number(cur) : null);
      setSelectedProject(validatedProject || null);
    } catch (error) {
      if (requestId !== requestIdRef.current) return;
      // TeamCycle 暂时不可用时保留最后一次成功快照，避免页面和侧栏误显为空。
      setError(error);
      throw error;
    } finally {
      if (requestId === requestIdRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user) refresh().catch(() => {});
    else {
      requestIdRef.current += 1;
      hasSnapshotRef.current = false;
      setProjects([]);
      setProjectId(null);
      setSelectedProject(null);
      setError(null);
      setLoading(false);
    }
  }, [user, refresh]);

  const setCurrent = useCallback((id) => {
    localStorage.setItem(LS_KEY, String(id));
    setProjectId(id);
    setSelectedProject(
      projects.find((project) => String(project.id) === String(id)) || null,
    );
  }, [projects]);

  return (
    <Ctx.Provider
      value={{
        projects,
        projectId,
        selectedProject,
        setCurrent,
        refresh,
        loading,
        error,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

export function useProject() {
  const c = useContext(Ctx);
  if (!c) throw new Error("useProject 必须在 ProjectProvider 内");
  return c;
}
