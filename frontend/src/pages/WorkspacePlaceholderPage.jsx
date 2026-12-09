export default function WorkspacePlaceholderPage({ title, description }) {
  return (
    <div className="page">
      <div className="project-table-container">
        <div className="project-table-header">
          <h3>{title}</h3>
        </div>
        <div style={{ padding: 32 }}>
          <p className="hint">{description || "功能建设中，后续将在这里承载对应工作台能力。"}</p>
        </div>
      </div>
    </div>
  );
}
