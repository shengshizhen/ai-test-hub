import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import TopBar from "./TopBar.jsx";

const mocks = vi.hoisted(() => ({
  navigate: vi.fn(),
  me: vi.fn(),
  logout: vi.fn(),
}));

vi.mock("react-router-dom", async (importOriginal) => ({
  ...(await importOriginal()),
  useNavigate: () => mocks.navigate,
}));

vi.mock("../api.js", () => ({
  api: {
    me: mocks.me,
    logout: mocks.logout,
  },
}));

describe("TopBar user menu", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.me.mockResolvedValue({ id: 1, username: "alice" });
    mocks.logout.mockResolvedValue();
  });

  it("exposes an accessible menu button and toggles the menu", async () => {
    const user = userEvent.setup();
    render(<TopBar />);

    const button = await screen.findByRole("button", { name: /alice/ });
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");

    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "个人中心" })).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "退出登录" })).toBeInTheDocument();
  });

  it("closes the menu on Escape and outside click", async () => {
    const user = userEvent.setup();
    render(<TopBar />);

    const button = await screen.findByRole("button", { name: /alice/ });
    await user.click(button);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();

    await user.click(button);
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("moves focus into the menu and restores it to the trigger on Escape", async () => {
    const user = userEvent.setup();
    render(<TopBar />);

    const trigger = await screen.findByRole("button", { name: /alice/ });
    await user.click(trigger);
    const firstItem = screen.getByRole("menuitem", { name: "个人中心" });
    expect(firstItem).toHaveFocus();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("navigates to the profile page and closes the menu", async () => {
    const user = userEvent.setup();
    render(<TopBar />);

    await user.click(await screen.findByRole("button", { name: /alice/ }));
    await user.click(screen.getByRole("menuitem", { name: "个人中心" }));

    expect(mocks.navigate).toHaveBeenCalledWith("/profile");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });

  it("logs out and redirects to login", async () => {
    const user = userEvent.setup();
    render(<TopBar />);

    await user.click(await screen.findByRole("button", { name: /alice/ }));
    await user.click(screen.getByRole("menuitem", { name: "退出登录" }));

    await waitFor(() => expect(mocks.logout).toHaveBeenCalledTimes(1));
    expect(mocks.navigate).toHaveBeenCalledWith("/login", { replace: true });
  });
});
