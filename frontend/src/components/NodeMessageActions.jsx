import { useEffect, useRef, useState } from "react";

export default function NodeMessageActions({ message, accepted = false, disabled = false, onCopy, onRegenerate, onAccept }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef(null);
  const triggerRef = useRef(null);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const closeOutside = (event) => {
      if (!rootRef.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [open]);

  useEffect(() => {
    if (open) menuRef.current?.querySelector('[role="menuitem"]:not(:disabled)')?.focus();
  }, [open]);

  const closeAndRestoreFocus = () => {
    setOpen(false);
    triggerRef.current?.focus();
  };

  const invoke = (callback) => {
    closeAndRestoreFocus();
    callback?.(message);
  };

  const handleMenuKeyDown = (event) => {
    const items = [...menuRef.current.querySelectorAll('[role="menuitem"]:not(:disabled)')];
    const current = items.indexOf(document.activeElement);
    let target;
    if (event.key === "ArrowDown") target = items[(current + 1) % items.length];
    else if (event.key === "ArrowUp") target = items[(current - 1 + items.length) % items.length];
    else if (event.key === "Home") target = items[0];
    else if (event.key === "End") target = items[items.length - 1];
    else if (event.key === "Escape") {
      event.preventDefault();
      closeAndRestoreFocus();
      return;
    } else if (event.key === "Tab") {
      triggerRef.current?.focus();
      queueMicrotask(() => setOpen(false));
      return;
    } else return;
    event.preventDefault();
    target?.focus();
  };

  return (
    <div className="workflow-message-actions" ref={rootRef}>
      {accepted && <span className="workflow-message-accepted">已采纳</span>}
      {open && (
        <div className="workflow-message-menu" role="menu" ref={menuRef} onKeyDown={handleMenuKeyDown}>
          <button type="button" role="menuitem" tabIndex={-1} onClick={() => invoke(onCopy)}>复制</button>
          {!message.read_only && (
            <button type="button" role="menuitem" tabIndex={-1} disabled={disabled} onClick={() => invoke(onRegenerate)}>重新生成</button>
          )}
          {!message.read_only && !accepted && (
            <button type="button" role="menuitem" tabIndex={-1} disabled={disabled} onClick={() => invoke(onAccept)}>采纳</button>
          )}
        </div>
      )}
      <button
        type="button"
        ref={triggerRef}
        tabIndex={open ? -1 : undefined}
        className="workflow-message-menu-trigger"
        aria-label="消息操作"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        onKeyDown={(event) => {
          if (event.key !== "ArrowDown") return;
          event.preventDefault();
          setOpen(true);
        }}
      >
        &#8943;
      </button>
    </div>
  );
}
