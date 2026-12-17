# 5.5 Run control

**Release:** R5 · **Depends on:** 1.5, 5.4 · **Covers:** F-07, A-04 (rest) · **Estimate:** 6 days

## Goal
Long runs can be paused, resumed, cancelled and restarted fresh; they keep going when the API restarts;
a run says what it will do before it starts.

## Context — read first
- `analyzer/runner/*.py`, `api/routes/runs.py`, `analyzer/cli/main.py`
- `OLD_REPO/project-context/history/16-2026-10-30.md` entries 2026-11-03c, 2026-11-04, 2026-11-04b/c (pause/resume lessons)

## Files
- edit `analyzer/runner/worker.py`, `pool.py`, `jobs.py`; `api/routes/runs.py`; `analyzer/cli/main.py` (`pause`, `resume`, `cancel`, `generate --fresh --detach`)
- create `tests/unit/test_run_control.py`

## Steps
1. Run states: queued, planning, running, pausing, paused, cancelling, cancelled, succeeded, failed. Transitions in one function with a table; illegal ones raise.
2. Pause: stop handing out tasks, terminate in-flight tasks at once, mark them `interrupted` (their partial results are not stored).
   Resume: replan; stored results are cached, so work continues where it stopped.
3. Cancel: as pause, then `cancelled`; the version keeps what was stored.
4. Fresh run: ignore cached results for this run's tasks (but still store new ones); the plan lists corrections that will be orphaned.
5. Plan preview: before running, log and store counts of tasks by kind and how many are cached; the API returns it.
6. Runs live in the worker, not the API: restarting the API changes nothing; the web reads state from the database.

## Do not
- leave a run in `running` after its worker died: a heartbeat every 10 s; a run with no heartbeat for 60 s becomes `failed` with reason `worker lost` and can be resumed.

## Passing criteria
1. `pytest tests/unit/test_run_control.py -q` passes: pause and resume at each phase give the same final results as an uninterrupted run; cancel keeps stored results; illegal transitions raise; a lost worker is detected.
2. An API test restarts the app (new TestClient) during a run and still reads its progress.
3. `mypy analyzer api` passes.
