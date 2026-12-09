import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function Register() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [ok, setOk] = useState(false);
  const [loading, setLoading] = useState(false);
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.register(username, password);
      setOk(true);
      setTimeout(() => nav("/login"), 800);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "注册失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-layout">
        {/* 左侧品牌区 — 与登录页一致 */}
        <div className="auth-brand">
          <div className="brand-hex">
            <svg viewBox="0 0 200 200" className="hex-svg">
              <defs>
                <linearGradient id="gradPurple" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#7c3aed" />
                  <stop offset="100%" stopColor="#6d28d9" />
                </linearGradient>
                <linearGradient id="gradGold" x1="0%" y1="100%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#f59e0b" />
                  <stop offset="100%" stopColor="#d97706" />
                </linearGradient>
              </defs>
              <polygon
                points="100,15 175,55 175,135 100,175 25,135 25,55"
                fill="none" stroke="url(#gradPurple)" strokeWidth="2"
                strokeDasharray="350" strokeDashoffset="350"
                className="hex-draw"
              />
              <polygon
                points="100,35 158,68 158,132 100,165 42,132 42,68"
                fill="none" stroke="#a78bfa" strokeWidth="1"
                strokeDasharray="280" strokeDashoffset="280" opacity="0.5"
                className="hex-draw-inner"
              />
              <circle cx="100" cy="100" r="18" fill="none" stroke="url(#gradGold)" strokeWidth="2"
                className="core-circle" />
              <circle cx="100" cy="100" r="6" fill="url(#gradPurple)" className="core-dot" />
              <line x1="100" y1="70" x2="100" y2="82" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              <line x1="75" y1="100" x2="82" y2="100" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              <line x1="118" y1="100" x2="125" y2="100" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              <polygon
                points="100,15 175,55 175,135 100,175 25,135 25,55"
                fill="#ede9fe" opacity="0" className="hex-fill"
              />
            </svg>
          </div>
          <div className="brand-text">
            <h1 className="brand-title">AI 测试中心</h1>
            <div className="brand-divider" />
            <p className="brand-subtitle">AI 测试评测平台</p>
            <p className="brand-en">智能评测平台</p>
          </div>
        </div>

        {/* 右侧注册卡片 */}
        <div className="auth-card">
          <h2 className="auth-title">注册</h2>
          <p className="auth-subtitle">创建新账号，开始使用</p>
          <form onSubmit={submit} className="auth-form">
            <div className="auth-field">
              <label>用户名</label>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="3-32 位字母、数字或下划线"
                autoComplete="username"
              />
            </div>
            <div className="auth-field">
              <label>密码</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="至少 8 位"
                autoComplete="new-password"
              />
            </div>
            {ok && <p className="auth-ok">注册成功，即将跳转登录…</p>}
            {error && <p className="auth-error">{error}</p>}
            <button type="submit" className="auth-btn" disabled={loading}>
              {loading ? "注册中…" : "注 册"}
            </button>
          </form>
          <p className="auth-switch">
            已有账号？<Link to="/login">立即登录</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
