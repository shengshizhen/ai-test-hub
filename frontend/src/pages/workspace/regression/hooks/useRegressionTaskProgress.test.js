import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import useRegressionTaskProgress from "./useRegressionTaskProgress.js";

describe("useRegressionTaskProgress", () => {
  afterEach(() => vi.useRealTimers());

  it("stops after a terminal task status", async () => {
    vi.useFakeTimers();
    const loader = vi.fn()
      .mockResolvedValueOnce({ status: "running" })
      .mockResolvedValueOnce({ status: "passed" });
    const { result } = renderHook(() => useRegressionTaskProgress(loader, {
      enabled: true,
      interval: 1000,
    }));

    await act(async () => { await Promise.resolve(); });
    expect(result.current.progress?.status).toBe("running");
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(result.current.progress?.status).toBe("passed");
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(loader).toHaveBeenCalledTimes(2);
  });
});
