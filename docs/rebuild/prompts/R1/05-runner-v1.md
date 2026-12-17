# 1.5 Runner v1 — task graph and worker pool

**Release:** R1 · **Depends on:** 0.8, 1.4 · **Covers:** F-06 (rest) · **Estimate:** 5 days

## Goal
Replace the linear step list with a task graph per run: small tasks with inputs, a cache key and
dependencies, run by a pool of long-lived processes, skipped when their result is already stored.

## Context — read first
- `analyzer/runner/*.py`, `analyzer/store/*.py`, `analyzer/parse/step.py`
- `docs/rebuild/GROUND_RULES.md`, row "Cache key"

## Files
- create `analyzer/runner/graph.py`, `analyzer/runner/pool.py`, `analyzer/runner/registry.py`
- edit `analyzer/runner/worker.py`, `analyzer/runner/steps.py`
- create migration `0004_tasks.py` (table `run_tasks`: run_id, task_id, kind, key, status, started_at, finished_at, error)
- create `tests/unit/test_runner_graph.py`

## Steps
1. `TaskSpec`: frozen dataclass (task_id, kind, item_id, depends_on: tuple[str, ...], params: dict). A `TaskKind`
   registry maps kind -> `key(spec, inputs) -> str` and `run(spec, inputs, ctx) -> dict` where `inputs` are the results of
   its dependencies. Both functions are pure apart from `ctx` (logging, blob store).
2. `graph.py`: `plan(run) -> list[TaskSpec]` built by phase planners registered per kind (parse planner: one task per file
   plus one merge task). Validate: no cycles, every dependency exists; sort topologically, ties by task_id.
3. Execution: a task is ready when its dependencies succeeded. Compute its key; if `ResultStore` has it, mark `cached`
   and link it; else run it in the pool, store, link.
4. `pool.py`: `multiprocessing` with `spawn`, N workers from `workers.count`, each process imports the registry once
   and keeps a libclang `Index` per process. Tasks and results cross the process boundary as JSON-able dicts.
5. A task that raises: status `failed` with the error; its dependents `skipped`; the run `failed` after running all
   tasks that do not depend on it.
6. Port the `parse` step to this graph (one task per file, one merge task) without changing its output.

## Do not
- pass open connections or libclang objects between processes.
- let task order or worker count change any stored result.

## Passing criteria
1. `pytest tests/unit/test_runner_graph.py -q` passes with tests for: topological order; a cycle refused; a cached task not run
   again (count calls); a failure skips only its dependents; results identical for 1 and 4 workers.
2. A test kills a worker process during a run, reruns the run, and asserts no task with a stored result ran twice.
3. Parse output for the sample is identical before and after the port (compare stored rows).
4. `mypy analyzer` passes.
