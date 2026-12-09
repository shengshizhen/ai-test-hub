# Workflow Report Documents Design

## Goal

Render requirement-workflow reports as readable Markdown, store workflow artifacts in a project/requirement/run/node hierarchy, and expose every document related to a node report for preview and download.

## Storage

All workflow files live below `workspace/projects/`. Directory components use a sanitized display name plus the stable database identifier: `项目名-<project_id>/YYYY-MM-DD/需求名-<requirement_id>/运行-<run_id>/节点名-<node_id>/`.

Creating a project creates its project directory. Creating a requirement creates its date and requirement directories. The existing requirement material is moved to the requirement directory on upload; legacy material paths remain readable. Each accepted or edited node report is written as `报告.md` in that node directory. Node-specific uploads retain a safe original filename in `附件/`.

## Data Model And APIs

`WorkflowNodeDocument` records the node run, relative workspace path, display filename, category (`source`, `report`, `attachment`), and creation time. The report row is upserted, so repeated edits update one `报告.md` record. Original material is attached as a `source` document for each node execution. APIs list documents, upload a node attachment, preview supported text/Markdown formats, and download all stored document types with ownership and path validation.

## UI

`react-markdown` renders all read-only reports using semantic custom renderers for headings, lists, tables, block quotes, links, and code. Edit mode stays textual Markdown. The report panel includes an "关联文档" section grouped by source material, generated report, and attachments. Every document has preview where supported and download; uploads are available for business nodes still under review.

## Compatibility

Existing report rows with no document mapping remain readable. The first report save/adoption backfills `报告.md`; list responses synthesize a report entry for historical content when no file has been created. Existing requirement document paths remain readable until newly uploaded or migrated material uses the new hierarchy.

