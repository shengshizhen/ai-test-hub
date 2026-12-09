const FILE_TYPES = [
  { label: "📄MD", title: "Markdown", accept: ".md" },
  { label: "📊CSV", title: "CSV", accept: ".csv" },
  { label: "📋JSON", title: "JSON", accept: ".json" },
  { label: "📊Excel", title: "Excel", accept: ".xlsx,.xls" },
  { label: "📘Word", title: "Word", accept: ".docx" },
];

export default function AttachmentTypeButtons({ onFileType, onUrl }) {
  return (
    <>
      {FILE_TYPES.map((type) => (
        <button
          key={type.label}
          type="button"
          onClick={() => onFileType(type.accept)}
          title={type.title}
        >
          {type.label}
        </button>
      ))}
      <button type="button" onClick={onUrl} title="URL">
        🔗URL
      </button>
    </>
  );
}