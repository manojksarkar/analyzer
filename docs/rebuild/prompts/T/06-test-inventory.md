# T.6 Test inventory

**Release:** rule-book track · **Depends on:** T.1, T.2 · **Covers:** C-07 · **Estimate:** 1 day

## Goal
Create `docs/rules/TEST_INVENTORY.md` (for every rule id, the tests that check it) and a checker that
keeps it complete as tests are added.

## Context — read first
- `docs/rules/SWE3_RULES.md`, `docs/rules/SWE4_RULES.md`, `tools/rules/check_rules.py`
- `OLD_REPO/docs/spec/TEST_INVENTORY.md`

## Files
- create `docs/rules/TEST_INVENTORY.md`, `tools/rules/check_inventory.py`, `tests/unit/test_inventory.py`

## Steps
1. One table per rule book: `Rule id | Test | Level (unit, e2e, golden) | Status (planned, exists)`.
2. Every rule id has at least one row. Planned names follow `tests/<level>/test_<area>.py::test_<behaviour>`.
3. `check_inventory.py` fails when a rule id has no row, a row names an unknown rule id, or a row marked
   `exists` names a test that `pytest --collect-only -q` does not list.
4. Add the checker to CI (the workflow from task 0.1) as its own step.

## Do not
- mark a test `exists` that does not exist.

## Passing criteria
1. `python tools/rules/check_inventory.py` exits 0.
2. `pytest tests/unit/test_inventory.py -q` passes, including a test where a missing rule id makes the checker fail.
3. The CI workflow file runs the checker (show the step in the report).
4. The report gives the count of rule ids, rows, and rows marked `exists`.
