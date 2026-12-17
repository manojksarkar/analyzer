# 7.5 Observability

**Release:** R7 · **Depends on:** 2.3, 5.5, 6.5 · **Covers:** O-08 · **Estimate:** 2 days

## Goal
A slow or failed run explains itself in its run report: time per phase and task kind, LLM calls by stage
and endpoint, cache share, and the slowest tasks.

## Context — read first
- `analyzer/runner/*.py` (`run_tasks`), `analyzer/llm/stats.py`, `api/routes/runs.py`

## Files
- create `analyzer/reports.py`; `GET /runs/{rid}/report`; CLI `analyzer report --run ID`; `tests/unit/test_reports.py`
- edit `api/main.py`: `/health` also reports database, broker and worker heartbeat status

## Steps
1. Report: wall time per phase; per task kind count, cached, total and 95th percentile seconds; top 10 slowest tasks; LLM calls by
   task kind and endpoint with answer times and failures; failures with their errors.
2. Durations formatted as `1 h 05 min`, `42 s`.
3. The Versions page's View runs (6.3) shows the report.

## Do not
- compute the report from log text; use the tables.

## Passing criteria
1. `pytest tests/unit/test_reports.py -q` passes: totals equal the task and call rows for a sample run.
2. `analyzer report --run <id>` prints the report for a sample run (paste it).
3. `/health` reports each dependency's status (test with the broker stopped).
