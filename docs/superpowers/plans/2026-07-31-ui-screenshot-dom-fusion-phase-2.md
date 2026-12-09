# UI Screenshot and DOM Fusion - Phase 2 Plan

**Goal:** Improve UI element parsing quality by combining the existing `web-page-extractor` Skill output with a page screenshot, while preserving executable DOM selectors.

## Scope

- URL capture automatically uses the Playwright screenshot already produced in phase one.
- HTML upload optionally accepts a PNG/JPEG/WebP page screenshot.
- The existing Skill remains the source of executable selectors.
- The project default multimodal model matches visual labels and layout regions back to Skill element indexes.
- Visual-only items without a DOM selector are reported as findings, but are not inserted into the executable element library.
- Upload history records whether screenshot fusion was used.
- Local browser extension/desktop collector remains out of scope.

## Tasks

1. Add screenshot upload persistence and validation.
2. Add multimodal DOM/screenshot enrichment with safe index-based merging.
3. Store fusion metadata and visual findings in JSON/Markdown results.
4. Add optional screenshot input and fusion status to the frontend.
5. Add backend/frontend regression tests and build verification.
