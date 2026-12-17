# 0.11 Web app v0

**Release:** R0 · **Depends on:** 0.10 · **Covers:** W-02 (part), W-03 (part), W-04 (part) · **Estimate:** 6 days

## Goal
A first web app a new user can use without help: sign in, see projects, create one from a server folder
and a config file, start a run, watch its progress and log, and browse the functions found.

## Context — read first
- The OpenAPI document from `GET /openapi.json` (run the API locally), `api/schemas/`
- `OLD_REPO/docs/ui-mockups/` (look and wording reference) and `OLD_REPO/.claude/skills/ui-dev/SKILL.md` (conventions)

## Files
- `web/src/ui/` primitives (Button, Input, Field, Card, Table, Badge, Spinner, Dialog, Toast) built on design tokens in `web/src/ui/tokens.css`
- `web/src/api/` (typed client generated from OpenAPI with `openapi-typescript`, plus one fetch wrapper), `web/src/hooks/` (TanStack Query hooks)
- `web/src/pages/` SignIn, Projects, NewProject, ProjectDetail (runs + functions), RunDetail
- tests under `web/src/**/__tests__`

## Steps
1. Tokens: colours, spacing, radius, type scale as CSS variables, light and dark themes, minimum text 11px,
   one focus ring style. Components use tokens only: no hex values and no inline `style` (add an ESLint rule).
2. Data flow: pages call hooks; hooks call the typed client; no `fetch` in components. Server state in
   TanStack Query; UI state in Zustand only where shared across pages.
3. Run progress: poll `GET /runs/{rid}` every 2 s while running; logs fetched with `after=<last seq>`.
4. Every list has a loading state without layout jump, an empty state that says what to do, and an error state
   showing the API's `message`.
5. Every control is reachable and usable by keyboard; every input has a label; pages have `main` and `nav` landmarks.

## Do not
- hand-write API types that the generator produces.
- show raw JSON to the user.

## Passing criteria
1. `npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test -- --run` pass.
2. A Playwright test (`web/e2e/onboard.spec.ts`) against a local `compose up`: sign in, create the sample project,
   start a run, wait for `succeeded`, see at least one function row. It passes.
3. A test renders each page and finds no element with an inline `style` attribute and no image or input without an accessible name (use `@testing-library` + `axe-core`).
4. `grep -rn "fetch(" web/src --include=*.tsx` prints nothing.
