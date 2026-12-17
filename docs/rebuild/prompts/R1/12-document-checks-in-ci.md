# 1.12 Document checks in CI

**Release:** R1 · **Depends on:** 1.11, T.5 · **Covers:** C-06, E-05 · **Estimate:** 7 days

## Goal
A tool that compares two Word documents by content and an end-to-end test that runs the whole pipeline
on the sample and compares the result with the golden expectations on every merge.

## Context — read first
- `OLD_REPO/tools/doccheck/` and its README (five levels, P1-P4 priorities, SWE.3/SWE.4 pair check)
- `samples/golden/*.yaml`, `samples/golden/README.md`
- `analyzer/cli/main.py`, `.github/workflows/ci.yml`

## Files
- create `tools/doccheck/__init__.py`, `extract.py`, `compare.py`, `report.py`, `__main__.py`
- create `tests/e2e/test_sample_pipeline.py`, `tests/unit/test_doccheck.py`
- edit `.github/workflows/ci.yml` (an `e2e` job)

## Steps
1. `extract.py`: Word file -> a content tree: headings with level, tables as rows of cell text, pictures as sha256 of their
   bytes, paragraphs. Ignore styles and layout.
2. `compare.py`: compare two trees on five levels: L1 headings, L2 sections present, L3 table rows by key column, L4 cell
   values, L5 paragraph text. Each difference gets a priority P1 (missing or extra section, row or id) to P4 (wording).
3. Golden mode: `python -m tools.doccheck --golden samples/golden/<component>.yaml <file.docx>` checks the document's units,
   interface rows, header items and flowchart count against the YAML; `uncertain` items are listed, not failed.
4. Output as Markdown, JSON and a terminal summary; exit 1 when any P1 or P2.
5. `test_sample_pipeline.py`: on SQLite, onboard the sample, run generate with the LLM disabled, run golden mode on every
   produced document.

## Do not
- compare by raw XML or byte equality.
- mark LLM-written text differences above P4.

## Passing criteria
1. `pytest tests/unit/test_doccheck.py -q` passes with planted differences: a removed row is P1, a changed id is P1, a changed description is P4.
2. `pytest tests/e2e/test_sample_pipeline.py -q` passes (no P1/P2 against golden outside LLM text). Paste the summary.
3. The CI `e2e` job runs on pull requests (quote the job).
4. `mypy analyzer api` passes; `tools/` is type-checked too (add it to the mypy command in CI).
