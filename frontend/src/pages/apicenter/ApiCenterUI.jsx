// 接口中心通用 UI 原子组件（与 AI 测试中心一致的浅色主题）。
import { useEffect } from "react";

export function MethodTag({ m }) {
  return <span className={`ac-method ${m || "GET"}`}>{m || "GET"}</span>;
}

export function StatusTag({ s }) {
  const cls = `ac-status-${(s || "").toLowerCase()}`;
  return <span className={`ac-status ${cls}`}>{s || "—"}</span>;
}

export function Drawer({ title, onClose, children, wide }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="ac-overlay" onClick={onClose}>
      <div className={`ac-drawer ${wide ? "wide" : ""}`} style={wide ? { width: "min(960px,96vw)" } : undefined}
        onClick={(e) => e.stopPropagation()}>
        <div className="ac-drawer-h">
          <span className="bar" style={{ width: 4, height: 18, borderRadius: 3, background: "var(--primary)" }} />
          <h2>{title}</h2>
          <button className="ac-close" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
  return (
    <div className="ac-overlay" style={{ justifyContent: "center" }} onClick={onClose}>
      <div className="ac-modal" onClick={(e) => e.stopPropagation()}>
        <div className="ac-modal-h">
          <h2>{title}</h2>
          <button className="ac-close" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Field({ label, children, tip }) {
  return (
    <div className="ac-field">
      {label && <label>{label}</label>}
      {children}
      {tip && <div className="ac-tip">{tip}</div>}
    </div>
  );
}

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export function JsonView({ data, dark }) {
  const text = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  const safe = escapeHtml(text);
  const html = safe.replace(
    /("(?:\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)/g,
    (m) => {
      let cls = "jnum";
      if (/^"/.test(m)) cls = /:$/.test(m) ? "jkey" : "jstr";
      else if (/true|false|null/.test(m)) cls = "jbool";
      return `<span class="${cls}">${m}</span>`;
    }
  );
  return (
    <pre className={`ac-json${dark ? " dark" : ""}`} dangerouslySetInnerHTML={{ __html: html }} />
  );
}

export function StatCard({ num, label, icon }) {
  return (
    <div className="ac-stat">
      <div className="num">{num}</div>
      <div className="lbl">{label}</div>
      {icon && <div className="icn">{icon}</div>}
    </div>
  );
}

export function ConfirmBtn({ label, onConfirm, danger, children }) {
  return (
    <button className={`ac-btn ${danger ? "danger" : "danger"} sm`}
      onClick={() => { if (window.confirm(label)) onConfirm(); }}>
      {children}
    </button>
  );
}

export function Empty({ children }) {
  return <div className="ac-empty">{children}</div>;
}
