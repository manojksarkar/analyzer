# 5.2 Onboarding wizard

**Release:** R5 · **Depends on:** 5.1, 0.11 · **Covers:** I-02 (rest), A-03 (rest), W-04 (rest) · **Estimate:** 6 days

## Goal
The full New Project wizard: repository (Remote or Local), branch, cores from one folder pick, layers and
components with path checks, team; plus config import and download. A first-time user finishes in under 10 minutes.

## Context — read first
- `analyzer/repos/*.py`, `analyzer/projects.py`, `api/routes/projects.py`, `web/src/pages/NewProject/`
- `OLD_REPO/project-context/API_AND_FRONTEND.md` sections "Repositories" and the wizard notes; `OLD_REPO/docs/ui-mockups/` wizard screens
- `OLD_REPO/project-context/history/12-2026-09-29-web-app.md` (wizard lessons: per-core inputs, one folder pick, path checks)

## Files
- edit `api/routes/projects.py`; create `api/routes/repositories.py` (branches, folder listing under allowed roots, tree of a branch)
- rebuild `web/src/pages/NewProject/` as 4 steps; tests and `web/e2e/wizard.spec.ts`

## Steps
1. Step 1 Repository: Remote | Local switch; remote URL + access token (a text field shown as dots, `autocomplete=off`, not a
   password field); branch search box; Local: Browse panel of allowed folders.
2. Step 2 Cores: pick one folder; detect each core's `compile_commands.json`, macros JSON and data dictionary by name;
   show what was found; Import config fills every step from a project config file.
3. Step 3 Layers and components: tree of the branch; each component path checked on the server; a component with no file blocks Next.
4. Step 4 Team: add members by email with a role.
5. The wizard keeps its step and values on reload (session storage). Download config on a project returns the same file format.

## Do not
- call the API on every keystroke (debounce search 300 ms; tree fetched once per branch).

## Passing criteria
1. `web/e2e/wizard.spec.ts` passes: onboard the sample from a local bare git repository via Remote, with import config; and once via Local.
2. API tests cover branch listing, folder listing refusing paths outside roots, and config download equal to import (round trip).
3. A test counts API calls while typing 10 characters in the branch search: at most 2.
4. Web checks and `mypy api` pass.
