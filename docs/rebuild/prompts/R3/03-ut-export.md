# 3.3 UT export

**Release:** R3 · **Depends on:** 3.1, T.2 · **Covers:** V-12 · **Estimate:** 5 days

## Goal
Write the UT test-case files: one file per unit in the target format plus `hierarchy.json`, with input
values solved from the control-flow paths and the layer's macros. A UT failure is a warning, never a failed run.

## Context — read first
- `docs/rules/UT_FORMAT.md`, `docs/rules/ut_schema/*.json`
- `analyzer/views/swe4/steps.py`, `analyzer/flowchart/cfg.py`, `analyzer/parse/inputs.py` (macros)
- `OLD_REPO/project-context/UT_EXPORT.md`, `OLD_REPO/engine/views/ut_export.py`, `ut_paths.py`, `ut_target.py`

## Files
- create `analyzer/views/ut/__init__.py`, `paths.py` (solving), `target.py` (file format), `task.py`
- create `tests/unit/test_ut_export.py`

## Steps
1. `paths.py`: for each return path, collect the decision conditions; solve simple ones (comparisons of a parameter or
   global with a literal or macro value, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, enum cases) to concrete input values.
   Unsolvable conditions leave the value `null` with a note saying which condition.
2. `target.py`: build one `<LAYER>_<COMPONENT>_<UNIT>_TS.json` per unit and one `hierarchy.json`; validate each against the
   schemas before writing anything; if any fails validation, write none and log a warning with the reason.
3. Store the files as blobs and list them per version; the task's failure is caught, logged as a warning, and never fails the run.

## Do not
- guess a value for an unsolved condition.
- write partial output.

## Passing criteria
1. `pytest tests/unit/test_ut_export.py -q` passes: every produced file validates against its schema; a switch case gets its case value;
   an unsolvable condition gives `null` with a note; a forced failure leaves no files and the run still succeeds.
2. The sample's UT files match `samples/golden/ut/*.json` if T.5 produced them; otherwise the report lists the files and their case counts.
3. `mypy analyzer` passes.
