import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api } from "../api.js";
import { useToast } from "../components/Toast.jsx";

function formatUpdatedAt(value) {
  return value ? value.slice(0, 19).replace("T", " ") : "—";
}

export default function ProfilePage() {
  const { show } = useToast();
  const [user, setUser] = useState(null);
  const [tokenProfile, setTokenProfile] = useState(null);
  const [tokenProfileError, setTokenProfileError] = useState("");
  const [retryingProfile, setRetryingProfile] = useState(false);
  const [loading, setLoading] = useState(true);
  const [token, setToken] = useState("");
  const [saving, setSaving] = useState(false);
  const tokenProfileRequestVersion = useRef(0);

  const loadTokenProfile = useCallback(async () => {
    const requestVersion = ++tokenProfileRequestVersion.current;
    try {
      const profile = await api.getGitTokenProfile();
      if (requestVersion === tokenProfileRequestVersion.current) {
        setTokenProfile(profile);
        setTokenProfileError("");
      }
      return profile;
    } catch (error) {
      if (requestVersion !== tokenProfileRequestVersion.current) return null;
      throw error;
    }
  }, []);

  useEffect(() => {
    let active = true;
    const requestVersion = ++tokenProfileRequestVersion.current;
    Promise.all([api.me(), api.getGitTokenProfile()])
      .then(([currentUser, profile]) => {
        if (!active) return;
        setUser(currentUser);
        if (requestVersion === tokenProfileRequestVersion.current) {
          setTokenProfile(profile);
          setTokenProfileError("");
        }
      })
      .catch((error) => {
        if (!active) return;
        if (requestVersion === tokenProfileRequestVersion.current) {
          setTokenProfile(null);
          setTokenProfileError("Git Token 状态加载失败");
        }
        show(error instanceof ApiError ? error.message : "加载个人中心失败");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [show]);

  async function retryTokenProfile() {
    setRetryingProfile(true);
    try {
      await loadTokenProfile();
    } catch {
      setTokenProfileError("Git Token 状态加载失败");
    } finally {
      setRetryingProfile(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const nextToken = token.trim();
    if (!nextToken) {
      show("请输入新的 Git Token");
      return;
    }

    setSaving(true);
    try {
      let updated;
      try {
        updated = await api.updateGitToken(nextToken);
      } catch (error) {
        show(error instanceof ApiError ? error.message : "保存 Git Token 失败");
        return;
      }

      setToken("");
      tokenProfileRequestVersion.current += 1;
      setTokenProfile(updated);
      try {
        await loadTokenProfile();
        show("Git Token 已保存", { type: "success" });
      } catch {
        show("Git Token 已保存，但刷新状态失败", { type: "warning" });
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="page profile-page" aria-labelledby="profile-page-title">
      <header className="profile-page-header">
        <div>
          <h2 id="profile-page-title">个人中心</h2>
          <p className="hint">管理账户信息和个人 Git 凭据。</p>
        </div>
        {user && <span className="profile-username">{user.username}</span>}
      </header>

      <div className="card profile-token-card">
        <div className="profile-card-heading">
          <div>
            <h3>Git Token</h3>
            <p className="hint">仅保存新的 Token，当前 Token 不会回显。</p>
          </div>
          {loading ? (
            <span className="badge badge-muted">加载中…</span>
          ) : tokenProfileError && !tokenProfile ? (
            <span className="badge badge-muted">状态未知</span>
          ) : tokenProfile?.configured ? (
            <span className="badge badge-ok">已配置</span>
          ) : (
            <span className="badge badge-muted">未配置</span>
          )}
        </div>

        {!loading && tokenProfileError && !tokenProfile && (
          <div className="retry-state" role="alert">
            <span>{tokenProfileError}</span>
            <button
              type="button"
              className="btn"
              disabled={retryingProfile}
              onClick={retryTokenProfile}
            >
              {retryingProfile ? "重试中…" : "重试"}
            </button>
          </div>
        )}

        {!loading && tokenProfile?.configured && (
          <dl className="profile-token-metadata">
            <div>
              <dt>当前 Token</dt>
              <dd className="mono">{tokenProfile.masked_token}</dd>
            </div>
            <div>
              <dt>最后更新</dt>
              <dd>{formatUpdatedAt(tokenProfile.updated_at)}</dd>
            </div>
          </dl>
        )}

        <form className="profile-token-form" onSubmit={handleSubmit}>
          <div className="form-field">
            <label htmlFor="git-token">新的 Git Token</label>
            <input
              id="git-token"
              type="password"
              autoComplete="new-password"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              placeholder="输入新的 Git Token"
              disabled={saving}
            />
          </div>
          <div className="toolbar">
            <button className="btn btn-primary" type="submit" disabled={saving}>
              {saving ? "保存中…" : "保存 Token"}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}
