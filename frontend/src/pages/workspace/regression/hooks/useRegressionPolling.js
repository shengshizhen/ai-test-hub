import { useEffect, useRef } from "react";

export default function useRegressionPolling(
  poll,
  { enabled = true, interval = 2000, hiddenInterval = interval * 3 } = {},
) {
  const pollRef = useRef(poll);
  pollRef.current = poll;

  useEffect(() => {
    if (!enabled) return undefined;

    let disposed = false;
    let timer = null;

    const schedule = () => {
      if (disposed) return;
      const delay = typeof document !== "undefined" && document.hidden
        ? hiddenInterval
        : interval;
      timer = setTimeout(run, delay);
    };

    const run = async () => {
      if (disposed) return;
      try {
        const shouldStop = await pollRef.current();
        if (!shouldStop) schedule();
      } catch {
        schedule();
      }
    };

    run();
    return () => {
      disposed = true;
      if (timer) clearTimeout(timer);
    };
  }, [enabled, interval, hiddenInterval]);
}
