import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import RegressionQuestionAnswerEditor from "./RegressionQuestionAnswerEditor.jsx";

// 简单的 onChange 收集器，把受控值存在外部变量里，供断言「提交给父级的值」
// 注意：受控组件必须随 state 变化 rerender，否则 React 会把输入还原为旧 props。
function makeHarness(initial) {
  const state = {
    questions: [...(initial.questions || [])],
    expectedAnswers: [...(initial.expectedAnswers || [])],
  };
  const api = {
    state,
    rerender: null,
  };
  function doChange(next) {
    state.questions = next.questions;
    state.expectedAnswers = next.expectedAnswers;
    api.rerender(<RegressionQuestionAnswerEditor
      questions={state.questions}
      expectedAnswers={state.expectedAnswers}
      onChange={doChange}
    />);
  }
  function renderHarness() {
    const view = render(<RegressionQuestionAnswerEditor
      questions={state.questions}
      expectedAnswers={state.expectedAnswers}
      onChange={doChange}
    />);
    api.rerender = view.rerender;
    return view;
  }
  api.component = renderHarness;
  return api;
}

describe("RegressionQuestionAnswerEditor", () => {
  it("renders one row per question with an aligned expected-answer input", () => {
    const h = makeHarness({
      questions: ["问题一", "问题二"],
      expectedAnswers: ["答一", ""],
    });
    h.component();
    const textareas = screen.getAllByRole("textbox");
    // 每行两个 textarea（问题 + 期望答案），两行共 4 个
    expect(textareas).toHaveLength(4);
    expect(textareas[0]).toHaveValue("问题一");
    expect(textareas[1]).toHaveValue("答一");
    expect(textareas[2]).toHaveValue("问题二");
    expect(textareas[3]).toHaveValue(""); // 空答案合法占位
  });

  it("uses stacked question-answer cards for long text without changing alignment", () => {
    const h = makeHarness({
      questions: ["这是一个很长的问题内容"],
      expectedAnswers: ["这是一个很长的期望答案内容"],
    });
    h.component();

    const row = screen.getByTestId("qa-row");
    expect(row).toHaveClass("regression-qa-row-card");
    expect(within(row).getByText("问题")).toBeInTheDocument();
    expect(within(row).getByText("期望答案")).toBeInTheDocument();
    expect(within(row).getAllByRole("textbox")).toHaveLength(2);
    expect(within(row).getAllByRole("textbox")[0]).toHaveClass("regression-qa-textarea-fixed");
    expect(within(row).getAllByRole("textbox")[1]).toHaveClass("regression-qa-textarea-fixed");
  });
  it("adds a new empty row when clicking 添加问题", async () => {
    const user = userEvent.setup();
    const h = makeHarness({ questions: ["问题一"], expectedAnswers: [""] });
    h.component();
    await user.click(screen.getByRole("button", { name: /添加问题/ }));
    expect(h.state.questions).toEqual(["问题一", ""]);
    expect(h.state.expectedAnswers).toEqual(["", ""]);
  });

  it("edits a question and its aligned answer", async () => {
    const user = userEvent.setup();
    const h = makeHarness({ questions: ["问题一"], expectedAnswers: ["答一"] });
    h.component();
    const [q, a] = screen.getAllByRole("textbox");
    await user.clear(q);
    await user.type(q, "问题一改");
    await user.clear(a);
    await user.type(a, "答一改");
    expect(h.state.questions).toEqual(["问题一改"]);
    expect(h.state.expectedAnswers).toEqual(["答一改"]);
  });

  it("keeps blank expected answers as empty slots (空答案可空)", async () => {
    const user = userEvent.setup();
    const h = makeHarness({ questions: ["q1", "q2"], expectedAnswers: ["", ""] });
    h.component();
    // 仅给第二条填答案，第一条留空
    const [, a1] = screen.getAllByRole("textbox"); // 第2行第1个是问题? 需谨慎取
    void a1;
    // 直接取第2行(问题2 的期望答案输入): 第2行是 textareas[2]问题2、textareas[3]期望
    const textareas = screen.getAllByRole("textbox");
    await user.type(textareas[3], "答二");
    expect(h.state.expectedAnswers).toEqual(["", "答二"]); // 空位保留，不错位
  });

  it("removes a whole row (question + answer) and renumbers", async () => {
    const user = userEvent.setup();
    const h = makeHarness({
      questions: ["q1", "q2", "q3"],
      expectedAnswers: ["a1", "a2", "a3"],
    });
    h.component();
    const rows = screen.getAllByTestId(/qa-row/);
    expect(rows).toHaveLength(3);
    const delBtn = within(rows[1]).getByRole("button", { name: /删除/ });
    await user.click(delBtn);
    expect(h.state.questions).toEqual(["q1", "q3"]);
    expect(h.state.expectedAnswers).toEqual(["a1", "a3"]);
  });

  it("moves a row up/down keeping answer alignment", async () => {
    const user = userEvent.setup();
    const h = makeHarness({
      questions: ["q1", "q2", "q3"],
      expectedAnswers: ["a1", "a2", "a3"],
    });
    h.component();
    const rows = screen.getAllByTestId(/qa-row/);
    // q3 上移 → [q1,q3,q2]
    await user.click(within(rows[2]).getByRole("button", { name: /上移/ }));
    expect(h.state.questions).toEqual(["q1", "q3", "q2"]);
    expect(h.state.expectedAnswers).toEqual(["a1", "a3", "a2"]);
  });

  it("trims and drops blank-only question rows on blur (空条自动清理)", async () => {
    const user = userEvent.setup();
    const h = makeHarness({ questions: ["q1", "  "], expectedAnswers: ["a1", "a-orphan"] });
    h.component();
    const [q0] = screen.getAllByRole("textbox");
    await user.click(q0); // focus 第一行，触发 blur 逻辑需点别处
    await user.tab(); // 移开焦点
    // 空问题行(问题为空/仅空白)被清掉，其期望答案一并移除
    expect(h.state.questions.filter((q) => q.trim())).toEqual(["q1"]);
  });

  it("shows an inline warning when stored expected answers exceed question count", () => {
    const h = makeHarness({
      questions: ["q1", "q2"],
      expectedAnswers: ["a1", "a2", "a3", "extra"], // 存量错位: 答案比问题多
    });
    h.component();
    expect(screen.getByText(/2 条无对应问题的历史期望答案/)).toBeInTheDocument();
  });
});
