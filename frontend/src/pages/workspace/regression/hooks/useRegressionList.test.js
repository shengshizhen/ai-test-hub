import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import useRegressionList, { sortRegressionItemsByCreatedAtDesc } from "./useRegressionList.js";

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("useRegressionList", () => {
  it("sorts regression rows by creation time descending with id tie-breaker", () => {
    const rows = [
      { id: 1, created_at: "2026-09-01T10:00:00Z" },
      { id: 3, created_at: "2026-09-02T10:00:00Z" },
      { id: 2, created_at: "2026-09-02T10:00:00Z" },
      { id: 4 },
    ];

    expect(sortRegressionItemsByCreatedAtDesc(rows).map((row) => row.id)).toEqual([3, 2, 1, 4]);
    expect(rows.map((row) => row.id)).toEqual([1, 3, 2, 4]);
  });

  it("ignores stale responses after a project switch", async () => {
    const first = deferred();
    const second = deferred();
    const loader = vi.fn((projectId) => projectId === 1 ? first.promise : second.promise);
    const onError = vi.fn();

    const { result, rerender } = renderHook(
      ({ projectId }) => useRegressionList(
        () => loader(projectId),
        [projectId],
        { onError },
      ),
      { initialProps: { projectId: 1 } },
    );

    rerender({ projectId: 2 });
    await act(async () => {
      second.resolve({ results: [{ id: 2 }], count: 1 });
      await second.promise;
    });
    await waitFor(() => expect(result.current.items).toEqual([{ id: 2 }]));

    await act(async () => {
      first.resolve({ results: [{ id: 1 }], count: 1 });
      await first.promise;
    });

    expect(result.current.items).toEqual([{ id: 2 }]);
    expect(onError).not.toHaveBeenCalled();
  });

  it("aborts the active request on unmount", () => {
    let capturedSignal;
    const loader = vi.fn(({ signal }) => {
      capturedSignal = signal;
      return new Promise(() => {});
    });

    const { unmount } = renderHook(() => useRegressionList(loader, []));
    expect(capturedSignal.aborted).toBe(false);

    unmount();

    expect(capturedSignal.aborted).toBe(true);
  });
});
