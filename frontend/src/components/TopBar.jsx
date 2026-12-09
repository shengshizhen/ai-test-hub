import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import Breadcrumb from "./Breadcrumb.jsx";

export default function TopBar({ breadcrumbItems = [] }) {
  const [user, setUser] = useState(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);
  const triggerRef = useRef(null);
  const firstMenuItemRef = useRef(null);
  const navigate = useNavigate();

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null));
  }, []);

  useEffect(() => {
    function closeOnOutsideClick(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }

    document.addEventListener("mousedown", closeOnOutsideClick);
    return () => {
      document.removeEventListener("mousedown", closeOnOutsideClick);
    };
  }, []);

  useEffect(() => {
    if (!menuOpen) return undefined;
    firstMenuItemRef.current?.focus();

    function closeOnEscape(event) {
      if (event.key !== "Escape") return;
      setMenuOpen(false);
      triggerRef.current?.focus();
    }

    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  async function handleLogout() {
    setMenuOpen(false);
    try {
      await api.logout();
    } catch {
      /* ignore */
    }
    navigate("/login", { replace: true });
  }

  function handleProfile() {
    setMenuOpen(false);
    navigate("/profile");
  }

  return (
    <header className="topbar">
      {/* Breadcrumb */}
      <div className="topbar-breadcrumb">
        <Breadcrumb items={breadcrumbItems} />
      </div>

      {/* spacer */}
      <div className="topbar-spacer" />

      {/* user area */}
      <div className="topbar-user" ref={menuRef}>
        {user ? (
          <div className="topbar-user-menu">
            <button
              ref={triggerRef}
              className="topbar-user-trigger"
              type="button"
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen((open) => !open)}
            >
              <span className="topbar-username">{user.username}</span>
              <span className="topbar-user-arrow" aria-hidden="true">▾</span>
            </button>
            {menuOpen && (
              <div className="topbar-user-dropdown" role="menu" aria-label="用户菜单">
                <button
                  ref={firstMenuItemRef}
                  type="button"
                  role="menuitem"
                  onClick={handleProfile}
                >
                  个人中心
                </button>
                <button type="button" role="menuitem" onClick={handleLogout}>
                  退出登录
                </button>
              </div>
            )}
          </div>
        ) : (
          <span className="topbar-username hint">未登录</span>
        )}
      </div>
    </header>
  );
}
