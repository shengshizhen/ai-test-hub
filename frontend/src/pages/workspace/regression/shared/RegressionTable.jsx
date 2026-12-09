import { useMemo, useState } from "react";
import RegressionEmptyState from "./RegressionEmptyState.jsx";

function cellValue(value, truncate) {
  if (!truncate || value === null || value === undefined) return value ?? "-";
  const text = String(value);
  return <span className="regression-truncated-cell" title={text}>{text}</span>;
}

function TableRows({ columns, rows, rowOffset = 0 }) {
  return rows.map((row, index) => (
    <tr key={row.id ?? row.key ?? rowOffset + index} data-testid="regression-table-row">
      {columns.map((column) => (
        <td key={column.key} className={column.sticky ? "regression-sticky-column" : undefined} style={column.width ? { width: column.width } : undefined}>
          {column.render ? column.render(row, rowOffset + index) : cellValue(row[column.key], column.truncate)}
        </td>
      ))}
    </tr>
  ));
}

function VirtualTable({ columns, rows, rowHeight, height, tableClassName }) {
  const [scrollTop, setScrollTop] = useState(0);
  const overscan = 3;
  const visibleCount = Math.max(1, Math.ceil(height / rowHeight));
  const start = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
  const end = Math.min(rows.length, start + visibleCount + overscan * 2);
  const visibleRows = useMemo(() => rows.slice(start, end), [rows, start, end]);
  return (
    <div className={`automation-table-wrap regression-virtual-table-wrap ${tableClassName}`.trim()} style={{ height, maxHeight: height, overflowY: "auto" }} data-testid="regression-virtual-table" onScroll={(event) => setScrollTop(event.currentTarget.scrollTop)}>
      <table className="automation-table regression-virtual-table">
        <thead><tr>{columns.map((column) => <th key={column.key} className={column.sticky ? "regression-sticky-column" : undefined} style={column.width ? { width: column.width } : undefined}>{column.title}</th>)}</tr></thead>
        <tbody>
          {start > 0 && <tr className="regression-virtual-spacer" aria-hidden="true"><td colSpan={columns.length} style={{ height: start * rowHeight }} /></tr>}
          <TableRows columns={columns} rows={visibleRows} rowOffset={start} />
          {end < rows.length && <tr className="regression-virtual-spacer" aria-hidden="true"><td colSpan={columns.length} style={{ height: (rows.length - end) * rowHeight }} /></tr>}
        </tbody>
      </table>
    </div>
  );
}

export default function RegressionTable({
  columns,
  rows = [],
  loading = false,
  empty = "暂无数据",
  tableClassName = "",
  virtualized = false,
  virtualRowHeight = 48,
  virtualHeight = 520,
}) {
  if (virtualized && !loading && rows.length > 0) {
    return <VirtualTable columns={columns} rows={rows} rowHeight={virtualRowHeight} height={virtualHeight} tableClassName={tableClassName} />;
  }

  return (
    <div className={`automation-table-wrap ${tableClassName}`.trim()}>
      <table className="automation-table">
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                className={column.sticky ? "regression-sticky-column" : undefined}
                style={column.width ? { width: column.width } : undefined}
              >
                {column.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading ? (
            <tr><td className="automation-empty" colSpan={columns.length}><RegressionEmptyState state="loading" /></td></tr>
          ) : rows.length === 0 ? (
            <tr><td className="automation-empty" colSpan={columns.length}><RegressionEmptyState message={empty} /></td></tr>
          ) : <TableRows columns={columns} rows={rows} />}
        </tbody>
      </table>
    </div>
  );
}
