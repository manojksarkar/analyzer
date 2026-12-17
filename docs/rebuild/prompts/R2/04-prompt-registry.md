# 2.4 Prompt registry

**Release:** R2 · **Depends on:** 2.1 · **Covers:** D-07 · **Estimate:** 2 days

## Goal
Keep every prompt as a versioned template file with its JSON answer schema, so a prompt change is visible,
reviewable, and invalidates only the tasks that use it.

## Context — read first
- `OLD_REPO/engine/llm_enrichment.py` and `OLD_REPO/engine/few_shot_examples/` (current prompts and examples), `OLD_REPO/engine/config/abbreviations.txt`
- `analyzer/llm/types.py`

## Files
- create `analyzer/llm/prompts/__init__.py` (`load_prompt`, `render`), `analyzer/llm/prompts/templates/*.md`,
  `analyzer/llm/prompts/schemas/*.json`, `analyzer/llm/prompts/few_shot/*.yaml`, `analyzer/llm/prompts/abbreviations.txt`
- create `tests/unit/test_prompts.py`

## Steps
1. A template file has a front-matter block: `name`, `version` (integer), `schema` (file name), `trimmable` (section names),
   then `## system` and `## user` sections with `{placeholders}`.
2. `load_prompt(name) -> Prompt` with `prompt_hash` = sha256 of the template, schema and few-shot file contents.
   `render(prompt, values) -> LlmRequest`: every placeholder must be supplied, and no extra value; otherwise `PromptError`.
3. Templates to create now (filled in by later tasks, but with a first working version here): `function_texts`,
   `unit_text`, `struct_texts`, `global_texts`, `flowchart_labels`, `call_descriptions`.
4. Every template's answer schema requires each item's `id` to be echoed back (GROUND_RULES "Matching").
5. A test fails if a template changes without its `version` changing (store known hashes in `tests/unit/data/prompt_hashes.json`).

## Do not
- build prompts with f-strings in task code.

## Passing criteria
1. `pytest tests/unit/test_prompts.py -q` passes, with tests for: a missing and an extra placeholder each raise; every schema
   requires `id` per item; every template loads and renders with sample values; the version-bump guard works.
2. `mypy analyzer` passes.
