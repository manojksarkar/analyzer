# 3.1 SWE.4 test specs

**Release:** R3 · **Depends on:** 1.9, 2.6, 2.9, T.2 · **Covers:** V-11 · **Estimate:** 6 days

## Goal
Build the SWE.4 test specification content for every function that gets a spec: Table A (test content)
and Table B (metadata), plus dynamic-behaviour specs, from the same model and flowcharts as SWE.3.

## Context — read first
- `docs/rules/SWE4_RULES.md` (all), `samples/golden/*.yaml` (which functions get a spec)
- `analyzer/flowchart/cfg.py`, `analyzer/views/behaviour.py`, `analyzer/views/registry.py`, `analyzer/derive/ids.py` (printed names)
- `OLD_REPO/engine/views/test_specs.py`, `test_steps.py`, `dynamic_specs.py` (reference)

## Files
- create `analyzer/views/swe4/__init__.py`, `who.py`, `steps.py`, `tables.py`, `dynamic.py`
- create `tests/unit/test_swe4_specs.py`

## Steps
1. `who.py`: `spec_functions(component, model) -> list[str]` implementing SWE4-WHO rules; docstring quotes the rule ids.
   Header-defined published functions get no spec of their own (as the rule book states).
2. `steps.py`: test steps from the CFG: one path per return (decision outcomes listed in order); stub/mocks for callees in
   other units; preconditions from globals read; expected results from returns and globals written.
3. `tables.py`: Table A and Table B rows exactly as the rule book's columns; names via `printed_names` (class-qualified,
   overloads with parameter types).
4. `dynamic.py`: specs for dynamic-behaviour diagrams per SWE4-DYN.
5. Register the views with `document='swe4'`; keys include CFG hashes and slot texts used.

## Do not
- call the LLM; SWE.4 reuses SWE.3's texts.
- decide external callers differently from SWE.3 (use the same model fields).

## Passing criteria
1. `pytest tests/unit/test_swe4_specs.py -q` passes: the spec'd functions equal the golden list; the worked examples in SWE4_RULES.md are reproduced for the matching sample functions;
   overloads give separate specs with distinct names.
2. Every SWE4 rule id has a test in TEST_INVENTORY.md; `python tools/rules/check_inventory.py` exits 0.
3. `mypy analyzer` passes.
