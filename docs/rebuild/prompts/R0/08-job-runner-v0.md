# 0.8 Job runner v0

**Release:** R0 · **Depends on:** 0.3, 0.7 · **Covers:** F-06 (part) · **Estimate:** 3 days

## Goal
A worker process that takes queued runs from the database one at a time, runs their steps in order, and
records status and log lines, so a failed run shows its error on the web page.

## Context — read first
- `analyzer/db/schema.py` (`runs`, `run_logs`, `versions`), `analyzer/projects.py`

## Files
- create `analyzer/runner/__init__.py`, `analyzer/runner/jobs.py`, `analyzer/runner/worker.py`, `analyzer/runner/steps.py`
- create `tests/unit/test_runner_v0.py`

## Steps
1. `jobs.py`: `enqueue_run(conn, project_id: str, version_name: str, commit: str | None) -> str` creates the version
   (or reuses it by name) and a run with status `queued`. `claim_next_run(conn) -> str | None` takes the oldest queued
   run and sets `running` in one transaction (`SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL; a single
   `UPDATE ... WHERE status='queued'` check on SQLite).
2. `steps.py`: a `Step` protocol with `name: str` and `run(ctx: RunContext) -> None`. `RunContext` holds the
   connection factory, run id, version id, project folder and config, and `log(level, message)`.
   Register steps in an ordered list; for now one step, `parse` (task 0.9 provides it; until then a step that
   logs `parse not available` and succeeds).
3. `worker.py`: `python -m analyzer.runner.worker` loops: claim, run each step, set `succeeded` or `failed`
   with the exception message in `error`, sleep 2 s when idle, stop cleanly on SIGTERM. A step's exception never
   kills the loop.
4. Log lines go to `run_logs` with an increasing `seq` and to stderr.

## Do not
- run two runs of one version at the same time (a second claim on a version already running waits).
- swallow an exception without storing it.

## Passing criteria
1. `pytest tests/unit/test_runner_v0.py -q` passes with tests for: queued -> running -> succeeded; a step that raises
   gives `failed` with the message; two claims never get the same run; log lines are stored in order.
2. The `worker` service in `deploy/compose.yaml` runs `python -m analyzer.runner.worker` and logs `worker ready` (show `docker compose logs worker`).
3. `mypy analyzer` passes.
