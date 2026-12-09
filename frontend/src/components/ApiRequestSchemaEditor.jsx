import { useEffect, useMemo, useRef, useState } from "react";

const BODY_MODES = [
  ["none", "none"],
  ["form-data", "form-data"],
  ["x-www-form-urlencoded", "urlencoded"],
  ["binary", "binary"],
  ["raw", "raw"],
];

const RAW_FORMATS = [
  ["json", "JSON", "application/json"],
  ["text", "Text", "text/plain"],
  ["xml", "XML", "application/xml"],
  ["html", "HTML", "text/html"],
];

function parameterRow(name = "", value = "", source = {}) {
  return {
    name: String(name || ""),
    value: source.value ?? value,
    data_type: source.data_type || "string",
    required: Boolean(source.required),
    enabled: source.enabled !== false,
    description: source.description || "",
    ...(source.value_type ? { value_type: source.value_type } : {}),
  };
}

export function normalizeParameterRows(value) {
  if (Array.isArray(value)) {
    return value.filter((item) => item && item.name).map((item) => parameterRow(item.name, item.value, item));
  }
  if (value && typeof value === "object") {
    return Object.entries(value).map(([name, item]) => parameterRow(name, item));
  }
  return [];
}

export function pathParameterNames(path) {
  return [...String(path || "").matchAll(/\{([A-Za-z_][\w.-]*)\}/g)].map((match) => match[1])
    .filter((name, index, rows) => rows.indexOf(name) === index);
}

function normalizeBody(body) {
  if (!body || (typeof body === "object" && !Array.isArray(body) && Object.keys(body).length === 0)) {
    return { type: "none" };
  }
  if (!body.type) return { type: "json", content: body, content_text: JSON.stringify(body, null, 2) };
  if (body.type === "json") {
    return { ...body, content_text: body.content_text ?? JSON.stringify(body.content ?? null, null, 2) };
  }
  if (["form-data", "x-www-form-urlencoded"].includes(body.type)) {
    return { ...body, fields: normalizeParameterRows(body.fields || body.params).map((item) => ({
      ...item,
      ...(body.type === "form-data" ? { value_type: item.value_type || "text" } : {}),
    })) };
  }
  if (body.type === "raw") return { type: "raw", content_type: body.content_type || "text/plain", content: body.content || "" };
  if (body.type === "binary") return { type: "binary", file: body.file || "", content_type: body.content_type || "application/octet-stream" };
  return { type: "none" };
}

export function normalizeRequestSchema(schema, path = "") {
  const source = schema && typeof schema === "object" ? schema : {};
  const existingPath = new Map(normalizeParameterRows(source.path).map((item) => [item.name, item]));
  return {
    schema_version: 2,
    path: pathParameterNames(path).map((name) => ({
      ...parameterRow(name, existingPath.get(name)?.value || "", existingPath.get(name)),
      required: true,
      enabled: true,
    })),
    query: normalizeParameterRows(source.query),
    headers: normalizeParameterRows(source.headers),
    body: normalizeBody(source.body),
  };
}

function splitAddress(value, pathOnly = false) {
  const text = String(value || "").trim();
  if (!text) return { address: "", query: [] };
  let address = text;
  let queryText = "";
  try {
    if (/^https?:\/\//i.test(text)) {
      const parsed = new URL(text);
      queryText = parsed.search.slice(1);
      parsed.search = "";
      parsed.hash = "";
      address = pathOnly ? parsed.pathname || "/" : parsed.toString().replace(/\/$/, parsed.pathname === "/" ? "/" : "");
    } else {
      [address, queryText = ""] = text.split("?", 2);
      address = address.split("#", 1)[0];
    }
  } catch {
    [address, queryText = ""] = text.split("?", 2);
  }
  if (pathOnly && address && !address.startsWith("/")) address = `/${address}`;
  return {
    address,
    query: [...new URLSearchParams(queryText).entries()].map(([name, value]) => parameterRow(name, value)),
  };
}

function mergeQueryRows(...groups) {
  const rows = [];
  const seen = new Set();
  groups.flat().forEach((item) => {
    if (!item?.name) return;
    const key = `${item.name}\u0000${JSON.stringify(item.value ?? "")}`;
    if (seen.has(key)) return;
    seen.add(key);
    rows.push(parameterRow(item.name, item.value, item));
  });
  return rows;
}

export function normalizeAddressFields(path, url, schema) {
  const pathResult = splitAddress(path, true);
  const urlResult = splitAddress(url, false);
  const normalized = normalizeRequestSchema(schema, pathResult.address);
  normalized.query = mergeQueryRows(pathResult.query, urlResult.query, normalized.query);
  return {
    path: pathResult.address,
    url: urlResult.address,
    request_schema: normalized,
    movedQueryCount: pathResult.query.length + urlResult.query.length,
  };
}

export function serializeRequestSchema(schema) {
  const normalized = normalizeRequestSchema(schema, "");
  normalized.path = normalizeParameterRows(schema?.path).map((item) => ({ ...item, required: true, enabled: true }));
  if (normalized.body.type === "json") {
    try {
      normalized.body = {
        type: "json",
        content: JSON.parse(schema.body.content_text ?? JSON.stringify(schema.body.content ?? null)),
      };
    } catch {
      throw new Error("JSON Body 不是合法 JSON");
    }
  }
  return normalized;
}

function ParameterTable({ label, rows, onChange, readOnly, allowAdd = true, formData = false }) {
  function update(index, fields) {
    onChange(rows.map((row, rowIndex) => rowIndex === index ? { ...row, ...fields } : row));
  }

  if (readOnly) {
    return rows.length ? (
      <div className="api-request-parameter-table-wrap">
        <table className="api-request-parameter-table">
          <thead><tr><th>参数名</th><th>参数值</th><th>类型</th><th>必填</th><th>描述</th></tr></thead>
          <tbody>{rows.map((row, index) => (
            <tr key={`${row.name}-${index}`}>
              <td title={row.name}>{row.name}</td>
              <td title={String(row.value ?? "")}>{String(row.value ?? "") || "-"}</td>
              <td>{formData ? row.value_type || "text" : row.data_type || "string"}</td>
              <td>{row.required ? "是" : "否"}</td>
              <td title={row.description || ""}>{row.description || "-"}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    ) : <div className="api-request-empty">暂无{label}参数</div>;
  }

  return (
    <div className="api-request-parameter-editor">
      <div className="api-request-parameter-table-wrap">
        <table className="api-request-parameter-table">
          <thead><tr><th>启用</th><th>参数名</th><th>参数值</th><th>{formData ? "值类型" : "数据类型"}</th><th>必填</th><th>描述</th><th>操作</th></tr></thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={`${label}-${index}`}>
                <td><input aria-label={`启用${label}参数${index + 1}`} type="checkbox" checked={row.enabled !== false} disabled={label === "Path"} onChange={(event) => update(index, { enabled: event.target.checked })} /></td>
                <td><input aria-label={`${label}参数名${index + 1}`} value={row.name} disabled={label === "Path"} onChange={(event) => update(index, { name: event.target.value })} /></td>
                <td><input aria-label={`${label}参数值${index + 1}`} value={row.value ?? ""} onChange={(event) => update(index, { value: event.target.value })} /></td>
                <td>{formData ? (
                  <select aria-label={`${label}值类型${index + 1}`} value={row.value_type || "text"} onChange={(event) => update(index, { value_type: event.target.value })}>
                    <option value="text">文本</option><option value="file">文件</option>
                  </select>
                ) : (
                  <select aria-label={`${label}数据类型${index + 1}`} value={row.data_type || "string"} onChange={(event) => update(index, { data_type: event.target.value })}>
                    {["string", "integer", "number", "boolean", "object", "array"].map((type) => <option key={type}>{type}</option>)}
                  </select>
                )}</td>
                <td><input aria-label={`${label}必填${index + 1}`} type="checkbox" checked={label === "Path" || Boolean(row.required)} disabled={label === "Path"} onChange={(event) => update(index, { required: event.target.checked })} /></td>
                <td><input aria-label={`${label}描述${index + 1}`} value={row.description || ""} onChange={(event) => update(index, { description: event.target.value })} /></td>
                <td><button className="automation-action danger" type="button" disabled={label === "Path"} onClick={() => onChange(rows.filter((_, rowIndex) => rowIndex !== index))}>删除</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {allowAdd && <button className="btn btn-sm" type="button" onClick={() => onChange([...rows, { ...parameterRow(), ...(formData ? { value_type: "text" } : {}) }])}>新增{label}参数</button>}
    </div>
  );
}

function bodyMode(body) {
  return body.type === "json" ? "raw" : body.type || "none";
}

function rawFormat(body) {
  if (body.type === "json") return "json";
  const contentType = String(body.content_type || "").toLowerCase();
  if (contentType.includes("json")) return "json";
  if (contentType.includes("xml")) return "xml";
  if (contentType.includes("html")) return "html";
  return "text";
}

function rawText(body) {
  if (body.type === "json") return body.content_text ?? JSON.stringify(body.content ?? null, null, 2);
  return String(body.content ?? "");
}

function BodyCodeEditor({ label, value, onChange, readOnly }) {
  const gutterRef = useRef(null);
  const lineCount = Math.max(1, String(value || "").split("\n").length);
  const lineNumbers = Array.from({ length: lineCount }, (_, index) => index + 1).join("\n");

  return (
    <div className="api-request-code-editor">
      <pre ref={gutterRef} className="api-request-code-lines" aria-hidden="true">{lineNumbers}</pre>
      {readOnly ? (
        <pre className="api-request-code-content">{value || ""}</pre>
      ) : (
        <textarea
          aria-label={label}
          value={value || ""}
          onChange={(event) => onChange(event.target.value)}
          onScroll={(event) => {
            if (gutterRef.current) gutterRef.current.scrollTop = event.currentTarget.scrollTop;
          }}
          spellCheck="false"
        />
      )}
    </div>
  );
}

function BodyEditor({ body, onChange, readOnly }) {
  const mode = bodyMode(body);
  const format = rawFormat(body);

  function changeMode(nextMode) {
    if (nextMode === "none") onChange({ type: "none" });
    else if (nextMode === "form-data") onChange({ type: "form-data", fields: [] });
    else if (nextMode === "x-www-form-urlencoded") onChange({ type: "x-www-form-urlencoded", fields: [] });
    else if (nextMode === "binary") onChange({ type: "binary", content_type: "application/octet-stream", file: "" });
    else if (!["json", "raw"].includes(body.type)) onChange({ type: "json", content: null, content_text: "{}" });
  }

  function changeRawFormat(nextFormat) {
    const text = rawText(body);
    if (nextFormat === "json") {
      onChange({ type: "json", content: null, content_text: text || "{}" });
      return;
    }
    const contentType = RAW_FORMATS.find(([value]) => value === nextFormat)?.[2] || "text/plain";
    onChange({ type: "raw", content_type: contentType, content: text });
  }

  function changeRawText(value) {
    if (format === "json") onChange({ type: "json", content: null, content_text: value });
    else onChange({ ...body, type: "raw", content: value });
  }

  return (
    <div className="api-request-body-editor">
      <div className="api-request-body-toolbar">
        <div className="api-request-body-modes" role="radiogroup" aria-label="Body 类型">
          {BODY_MODES.map(([value, label]) => (
            <label key={value} className={mode === value ? "active" : ""}>
              <input
                type="radio"
                name="api-request-body-mode"
                value={value}
                checked={mode === value}
                disabled={readOnly}
                onChange={() => changeMode(value)}
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
        {mode === "raw" && (
          <select aria-label="Raw 格式" value={format} disabled={readOnly} onChange={(event) => changeRawFormat(event.target.value)}>
            {RAW_FORMATS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        )}
      </div>

      <div className="api-request-body-content">
        {mode === "none" && <div className="api-request-empty">无请求体</div>}
        {mode === "form-data" && <ParameterTable label="Body" rows={body.fields || []} onChange={(fields) => onChange?.({ ...body, fields })} readOnly={readOnly} formData />}
        {mode === "x-www-form-urlencoded" && <ParameterTable label="Body" rows={body.fields || []} onChange={(fields) => onChange?.({ ...body, fields })} readOnly={readOnly} />}
        {mode === "binary" && (readOnly ? (
          <div className="api-request-binary-value" title={body.file || ""}>{body.file || "-"}</div>
        ) : (
          <div className="api-request-binary-fields">
            <label>文件变量或产物引用<input aria-label="Binary 文件引用" value={body.file || ""} onChange={(event) => onChange({ ...body, file: event.target.value })} /></label>
            <label>Content-Type<input aria-label="Binary Content-Type" value={body.content_type || ""} onChange={(event) => onChange({ ...body, content_type: event.target.value })} /></label>
          </div>
        ))}
        {mode === "raw" && <BodyCodeEditor label={format === "json" ? "JSON 内容" : "Raw 内容"} value={rawText(body)} onChange={changeRawText} readOnly={readOnly} />}
      </div>
    </div>
  );
}
export function RequestSchemaTabs({ value, onChange, readOnly = false }) {
  const [active, setActive] = useState("path");
  const schema = value || normalizeRequestSchema({});
  const tabs = useMemo(() => [
    ["path", "Path"], ["query", "Query"], ["headers", "Header"], ["body", "Body"],
  ], []);

  useEffect(() => {
    if (!tabs.some(([key]) => key === active)) setActive("path");
  }, [active, tabs]);

  return (
    <div className="api-request-schema-tabs">
      <div className="api-request-tab-list" role="tablist" aria-label="请求参数分类">
        {tabs.map(([key, label]) => <button key={key} type="button" role="tab" aria-selected={active === key} className={active === key ? "active" : ""} onClick={() => setActive(key)}>{label}<span>{key === "body" ? (schema.body?.type === "none" ? 0 : 1) : schema[key]?.length || 0}</span></button>)}
      </div>
      <div className="api-request-tab-panel" role="tabpanel">
        {active === "path" && <ParameterTable label="Path" rows={schema.path || []} onChange={(path) => onChange?.({ ...schema, path })} readOnly={readOnly} allowAdd={false} />}
        {active === "query" && <ParameterTable label="Query" rows={schema.query || []} onChange={(query) => onChange?.({ ...schema, query })} readOnly={readOnly} />}
        {active === "headers" && <ParameterTable label="Header" rows={schema.headers || []} onChange={(headers) => onChange?.({ ...schema, headers })} readOnly={readOnly} />}
        {active === "body" && <BodyEditor body={schema.body || { type: "none" }} onChange={(body) => onChange?.({ ...schema, body })} readOnly={readOnly} />}
      </div>
    </div>
  );
}

export function requestPreview(asset) {
  const schema = normalizeRequestSchema(asset?.request_schema || {}, asset?.path || "");
  let address = asset?.url || asset?.path || "";
  schema.path.forEach((item) => {
    if (item.value !== "") address = address.replace(`{${item.name}}`, String(item.value));
  });
  const query = schema.query.filter((item) => item.enabled !== false && item.name).map((item) => `${encodeURIComponent(item.name)}=${String(item.value ?? "").includes("{{") ? item.value : encodeURIComponent(item.value ?? "")}`).join("&");
  return query ? `${address}?${query}` : address;
}