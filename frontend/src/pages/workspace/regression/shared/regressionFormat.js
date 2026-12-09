export function formatRegressionTime(value) {
  if (!value) return "-";
  const source = value instanceof Date ? value : String(value);
  const normalized = source instanceof Date || /(?:Z|[+-]\d{2}:?\d{2})$/i.test(source)
    ? source
    : `${source}+08:00`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(date);
}
