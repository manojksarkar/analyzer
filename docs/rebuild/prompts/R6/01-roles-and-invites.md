# 6.1 Roles and invites

**Release:** R6 · **Depends on:** 0.6, 0.10 · **Covers:** A-02 (rest) · **Estimate:** 3 days

## Goal
Project roles (admin, developer, reviewer) and superusers, enforced on every route by one access matrix;
invites that add a member and create the account when needed.

## Context — read first
- `api/deps.py`, `api/routes/*.py`, `analyzer/accounts.py`, `analyzer/db/schema.py` (`project_members`)
- `OLD_REPO/project-context/history/08-2026-09-21.md` entry 2026-09-22b (superuser) and `11-2026-09-29e.md` entry 2026-10-01e (invites)

## Files
- create `api/access.py` (the matrix), edit every route to declare its action; create `tests/api/test_access_matrix.py`

## Steps
1. Actions: `project.read`, `project.admin`, `run.start`, `run.control`, `slot.edit`, `review.assign`, `review.decide`, `logs.read`.
   Matrix: admin all project actions; developer read, run.start, run.control, slot.edit; reviewer read, slot.edit, review.decide;
   superuser everything including `logs.read`.
2. `require(action)` dependency resolves the project from the path and checks the matrix; non-members get 404.
3. Invites: `POST /projects/{pid}/members` with email and role; unknown email creates an inactive account with a one-time
   set-password link (printed in the response for the admin to send; no email sending in this task).
4. The last admin of a project cannot be removed or demoted.

## Do not
- check roles inside route bodies; only through `require`.

## Passing criteria
1. `tests/api/test_access_matrix.py` enumerates every route in the OpenAPI document x every role and asserts the expected status; it fails when a new route has no declared action.
2. Invite and last-admin tests pass.
3. `mypy api` passes.
