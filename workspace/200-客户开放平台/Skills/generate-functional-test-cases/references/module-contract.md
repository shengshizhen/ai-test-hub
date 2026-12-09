# Current Quick-Generation Module Contract

Source of truth inspected in this repository:

- `client/src/views/functional/TestCaseGenerator.vue`
- `server/routes/generate.js`
- `server/services/fileParser.js`
- `server/services/xmindGenerator.js`
- `server/services/historyService.js`
- `server/routes/history.js`

## Input and page behavior

- Route: `/functional/generate`.
- Default provider: `cybotstar`; alternative: `deepseek`.
- Default input mode: text; alternative: one uploaded file.
- Text generation is enabled only when trimmed text is non-empty and a provider is selected.
- File generation is enabled only after a valid uploaded file and provider are selected.
- Page-declared extensions: `.txt`, `.md`, `.docx`, `.doc`, `.pdf`, `.xlsx`, `.xls`, `.json`, `.xml`, `.csv`.
- Client limit: file size strictly less than 10 MB. Server multer limit: at most 10 MB.
- Starting generation clears the previous result and download URL, sets loading state, and disables/relabels the action as `生成中...`.

Requests:

- Text: `POST /api/generate`, JSON `{ "content": <text>, "apiProvider": <provider> }`.
- File: `POST /api/generate`, multipart fields `file` and `apiProvider`.
- Server also accepts `textInput` and concatenates it after extracted file text; then appends `content`.
- Empty combined input returns HTTP 400 with `请提供输入内容或上传文件`.

## File extraction behavior

The quick route calls `parseFile(filePath, mimetype)`, not the richer extension-based `parseUploadedFile`:

- `.docx` and `.doc`: Mammoth raw-text extraction.
- `.pdf`: `pdf-parse` text extraction.
- All other accepted page types, including Excel, are read as UTF-8 text.
- Temporary upload is removed only after successful parsing. A parse failure can leave the temp file behind.

This means the page advertises `.xlsx` and `.xls`, but the current quick route does not structurally parse spreadsheets. Preserve this only when exact compatibility is required; otherwise flag it as a known mismatch before improving it.

## Provider calls

DeepSeek:

- Endpoint from `DEEPSEEK_API_URL`; model `deepseek-chat`; non-streaming; 600000 ms timeout.
- User message: `请为以下功能生成测试用例：\n\n<input>`.
- System contract is represented by `generation-rules.md`.
- Generated text is `response.data.choices[0].message.content`.

Cybotstar:

- Endpoint from `CYBOTSTAR_API_URL`; username from configuration; 600000 ms timeout.
- Question: `请为以下内容生成测试用例：\n\n<input>`.
- Headers use the configured test-point-generation robot key/token.
- Extract response text in this order: `data.data.answer`, then `data.answer`, `data.content`, `data.result`.
- Missing/non-string generated content is an error; there is no actual local fallback.

## Result presentation and clipboard

- A successful response is `{ success: true, content, downloadUrl }`.
- The current quick page displays `content` verbatim inside `<pre>`; it does not render Markdown to HTML.
- Preserve line breaks, heading markers, indentation, and all source characters.
- Show Download and Copy actions in the result header.
- Copy uses `navigator.clipboard.writeText` in secure contexts, then falls back to an off-screen textarea plus `document.execCommand('copy')`.
- Errors prefer the server's `error` string; otherwise display the generic generation failure message.

## XMind generation and download

- Filename at generation: `test-cases-<epoch-ms>.xmind`.
- Download URL: `/api/download/<filename>`.
- XMind is a ZIP with `content.xml`, `META-INF/manifest.xml`, and `meta.xml`.
- Only non-empty Markdown heading lines become XMind topics. Heading depth defines nesting.
- Root topic is fixed to `测试用例`; generated headings are attached beneath it, including a generated `# 测试用例` heading if present.
- Step detection matches a title containing `步骤` (excluding titles containing `结果`) or `步骤N:`/`步骤N：`.
- Result detection is symmetric for `结果`.
- XML text must escape `& < > " '`.
- Browser download fetches the URL as a blob, creates a temporary object URL, and forces the client filename `test-cases-<new-epoch-ms>.xmind`; therefore it may differ from the server filename.
- Missing server file returns 404 `文件不存在`; other download errors return 500 `下载文件失败`.

## History side effect

After XMind generation, save a history item:

```json
{
  "id": 0,
  "title": "first input line or timestamp fallback",
  "description": "first 100 input characters, with ... if truncated",
  "createTime": 0,
  "downloadUrl": "/api/download/test-cases-<epoch-ms>.xmind",
  "fileName": "test-cases-<epoch-ms>.xmind"
}
```

- `id` and `createTime` use the same epoch millisecond value as the server filename.
- Title is the trimmed first input line when it is at most 50 characters; when longer, use its first 30 characters plus `...`; otherwise fall back to `测试用例-<zh-CN local datetime>`.
- Insert newest first and retain only 10 records.
- History persistence errors are logged but do not fail generation.
