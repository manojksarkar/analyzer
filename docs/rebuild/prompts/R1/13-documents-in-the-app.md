# 1.13 Documents in the app

**Release:** R1 · **Depends on:** 1.11, 0.10, 0.11 · **Covers:** A-05 (part), A-06 (part), W-06 (part) · **Estimate:** 8 days

## Goal
Users download each Word document and read it in the browser: a reader that shows the same sections,
tables and flowcharts as the Word file.

## Context — read first
- `api/routes/*.py`, `api/schemas/`, `analyzer/views/*.py`, `analyzer/export/swe3.py`, `analyzer/store/blobs.py`
- `web/src/pages/*`, `web/src/ui/*`, `web/src/hooks/*`
- `OLD_REPO/docs/ui-mockups/` (document reader screens)

## Files
- create `api/routes/documents.py`, `api/services/document_payload.py`
- create `web/src/pages/Documents/`, `web/src/pages/Reader/`, components under `web/src/components/reader/`
- create `tests/api/test_documents.py`, web tests, `web/e2e/reader.spec.ts`

## Steps
1. API: `GET /versions/{vid}/documents` (component, kind, status, size, sha); `GET /documents/{did}/file` streams the
   `.docx` with `Content-Disposition`; `GET /documents/{did}/content` returns the reader payload: the ordered sections the
   exporter writes, as structured JSON (headings, tables, picture references), built from the same view outputs.
   `GET /blobs/{sha}` streams an SVG or PNG the user may read.
2. `document_payload.py` uses the same section order code as `swe3.py`. Extract a shared `swe3_outline(...)` into
   `analyzer/export/swe3.py` if needed, and call it from both.
3. Web: Documents page (list, download); Reader page: left outline, sections, tables, flowcharts as SVG fitted to the
   column and opening full size in a dialog. Deep links by section anchor.

## Do not
- build the reader's content separately from the exporter's order.
- load whole files into memory to stream them.

## Passing criteria
1. `pytest tests/api/test_documents.py -q` passes, including: a user from another project gets 404; the file streams with the right content type;
   the payload's section titles equal the headings `tools.doccheck` extracts from the `.docx`.
2. Web tests pass; `web/e2e/reader.spec.ts` opens a component's reader, sees a flowchart SVG and downloads the file.
3. Web checks (PREAMBLE section 7) pass.
