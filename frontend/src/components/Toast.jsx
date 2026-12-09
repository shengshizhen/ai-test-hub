import { createContext, useCallback, useContext, useMemo, useState } from "react";

// 全局瞬时错误提示（6.5）。挂载一次，任意组件通过 useToast().show 投递。
const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const remove = useCallback((id) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const show = useCallback(
    (message, { type = "error", timeout } = {}) => {
      const effectiveTimeout =
        timeout ?? (type === "success" ? 3000 : 5000);
      const id = Date.now() + Math.random();
      setToasts((t) => [...t, { id, message, type }]);
      if (effectiveTimeout > 0) {
        setTimeout(() => remove(id), effectiveTimeout);
      }
      return id;
    },
    [remove],
  );

  const ctx = useMemo(() => ({ show }), [show]);
  return (
    <ToastContext.Provider value={ctx}>
      {children}
      <div className="toast-host">
        {toasts.map((t) => (
          <div key={t.id} className={`toast toast-${t.type}`} onClick={() => remove(t.id)}>
            {t.type === "success" && <span className="toast-icon">&#10003;</span>}
            <span className="toast-message">{t.message}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast 必须在 ToastProvider 内使用");
  return ctx;
}
