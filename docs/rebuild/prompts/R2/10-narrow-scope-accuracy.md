# 2.10 Narrow-scope accuracy

**Release:** R2 · **Depends on:** 2.6 · **Covers:** D-11 · **Estimate:** 1 day

## Goal
When a run generates only some components, still describe the direct callees of their functions in other
components, so every requested prompt sees its callees' descriptions.

## Context — read first
- `analyzer/texts/functions.py`, `analyzer/runner/graph.py` (how a run's scope is planned)
- `OLD_REPO/docs/design/PIPELINE_SPEED_PLAN.md`, the paragraph "The demo branch's accuracy catch"

## Files
- edit `analyzer/texts/functions.py` (the planner)
- create `tests/unit/test_scope_callees.py`

## Steps
1. In the function-text planner, when the run has a component scope: the set to describe is the requested functions plus
   their direct callees anywhere in the version.
2. Log how many extra functions were added and from which components.
3. Extra callees get their texts stored as normal slots (they are reused when their component is generated later).

## Do not
- add callees of callees.

## Passing criteria
1. `pytest tests/unit/test_scope_callees.py -q` passes: scoped to one component of the sample, every requested function's prompt
   (captured from the stand-in) contains a description for each of its callees; no callee-of-callee outside the scope is described.
2. `mypy analyzer` passes.
