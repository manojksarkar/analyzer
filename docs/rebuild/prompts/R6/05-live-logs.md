# 6.5 Live logs

**Release:** R6 · **Depends on:** 6.1, 0.8 · **Covers:** A-09, W-10 · **Estimate:** 4 days

## Goal
Superusers watch the API's and every run's log lines live in a panel docked on every page.

## Context — read first
- `OLD_REPO/docs/spec/LIVE_LOGS_SPEC.md`, `OLD_REPO/docs/design/LIVE_LOGS_DESIGN.md`
- `analyzer/runner/worker.py` (logging), `api/main.py`, `api/access.py`

## Files
- create `analyzer/logs/live.py` (per-process JSON-lines files under `paths.workspaces/logs/live/`), `api/routes/logs.py`
- create the web panel `web/src/components/logs/`; tests `tests/api/test_live_logs.py`, web tests

## Steps
1. Every process writes structured lines (time, level, process, run id, job id, message) to its own file; files rotate at 10 MB, keep 5.
2. `GET /admin/logs/tail?lines=500&run=<id>` returns the newest lines merged by time; `GET /admin/logs/stream` is Server-Sent Events
   of new lines (poll the files every 500 ms server-side). Superuser only (`logs.read`).
3. Panel: docked at the bottom of every page for superusers, filter by run, pause scrolling, a run's Logs link opens it filtered.
   Runs list in the panel turns a run amber when it has logged nothing for 5 minutes.
4. Secrets are scrubbed by the logging formatter (tokens, `Authorization`, passwords) before writing.

## Do not
- stream to non-superusers.

## Passing criteria
1. `pytest tests/api/test_live_logs.py -q` passes: tail merges two processes' files by time; the stream delivers a new line within 1 s; a non-superuser gets 404; a logged token appears scrubbed.
2. Web tests for the panel pass; web checks pass.
