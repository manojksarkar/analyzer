# 0.9 Parse v0

**Release:** R0 · **Depends on:** 0.8, T.3, T.4 · **Covers:** P-03, P-04, P-05 (part) · **Estimate:** 5 days

## Goal
Parse the project's C++ files with libclang in one process and store every function definition and
global variable, with its key and location, for the run's version.

## Context — read first
- `analyzer/derive/ids.py` (keys and unit names: use them, do not rebuild keys here)
- `analyzer/runner/steps.py`, `analyzer/db/schema.py` (`functions`, `globals`, `source_files`)
- `samples/sample.config.json`, `samples/SampleCppProject/CASES.md`
- `OLD_REPO/engine/parser.py` (how files are chosen and which cursor kinds are read; reference only)
- `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md` Risk 1 (path containment)

## Files
- create `analyzer/parse/__init__.py`, `analyzer/parse/files.py`, `analyzer/parse/tu.py`, `analyzer/parse/records.py`,
  `analyzer/parse/extract.py`, `analyzer/parse/step.py`
- create `tests/unit/test_parse_v0.py`

## Steps
1. `files.py`: `select_files(folder: Path, layers: Sequence[LayerConfig], excludes: Sequence[str]) -> list[SourceFile]`.
   Extensions in any case: `.c .cc .cpp .cxx .h .hh .hpp .hxx`; `.c` is marked language C. Containment with
   `is_relative_to`. Sorted by repo-relative POSIX path.
2. `tu.py`: `parse_tu(index, file: SourceFile, args: Sequence[str]) -> TranslationUnit` with options
   `PARSE_DETAILED_PROCESSING_RECORD | PARSE_KEEP_GOING` (KeepGoing so a missing include does not drop later code).
3. `records.py`: frozen dataclasses `FunctionRecord` (key, unit, component_id, qualified_name, param_types,
   file, start_line, end_line, is_definition_in_header) and `GlobalRecord` (key, unit, component_id, name, type,
   file, line, is_static). `FileRecord` holds both lists for one file.
4. `extract.py`: `extract_file(tu, file: SourceFile, ctx: ExtractContext) -> FileRecord`: one traversal; keep only
   cursors whose location is in this file; functions only when `is_definition()`; globals at namespace scope;
   component and unit from the layer config and `ids.py`.
5. `step.py`: the `parse` step: select files, parse each `.cpp`/`.c` file, then each header not yet seen as
   a location, extract, store rows (replace the version's rows in one transaction), log a summary line
   (`parsed N files, M functions, K globals, X errors`).

## Do not
- record a declaration as a function.
- use `str.startswith` for paths.

## Passing criteria
1. `pytest tests/unit/test_parse_v0.py -q` passes with tests for: extensions in any case selected; a file outside the
   layers ignored; overloads give two keys; the `.h` + `.cpp` unit gives one unit name; the header-only inline function
   is recorded; the missing-include file still yields its functions; the Layer1 and Layer2 twins give different keys.
2. A test compares the stored function keys for the sample against an expected list file `tests/unit/data/sample_function_keys.txt`
   that you write by reading the code (and list in the report any you were unsure of).
3. Running the step twice stores the same rows (determinism test).
4. `mypy analyzer` passes.
