export default function RegressionEmptyState({ state = "empty", message = "暂无数据", children }) {
  if (state === "loading") {
    return (
      <div className="regression-skeleton" aria-hidden="true" data-testid="regression-skeleton">
        {Array.from({ length: 5 }).map((_, row) => (
          <div key={row} className="regression-skeleton-row">
            {[40, 24, 18, 14, 10].map((width, cell) => (
              <div key={cell} className="regression-skeleton-cell" style={{ width: `${width}%` }} />
            ))}
          </div>
        ))}
      </div>
    );
  }

  if (state === "error") {
    return <div className="automation-empty" role="alert">{message}</div>;
  }

  return <div className="automation-empty">{children || message}</div>;
}
