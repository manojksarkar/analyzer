# 4.8 Edit mode

**Release:** R4 · **Depends on:** 4.7, 2.11 · **Covers:** W-07 · **Estimate:** 5 days

## Goal
Reviewers correct texts directly in the reader, with each text's code block open beside the editor, and
update the Word files when they are done.

## Context — read first
- `web/src/pages/Reader/`, `web/src/components/reader/TextWithCode.tsx`, `CodeBlock.tsx`, `web/src/ui/`
- `api/schemas/review.py`
- `OLD_REPO/project-context/API_AND_FRONTEND.md` section "Review & update in the web app"; `OLD_REPO/docs/ui-mockups/` edit-mode screens

## Files
- create `web/src/components/reader/edit/` (EditableText, LabelEditorDialog, UpdateFilesBanner), hooks in `web/src/hooks/review.ts`
- tests under `web/src/**/__tests__`, `web/e2e/edit-mode.spec.ts`

## Steps
1. An Edit button switches the reader to edit mode: a pencil on every editable text (from the catalogue). Editing opens an inline
   editor with the code block beside it (below on narrow screens), Save, Cancel, Undo and History.
2. Save sends `expected_updated_at`; on `CONFLICT` show the newer text and let the user choose.
3. Flowchart: clicking a box in edit mode opens a dialog that stays inside the screen (the chart scrolls in its pane), with the
   box's code and a label field; save shows the redrawn SVG.
4. Done leaves edit mode; Cancel asks before reverting the texts changed since Edit was pressed (calls undo for each).
5. A banner lists out-of-date documents with Update files (confirm dialog), then shows progress until the job ends.

## Do not
- keep unsaved edits in a global store; local component state only.

## Passing criteria
1. `web/e2e/edit-mode.spec.ts` passes: edit a description with its code visible, save, see it in the reader; edit a flowchart label, see the new SVG;
   update files and download the document containing the new text (check with the API's `/content`).
2. The same flow completes using only the keyboard (a Playwright test with no mouse actions).
3. Web checks pass.
