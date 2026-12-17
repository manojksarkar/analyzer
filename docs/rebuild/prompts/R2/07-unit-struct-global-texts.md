# 2.7 Unit, struct and global texts

**Release:** R2 · **Depends on:** 2.6 · **Covers:** D-09 · **Estimate:** 3 days

## Goal
Write the descriptions of units, structs/classes/unions and globals in batched calls, each text returned
with its item's id so it is stored against the right code.

## Context — read first
- `analyzer/texts/functions.py` (task pattern to follow), `analyzer/slots/*.py`
- `analyzer/llm/prompts/templates/unit_text.md`, `struct_texts.md`, `global_texts.md`

## Files
- create `analyzer/texts/units.py`, `analyzer/texts/structs.py`, `analyzer/texts/globals.py`, `analyzer/texts/batching.py`
- edit the three templates (bump versions)
- create `tests/unit/test_batched_texts.py`

## Steps
1. `batching.py`: `batches(items, max_items: int, max_prompt_tokens: int, size_of) -> list[list[Item]]`, greedy in sorted id
   order; an item too big for a batch alone goes alone (trimmed by `budget.fit`).
2. Structs and globals: one task per unit per kind, batched; the answer is a list of `{id, description}`.
3. Validation of a batched answer: the set of returned ids must equal the requested set. Missing ids are re-asked in a
   smaller batch once; unknown or duplicate ids fail the task. Never match by list position.
4. Unit description: one call per unit with the unit's function descriptions and published interfaces; runs after the
   unit's function texts.
5. Each text is written as a slot with its anchor (declaration for structs and globals, the unit's files for units).

## Do not
- accept an answer whose ids differ from the request.

## Passing criteria
1. `pytest tests/unit/test_batched_texts.py -q` passes, with tests for: batches respect both limits; a shuffled answer is stored
   against the right items; a missing id is re-asked once; a duplicate id fails.
2. On the sample, calls per unit for these three kinds is at most 2 on average (report the numbers).
3. `mypy analyzer` passes.
