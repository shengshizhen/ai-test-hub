import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

import TestcaseMarkdownTable from "./TestcaseMarkdownTable.jsx";

const CONTENT = [
  "| 用例编号 | 用例标题 | 前置条件 | 操作步骤 | 预期结果 |",
  "| --- | --- | --- | --- | --- |",
  "| TC-001 | 登录成功 | 已注册 | 输入账号密码 | 进入首页 |",
  "| TC-002 | 登录失败 | 已注册 | 输入错误密码 | 提示错误 |",
].join("\n");

const GENERATED_CONTENT = [
  "测试用例文件已重新生成，输出到 `projects/百工-8/2026-07-22/邮件触发器-22/功能测试用例-邮件触发器.md`。",
  "",
  "## 📋 用例生成总结",
  "",
  "| 维度 | 数据 |",
  "|------|------|",
  "| **用例总数** | 94 条 |",
  "",
  "```markdown",
  "# 测试用例",
  "",
  "## 触发器创建入口",
  "",
  "### tc-p1:创建邮件触发器-正常流程",
  "##### pc:前置条件",
  "###### 已登录且具备Agent编辑权限，当前Agent处于草稿态",
  "##### 步骤1:在左侧「Agent配置」面板 → 触发器区域 → 点击「+」按钮",
  "###### 结果1:弹出触发事件选择列表，列表中包含「邮件触发（IMAP）」选项",
  "##### 步骤2:选择「邮件触发（IMAP）」",
  "###### 结果2:进入邮件触发器配置页面",
  "",
  "### tc-p2:创建邮件触发器-权限不足",
  "##### pc:前置条件",
  "###### 已登录但不具备Agent编辑权限",
  "##### 步骤1:进入触发器区域",
  "###### 结果1:「+」按钮不可点击",
  "```",
].join("\n");

const DUPLICATE_CASE_IDS_CONTENT = [
  "```markdown",
  "# 测试用例",
  "## 登录模块",
  "### 正常登录",
  "#### tc-p1:正确账号密码登录",
  "##### 步骤1:打开登录页面",
  "###### 结果1:显示用户名和密码输入框",
  "## 注册模块",
  "### 正常注册",
  "#### tc-p1:手机号注册成功",
  "##### 步骤1:输入手机号",
  "###### 结果1:注册成功",
  "```",
].join("\n");

test("renders markdown test cases as selectable table rows", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<TestcaseMarkdownTable content={CONTENT} onChange={onChange} readOnly={false} />);

  expect(screen.getByRole("table", { name: "用例生成结果" })).toBeInTheDocument();
  expect(screen.getByText("TC-001")).toBeInTheDocument();
  expect(screen.getByText("登录失败")).toBeInTheDocument();

  await user.click(screen.getByRole("checkbox", { name: "标注采纳 TC-001" }));

  expect(onChange).toHaveBeenCalledWith(expect.stringContaining("已采纳"));
});

test("keeps non testcase markdown readable when no markdown table is present", () => {
  render(<TestcaseMarkdownTable content={"# 用例说明\n\n暂无表格"} readOnly={false} />);

  expect(screen.getByText("用例说明")).toBeInTheDocument();
});

test("renders summary as markdown and testcase headings as selectable cases", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<TestcaseMarkdownTable content={GENERATED_CONTENT} onChange={onChange} readOnly={false} />);

  expect(screen.getByText(/用例生成总结/)).toBeInTheDocument();
  expect(screen.getByText("94 条")).toBeInTheDocument();
  expect(screen.getByRole("table", { name: "测试用例采纳列表" })).toBeInTheDocument();
  expect(screen.getAllByText("创建邮件触发器-正常流程")).toHaveLength(2);
  expect(screen.queryByRole("checkbox", { name: /用例总数/ })).not.toBeInTheDocument();

  const checkboxes = screen.getAllByRole("checkbox");
  expect(checkboxes).toHaveLength(3);
  expect(checkboxes.every((checkbox) => checkbox.checked)).toBe(true);
  expect(screen.queryByText("未采纳")).not.toBeInTheDocument();

  await user.click(screen.getByRole("checkbox", { name: "采纳 创建邮件触发器-正常流程 步骤1" }));

  const nextContent = onChange.mock.calls[0][0];
  expect(nextContent).not.toContain("<!-- adopted-step:tc-p1:创建邮件触发器-正常流程#step:1 -->");
  expect(nextContent).toContain("<!-- adopted-step:tc-p1:创建邮件触发器-正常流程#step:2 -->");
});

test("uses a unique adoption key for duplicate tc ids", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<TestcaseMarkdownTable content={DUPLICATE_CASE_IDS_CONTENT} onChange={onChange} readOnly={false} />);

  await user.click(screen.getByRole("checkbox", { name: "采纳 手机号注册成功 步骤1" }));

  const nextContent = onChange.mock.calls[0][0];
  expect(nextContent).not.toContain("<!-- adopted-step:tc-p1:手机号注册成功#step:1 -->");
  expect(nextContent).toContain("<!-- adopted-step:tc-p1:正确账号密码登录#step:1 -->");
});

test("renders heading testcases as excel-like step rows", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<TestcaseMarkdownTable content={GENERATED_CONTENT} onChange={onChange} readOnly={false} />);

  const table = screen.getByRole("table", { name: "测试用例采纳列表" });
  expect(table).toHaveTextContent("模块名称");
  expect(table).toHaveTextContent("用例编号");
  expect(table).toHaveTextContent("用例标题");
  expect(table).toHaveTextContent("前置条件");
  expect(table).toHaveTextContent("步骤");
  expect(table).toHaveTextContent("结果");
  expect(screen.getAllByText("触发器创建入口")).toHaveLength(3);
  expect(screen.getAllByText("tc-p1")).toHaveLength(2);
  expect(screen.getAllByText("已登录且具备Agent编辑权限，当前Agent处于草稿态")).toHaveLength(2);
  expect(screen.getByText("在左侧「Agent配置」面板 → 触发器区域 → 点击「+」按钮")).toBeInTheDocument();
  expect(screen.getByText("弹出触发事件选择列表，列表中包含「邮件触发（IMAP）」选项")).toBeInTheDocument();
  expect(screen.getByText("选择「邮件触发（IMAP）」")).toBeInTheDocument();
  expect(screen.getByText("进入邮件触发器配置页面")).toBeInTheDocument();

  const caseCheckboxes = screen.getAllByRole("checkbox", { name: /采纳 创建邮件触发器-正常流程 步骤/ });
  expect(caseCheckboxes).toHaveLength(2);
  await user.click(caseCheckboxes[1]);

  const nextContent = onChange.mock.calls[0][0];
  expect(caseCheckboxes[0].checked).toBe(true);
  expect(caseCheckboxes[1].checked).toBe(false);
  expect(nextContent).toContain("<!-- adopted-step:tc-p1:创建邮件触发器-正常流程#step:1 -->");
  expect(nextContent).not.toContain("<!-- adopted-step:tc-p1:创建邮件触发器-正常流程#step:2 -->");
});
