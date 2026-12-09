import { useEffect, useState } from "react";
import MarkdownReport from "./MarkdownReport.jsx";
import {
  hasAdoptionMark,
  hasAnyHeadingAdoptionMark,
  hasStepAdoptionMark,
  isAdoptedCell,
  parseHeadingTestcaseRows,
  parseMarkdownTable,
  setHeadingTestcaseRowsAdopted,
  setMarkdownTableRowsAdopted,
  splitGeneratedTestcaseContent,
} from "../utils/testcaseMarkdown.js";

export default function TestcaseMarkdownTable({ content, onChange, readOnly }) {
  const generated = splitGeneratedTestcaseContent(content);
  const headingRows = parseHeadingTestcaseRows(generated.testcaseMarkdown);
  if (headingRows.length > 0) {
    return <HeadingTestcaseRowsTable content={content} generated={generated} rows={headingRows} onChange={onChange} readOnly={readOnly} />;
  }

  const table = parseMarkdownTable(content);
  if (!table) return <MarkdownReport content={content} />;
  return <MarkdownRowsTable content={content} table={table} onChange={onChange} readOnly={readOnly} />;
}

function initialHeadingSelection(content, rows) {
  const hasMarkers = hasAnyHeadingAdoptionMark(content);
  return new Set(rows
    .filter((row) => !hasMarkers || hasStepAdoptionMark(content, row.rowKey) || hasAdoptionMark(content, row.caseKey))
    .map((row) => row.rowKey));
}

function HeadingTestcaseRowsTable({ content, generated, rows, onChange, readOnly }) {
  const [selectedRows, setSelectedRows] = useState(() => initialHeadingSelection(content, rows));

  useEffect(() => {
    setSelectedRows(initialHeadingSelection(content, rows));
  }, [content, rows]);

  const toggleRow = (rowKey, adopted) => {
    const nextSelected = new Set(selectedRows);
    if (adopted) nextSelected.add(rowKey);
    else nextSelected.delete(rowKey);
    setSelectedRows(nextSelected);
    onChange?.(setHeadingTestcaseRowsAdopted(content, nextSelected));
  };

  return (
    <div className="testcase-table-panel">
      {generated.summary && <MarkdownReport content={generated.summary} />}
      <div className="testcase-table-hint">默认全选；勾选状态只在页面本地保留，点击“通过”后一次性写回报告内容。</div>
      <div className="table-wrap">
        <table className="testcase-table testcase-adoption-list" aria-label="测试用例采纳列表">
          <thead>
            <tr>
              <th>采纳</th>
              <th>模块名称</th>
              <th>用例编号</th>
              <th>用例标题</th>
              <th>前置条件</th>
              <th>步骤</th>
              <th>结果</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => {
              const adopted = selectedRows.has(row.rowKey);
              return (
                <tr key={`${row.rowKey}-${rowIndex}`} className={adopted ? "is-adopted" : ""}>
                  <td>
                    <input
                      type="checkbox"
                      checked={adopted}
                      disabled={readOnly}
                      onChange={(event) => toggleRow(row.rowKey, event.target.checked)}
                      aria-label={`采纳 ${row.caseTitle} 步骤${row.stepNo || rowIndex + 1}`}
                    />
                  </td>
                  <td>{row.moduleName || "—"}</td>
                  <td>{row.caseId || "—"}</td>
                  <td>{row.caseTitle || "—"}</td>
                  <td>{row.precondition || "—"}</td>
                  <td>{row.step || "—"}</td>
                  <td>{row.result || "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function initialMarkdownSelection(table, adoptionIndex) {
  return new Set(table.rows
    .map((row, rowIndex) => ({ row, rowIndex }))
    .filter(({ row }) => adoptionIndex < 0 || isAdoptedCell(row[adoptionIndex]))
    .map(({ rowIndex }) => rowIndex));
}

function MarkdownRowsTable({ content, table, onChange, readOnly }) {
  const adoptionIndex = table.headers.indexOf("采纳标注");
  const visibleHeaders = table.headers.filter((_header, index) => index !== adoptionIndex);
  const titleIndex = table.headers.findIndex((header) => /编号|ID|标题|名称/.test(header));
  const [selectedTableRows, setSelectedTableRows] = useState(() => initialMarkdownSelection(table, adoptionIndex));

  useEffect(() => {
    setSelectedTableRows(initialMarkdownSelection(table, adoptionIndex));
  }, [content, table, adoptionIndex]);

  const toggle = (rowIndex, adopted) => {
    const nextSelected = new Set(selectedTableRows);
    if (adopted) nextSelected.add(rowIndex);
    else nextSelected.delete(rowIndex);
    setSelectedTableRows(nextSelected);
    onChange?.(setMarkdownTableRowsAdopted(content, nextSelected));
  };

  return (
    <div className="testcase-table-panel">
      <div className="testcase-table-hint">勾选“采纳”后会写回报告内容，后续节点可读取采纳标注。</div>
      <div className="table-wrap">
        <table className="testcase-table" aria-label="用例生成结果">
          <thead>
            <tr>
              <th>采纳</th>
              {visibleHeaders.map((header) => <th key={header}>{header}</th>)}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, rowIndex) => {
              const adopted = selectedTableRows.has(rowIndex);
              const label = row[titleIndex] || row[0] || `第 ${rowIndex + 1} 条用例`;
              return (
                <tr key={`${rowIndex}-${label}`} className={adopted ? "is-adopted" : ""}>
                  <td>
                    <label className="testcase-adoption-check">
                      <input
                        type="checkbox"
                        checked={adopted}
                        disabled={readOnly}
                        onChange={(event) => toggle(rowIndex, event.target.checked)}
                        aria-label={`标注采纳 ${label}`}
                      />
                      <span>{adopted ? "已采纳" : "未采纳"}</span>
                    </label>
                  </td>
                  {row.filter((_cell, index) => index !== adoptionIndex).map((cell, index) => (
                    <td key={`${rowIndex}-${index}`}>{cell || "—"}</td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
