import { useCallback, useState } from "react";
import useRegressionPolling from "./useRegressionPolling.js";

const TERMINAL_STATUSES = new Set(["passed", "failed", "cancelled", "interrupted"]);

export default function useRegressionTaskProgress(
  loader,
  { enabled = true, interval = 2000, hiddenInterval = interval * 3, onError } = {},
) {
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState(null);

  const poll = useCallback(async () => {
    try {
      const next = await loader();
      setProgress(next);
      setError(null);
      return TERMINAL_STATUSES.has(next?.status);
    } catch (reason) {
      setError(reason);
      onError?.(reason);
      return false;
    }
  }, [loader, onError]);

  useRegressionPolling(poll, { enabled, interval, hiddenInterval });
  return { progress, error };
}
