# 4.6 Out of date and Update file

**Release:** R4 · **Depends on:** 4.3, 4.4, 4.5, 1.11 · **Covers:** R-07 · **Estimate:** 3 days

## Goal
One rule for when a Word file is out of date, and an Update file action that runs the rewrite and export
only, for the out-of-date components.

## Context — read first
- `OLD_REPO/docs/design/WORD_FILE_UPDATES.md` (the one rule and why)
- `analyzer/review/rewrite.py`, `analyzer/export/task.py`, `analyzer/runner/jobs.py`

## Files
- create `analyzer/review/word_files.py`; edit `analyzer/runner/jobs.py` (job kind `update_files`)
- create `tests/unit/test_word_files.py`

## Steps
1. Each stored Word file records the set of (slot_key, text hash) it printed. `out_of_date(version_id) -> list[DocumentStatus]`:
   a document is out of date when any printed slot's current text hash differs from the recorded one.
2. `update_files(version_id, component_ids | None)` enqueues a job: rewrite dependents (4.3), redraw pictures (4.4), re-derive
   SWE.4/UT (4.5), export affected documents. One update job per version at a time; a second request joins the queued one.
3. Saves arriving while an update job exports a component wait until that component's export finishes (lock per component).

## Do not
- add a second notion of "stale" anywhere else; every screen and route calls `out_of_date`.

## Passing criteria
1. `pytest tests/unit/test_word_files.py -q` passes: a save makes exactly that document out of date; an update makes it current; undo back to the printed text makes it current without an update;
   two update requests create one job; a save during export waits and then lands.
2. `mypy analyzer` passes.
