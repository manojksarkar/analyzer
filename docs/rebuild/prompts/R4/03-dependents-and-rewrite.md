# 4.3 Dependents and rewrite

**Release:** R4 · **Depends on:** 4.2, 2.6, 2.7, 2.8 · **Covers:** R-03 · **Estimate:** 4 days

## Goal
When a reviewer corrects a text, re-ask the LLM only for the texts whose prompt contained the corrected
one, in the corrected components, so the documents stay consistent and the update takes seconds.

## Context — read first
- `analyzer/texts/*.py`, `analyzer/flowchart/labels.py` (what each prompt includes), `analyzer/review/overrides.py`
- `OLD_REPO/docs/design/FAST_WORD_FILE_UPDATES.md`, `OLD_REPO/engine/review/rewrite.py`

## Files
- create `analyzer/review/dependents.py`, `analyzer/review/rewrite.py`
- edit the text tasks so each records which slot keys its prompt used (`prompt_inputs` stored with the result)
- create `tests/unit/test_rewrite.py`

## Steps
1. Every text task stores `prompt_inputs: list[slot_key]` beside its result (callee descriptions, function description for labels, ...).
2. `dependents(version_id, slot_keys) -> set[slot_key]`: the slots whose `prompt_inputs` include any given key — one level
   only (a corrected description changes its callers' prompts, not their callers').
3. `rewrite(version_id, component_ids, changed_slot_keys) -> RewriteResult`: runs the text tasks for those dependents with
   the corrected texts in their prompts (priority 0 at the broker), never touching a slot that has `human_text`.
4. Because task keys include the texts used, the rewritten results are cached like any other.

## Do not
- re-run parse, derive or views that do not print the changed slots.
- overwrite a human correction.

## Passing criteria
1. `pytest tests/unit/test_rewrite.py -q` passes: correcting a callee's description re-asks exactly its callers' function texts and their flowchart labels (count stand-in calls);
   a caller that has a human correction is not rewritten; nothing in another component is rewritten.
2. A timed test: correcting one description in the sample and running rewrite plus export of its component takes under 30 s with the stand-in at 1 s delay.
3. `mypy analyzer` passes.
