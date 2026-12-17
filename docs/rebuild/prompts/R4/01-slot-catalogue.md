# 4.1 Slot catalogue

**Release:** R4 · **Depends on:** 2.5, 2.11, 3.2 · **Covers:** R-01 · **Estimate:** 2 days

## Goal
For each document, list exactly which LLM texts it prints and which of them a reviewer may correct,
each with its stable slot key and code anchor.

## Context — read first
- `analyzer/slots/*.py`, `analyzer/export/swe3.py`, `analyzer/export/swe4.py`, `api/services/document_payload.py`
- `OLD_REPO/engine/review/catalog.py`, `OLD_REPO/docs/spec/REVIEW_UPDATE_SPEC.md` (REQ-API-01, REQ-ID-*)

## Files
- create `analyzer/review/__init__.py`, `analyzer/review/catalog.py`
- create `tests/unit/test_review_catalog.py`

## Steps
1. `catalog(version_id, component_id, document_kind) -> list[CatalogEntry]` (slot_key, kind, item printed name, section
   anchor, editable: bool, anchor). Built from the same outline function the exporter uses, so it lists exactly what prints.
2. Editable kinds: every LLM-written kind. Code-text flowchart boxes are editable too (their correction replaces the code text).

## Do not
- list a slot the document does not print.

## Passing criteria
1. `pytest tests/unit/test_review_catalog.py -q` passes: for each sample document, the catalogue's slot keys equal the set of slot keys in the reader payload; every entry has an anchor.
2. `mypy analyzer` passes.
