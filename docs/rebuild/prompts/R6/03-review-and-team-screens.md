# 6.3 Review and team screens

**Release:** R6 · **Depends on:** 6.1, 6.2, 5.9 · **Covers:** W-08, W-09 (rest) · **Estimate:** 6 days

## Goal
Screens for the review workflow, the project team, and the version history with how each version was made.

## Context — read first
- `api/routes/workflow.py`, `api/routes/projects.py` (members), `web/src/pages/*`, `web/src/ui/*`
- `OLD_REPO/project-context/API_AND_FRONTEND.md` section "Review and approval"; `OLD_REPO/docs/ui-mockups/`

## Files
- create `web/src/pages/Review/`, `web/src/pages/Team/`, `web/src/pages/Versions/`; components in `web/src/components/review/`
- tests and `web/e2e/review-approval.spec.ts`

## Steps
1. Review tab per version: each document's state, reviewer, last event; actions shown only when the user's role allows them;
   an approval gauge (approved / total) readable in both themes.
2. Document reader header: state badge and the actions (Submit, Approve, Request changes with a required comment, Reopen).
3. Team page: members with roles, invite, change role, remove (last admin protected, with the server's message shown).
4. Versions page: list with branch, commit, created by, how made (runs, scope); View runs shows each run's plan, timings, LLM calls.

## Do not
- hide an action by CSS only; do not render it.

## Passing criteria
1. `web/e2e/review-approval.spec.ts` passes the 7 steps: admin assigns; developer edits and submits; reviewer requests changes; developer fixes and resubmits; reviewer approves; version shows approved; admin reopens.
2. Accessibility test (axe) on each new page reports no violations.
3. Web checks pass.
