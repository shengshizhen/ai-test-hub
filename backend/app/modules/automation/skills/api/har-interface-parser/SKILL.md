---
name: har-interface-parser
description: Parse HTTP Archive (.har) files into ordered API/interface documentation. Use when Codex needs to extract all request and response parameter information from HAR files, including method, host, path, request headers, Authorization, Cookie, query parameters, request body, response headers, response cookies, and response body, and export JSON plus Markdown files.
---

# HAR Interface Parser

## Workflow

Use the bundled script for deterministic HAR parsing:

```powershell
python "<skill-dir>\scripts\parse_har_interfaces.py" "<path-to.har>" --out-dir "<output-dir>"
```

The script writes two files:

- `<har-stem>_interfaces.json`: complete structured data for downstream processing.
- `<har-stem>_interfaces.md`: ordered human-readable interface documentation.

## Output Contract

Preserve the original order of retained business requests by iterating `log.entries` without sorting or de-duplicating.

For every entry, include:

- Basic interface identity: `index`, `startedDateTime`, `method`, `url`, `scheme`, `host`, `path`, `path_with_query`, `status`, `statusText`, `mimeType`.
- Request information: HTTP version, request headers, `authorization`, raw `cookie_header`, parsed cookies from `Cookie`, HAR `request.cookies`, query parameters, and parsed request body.
- Response information: status, response headers, HAR response cookies, response content metadata, parsed response body, and raw text when JSON parsing is not possible.

## Parsing Rules

- Treat header names case-insensitively when extracting `Authorization` and `Cookie`.
- Exclude HTTP/2 pseudo headers whose names start with `:` from request and response header maps because they are protocol metadata, not valid application headers.
- Exclude confirmed Sentry Envelope telemetry requests when the path matches `/api/<project-id>/envelope` and the request also carries a Sentry signature such as `application/x-sentry-envelope`, `X-Sentry-Auth`, a `sentry_*` query parameter, or a Sentry host.
- Do not broadly exclude requests by path alone; retain business endpoints unless a telemetry signature is present.
- Parse request query parameters from `request.queryString`.
- Parse request body from `request.postData`:
  - Use `params` when present.
  - Parse JSON when the MIME type contains `json`.
  - Parse URL-encoded form bodies when the MIME type contains `x-www-form-urlencoded`.
  - Preserve text when parsing is not possible.
- Parse response body from `response.content.text`:
  - Decode base64 content when `encoding` is `base64`.
  - Parse JSON when possible.
  - Preserve text when JSON parsing is not possible.
- Do not hide or redact sensitive fields unless the user explicitly asks for redaction. Warn users before sharing outputs externally because Authorization and Cookie values are sensitive.

## Validation

After running the script, validate:

```powershell
python -m json.tool "<output-json>" > $null
```

Then report the interface count and whether Authorization/Cookie fields were present.
