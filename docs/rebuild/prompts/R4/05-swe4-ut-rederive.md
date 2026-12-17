# 4.5 SWE.4 and UT re-derive on save

**Release:** R4 · **Depends on:** 4.2, 3.1, 3.3 · **Covers:** R-05 · **Estimate:** 2 days

## Goal
A saved correction that SWE.4 or the UT files print is reflected there too, through the same builders a run
uses, so a save writes exactly what a run would.

## Context — read first
- `analyzer/views/swe4/*.py`, `analyzer/views/ut/*.py`, `analyzer/review/overrides.py`
- `OLD_REPO/engine/review/swe4_rederive.py`

## Files
- create `analyzer/review/swe4_rederive.py`; create `tests/unit/test_swe4_rederive.py`

## Steps
1. After a save, find SWE.4 and UT view results that use the slot (they record the slot keys they read) and re-run those view
   tasks for the component.
2. A UT failure keeps the previous UT result and logs a warning; the SWE.4 rows are still re-derived.

## Do not
- write a separate code path for saves; call the view tasks.

## Passing criteria
1. `pytest tests/unit/test_swe4_rederive.py -q` passes: after a save, the SWE.4 view equals what a full run with that correction produces (compare canonical JSON);
   a forced UT failure leaves the old UT result and the SWE.4 result updated.
2. `mypy analyzer` passes.
