import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProfilePage from "./ProfilePage.jsx";

const mocks = vi.hoisted(() => ({
  me: vi.fn(),
  getGitTokenProfile: vi.fn(),
  updateGitToken: vi.fn(),
  showToast: vi.fn(),
}));

vi.mock("../api.js", () => ({
  ApiError: class ApiError extends Error {},
  api: {
    me: mocks.me,
    getGitTokenProfile: mocks.getGitTokenProfile,
    updateGitToken: mocks.updateGitToken,
  },
}));

vi.mock("../components/Toast.jsx", () => ({
  useToast: () => ({ show: mocks.showToast }),
}));

const unconfigured = { configured: false, masked_token: null, updated_at: null };
const configured = {
  configured: true,
  masked_token: "ghp_••••••1234",
  updated_at: "2026-07-23T09:15:00",
};
const refreshed = {
  configured: true,
  masked_token: "ghp_••••••5678",
  updated_at: "2026-07-23T10:30:00",
};

function deferred() {
  let resolve;
  const promise = new Promise((resolvePromise) => {
    resolve = resolvePromise;
  });
  return { promise, resolve };
}

describe("ProfilePage Git token settings", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.me.mockResolvedValue({ id: 1, username: "alice" });
    mocks.getGitTokenProfile.mockResolvedValue(unconfigured);
  });

  it("shows an unconfigured Git token state without pre-filling the password", async () => {
    render(<ProfilePage />);

    expect(await screen.findByText("未配置")).toBeInTheDocument();
    const input = screen.getByLabelText("新的 Git Token");
    expect(input).toHaveAttribute("type", "password");
    expect(input).toHaveAttribute("autocomplete", "new-password");
    expect(input).toHaveValue("");
  });

  it("shows the configured token mask and its update time", async () => {
    mocks.getGitTokenProfile.mockResolvedValue(configured);
    render(<ProfilePage />);

    expect(await screen.findByText("已配置")).toBeInTheDocument();
    expect(screen.getByText("ghp_••••••1234")).toBeInTheDocument();
    expect(screen.getByText(/2026-07-23/)).toBeInTheDocument();
  });

  it("keeps Git token status unknown when the initial metadata request fails", async () => {
    mocks.getGitTokenProfile.mockRejectedValueOnce(
      new Error("metadata unavailable"),
    );
    render(<ProfilePage />);

    await waitFor(() => {
      expect(screen.queryByText("加载中…")).not.toBeInTheDocument();
    });
    expect(screen.queryByText("未配置")).not.toBeInTheDocument();
    expect(screen.getByText("状态未知")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Git Token 状态加载失败",
    );
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();
  });

  it("retries failed initial metadata and renders the successful response", async () => {
    const user = userEvent.setup();
    mocks.getGitTokenProfile
      .mockRejectedValueOnce(new Error("metadata unavailable"))
      .mockResolvedValueOnce(unconfigured);
    render(<ProfilePage />);

    await waitFor(() => {
      expect(screen.queryByText("加载中…")).not.toBeInTheDocument();
    });
    const retry = screen.queryByRole("button", { name: "重试" });
    expect(retry).toBeInTheDocument();
    expect(screen.queryByText("未配置")).not.toBeInTheDocument();

    await user.click(retry);
    await waitFor(() =>
      expect(mocks.getGitTokenProfile).toHaveBeenCalledTimes(2),
    );
    expect(await screen.findByText("未配置")).toBeInTheDocument();
    expect(screen.queryByText("状态未知")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not claim unconfigured while an initial metadata retry is pending", async () => {
    const user = userEvent.setup();
    const retryProfile = deferred();
    mocks.getGitTokenProfile
      .mockRejectedValueOnce(new Error("metadata unavailable"))
      .mockReturnValueOnce(retryProfile.promise);
    render(<ProfilePage />);

    const retry = await screen.findByRole("button", { name: "重试" });
    await user.click(retry);

    expect(screen.queryByText("未配置")).not.toBeInTheDocument();
    expect(screen.getByText("状态未知")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "重试中…" }),
    ).toBeDisabled();

    await act(async () => {
      retryProfile.resolve(unconfigured);
      await retryProfile.promise;
    });
    expect(await screen.findByText("未配置")).toBeInTheDocument();
  });

  it("disables saving while an update is pending", async () => {
    const user = userEvent.setup();
    let resolveUpdate;
    mocks.updateGitToken.mockImplementation(() => new Promise((resolve) => {
      resolveUpdate = resolve;
    }));
    render(<ProfilePage />);

    await user.type(await screen.findByLabelText("新的 Git Token"), "new-secret");
    await user.click(screen.getByRole("button", { name: "保存 Token" }));

    expect(screen.getByRole("button", { name: "保存中…" })).toBeDisabled();
    resolveUpdate(configured);
  });

  it("clears input and refreshes the masked metadata after a successful update", async () => {
    const user = userEvent.setup();
    mocks.updateGitToken.mockResolvedValue(configured);
    mocks.getGitTokenProfile
      .mockResolvedValueOnce(unconfigured)
      .mockResolvedValueOnce(configured);
    render(<ProfilePage />);

    const input = await screen.findByLabelText("新的 Git Token");
    await user.type(input, "new-secret");
    await user.click(screen.getByRole("button", { name: "保存 Token" }));

    await waitFor(() => expect(mocks.updateGitToken).toHaveBeenCalledWith("new-secret"));
    await waitFor(() => expect(mocks.getGitTokenProfile).toHaveBeenCalledTimes(2));
    expect(input).toHaveValue("");
    expect(screen.getByText("ghp_••••••1234")).toBeInTheDocument();
    expect(mocks.showToast).toHaveBeenCalledWith("Git Token 已保存", { type: "success" });
  });

  it("keeps input and reports a save error without refreshing when PUT fails", async () => {
    const user = userEvent.setup();
    mocks.updateGitToken.mockRejectedValue(new Error("网络异常"));
    render(<ProfilePage />);

    const input = await screen.findByLabelText("新的 Git Token");
    await user.type(input, "new-secret");
    await user.click(screen.getByRole("button", { name: "保存 Token" }));

    await waitFor(() => expect(mocks.showToast).toHaveBeenCalledWith("保存 Git Token 失败"));
    expect(input).toHaveValue("new-secret");
    expect(mocks.getGitTokenProfile).toHaveBeenCalledTimes(1);
    expect(mocks.showToast).not.toHaveBeenCalledWith(
      "Git Token 已保存，但刷新状态失败",
      { type: "warning" },
    );
  });

  it("clears input and reports a refresh warning after a successful PUT", async () => {
    const user = userEvent.setup();
    mocks.updateGitToken.mockResolvedValue(refreshed);
    mocks.getGitTokenProfile
      .mockResolvedValueOnce(unconfigured)
      .mockRejectedValueOnce(new Error("metadata unavailable"));
    render(<ProfilePage />);

    const input = await screen.findByLabelText("新的 Git Token");
    await user.type(input, "new-secret");
    await user.click(screen.getByRole("button", { name: "保存 Token" }));

    await waitFor(() => expect(mocks.getGitTokenProfile).toHaveBeenCalledTimes(2));
    expect(input).toHaveValue("");
    expect(screen.getByText("ghp_••••••5678")).toBeInTheDocument();
    expect(mocks.showToast).toHaveBeenCalledWith(
      "Git Token 已保存，但刷新状态失败",
      { type: "warning" },
    );
    expect(mocks.showToast).not.toHaveBeenCalledWith("保存 Git Token 失败");
  });

  it("does not let stale initial metadata overwrite a completed save", async () => {
    const user = userEvent.setup();
    const initialProfile = deferred();
    mocks.updateGitToken.mockResolvedValue(refreshed);
    mocks.getGitTokenProfile
      .mockReturnValueOnce(initialProfile.promise)
      .mockResolvedValueOnce(refreshed);
    render(<ProfilePage />);

    const input = screen.getByLabelText("新的 Git Token");
    await user.type(input, "new-secret");
    await user.click(screen.getByRole("button", { name: "保存 Token" }));

    await act(async () => {
      initialProfile.resolve(unconfigured);
      await initialProfile.promise;
    });

    expect(await screen.findByText("ghp_••••••5678")).toBeInTheDocument();
    expect(screen.queryByText("未配置")).not.toBeInTheDocument();
  });
});
