# 2.9 Behaviour diagrams

**Release:** R2 · **Depends on:** 1.8, 1.10, 2.6 · **Covers:** V-09 · **Estimate:** 5 days

## Goal
Draw each component's dynamic behaviour: Mermaid sequence diagrams of how other units call into a unit,
with call descriptions written in batched LLM calls.

## Context — read first
- `docs/rules/SWE3_RULES.md` section DB
- `analyzer/views/registry.py`, `analyzer/render/mermaid.py`, `analyzer/derive/model.py`, `analyzer/texts/batching.py`
- `OLD_REPO/engine/behaviour_diagram/` and `OLD_REPO/.claude/skills/engine-behaviour/SKILL.md` (which functions get a
  diagram, call-chain tracing, the default filter)

## Files
- create `analyzer/views/behaviour.py`, `analyzer/views/call_chains.py`; edit template `call_descriptions.md` (bump version)
- create `tests/unit/test_behaviour.py`

## Steps
1. `call_chains.py`: for each published function called from another unit, trace the chain inside the component (depth limit
   from config), deterministic order by key.
2. Which functions get a diagram follows the DB rules; implement the selection as one function with a docstring quoting the rule ids.
3. Call descriptions: batched per component (task 2.7's batching and id validation), slot kind `call_description`, anchored
   to the call expression's line.
4. Mermaid source per diagram uses `text_of(slot)` for messages; rendered through `MermaidRenderer`; stored as blobs.

## Do not
- send one call per arrow.

## Passing criteria
1. `pytest tests/unit/test_behaviour.py -q` passes, with tests for: the sample's Sample Core gets the expected diagrams (names listed
   in `samples/golden/`); call order is stable across runs; a shuffled answer is stored against the right calls.
2. Every SWE3-DB rule id has a test listed in TEST_INVENTORY.md; `python tools/rules/check_inventory.py` exits 0.
3. `mypy analyzer` passes.
