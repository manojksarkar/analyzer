# 2.11 Text and code view

**Release:** R2 · **Depends on:** 2.5, 2.8, 1.13 · **Covers:** A-06 (rest), W-06 (rest) · **Estimate:** 5 days

## Goal
In the document reader, every LLM-written text can be shown beside the exact code block it describes,
with the lines highlighted; clicking a flowchart box shows that box's code.

## Context — read first
- `docs/rebuild/GROUND_RULES.md` "Text slots and code anchors"
- `analyzer/slots/store.py`, `api/services/document_payload.py`, `api/routes/documents.py`
- `web/src/pages/Reader/`, `web/src/components/reader/`, `web/src/ui/`

## Files
- edit `api/services/document_payload.py`, `api/schemas/`; create `api/routes/slots.py` (`GET /versions/{vid}/slots/{slot_key}`)
- create `web/src/components/reader/TextWithCode.tsx`, `CodeBlock.tsx`; edit the Reader page and flowchart component
- tests: `tests/api/test_slots_payload.py`, web tests, `web/e2e/text-and-code.spec.ts`

## Steps
1. The reader payload marks each LLM text with its `slot_key`. `GET .../slots/{slot_key}` returns `text`, `llm_text`,
   `human_text`, `kind`, and the anchor (`file`, `start_line`, `end_line`, `code`).
2. SVG flowcharts carry each node's slot key as a `data-slot` attribute (set in `flowchart/dot.py` via the DOT `id` attribute).
3. Reader: a "Text and code" toggle. When on, each text shows an expand control; expanded, the code block appears beside it
   on wide screens and below it on narrow ones, with line numbers from `start_line`. Hovering a text highlights its block.
   Clicking a flowchart box opens its code in a side panel. Code is shown with monospace and simple C++ highlighting
   (`highlight.js`, C++ language only — add the dependency).
4. Keyboard: the toggle, each expand control and each flowchart box are focusable; Escape closes the panel.

## Do not
- fetch every anchor up front; fetch on expand.
- show code from a different version than the document.

## Passing criteria
1. `pytest tests/api/test_slots_payload.py -q` passes: for every slot key in a sample document's payload, the slot route returns an anchor whose file and lines match the slot table.
2. `web/e2e/text-and-code.spec.ts` passes: open a component, toggle on, expand a function description, see code containing that function's name; click a flowchart box, see its code.
3. A unit test asserts every flowchart SVG node with a label has a `data-slot` attribute.
4. Web checks pass.
