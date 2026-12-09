import { describe, expect, it, vi } from "vitest";
import { openFilePicker } from "./filePicker";

describe("openFilePicker", () => {
  it("sets the requested accept filter before opening", () => {
    const input = document.createElement("input");
    input.type = "file";
    input.click = vi.fn();

    openFilePicker(input, ".docx");

    expect(input.accept).toBe(".docx");
    expect(input.click).toHaveBeenCalledOnce();
  });

  it("does nothing when the input is unavailable", () => {
    expect(() => openFilePicker(null, ".docx")).not.toThrow();
  });
});