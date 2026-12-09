import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import useRegressionPolling from "./useRegressionPolling.js";

function deferred() {
  let resolve;
  const promise = new Promise((res) => { resolve = res; });
  return { promise, resolve };
}

describe("useRegressionPolling", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("never overlaps polling requests", async () => {
    vi.useFakeTimers();
    const first = deferred();
    const poll = vi.fn()
      .mockReturnValueOnce(first.promise)
      .mockResolvedValue(false);

    renderHook(() => useRegressionPolling(poll, { interval: 1000 }));
    await act(async () => { await Promise.resolve(); });
    expect(poll).toHaveBeenCalledTimes(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(poll).toHaveBeenCalledTimes(1);

    await act(async () => {
      first.resolve(false);
      await first.promise;
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(poll).toHaveBeenCalledTimes(2);
  });

  it("stops polling when disabled", async () => {
    vi.useFakeTimers();
    const poll = vi.fn().mockResolvedValue(false);
    const { rerender } = renderHook(
      ({ enabled }) => useRegressionPolling(poll, { enabled, interval: 1000 }),
      { initialProps: { enabled: true } },
    );
    await act(async () => { await Promise.resolve(); });
    expect(poll).toHaveBeenCalledTimes(1);

    rerender({ enabled: false });
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(poll).toHaveBeenCalledTimes(1);
  });
});
