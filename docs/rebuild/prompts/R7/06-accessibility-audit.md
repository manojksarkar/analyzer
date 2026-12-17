# 7.6 Accessibility audit

**Release:** R7 · **Depends on:** all web tasks · **Covers:** W-02 (rest) · **Estimate:** 3 days

## Goal
The whole web app meets WCAG 2.2 AA in light and dark themes, checked automatically and by hand.

## Context — read first
- `web/src/ui/tokens.css`, every page under `web/src/pages/`
- `OLD_REPO/.claude/skills/ui-dev/SKILL.md` section 8 (accessibility rules) and `OLD_REPO/web-app/src/__tests__/accessibility.test.ts`

## Files
- create `web/src/__tests__/accessibility.test.ts`, `web/e2e/accessibility.spec.ts` (axe on every route, both themes)
- fix findings in the pages and components they name

## Steps
1. Automated: axe on every route in both themes; a contrast check of every token pair used for text (4.5:1 normal, 3:1 large and UI).
2. By hand, record in the report: keyboard-only walk of the wizard, reader edit mode and review flow; screen reader names of flowchart boxes and icon buttons; 200% zoom without horizontal scroll at 1280 px.
3. Fix each finding; add a regression test where possible.

## Do not
- silence an axe rule.

## Passing criteria
1. `web/e2e/accessibility.spec.ts` passes with zero violations on every route, light and dark.
2. The contrast test passes for every token pair.
3. The report lists each manual check with its result.
