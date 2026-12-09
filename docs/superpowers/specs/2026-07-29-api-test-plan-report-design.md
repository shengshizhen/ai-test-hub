# API Test Plan Report Design

## Goal

Make interface test-plan reports readable at a glance and useful for debugging by presenting summary metrics, per-scenario outcomes, per-interface logs, AI failure analysis, and the generated Markdown report in one consistent detail view.

## Report Data

The report already contains enough structure to drive the UI:

- `summary`: total, passed, failed, duration, status
- `logs[]`: one entry per scenario, including scenario status and interface rows
- scenario row fields: `scenario_name`, `scenario_module`, `status`, `total_count`, `passed_count`, `failed_count`
- interface row fields: `sequence`, `name`, `method`, `url`, `status_code`, `response_time`, `passed`, `assertions_results`, `extracted_variables`, `response_body`, `ai_error_analysis`
- `content`: generated Markdown report body, when available

The UI should treat `content` as a fallback/official narrative, not the only view.

## Layout

Use a single report detail drawer/page with four stacked zones:

1. **Header**
   - Report title
   - Status badge
   - Create time
   - Run duration

2. **Summary cards**
   - 场景通过/总数
   - 接口通过数
   - 接口失败数
   - 执行耗时

3. **AI failure analysis**
   - Collapsible summary block
   - Only show when at least one interface has `ai_error_analysis`
   - List failures by scenario and interface name

4. **Tabbed detail**
   - `场景结果`
   - `完整日志`
   - `Markdown报告`

## Tab Content

### 场景结果

Show each scenario as a compact row:

- scenario name
- scenario module
- status pill
- passed/total interface count

This tab answers: “which scenario failed?”

### 完整日志

Show each scenario as a group, then each interface as a log row:

- method + URL
- pass/fail badge
- status code
- response time
- assertion result preview
- extracted variables preview
- response body preview when useful
- AI error analysis block for failures

This tab answers: “which interface failed and why?”

### Markdown报告

Render `content` with the existing `MarkdownReport` component.

This tab answers: “what is the generated formal report text?”

## Empty and Fallback Behavior

- If `logs[]` is empty, keep the drawer simple and show the Markdown report or an empty-state hint.
- If `content` is empty, keep the structured tabs and hide the Markdown tab.
- If a scenario has no interface rows, show a compact empty hint inside the scenario group.

## Presentation Rules

- Prefer compact rows and small badges over card-heavy blocks.
- Keep scenario and interface information sorted in execution order.
- Truncate long URLs/body snippets in the default view; allow hover for full text.
- Highlight failed rows more strongly than passed rows.
- AI analysis should be collapsible by default when there are many failures.

## Compatibility

- Existing report records remain valid.
- If older reports only have Markdown content, the `Markdown报告` tab still renders them.
- If structured logs exist, the report should not depend on Markdown formatting for core navigation.

## Validation

Verify with:

- a passing plan report
- a mixed pass/fail plan report
- a report that only has Markdown content
- a report with multiple scenarios and failure analysis

