# 7.3 Scaling

**Release:** R7 · **Depends on:** 1.5, 2.2, 5.5 · **Covers:** O-05 · **Estimate:** 3 days

## Goal
Add worker hosts against the same database to finish runs faster, while the LLM endpoints' limits hold
across all hosts.

## Context — read first
- `analyzer/runner/pool.py`, `worker.py`, `analyzer/llm/broker/lanes.py`, `deploy/compose.yaml`
- `OLD_REPO/docs/design/PIPELINE_SPEED_PLAN.md` section 5 (the cross-process limiter design: leases, one clock)

## Files
- edit `analyzer/runner/worker.py` (task claiming from the database instead of an in-process queue), `analyzer/llm/broker/lanes.py`
  (slots in the database when `llm_server.shared_limits` is true); migration `0012_task_claims.py`
- create `deploy/compose.worker-only.yaml`, `tests/unit/test_multi_host.py`

## Steps
1. Ready tasks are rows; a worker claims one with `FOR UPDATE SKIP LOCKED`, heartbeats, and a task whose heartbeat stops for
   60 s returns to ready.
2. With more than one broker, endpoint slots are leases in a table (endpoint, holder, expires_at) using the database clock (`now()`).
3. `compose.worker-only.yaml` starts workers (and optionally a broker) pointing at another host's database.

## Do not
- use the machine's clock for leases across hosts.

## Passing criteria
1. `pytest tests/unit/test_multi_host.py -q` passes on PostgreSQL (`TEST_DATABASE_URL` required; skip with message otherwise): two worker pools never run the same task; a killed worker's task is picked up; two brokers together never exceed an endpoint's slots.
2. A timed run with two pools is faster than one on the perf project (report both times).
3. `mypy analyzer` passes.
