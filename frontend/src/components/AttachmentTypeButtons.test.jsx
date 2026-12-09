import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import AttachmentTypeButtons from "./AttachmentTypeButtons";

describe("AttachmentTypeButtons", () => {
  it("offers Word and requests docx files", async () => {
    const onFileType = vi.fn();
    const user = userEvent.setup();

    render(
      <AttachmentTypeButtons
        onFileType={onFileType}
        onUrl={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "📘Word" }));

    expect(onFileType).toHaveBeenCalledWith(".docx");
  });

  it("keeps the existing attachment actions", () => {
    render(
      <AttachmentTypeButtons
        onFileType={vi.fn()}
        onUrl={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "📄MD" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📊CSV" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📋JSON" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "📊Excel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "🔗URL" })).toBeInTheDocument();
  });
});