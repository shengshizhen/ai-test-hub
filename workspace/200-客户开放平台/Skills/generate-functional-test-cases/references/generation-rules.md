# Generation Rules

## Required hierarchy

Use Markdown headings as the only structural source for XMind. A compatible baseline is:

```markdown
# 测试用例
## 功能分组
### 子功能分组
#### tc-p1:用例标题
##### pc:前置条件
###### 前置条件内容
##### 步骤1:单一、可执行的操作
###### 结果1:该操作对应的可观察结果
##### 步骤2:下一项操作
###### 结果2:该操作对应的可观察结果
```

Grouping levels may be omitted only when the requirement has no meaningful sub-function split, but the root heading must remain `# 测试用例`, case headings must remain level 4, and all descendants must stay deeper than their parent. Do not exceed six Markdown heading levels.

The output must be raw Markdown only. Do not add preambles, workflow status, validation checklists, summaries, coverage tables, bullets, numbered lists, prose paragraphs, or code fences.

## Case title rules

- Start every case title with lowercase `tc-`.
- Use exactly `tc-p1:标题`, `tc-p2:标题`, or `tc-p3:标题`.
- Write every case title as a level-4 heading, for example `#### tc-p1:正确账号密码登录`.
- Do not use serial-number forms such as `tc-p1-001` or non-heading text such as `tc-p1 创建...`.
- Make the title identify the function, scenario type, and key condition.
- Do not reuse a title for different inputs or branches.

Priority meanings:

- `p1`: core happy path, availability blocker, severe data/security risk.
- `p2`: important exception, boundary, state transition, or common alternate path.
- `p3`: low-risk compatibility, presentation, convenience, or rare path.

## Step-result rules

- Write steps as `步骤N:...` and number them from 1 without gaps.
- Write the matching result as `结果N:...` with the same number.
- Place the result immediately after its step and exactly one heading level deeper.
- Give every step one direct result child. Split a step if it contains multiple independent actions.
- Describe observable UI, API, stored-data, message, state, or navigation outcomes.
- Do not use a later result to cover multiple earlier steps.

## Required metadata

Place exactly one precondition section under every case before the first step:

```markdown
##### pc:前置条件
###### 已登录且具备对应权限
```

Do not output `tx`, `owner`, or other metadata nodes unless the user explicitly asks for them in this invocation.

## Coverage design

For each explicit rule, consider:

1. Normal success flow.
2. Invalid, missing, duplicate, or malformed input.
3. Lower/upper boundary and just-inside/just-outside values.
4. Role, permission, login, and object-state differences.
5. Retry, repeat submission, idempotency, and concurrency when relevant.
6. Persistence, refresh, rollback, and downstream consistency when relevant.
7. User-visible validation and recovery behavior.

Do not force irrelevant security or performance cases into a purely functional request. Do not claim 100% coverage unless the requirement is complete and traceability has actually been checked.

## Quality gate

Reject or repair output when any of these is true:

- A case lacks the `tc-pN:` prefix.
- A case is not a level-4 heading.
- A case uses `tc-p1-001`, `tc-p2-001`, or any other serial-number form.
- A case does not contain exactly one `pc:前置条件` node before its first step.
- A step has no direct child result.
- Step and result numbering differ.
- The answer contains prose, bullets, numbered lists, code fences, summaries, or workflow/status text outside the Markdown heading tree.
- A result merely says “成功”, “正常”, or “符合预期” without an observable condition.
- The output adds unsupported business rules without labeling assumptions.
- Important explicit requirements have no corresponding case.
