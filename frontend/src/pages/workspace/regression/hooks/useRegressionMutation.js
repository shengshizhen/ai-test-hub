import { useCallback, useRef, useState } from "react";

export default function useRegressionMutation(mutation, { onSuccess, onError } = {}) {
  const activeRef = useRef(null);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const run = useCallback((...args) => {
    if (activeRef.current) return activeRef.current;

    setLoading(true);
    setError(null);
    const active = Promise.resolve()
      .then(() => mutation(...args))
      .then((result) => {
        setData(result);
        onSuccess?.(result);
        return result;
      })
      .catch((reason) => {
        setError(reason);
        onError?.(reason);
        throw reason;
      })
      .finally(() => {
        activeRef.current = null;
        setLoading(false);
      });
    activeRef.current = active;
    return active;
  }, [mutation, onError, onSuccess]);

  return { run, loading, data, error };
}
