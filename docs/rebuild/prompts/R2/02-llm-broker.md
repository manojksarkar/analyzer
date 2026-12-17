# 2.2 LLM broker

**Release:** R2 · **Depends on:** 2.1, 1.5 · **Covers:** F-09 · **Estimate:** 6 days

## Goal
One service per server through which every LLM call goes, so all runs share the endpoints' limits: calls
in flight per endpoint, failover between endpoints, priorities, and leases so a dead caller frees its slot.

## Context — read first
- `analyzer/llm/*.py`, `analyzer/config/models.py`, `deploy/compose.yaml`
- `OLD_REPO/engine/llm_core/pool.py` and `OLD_REPO/docs/design/PIPELINE_SPEED_PLAN.md` sections 4.2 and 5 (lanes, failover,
  the cross-process limiter design). There is no pacing gap between calls in this rebuild.

## Files
- create `analyzer/llm/broker/__init__.py`, `app.py` (FastAPI), `lanes.py`, `queue.py`, `client.py` (`BrokerClient`)
- edit `deploy/compose.yaml` (service `broker`), `analyzer/config/models.py` (`llm_server.endpoints`: list of
  name, base_url, api_key, model, max_in_flight)
- create `tests/unit/test_broker.py`

## Steps
1. `POST /complete` takes an `LlmRequest` plus `priority` (0 review, 1 normal, 2 bulk) and `caller` (run id); returns
   the `LlmResponse` or an error. `GET /status` lists endpoints with in-flight count, queued count, errors in the last 5 min.
2. `queue.py`: a priority queue (priority, then arrival); a request waits until some endpoint has a free slot.
3. `lanes.py`: per endpoint, `max_in_flight` slots. On 429/503 from an endpoint, lower its slots by one (minimum 1) for
   60 s and retry the request on another endpoint; after 3 consecutive errors mark the endpoint down for 30 s; a 401/403
   marks it down until restart and logs which endpoint (never the key).
4. Leases: each in-flight call holds a lease that expires at twice the call timeout; an expired lease frees the slot.
5. `BrokerClient.complete(request, priority) -> LlmResponse` used by all tasks; it raises the same errors as `LlmClient`.
6. Without endpoints configured, the broker refuses to start with a `ConfigError`.

## Do not
- let a task call a provider directly.
- hold a slot while waiting in the queue.

## Passing criteria
1. `pytest tests/unit/test_broker.py -q` passes, against two stand-in endpoints, with tests for: never more than `max_in_flight`
   calls in flight per endpoint (stand-in records concurrency); two callers together stay within the limit; priority 0 served
   before queued priority 2; a 503 endpoint's calls go to the other; a 401 endpoint taken out; an expired lease frees its slot.
2. 200 calls with 8 slots and a 0.5 s stand-in delay finish in under 20 s (shows the parallelism works).
3. `docker compose ... up broker` starts and `GET /status` answers.
4. `mypy analyzer` passes.
