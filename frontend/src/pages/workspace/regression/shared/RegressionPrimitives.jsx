export function RegressionModal({ title, open, onClose, children, footer, size = "normal" }) {
  if (!open) return null;
  return (
    <div className="modal-mask" onClick={onClose}>
      <div className={`modal automation-modal automation-modal-${size}`} onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <h3>{title}</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-footer">{footer}</div>}
      </div>
    </div>
  );
}

export function RegressionDrawer({ title, open, onClose, children, footer, size = "medium" }) {
  if (!open) return null;
  return (
    <div className="automation-drawer-mask" onClick={onClose}>
      <aside className={`automation-drawer automation-drawer-${size}`} onClick={(event) => event.stopPropagation()}>
        <header>
          <h3>{title}</h3>
          <button className="modal-close" type="button" onClick={onClose}>×</button>
        </header>
        <div className="automation-drawer-body">{children}</div>
        {footer && <div className="automation-drawer-footer">{footer}</div>}
      </aside>
    </div>
  );
}

export function RegressionFormRow({ label, children, required = false, full = false }) {
  return (
    <label className={`automation-form-row${full ? " full" : ""}`}>
      <span>{required && <b>*</b>}{label}</span>
      {children}
    </label>
  );
}

export function RegressionConfirmModal({
  open,
  title = "确认操作",
  message = "",
  confirmText = "确认",
  cancelText = "取消",
  danger = false,
  loading = false,
  onConfirm,
  onClose,
}) {
  return (
    <RegressionModal
      title={title}
      open={open}
      onClose={() => { if (!loading) onClose?.(); }}
      size="compact"
      footer={(
        <>
          <button type="button" className="btn" onClick={onClose} disabled={loading}>{cancelText}</button>
          <button type="button" className={`btn ${danger ? "btn-danger-solid" : "btn-primary"}`} disabled={loading} onClick={onConfirm}>
            {loading ? "处理中..." : confirmText}
          </button>
        </>
      )}
    >
      <p className="regression-confirm-message">{message}</p>
    </RegressionModal>
  );
}
