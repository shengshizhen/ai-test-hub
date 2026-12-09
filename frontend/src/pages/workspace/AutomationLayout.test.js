import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const stylesheet = readFileSync(resolve("src/index.css"), "utf8");

describe("automation workspace layout", () => {
  it("uses the full available content width on wide screens", () => {
    const automationPageRule = stylesheet.match(/\.automation-page\s*\{([^}]*)\}/)?.[1] ?? "";

    expect(automationPageRule).toContain("width: 100%");
    expect(automationPageRule).toContain("max-width: none");
    expect(automationPageRule).not.toContain("max-width: 1440px");
  });

  it("does not reintroduce a width limit on the API assets page", () => {
    const apiAssetsPageRule = stylesheet.match(/\.api-assets-page\s*\{([^}]*)\}/)?.[1] ?? "";

    expect(apiAssetsPageRule).not.toContain("max-width: 1440px");
  });
});