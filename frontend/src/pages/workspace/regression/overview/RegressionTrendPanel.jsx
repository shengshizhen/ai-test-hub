export default function RegressionTrendPanel({ trend = [] }) {
  if (trend.length === 0) return null;
  const maxTrend = Math.max(1, ...trend.map((day) => day.count));

  return (
    <div className="automation-card">
      <div className="automation-page-header"><div><h3>近 7 天任务趋势</h3></div></div>
      <div className="regression-trend">
        {trend.map((day) => (
          <div
            key={day.date}
            className="regression-trend-day"
            title={`${day.date} · 总数 ${day.count} · 通过 ${day.passed} / 失败 ${day.failed}`}
          >
            <div
              className="regression-trend-bar"
              style={{ height: `${Math.max(2, (day.count / maxTrend) * 60)}px` }}
            >
              <span>{day.count}</span>
            </div>
            <div className="regression-trend-label">{day.date.slice(5)}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
