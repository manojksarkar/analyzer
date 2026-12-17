# 1.1 Per-core inputs

**Release:** R1 · **Depends on:** 0.9, T.4 · **Covers:** P-01 · **Estimate:** 4 days

## Goal
Read each core's build inputs: compile commands (include paths and target flags), macros, data dictionary,
and the compiler's own headers and predefined macros. Turn them into the exact clang arguments per file.

## Context — read first
- `analyzer/parse/tu.py`, `analyzer/parse/files.py`, `analyzer/config/models.py`
- `samples/SampleCppProject/` core1/core2 inputs and `samples/sample.config.json`
- `OLD_REPO/project-context/CLI_AND_CONFIG.md` section 6 ("Per-layer inputs"), and history entries 2026-09-02,
  2026-11-25b, 2026-11-27 in `OLD_REPO/project-context/history/` (compile commands, target flags, armclang)

## Files
- create `analyzer/parse/inputs.py`, `analyzer/parse/compiler.py`
- edit `analyzer/parse/step.py` to use them
- create `tests/unit/test_parse_inputs.py`

## Steps
1. `load_compile_commands(path: Path, project_folder: Path) -> dict[str, list[str]]`: key is the repo-relative POSIX
   path of each file. Accept `arguments` or `command` (split with `shlex`, Windows paths kept). A `directory` from the
   build machine that does not exist is remapped: find the longest suffix of the file path that exists under
   `project_folder`. Keep `-I`, `-isystem`, `-D`, `-U`, `-include`, `--target`, `-mcpu`, `-mfpu`, `-mfloat-abi`, `-std`;
   drop output, dependency and optimisation flags. Include paths become absolute.
2. `load_macros(path: Path) -> list[str]`: the macros JSON (format as in the sample) to `-D` arguments, sorted.
3. `load_data_dictionary(path: Path) -> list[DataDictEntry]`: CSV rows (name, type, min, max, unit); a bad row raises
   `InputError` naming the line number.
4. `compiler.py`: `compiler_builtins(path: Path) -> CompilerBuiltins`: runs the compiler with `-E -dM -x c++ -` and
   `-E -v -x c++ -` (timeout 30 s) and returns its predefined macros and system include directories. Cache the result per
   compiler path and file hash. Without `arm_compiler.path`, return empty and log one info line.
5. `clang_args(file, core_inputs, builtins, document_config) -> list[str]`: the final, ordered argument list.

## Do not
- pass build-machine absolute paths through unchanged.
- run the compiler without a timeout.

## Passing criteria
1. `pytest tests/unit/test_parse_inputs.py -q` passes with tests for: `arguments` and `command` forms; a missing
   `directory` remapped; unwanted flags dropped; a bad CSV row named by line; macros sorted; `compiler_builtins` parsed
   from recorded output files (no real compiler in the test).
2. Parsing the sample with both cores' inputs reports zero missing headers except the deliberate one (test reads the parse summary).
3. `mypy analyzer` passes.
