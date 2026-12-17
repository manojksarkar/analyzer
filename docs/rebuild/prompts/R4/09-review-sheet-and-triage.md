# 4.9 Review sheet and triage

**Release:** R4 · **Depends on:** 4.1, 4.2, T.1 · **Covers:** R-10, R-09 · **Estimate:** 6 days

## Goal
Reviewers can review a document offline in a sheet with every LLM text beside its code block, and their
verdicts and corrections import back onto the right slots. Review comments are triaged by verdict and rule.

## Context — read first
- `analyzer/review/catalog.py`, `analyzer/review/overrides.py`
- `OLD_REPO/docs/spec/REVIEW_TRIAGE_SPEC.md` (verdicts Defect, Gap, Expected, Incorrect observation; scores)

## Files
- create `analyzer/review/sheets.py`, `analyzer/review/triage.py`; add `openpyxl` to dependencies
- create routes `GET /documents/{did}/review-sheet.xlsx`, `GET .../review-sheet.html`, `POST .../review-sheet` (import)
- create `tests/unit/test_review_sheets.py`, `tests/unit/test_triage.py`

## Steps
1. Sheet columns: slot key (hidden but kept), section, item, kind, text, code (file:start-end and the code text, monospace,
   wrapped), verdict (dropdown: OK, Defect, Gap, Expected, Incorrect observation), corrected text, comment.
   HTML version: the same as a static page with text and code side by side.
2. Import: match rows by slot key only; a corrected text calls `overrides.save`; a row whose slot no longer exists or whose
   anchor hash changed since export is reported, not applied. Returns a summary (applied, skipped with reason).
3. `triage.py`: verdicts and rule ids per comment, section scores as in REVIEW_TRIAGE_SPEC.

## Do not
- match imported rows by row number or by text.

## Passing criteria
1. `pytest tests/unit/test_review_sheets.py tests/unit/test_triage.py -q` passes: export then import with two corrections applies exactly those two; a reordered sheet imports correctly;
   a row for a changed anchor is skipped with its reason; triage scores reproduce a worked example from the spec.
2. The exported xlsx opens with `openpyxl` and has the verdict dropdown on every row.
3. `mypy analyzer api` passes.
