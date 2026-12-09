// 回归模块通用确认弹窗 hook：替代 window.confirm，统一确认交互。
// request(options) 打开弹窗；onConfirm 异步执行结束后自动复位 loading；
// 成功路径由调用方显式调用 close() 关闭。
import { useState } from "react";
import { RegressionConfirmModal } from "./RegressionPrimitives.jsx";

export function useRegressionConfirm() {
  const [state, setState] = useState(null); // { title, message, confirmText, danger, onConfirm }
  const [busy, setBusy] = useState(false);

  const request = (options) => setState(options);
  const close = () => setState(null);

  const node = (
    <RegressionConfirmModal
      open={state !== null}
      title={state?.title}
      message={state?.message}
      confirmText={state?.confirmText}
      danger={state?.danger}
      loading={busy}
      onConfirm={() => {
        if (!state || busy) return;
        setBusy(true);
        Promise.resolve()
          .then(state.onConfirm)
          .catch(() => {})
          .finally(() => setBusy(false));
      }}
      onClose={close}
    />
  );

  return { node, request, close, busy };
}
