# 5.4 Staged generation

**Release:** R5 · **Depends on:** 5.3, 1.11 · **Covers:** I-04 · **Estimate:** 4 days

## Goal
A version's documents can be produced by any number of runs, each for some components; adding a layer
to a version re-parses all layers, asks the LLM only about the new layer, and marks affected documents out of date.

## Context — read first
- `analyzer/runner/graph.py`, `analyzer/texts/functions.py` (scope planning), `analyzer/review/word_files.py`
- `OLD_REPO/project-context/API_AND_FRONTEND.md` section "Staged generation"; `OLD_REPO/project-context/history/11-2026-09-29e.md` entries 2026-10-02 and 2026-10-04e

## Files
- edit `analyzer/runner/graph.py`, `analyzer/runner/jobs.py` (run scope: components, layers); create `tests/unit/test_staged.py`

## Steps
1. A run's scope selects which view and export tasks are planned; parse and derive always cover the whole version (cached when unchanged).
2. Adding a layer: the version's layer list grows; parse and derive rerun (cached files skip); text tasks run only for functions
   whose key is new or whose inputs changed; documents of old layers whose printed content changed are out of date (4.6's rule).
3. One writer per version: a second run on a version waits in the queue.

## Do not
- re-ask the LLM for unchanged functions in old layers.

## Passing criteria
1. `pytest tests/unit/test_staged.py -q` passes: three runs of one component each produce the same documents (byte-identical) as one run of three; adding Layer2 makes LLM calls only for Layer2 functions (stand-in call log) and Layer1 documents stay current unless Layer2 changes them.
2. `mypy analyzer` passes.
