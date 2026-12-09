import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import useRegressionMutation from "./useRegressionMutation.js";

describe("useRegressionMutation", () => {
  it("prevents duplicate submissions and exposes the result", async () => {
    let resolve;
    const mutation = vi.fn(() => new Promise((done) => { resolve = done; }));
    const { result } = renderHook(() => useRegressionMutation(mutation));

    let first;
    await act(async () => {
      first = result.current.run("payload");
      await Promise.resolve();
    });
    expect(result.current.loading).toBe(true);
    expect(result.current.run("duplicate")).toBe(first);
    expect(mutation).toHaveBeenCalledTimes(1);

    await act(async () => {
      resolve({ id: 1 });
      await first;
    });
    expect(result.current.loading).toBe(false);
    expect(result.current.data).toEqual({ id: 1 });
  });
});
