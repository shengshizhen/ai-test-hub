import { useState } from "react";

const BASE_FORMATS = [
  { value: "md", label: "Markdown (.md)" },
  { value: "txt", label: "纯文本 (.txt)" },
  { value: "docx", label: "Word (.docx)" },
];

export default function ReportDownloadMenu({ disabled, busy, onDownload, extraFormats = [] }) {
  const [open, setOpen] = useState(false);
  const formats = [...BASE_FORMATS, ...extraFormats];
  const choose = async (format) => {
    setOpen(false);
    await onDownload(format);
  };
  return (
    <div className="report-download-menu">
      <button
        type="button"
        className="btn btn-sm"
        disabled={disabled || busy}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="M12 3v12m0 0 5-5m-5 5-5-5M5 21h14" />
        </svg>
        {busy ? "下载中…" : "下载"}
      </button>
      {open && (
        <div className="report-download-options" role="menu">
          {formats.map((item) => (
            <button type="button" role="menuitem" key={item.value} onClick={() => choose(item.value)}>
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
