# 1.8 Tables and diagrams

**Release:** R1 · **Depends on:** 1.7 · **Covers:** V-01…V-04 · **Estimate:** 12 days

## Goal
A view registry and the views for the SWE.3 tables and diagrams: interface tables, unit header tables,
the component's static diagram and each unit's diagram, stored per component and cached.

## Context — read first
- `docs/rules/SWE3_RULES.md` sections SD, UH, UI
- `analyzer/derive/model.py`, `analyzer/runner/registry.py`, `analyzer/store/*.py`
- `samples/golden/*.yaml`
- `OLD_REPO/engine/views/interface_tables.py`, `unit_headers.py`, `unit_diagrams.py` (reference for content; note the
  fixes in `OLD_REPO/project-context/history/` entries 2026-09-23 … 2026-09-25b about unit headers)

## Files
- create `analyzer/views/__init__.py`, `registry.py`, `interface_tables.py`, `unit_headers.py`, `diagrams.py`, `printed.py`
- create `tests/unit/test_views_tables.py`

## Steps
1. `registry.py`: a `View` protocol: `name`, `document` (`swe3` or `swe4`), `key(component, model) -> str`,
   `build(component, model) -> dict`. Register views; the planner adds one task per (view, component).
2. `printed.py`: `printed_functions(component, model) -> list[str]`, the one rule for what the SWE.3 document prints;
   export (1.11) and flowcharts (1.9) call it too.
3. Interface table per unit: rows for published functions and globals, ordered by interface id; columns per SWE3-UI rules;
   source/destination lists every other unit that uses it.
4. Unit header table: struct, class, union, enum, typedef, macros (value as written, multi-line kept), declarations read
   until their braces close (ignore braces in comments and literals); an orphan header (not in any unit) listed once, by
   the unit that includes it first in sorted order.
5. Diagrams as Mermaid source text (rendering is 1.10): static diagram per component (units and their published
   interfaces), unit diagram per unit with published globals and edges oriented by the owner's In/Out.
6. Output dicts are sorted and contain no absolute paths.

## Do not
- decide publication or direction here; read them from the model.
- render pictures here.

## Passing criteria
1. `pytest tests/unit/test_views_tables.py -q` passes, comparing interface and header rows with `samples/golden/*.yaml`.
2. Tests for: a multi-line macro kept whole; a declaration with a brace inside a string literal read correctly; an orphan header listed once.
3. Running the views twice gives byte-identical output, and the second run is fully cached.
4. Each new test is listed in `docs/rules/TEST_INVENTORY.md` under its rule id with status `exists`; `python tools/rules/check_inventory.py` exits 0.
5. `mypy analyzer` passes.
