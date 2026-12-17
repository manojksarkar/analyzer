# 1.2 Input checks and `doctor`

**Release:** R1 · **Depends on:** 1.1, 0.12 · **Covers:** P-02, F-12 (part) · **Estimate:** 3 days

## Goal
Find bad inputs and missing tools before a run starts, with messages that say what to fix.

## Context — read first
- `analyzer/parse/inputs.py`, `analyzer/parse/compiler.py`, `analyzer/cli/main.py`, `analyzer/config/models.py`

## Files
- create `analyzer/checks.py`; edit `analyzer/cli/main.py` (commands `check-datadict`, `check-inputs`, `doctor`)
- edit `analyzer/runner/steps.py`: a `check_inputs` step that runs before `parse`
- create `tests/unit/test_checks.py`

## Steps
1. `check_inputs(project, document_config) -> list[Finding]`. `Finding` has `severity` (error, warning), `code`,
   `message`, `where` (file and line when known). Errors: unreadable or malformed compile commands, macros or data
   dictionary; a layer path missing; a component path that matches no file. Warnings: a compile-commands entry for a
   file not in any layer; a data dictionary type defined twice.
2. The `check_inputs` step logs every finding and fails the run when any is an error, before parsing.
3. `doctor(server_config) -> list[Finding]`: libclang loads and its version matches the pinned major; LLVM include path
   exists; `dot -V` runs; Chromium runs headless (`--version`); the database answers `SELECT 1`; the armclang path, if
   set, runs. Each check has a 10 s timeout and says how to fix a failure.
4. CLI: `analyzer check-datadict PATH`, `analyzer check-inputs --project NAME`, `analyzer doctor`; exit 1 when any error.

## Do not
- stop at the first finding; report all.
- print a database password in a doctor message.

## Passing criteria
1. `pytest tests/unit/test_checks.py -q` passes with one test per error and warning code, each using a tiny bad input in `tmp_path`.
2. A run of a project with a missing layer path fails in `check_inputs`, and no `parse` log line appears (test).
3. `analyzer doctor` inside the worker container prints every check as OK (show output).
4. `mypy analyzer` passes.
