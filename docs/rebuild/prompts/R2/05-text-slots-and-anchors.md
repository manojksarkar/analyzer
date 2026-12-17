# 2.5 Text slots and code anchors

**Release:** R2 · **Depends on:** 1.6, 1.7 · **Covers:** D-10, D-12 · **Estimate:** 4 days

## Goal
Store every LLM-written text as a slot together with the exact code block it describes, so any screen,
export or review can show text and code side by side.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`, section "Text slots and code anchors" (the fields and what each kind anchors to)
- `analyzer/parse/records.py` (body ranges, parameter lines, access lines, node code), `analyzer/derive/model.py`
- `OLD_REPO/engine/review/slot.py`, `OLD_REPO/docs/spec/REVIEW_UPDATE_SPEC.md` (slot keys and kinds)

## Files
- create `analyzer/slots/__init__.py`, `keys.py`, `anchors.py`, `store.py`; migration `0006_text_slots.py`
- create `tests/unit/test_slots.py`

## Steps
1. Table `text_slots`: version_id, slot_key, kind, item_id, llm_text, human_text, is_orphaned, prompt_hash,
   anchor_file, anchor_start_line, anchor_end_line, anchor_code, anchor_hash, updated_by, updated_at; unique (version_id, slot_key).
   Table `text_slot_history`: every change with old and new values and who.
2. `keys.py`: `slot_key(kind, item_id) -> str` for kinds `function_description`, `input_name`, `output_name`,
   `unit_description`, `struct_description`, `global_description`, `flowchart_label` (item id = function key + node id),
   `call_description`.
3. `anchors.py`: `anchor_for(kind, item, parsed_model, sources) -> Anchor` following GROUND_RULES: the exact lines read
   from the source file at that version, line endings normalised to `\n`, `anchor_hash` = sha256 of `anchor_code`.
   Input/output names anchor to the lines from the parameter list through the last global-access line (one range).
4. `store.py`: `write_llm_text(conn, version_id, kind, item_id, text, prompt_hash, anchor)`, `text_of(slot)`
   (`human_text` when set, else `llm_text`), `slots_for(version_id, kind=None)`. Strip NUL and control characters except
   newline and tab before storing.

## Do not
- store an anchor computed from line numbers alone; always store the code text.
- let an anchor point into a different file than the item's definition.

## Passing criteria
1. `pytest tests/unit/test_slots.py -q` passes, with tests for each kind's anchor on the sample (start and end line asserted), NUL stripped,
   `text_of` precedence, history row written on change.
2. A test walks every function in the sample, builds its description anchor, and asserts that `anchor_code` contains the function's name
   and its opening and closing braces.
3. `mypy analyzer` passes.
