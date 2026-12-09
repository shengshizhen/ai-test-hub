import React from "react";

export default function PaginationControls({
  total,
  page,
  pageSize,
  pageSizeOptions = [10, 20, 50],
  onPageChange,
  onPageSizeChange,
}) {
  if (!total) return null;

  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const start = Math.max(1, Math.min(page - 2, pageCount - 4));
  const end = Math.min(pageCount, start + 4);
  const pages = Array.from({ length: end - start + 1 }, (_, index) => start + index);

  return (
    <div className="pagination">
      <span className="pagination-total">共 {total} 条</span>
      <div className="pagination-controls">
        <button type="button" className="btn pagination-button" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>上一页</button>
        {pages.map((value) => (
          <button
            key={value}
            type="button"
            className={`btn pagination-button${value === page ? " active" : ""}`}
            aria-current={value === page ? "page" : undefined}
            onClick={() => onPageChange(value)}
          >
            {value}
          </button>
        ))}
        <button type="button" className="btn pagination-button" disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>下一页</button>
        <select
          className="form-select pagination-size"
          value={pageSize}
          onChange={(event) => onPageSizeChange(Number(event.target.value))}
          aria-label="每页条数"
        >
          {pageSizeOptions.map((size) => <option key={size} value={size}>{size} 条/页</option>)}
        </select>
      </div>
    </div>
  );
}
