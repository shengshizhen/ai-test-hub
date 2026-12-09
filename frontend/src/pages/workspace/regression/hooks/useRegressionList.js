import { useCallback, useEffect, useRef, useState } from "react";

export function sortRegressionItemsByCreatedAtDesc(items) {
  return [...(items || [])].sort((left, right) => {
    const rightTime = Date.parse(right?.created_at || "");
    const leftTime = Date.parse(left?.created_at || "");
    if (Number.isNaN(rightTime) && Number.isNaN(leftTime)) {
      return Number(right?.id || 0) - Number(left?.id || 0);
    }
    if (Number.isNaN(rightTime)) return -1;
    if (Number.isNaN(leftTime)) return 1;
    return rightTime - leftTime || Number(right?.id || 0) - Number(left?.id || 0);
  });
}

export default function useRegressionList(loader, deps, { onError, sortItems } = {}) {
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const requestRef = useRef({ sequence: 0, controller: null });

  const refresh = useCallback(async () => {
    requestRef.current.controller?.abort();
    const controller = new AbortController();
    const sequence = requestRef.current.sequence + 1;
    requestRef.current = { sequence, controller };
    setLoading(true);

    try {
      const data = await loader({ signal: controller.signal });
      if (controller.signal.aborted || requestRef.current.sequence !== sequence) return;
      setItems(sortItems ? sortItems(data?.results || []) : (data?.results || []));
      setCount(data?.count || 0);
    } catch (error) {
      if (controller.signal.aborted || error?.name === "AbortError") return;
      if (requestRef.current.sequence === sequence) onError?.(error);
    } finally {
      if (!controller.signal.aborted && requestRef.current.sequence === sequence) {
        setLoading(false);
      }
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    refresh();
    return () => requestRef.current.controller?.abort();
  }, [refresh]);

  return { items, count, loading, refresh };
}
