# 5.9 Compare and Overview

**Release:** R5 · **Depends on:** 5.3, 5.5, 4.7 · **Covers:** A-07, W-05, W-09 (part) · **Estimate:** 10 days

## Goal
Compare two versions section by section and text by text (and correct a text from there), and a project
Overview that says at a glance what is missing, running, stopped or out of date, with controls to act.

## Context — read first
- `api/routes/*.py`, `analyzer/review/word_files.py`, `analyzer/runner/jobs.py`
- `OLD_REPO/api/services/compare_engine.py`; `OLD_REPO/project-context/API_AND_FRONTEND.md` sections "The Overview while a run works", "Needs attention"; `OLD_REPO/docs/ui-mockups/`

## Files
- create `api/routes/compare.py`, `api/services/compare.py`; `api/routes/overview.py`
- create `web/src/pages/Compare/`, rebuild `web/src/pages/ProjectDetail/` as the Overview; tests and `web/e2e/compare.spec.ts`, `overview.spec.ts`

## Steps
1. Compare API: `GET /compare?from=<vid>&to=<vid>&document=<kind>&component=<cid>`: sections added, removed, changed; table rows by
   key; text slots by slot key with old and new text and both anchors.
2. Compare page: side-by-side sections; differences marked with words and icons, not colour alone; a changed text shows both
   code blocks; an Edit action on the newer version's text (uses the review API).
3. Overview API: per component and document: status (missing, running, stopped with reason, out of date, current); runs at work with
   per-step estimates; versions list.
4. Overview page: a Generation banner shown only when something needs attention; a Components drawer (layer -> group -> component chips; select and Generate);
   run cards with Pause, Resume, Cancel; a stopped run names the components left and why.

## Do not
- compute status in the browser; the API returns it.

## Passing criteria
1. API tests: comparing a version with itself returns no difference; the callee-body scenario from 5.8 shows exactly the changed texts.
2. `web/e2e/compare.spec.ts` and `overview.spec.ts` pass (generate one component from the drawer, pause and resume it, see the banner clear when done).
3. Web checks and `mypy api` pass.
