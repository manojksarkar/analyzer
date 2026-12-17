# 6.4 Notifications

**Release:** R6 · **Depends on:** 6.2 · **Covers:** new · **Estimate:** 2 days

## Goal
People learn in the app when something needs them: assigned a review, a document submitted, changes
requested, approved, a run finished or failed.

## Context — read first
- `analyzer/review/workflow.py` (events), `analyzer/runner/jobs.py`, `web/src/ui/`

## Files
- create `analyzer/notifications.py`, migration `0011_notifications.py`, `api/routes/notifications.py`, a bell component in the web shell
- `tests/unit/test_notifications.py`, web tests

## Steps
1. Notification rows: user, kind, project, link target, created_at, read_at. Created from workflow events and run endings
   (the run's starter and the project admins).
2. `GET /notifications?unread=` and `POST /notifications/{id}/read`, `POST /notifications/read-all`.
3. Bell in the shell with the unread count (polled every 30 s), a list linking to the target.

## Do not
- notify the person who caused the event.

## Passing criteria
1. `pytest tests/unit/test_notifications.py -q` passes: each event kind notifies the right people and not the actor.
2. Web test: the bell shows the count and marks read on click.
3. Web checks and `mypy analyzer api` pass.
