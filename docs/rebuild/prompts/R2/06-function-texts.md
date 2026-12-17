# 2.6 Function texts

**Release:** R2 · **Depends on:** 2.2, 2.3, 2.4, 2.5 · **Covers:** D-08 · **Estimate:** 5 days

## Goal
Write each function's description, input name and output name in ONE structured LLM call, callees first
so each prompt sees its callees' descriptions, with trivial functions templated without the LLM.

## Context — read first
- `analyzer/llm/prompts/templates/function_texts.md` and its schema, `analyzer/llm/broker/client.py`
- `analyzer/slots/*.py`, `analyzer/derive/model.py` (call graph)
- `OLD_REPO/engine/llm_enrichment.py` (what the current prompts ask for; the few-shot examples)

## Files
- create `analyzer/texts/__init__.py`, `analyzer/texts/functions.py`, `analyzer/texts/trivial.py`
- edit `analyzer/llm/prompts/templates/function_texts.md` (and bump its version)
- create `tests/unit/test_function_texts.py`

## Steps
1. Rounds: functions with no unprocessed callee first, then the next level; cycles broken by function key order. One
   task per function; its dependencies are its callees' text tasks.
2. Prompt inputs: the function's code (its anchor code), signature, globals read and written, callee names with their
   descriptions, the unit's name. The answer schema: `{id, description, input_name, output_name}`.
3. The task key: function anchor hash + callee description hashes + prompt hash + model.
4. `trivial.py`: getters (`return member;`), setters (`member = param;`), and empty bodies get template texts
   (`Returns <member>.`, `Sets <member> to <param>.`) with no LLM call. List the patterns in the module docstring.
5. Write three slots per function (description, input name, output name) with their anchors, checking the answer's `id`
   equals the requested function key; a mismatch is a failed task.

## Do not
- send more than one function per call in this task.
- write a slot whose `id` does not match.

## Passing criteria
1. `pytest tests/unit/test_function_texts.py -q` passes with the stand-in, with tests for: callees processed before callers; a callee's
   description appears in its caller's prompt; trivial functions make no call; a wrong `id` in the answer fails the task.
2. On the sample, calls made / functions with texts is at most 1.1 (print both numbers in the report).
3. A rerun makes zero calls.
4. `mypy analyzer` passes.
