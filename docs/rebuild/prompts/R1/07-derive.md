# 1.7 Derive

**Release:** R1 · **Depends on:** 1.6, T.3, T.5 · **Covers:** D-01…D-06 · **Estimate:** 10 days

## Goal
Turn the parsed model into the document model: units, components, groups, call graph, transitive global
access, publication, direction, interface ids, printed names and data ranges. Deterministic, no LLM.

## Context — read first
- `docs/rebuild/GROUND_RULES.md` (all of "Identity" and "What the document says")
- `docs/rules/SWE3_RULES.md` sections SD, UH, UI
- `analyzer/derive/ids.py`, `analyzer/parse/merge.py` (`ParsedModel`)
- `samples/golden/*.yaml` (your test oracle)
- `OLD_REPO/engine/model_deriver.py` (reference for order of steps only)

## Files
- create `analyzer/derive/model.py` (dataclasses), `units.py`, `callgraph.py`, `publication.py`, `direction.py`,
  `interfaces.py`, `ranges.py`, `derive.py` (`derive_model(parsed, config) -> DocumentModel`), `task.py` (task kind `derive`)
- create `tests/unit/test_derive.py`

## Steps
1. Units and components from layer config; a component id that two layers share by bare name stays layer-qualified.
2. Call graph from resolved calls; transitive global reads and writes through callees (cycle-safe).
3. Publication: a function or global is published when a function in another unit calls, reads or writes it. Nothing else.
4. Direction: In if the function (transitively) writes a global, writes through a pointer or reference parameter, or
   writes its own members; otherwise Out. Static members reached through an object count as globals.
5. Interface ids with `ids.interface_id`: per unit, published entries, `.cpp` before `.h`, then by line; table order by
   the id's trailing number.
6. Printed names with `ids.printed_names`.
7. Data ranges: the layer's data dictionary first; else computed from the type's size and signedness; else `NA`.
8. One `derive` task per version; key = merged model hash + document config hash.

## Do not
- read `PUBLIC`/`PRIVATE` macros or C++ access specifiers.
- call the LLM.

## Passing criteria
1. `pytest tests/unit/test_derive.py -q` passes, comparing units, interface rows (id, printed name, direction, source/destination units)
   and header items with `samples/golden/*.yaml`. Golden items marked `uncertain` are reported, not asserted.
2. A test asserts no duplicate interface id across the sample, and that `Uart1` and `Uart2` ids differ.
3. A test asserts a function with no global access and no pointer writes is `Out`.
4. For every mismatch with the golden files that you believe is a golden error, the report quotes the code and the rule; do not edit the golden files.
5. `mypy analyzer` passes.
