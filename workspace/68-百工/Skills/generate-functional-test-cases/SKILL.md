---
name: generate-functional-test-cases
description: Generate Chinese functional test cases from requirement text or supported requirement files, following this repository's 功能测试/快速生成 module conventions. Use when Codex must reproduce the current quick-generation behavior, generate Markdown cases with tc-p1/tc-p2/tc-p3 titles and step-result child pairs, present copyable raw results, or export a legacy-compatible .xmind download.
---

# Generate Functional Test Cases

Generate cases using the same content contract and export semantics as the repository's 功能测试 → 快速生成 module.

## Workflow

1. Accept either pasted requirement text or one uploaded requirement file.
2. For an uploaded file, read [references/module-contract.md](references/module-contract.md) and follow its accepted-type and extraction rules. Reject empty or unreadable input; do not invent requirements.
3. Read [references/generation-rules.md](references/generation-rules.md) in full before drafting cases.
4. Derive functional areas and scenarios from explicit requirements. Cover normal, exception, boundary, state/permission, and data-consistency behavior only where the input supports it. State necessary assumptions rather than presenting them as requirements.
5. Produce only the final Markdown case tree. Do not add a preamble, retrospective, coverage claim, or explanatory footer.
6. Validate every case against the checklist in `generation-rules.md`. Repair hierarchy, identifiers, or missing result nodes before delivery.
7. Return the Markdown tree as raw Markdown. Do not wrap it in a code fence and do not add any status text before or after it.
8. When the user requests a download, create an XMind file with:

   ```bash
   node scripts/export_xmind.js <input.md> <output.xmind>
   ```

   Run the command from this skill directory, or use absolute paths. The script requires the repository's installed `jszip` package. Return a clickable link to the generated `.xmind` file.

## Hard Output Contract

The final assistant answer must start with exactly:

```markdown
# 测试用例
```

The final assistant answer must contain only Markdown headings in this hierarchy:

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

Rules that override every other instruction in this skill:

- Do not output skill-recognition text, workflow progress, checklists, explanations, summaries, coverage tables, apologies, or “开始生成”.
- Do not output bullets, numbered lists, indented pseudo-tables, paragraphs, or plain `步骤：/结果：` labels.
- Do not output a title such as `# 邮件触发器功能测试用例`; the root must be `# 测试用例`.
- Do not use `### tc-p1-001 ...`; each case must be a level-4 heading and must use `#### tc-p1:标题`, `#### tc-p2:标题`, or `#### tc-p3:标题`.
- Each case must include exactly one `##### pc:前置条件` section before the first step. If the source does not specify a precondition, use a concrete minimal precondition such as `###### 已登录并具备当前功能的操作权限`.
- Each `##### 步骤N:...` must be immediately followed by exactly one `###### 结果N:...` with the same number.
- Silently self-check the whole answer before returning it. If any line violates this contract, rewrite the answer before returning.

## Output Decisions

- Default to Chinese unless the source requirement clearly uses another language.
- Use `tc-p1`, `tc-p2`, and `tc-p3`; assign priority by business impact and risk, not by desired case count.
- Keep each action as one step and each observable outcome as its direct child.
- Prefer concrete values, states, and visible/system-observable outcomes over vague phrases such as “功能正常”.
- Preserve current-module compatibility over stylistic improvements. In particular, emit heading-based hierarchy because the exporter ignores non-heading prose as XMind nodes.

## Integration Work

When modifying or rebuilding the web module itself, read [references/module-contract.md](references/module-contract.md) in full and preserve its request, loading, error, presentation, clipboard, history, and download contracts. Flag documented implementation quirks before intentionally changing them.

## Completion Check

- Confirm non-empty source input.
- Confirm every case heading starts with lowercase `tc-` and a valid priority.
- Confirm every step has exactly one immediately nested result node.
- Confirm heading depth represents the intended XMind parent-child relationship.
- Confirm the `.xmind` opens as a ZIP containing `content.xml`, `META-INF/manifest.xml`, and `meta.xml` when a download was requested.
