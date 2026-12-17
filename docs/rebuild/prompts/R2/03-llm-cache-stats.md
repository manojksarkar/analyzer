# 2.3 LLM cache, statistics, `check-llm`

**Release:** R2 · **Depends on:** 2.2, 1.4 · **Covers:** F-10, F-12 (rest) · **Estimate:** 3 days

## Goal
Never pay twice for the same prompt, record every call's cost and timing, and let an admin check the LLM
endpoints from the CLI.

## Context — read first
- `analyzer/llm/broker/*.py`, `analyzer/store/*.py`, `analyzer/cli/main.py`

## Files
- create `analyzer/llm/cache.py`, `analyzer/llm/stats.py`; migration `0005_llm_calls.py` (table `llm_calls`)
- edit `analyzer/llm/broker/app.py`, `analyzer/cli/main.py` (commands `check-llm`, `llm-stats`)
- create `tests/unit/test_llm_cache_stats.py`

## Steps
1. Cache in the broker: key = `input_key('llm', provider, model, system, user, schema)`. A hit returns the stored response
   with `cached: true` and does not use a slot.
2. `llm_calls` row per call: run id, task kind, endpoint name, model, input and output tokens, seconds queued, seconds
   answering, cached, outcome (ok, retried, failed), created_at.
3. `llm-stats --run ID`: table by task kind: calls, cached, tokens in/out, mean and 95th percentile answer time, failures.
4. `check-llm`: sends a tiny fixed prompt to each endpoint directly (bypassing the cache), prints per endpoint OK with
   seconds, or the failure reason.

## Do not
- cache a failed or invalid answer.
- store the prompt text in `llm_calls` (the cache holds it).

## Passing criteria
1. `pytest tests/unit/test_llm_cache_stats.py -q` passes, with tests for: the same request twice makes one stand-in call; a failed call
   is not cached; a stats row per call; `llm-stats` totals equal the rows.
2. Rerunning the sample pipeline with no change makes zero calls to the stand-in (end-to-end test counts them).
3. `analyzer check-llm` against two stand-ins, one returning 401, prints one OK and one failure naming the endpoint.
4. `mypy analyzer` passes.
