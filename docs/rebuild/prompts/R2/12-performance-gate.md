# 2.12 Performance gate

**Release:** R2 · **Depends on:** 2.6, 2.7, 2.8, 2.9 · **Covers:** O-09 · **Estimate:** 3 days

## Goal
Measure, on every merge, the run time and LLM calls per function of a full run on a project of about 1,500
functions, and fail the merge when either gets more than 10% worse.

## Context — read first
- `analyzer/llm/standin.py`, `analyzer/llm/stats.py`, `analyzer/cli/main.py`
- `docs/rebuild/GROUND_RULES.md` "Runtime targets"

## Files
- create `tools/perf/make_project.py` (generates the scaled C++ project), `tools/perf/run.py`, `tools/perf/baseline.json`
- edit `.github/workflows/ci.yml` (a `perf` job on pushes to `main` and on pull requests labelled `perf`)
- create `tests/unit/test_perf_tools.py`

## Steps
1. `make_project.py --functions 1500 --seed 1 OUT`: deterministic C++ project of 3 layers, 30 components, 150 units, with
   calls, globals, structs, switches and loops in realistic proportions (document them in the module docstring).
2. `run.py`: onboard it, start the stand-in with 5 s delay (configurable; CI uses 0.5 s and scales), broker with 8 slots,
   run generate, read `llm_calls` and run timings; write `perf_result.json` (calls per function by kind, wall time per
   phase, cached share).
3. Compare with `baseline.json`; exit 1 when calls per function or the scaled total time rises more than 10%.
   `--update-baseline` rewrites it (a human commits the change).

## Do not
- use the network or a real LLM.

## Passing criteria
1. `python tools/perf/run.py --delay 0.5` completes and prints the result; calls per function is at most 2.0.
2. The scaled estimate for 5 s answers and 8 slots is under 3,600 s (report the computed figure and how it was scaled).
3. Changing the flowchart prompt to send nodes in batches of 4 (temporarily, not committed) makes `run.py` exit 1 (show it).
4. `pytest tests/unit/test_perf_tools.py -q` passes (the generator is deterministic for a seed).
