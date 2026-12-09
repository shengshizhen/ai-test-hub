export default function StatsCard({ icon, value, label, color = "primary" }) {
  const formatted = typeof value === "number" ? value.toLocaleString() : value;

  return (
    <div
      className="stat-card-revamp"
      style={{ "--stat-color": `var(--${color})` }}
    >
      <div
        className="stat-card-revamp-icon"
        style={{ color: "var(--stat-color)" }}
      >
        {icon}
      </div>
      <div className="stat-card-revamp-value">{formatted}</div>
      <div className="stat-card-revamp-label">{label}</div>
    </div>
  );
}
