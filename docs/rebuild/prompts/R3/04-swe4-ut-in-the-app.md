# 3.4 SWE.4 and UT in the app

**Release:** R3 · **Depends on:** 3.2, 3.3, 2.11 · **Covers:** A-05 (part), W-06 (part) · **Estimate:** 3 days

## Goal
Show SWE.4 documents in the reader with the same text-and-code view, and let users download the UT files
of a version as one ZIP.

## Context — read first
- `api/routes/documents.py`, `api/services/document_payload.py`, `web/src/pages/Reader/`, `web/src/pages/Documents/`

## Files
- edit `api/services/document_payload.py` (SWE.4 outline), `api/routes/documents.py` (`GET /versions/{vid}/ut.zip`)
- edit web Documents and Reader pages
- tests: `tests/api/test_documents_swe4.py`, web tests, extend `web/e2e/reader.spec.ts`

## Steps
1. The payload builder gains the SWE.4 outline from `export/swe4.py` (shared order function, as in 1.13).
2. `ut.zip` is built on disk in a temp file and streamed; its entries are sorted.
3. Documents page groups documents by component with SWE.3 and SWE.4 side by side and a UT download per version.

## Do not
- build the ZIP in memory.

## Passing criteria
1. `pytest tests/api/test_documents_swe4.py -q` passes: SWE.4 payload headings equal doccheck's extracted headings; the ZIP lists every UT file.
2. The e2e reader test opens a SWE.4 document and expands a text's code.
3. Web checks pass.
