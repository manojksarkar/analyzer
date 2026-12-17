# 1.11 Word export

**Release:** R1 · **Depends on:** 1.8, 1.9, 1.10 · **Covers:** E-01, E-02, E-04 · **Estimate:** 10 days

## Goal
Write `software_detailed_design_<component>.docx` from stored views and pictures only. Export never
derives, draws or calls the LLM.

## Context — read first
- `docs/rules/SWE3_RULES.md` (all sections, especially DOC and FX)
- `analyzer/views/*.py`, `analyzer/views/printed.py`, `analyzer/store/blobs.py`
- `OLD_REPO/engine/docx_common.py`, `OLD_REPO/engine/docx_exporter.py` (structure, numbering, cover page, styles),
  `OLD_REPO/engine/assets/`

## Files
- create `analyzer/export/__init__.py`, `word_core.py`, `swe3.py`, `task.py`; copy cover assets to `analyzer/export/assets/`
- create `tests/unit/test_export_swe3.py`

## Steps
1. `word_core.py`: `WordDocument` wrapper with: cover page (project, component, version, date passed in, not `now()`),
   numbered headings, tables with header rows repeated across pages, pictures scaled to the page width, captions,
   abbreviations appendix, document texts from `docx` config.
2. `swe3.py`: `build_swe3(component, views, blobs, config) -> bytes`. Sections in rule-book order; one sub-section per unit;
   one per printed function (flowchart picture). Empty LLM text prints as an empty cell, never as `None`.
3. Determinism: set the document's core properties (created, modified, revision) from the version, so two exports are identical.
4. Export task per component; key = hash of every view result and picture it prints + export settings.

## Do not
- read the parsed or derived model directly; only view outputs.
- use the current time anywhere in the document.

## Passing criteria
1. `pytest tests/unit/test_export_swe3.py -q` passes with tests for: headings in rule-book order; every printed function has a flowchart picture;
   interface table rows equal the view's rows; two exports are byte-identical.
2. The generated file opens with `python-docx` and with LibreOffice headless conversion to PDF without error (`soffice --headless --convert-to pdf`; skip with a clear message when LibreOffice is absent).
3. An unchanged component is not exported again on a second run (task shows `cached`).
4. `mypy analyzer` passes.
