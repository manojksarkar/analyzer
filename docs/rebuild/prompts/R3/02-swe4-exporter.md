# 3.2 SWE.4 exporter

**Release:** R3 · **Depends on:** 3.1, 1.11, 1.12 · **Covers:** E-03 · **Estimate:** 3 days

## Goal
Write `software_unit_test_specification_<component>.docx` with the shared Word core, and add the SWE.3
to SWE.4 pair check to the document checks.

## Context — read first
- `docs/rules/SWE4_RULES.md`, `analyzer/export/word_core.py`, `analyzer/export/swe3.py` (structure to mirror)
- `analyzer/views/swe4/*.py`, `tools/doccheck/*.py`
- `OLD_REPO/engine/swe4_exporter.py` (layout reference)

## Files
- create `analyzer/export/swe4.py`; edit `analyzer/export/task.py` (export both kinds), `tools/doccheck/compare.py` (pair mode)
- edit `tests/e2e/test_sample_pipeline.py`; create `tests/unit/test_export_swe4.py`

## Steps
1. `build_swe4(component, views, config) -> bytes`; sections per the rule book; one Table A + Table B per spec'd function;
   dynamic specs after the units; deterministic core properties as in SWE.3.
2. doccheck pair mode: `--pair swe3.docx swe4.docx` checks every function with a SWE.4 spec is in the SWE.3 interface tables
   with the same printed name, and every published SWE.3 function either has a spec or is excluded by a SWE4-WHO rule
   (listed). Mismatches are P1.
3. The e2e test runs golden mode on SWE.4 and pair mode on each component.

## Do not
- read the model directly in the exporter; only the SWE.4 views.

## Passing criteria
1. `pytest tests/unit/test_export_swe4.py -q` passes, including byte-identical repeat export.
2. `pytest tests/e2e/test_sample_pipeline.py -q` passes with SWE.4 golden and pair checks (paste the summary).
3. `mypy analyzer tools` passes.
