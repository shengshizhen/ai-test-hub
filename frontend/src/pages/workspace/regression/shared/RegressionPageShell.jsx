export default function RegressionPageShell({
  title,
  description,
  stats = [],
  actions,
  children,
  className = "",
}) {
  return (
    <div className={`page automation-page ${className}`.trim()}>
      <div className="automation-page-header">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        {actions && <div className="automation-page-actions">{actions}</div>}
      </div>
      <div className="stats-row automation-stats">
        {stats.map((stat) => (
          <div key={stat.label} className="stat-card">
            <div className="label">{stat.label}</div>
            <div className="value">{stat.value}</div>
            {stat.sub && <div className="sub">{stat.sub}</div>}
          </div>
        ))}
      </div>
      {children}
    </div>
  );
}
