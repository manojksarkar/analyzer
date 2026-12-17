# 5.8 Incremental equivalence tool

**Release:** R5 · **Depends on:** 5.4, 5.6, 1.12 · **Covers:** I-07 · **Estimate:** 2 days

## Goal
Prove that a version generated incrementally from a baseline is identical to the same commit generated from scratch.

## Context — read first
- `analyzer/incremental/*.py`, `tools/doccheck/`, `analyzer/store/keys.py`

## Files
- create `tools/equivalence/run.py`, `tools/equivalence/scenarios.py`; `tests/e2e/test_incremental_equivalence.py`

## Steps
1. Scenarios (scripted commits on a copy of the sample in a temp git repo): edit a callee body; change a macro value; add a
   struct field; rename a file; delete a function.
2. For each: generate the baseline, apply the commit, generate incrementally; separately generate the same commit fresh in a
   new project. Compare: merged model, every view result (canonical JSON) and every document (doccheck, expect zero differences).
3. Also report LLM calls made by the incremental run against the fresh one.

## Do not
- compare documents by bytes only; report differences with doccheck.

## Passing criteria
1. `pytest tests/e2e/test_incremental_equivalence.py -q` passes for all five scenarios.
2. The report lists, per scenario, LLM calls incremental vs fresh (incremental must be lower for the callee-body scenario).
