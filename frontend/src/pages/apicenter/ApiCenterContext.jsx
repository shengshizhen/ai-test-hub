import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apicenter } from "../../api/apicenter.js";

const Ctx = createContext(null);

export function ApiCenterProvider({ children }) {
  const [projects, setProjects] = useState([]);
  const [pid, setPidState] = useState(() => localStorage.getItem("ac_pid") || "");
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const list = await apicenter.listProjects();
      setProjects(list || []);
      setPidState((cur) => {
        const valid = (list || []).some((p) => String(p.id) === String(cur));
        const next = valid ? cur : list && list.length ? String(list[0].id) : "";
        localStorage.setItem("ac_pid", next);
        return next;
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const setPid = useCallback((id) => {
    setPidState(String(id));
    localStorage.setItem("ac_pid", String(id));
  }, []);

  const notify = useCallback((msg, kind = "ok") => {
    setToast({ msg, kind, id: Date.now() });
    setTimeout(() => setToast(null), 2600);
  }, []);

  return (
    <Ctx.Provider value={{ projects, pid, setPid, loading, refresh, notify }}>
      {children}
      {toast && (
        <div style={{ position: "fixed", bottom: 24, right: 24, zIndex: 80,
          padding: "11px 16px", borderRadius: 10, fontSize: 13, fontWeight: 600,
          background: toast.kind === "err" ? "rgba(251,113,133,0.16)" : "rgba(52,211,153,0.16)",
          border: `1px solid ${toast.kind === "err" ? "rgba(251,113,133,0.5)" : "rgba(52,211,153,0.5)"}`,
          color: toast.kind === "err" ? "#fda4af" : "#86efac", backdropFilter: "blur(8px)" }}>
          {toast.msg}
        </div>
      )}
    </Ctx.Provider>
  );
}

export function useApiCenter() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useApiCenter must be inside ApiCenterProvider");
  return v;
}
