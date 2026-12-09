import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { api, ApiError } from "../api.js";

export default function ProtectedRoute({ children }) {
  const [state, setState] = useState("loading"); // loading | ok | unauth

  useEffect(() => {
    let alive = true;
    api
      .me()
      .then(() => alive && setState("ok"))
      .catch((e) => {
        if (!alive) return;
        if (e instanceof ApiError && e.status === 401) setState("unauth");
        else setState("unauth"); // 网络异常也按未登录处理，避免阻塞
      });
    return () => { alive = false; };
  }, []);

  if (state === "loading") return <div className="app-main">加载中…</div>;
  if (state === "unauth") return <Navigate to="/login" replace />;
  return children;
}
