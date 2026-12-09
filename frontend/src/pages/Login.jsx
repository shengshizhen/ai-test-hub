import { useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.login(username, password);
      window.location.href = "/";
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "登录失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-layout">
        {/* 左侧品牌区 */}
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
              {/* 六边形外框 */}
              <polygon
                points="100,15 175,55 175,135 100,175 25,135 25,55"
                fill="none" stroke="url(#gradPurple)" strokeWidth="2"
                strokeDasharray="350" strokeDashoffset="350"
                className="hex-draw"
              />
              {/* 六边形内框 */}
              <polygon
                points="100,35 158,68 158,132 100,165 42,132 42,68"
                fill="none" stroke="#a78bfa" strokeWidth="1"
                strokeDasharray="280" strokeDashoffset="280" opacity="0.5"
                className="hex-draw-inner"
              />
              {/* 中心节点 */}
              <circle cx="100" cy="100" r="18" fill="none" stroke="url(#gradGold)" strokeWidth="2"
                className="core-circle" />
              <circle cx="100" cy="100" r="6" fill="url(#gradPurple)" className="core-dot" />
              {/* 连线 */}
              <line x1="100" y1="70" x2="100" y2="82" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              <line x1="75" y1="100" x2="82" y2="100" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              <line x1="118" y1="100" x2="125" y2="100" stroke="#fff" strokeWidth="1.5"
                strokeLinecap="round" className="core-line" />
              {/* 六边形实体填充 */}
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

        {/* 右侧登录卡片 */}
        <div className="auth-card">
          <h2 className="auth-title">登录</h2>
          <p className="auth-subtitle">欢迎回来，请登录您的账号</p>
          <form onSubmit={submit} className="auth-form">
            <div className="auth-field">
              <label>用户名</label>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="请输入用户名"
                autoComplete="username"
              />
            </div>
            <div className="auth-field">
              <label>密码</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="请输入密码"
                autoComplete="current-password"
              />
            </div>
            {error && <p className="auth-error">{error}</p>}
            <button type="submit" className="auth-btn" disabled={loading}>
              {loading ? "登录中…" : "登 录"}
            </button>
          </form>
          <p className="auth-switch">
            没有账号？<Link to="/register">立即注册</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
