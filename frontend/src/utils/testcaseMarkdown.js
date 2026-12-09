const ADOPTION_HEADER = "采纳标注";
const ADOPTED = "已采纳";
const NOT_ADOPTED = "未采纳";
const STEP_MARK_PREFIX = "adopted-step";

function splitMarkdownRow(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function isSeparatorRow(cells) {
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell));
}

export function parseMarkdownTable(content) {
  const lines = (content || "").split(/\r?\n/);
  const start = lines.findIndex((line, index) => {
    if (!line.trim().startsWith("|")) return false;
    const next = lines[index + 1];
    return Boolean(next && isSeparatorRow(splitMarkdownRow(next)));
  });
  if (start < 0) return null;
  const headers = splitMarkdownRow(lines[start]);
  const rows = [];
  for (let index = start + 2; index < lines.length; index += 1) {
    const line = lines[index];
    if (!line.trim().startsWith("|")) break;
    const cells = splitMarkdownRow(line);
    if (cells.length) rows.push(cells);
  }
  return rows.length ? { headers, rows } : null;
}

export function setMarkdownTableRowAdopted(content, rowIndex, adopted) {
  const lines = (content || "").split(/\r?\n/);
  const start = lines.findIndex((line, index) => {
    if (!line.trim().startsWith("|")) return false;
    const next = lines[index + 1];
    return Boolean(next && isSeparatorRow(splitMarkdownRow(next)));
  });
  if (start < 0) return content;
  const headers = splitMarkdownRow(lines[start]);
  let adoptionIndex = headers.indexOf(ADOPTION_HEADER);
  if (adoptionIndex < 0) {
    headers.push(ADOPTION_HEADER);
    adoptionIndex = headers.length - 1;
    lines[start] = `| ${headers.join(" | ")} |`;
    const separators = splitMarkdownRow(lines[start + 1]);
    while (separators.length < headers.length) separators.push("---");
    lines[start + 1] = `| ${separators.join(" | ")} |`;
  }
  const targetLine = start + 2 + rowIndex;
  if (!lines[targetLine]?.trim().startsWith("|")) return lines.join("\n");
  const cells = splitMarkdownRow(lines[targetLine]);
  while (cells.length < headers.length) cells.push("");
  cells[adoptionIndex] = adopted ? ADOPTED : NOT_ADOPTED;
  lines[targetLine] = `| ${cells.join(" | ")} |`;
  return lines.join("\n");
}

export function setMarkdownTableRowsAdopted(content, adoptedRows) {
  let next = content;
  const table = parseMarkdownTable(next);
  if (!table) return next;
  table.rows.forEach((_row, rowIndex) => {
    next = setMarkdownTableRowAdopted(next, rowIndex, adoptedRows.has(rowIndex));
  });
  return next;
}

export function isAdoptedCell(value) {
  return String(value || "").trim() === ADOPTED;
}

const TESTCASE_BLOCK_RE = /```(?:markdown|md)?\s*([\s\S]*?#\s*测试用例[\s\S]*?)```/i;
const CASE_HEADING_RE = /^#{3,4}\s*(tc-[^:\s]+)\s*[:：]\s*(.+)$/i;
const MODULE_HEADING_RE = /^##\s+(.+)$/;
const PRECONDITION_HEADING_RE = /^#####\s*pc\s*[:：]?\s*(.*)$/i;
const STEP_HEADING_RE = /^#####\s*步骤\s*(\d*)\s*[:：]\s*(.*)$/i;
const RESULT_HEADING_RE = /^######\s*结果\s*(\d*)\s*[:：]\s*(.*)$/i;
const DETAIL_HEADING_RE = /^######\s+(.+)$/;

function escapeRegExp(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function splitGeneratedTestcaseContent(content) {
  const source = content || "";
  const match = TESTCASE_BLOCK_RE.exec(source);
  if (!match) {
    if (/^#\s*测试用例\s*$/im.test(source)) {
      return { summary: "", testcaseMarkdown: source.trim() };
    }
    return { summary: source, testcaseMarkdown: "" };
  }
  const summary = `${source.slice(0, match.index)}${source.slice(match.index + match[0].length)}`.trim();
  return {
    summary,
    testcaseMarkdown: match[1].trim(),
  };
}

export function parseHeadingTestcases(content) {
  const lines = (content || "").split(/\r?\n/);
  const cases = [];
  let current = null;
  for (const line of lines) {
    const match = CASE_HEADING_RE.exec(line.trim());
    if (match) {
      if (current) cases.push(current);
      current = {
        id: match[1],
        title: match[2].trim(),
        key: `${match[1]}:${match[2].trim()}`,
        lines: [line],
      };
      continue;
    }
    if (current) current.lines.push(line);
  }
  if (current) cases.push(current);
  return cases.map((item) => ({
    ...item,
    content: item.lines.join("\n").trim(),
  }));
}

function createHeadingCase(moduleName, id, title) {
  return {
    moduleName,
    id,
    title,
    key: `${id}:${title}`,
    precondition: "",
    steps: [],
    pendingDetail: "",
  };
}

export function parseHeadingTestcaseRows(content) {
  const lines = (content || "").split(/\r?\n/);
  const cases = [];
  let moduleName = "";
  let current = null;

  const pushCurrent = () => {
    if (!current) return;
    cases.push(current);
    current = null;
  };

  for (const line of lines) {
    const trimmed = line.trim();
    const moduleMatch = MODULE_HEADING_RE.exec(trimmed);
    if (moduleMatch) {
      moduleName = moduleMatch[1].trim();
      continue;
    }

    const caseMatch = CASE_HEADING_RE.exec(trimmed);
    if (caseMatch) {
      pushCurrent();
      current = createHeadingCase(moduleName, caseMatch[1], caseMatch[2].trim());
      continue;
    }

    if (!current) continue;

    const preconditionMatch = PRECONDITION_HEADING_RE.exec(trimmed);
    if (preconditionMatch) {
      const inlineValue = preconditionMatch[1].trim();
      current.precondition = inlineValue && inlineValue !== "前置条件" ? inlineValue : "";
      current.pendingDetail = "precondition";
      continue;
    }

    const stepMatch = STEP_HEADING_RE.exec(trimmed);
    if (stepMatch) {
      current.steps.push({
        stepNo: stepMatch[1] || String(current.steps.length + 1),
        step: stepMatch[2].trim(),
        result: "",
      });
      current.pendingDetail = "step";
      continue;
    }

    const resultMatch = RESULT_HEADING_RE.exec(trimmed);
    if (resultMatch) {
      const lastStep = current.steps[current.steps.length - 1];
      if (lastStep) lastStep.result = resultMatch[2].trim();
      current.pendingDetail = "";
      continue;
    }

    const detailMatch = DETAIL_HEADING_RE.exec(trimmed);
    if (detailMatch && current.pendingDetail === "precondition") {
      current.precondition = detailMatch[1].trim();
      current.pendingDetail = "";
    }
  }

  pushCurrent();

  return cases.flatMap((item) => {
    const steps = item.steps.length ? item.steps : [{ stepNo: "", step: "", result: "" }];
    return steps.map((step) => ({
      moduleName: item.moduleName,
      caseId: item.id,
      caseTitle: item.title,
      caseKey: item.key,
      rowKey: `${item.key}#step:${step.stepNo || "1"}`,
      precondition: item.precondition,
      stepNo: step.stepNo,
      step: step.step,
      result: step.result,
    }));
  });
}

export function hasAdoptionMark(content, caseKey) {
  return new RegExp(`<!--\\s*adopted:${escapeRegExp(caseKey)}\\s*-->`, "i").test(content || "");
}

export function hasStepAdoptionMark(content, rowKey) {
  return new RegExp(`<!--\\s*${STEP_MARK_PREFIX}:${escapeRegExp(rowKey)}\\s*-->`, "i").test(content || "");
}

export function hasAnyHeadingAdoptionMark(content) {
  return /<!--\s*adopted(?::|-step:)/i.test(content || "");
}

export function setHeadingTestcaseAdopted(fullContent, caseKey, adopted) {
  const marker = `<!-- adopted:${caseKey} -->`;
  const source = fullContent || "";
  const marked = hasAdoptionMark(source, caseKey);
  if (adopted && !marked) return `${source.trimEnd()}\n${marker}\n`;
  if (!adopted && marked) {
    return source.replace(new RegExp(`\\n?<!--\\s*adopted:${escapeRegExp(caseKey)}\\s*-->\\n?`, "ig"), "\n").trimEnd();
  }
  return source;
}

export function setHeadingTestcaseRowsAdopted(fullContent, selectedRowKeys) {
  const source = (fullContent || "")
    .replace(/\n?<!--\s*adopted:[\s\S]*?-->\n?/ig, "\n")
    .replace(/\n?<!--\s*adopted-step:[\s\S]*?-->\n?/ig, "\n")
    .trimEnd();
  const markers = [...selectedRowKeys].map((rowKey) => `<!-- ${STEP_MARK_PREFIX}:${rowKey} -->`);
  return markers.length ? `${source}\n${markers.join("\n")}\n` : source;
}

export function defaultHeadingRowsAdoptedContent(content) {
  const generated = splitGeneratedTestcaseContent(content);
  const rows = parseHeadingTestcaseRows(generated.testcaseMarkdown);
  if (!rows.length || hasAnyHeadingAdoptionMark(content)) return content;
  return setHeadingTestcaseRowsAdopted(content, new Set(rows.map((row) => row.rowKey)));
}

export function defaultMarkdownTableRowsAdoptedContent(content) {
  const table = parseMarkdownTable(content);
  if (!table) return content;
  const adoptionIndex = table.headers.indexOf(ADOPTION_HEADER);
  const hasExplicitAdoption = adoptionIndex >= 0 && table.rows.some((row) => String(row[adoptionIndex] || "").trim());
  if (hasExplicitAdoption) return content;
  return setMarkdownTableRowsAdopted(content, new Set(table.rows.map((_row, rowIndex) => rowIndex)));
}

export function defaultTestcaseAdoptedContent(content) {
  const generated = splitGeneratedTestcaseContent(content);
  if (parseHeadingTestcaseRows(generated.testcaseMarkdown).length > 0) {
    return defaultHeadingRowsAdoptedContent(content);
  }
  return defaultMarkdownTableRowsAdoptedContent(content);
}
