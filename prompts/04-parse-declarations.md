# 04 Parse: declarations

Read `AGENTS.md` first.

## Goal

Read the C++ code with libclang and build the model's skeleton: which file belongs to which component,
the units, and every function and global defined in a component, each under a stable key. What a function
body does (calls, reads, writes) is task 05.

## Keys

| Thing | Key | Example |
|---|---|---|
| Component | `<layer>.<component name>`, spaces as `-` | `Layer1.Sample-Core` |
| Unit | `<component>\|<file stem>`: `Foo.h` and `Foo.cpp` are one unit `Foo` | `Layer1.Sample-Core\|Core` |
| Function | `<unit key>\|<qualified name>(<parameter types, ", ">)` | `Layer1.Sample-Core\|Core\|coreAdd(int, int)` |
| Global | `<unit key>\|<qualified name>` | `Layer1.Sample-Core\|Core\|g_count` |

The qualified name joins the enclosing namespaces and classes with `::` (anonymous ones are left out):
`OvlShape::resize`, `fastpath::ovlInit`. Parameter types are libclang's spelling.

## Build

- `analyzer/model.py`: frozen dataclasses `Unit` (key, component, name, files), `Param` (name, type),
  `Function` (key, component, unit, name, qualified_name, params, return_type, file, start_line,
  end_line, class_name, returns_value), `Global` (key, component, unit, name, qualified_name, type, file,
  line), `Diagnostic` (file, line, message), and `Model` (functions, globals, units: dicts by key;
  diagnostics: a tuple). Helpers that make each key. File paths in the model are relative to the source
  root, with `/`.
- `analyzer/parse/layout.py`:
  - From the document settings, each component folder is `<layer path>/<folder>`. A file belongs to the
    component whose folder holds it; when folders nest, the deepest one wins.
  - Source files: `.cpp .cc .cxx`; headers: `.h .hpp .hh .hxx`; any case.
  - A file whose name contains one of `files.skip_names`, in any case, is not read at all.
  - Include folders: the source root and every folder under it, so `#include "Name.h"` resolves from
    anywhere.
- `analyzer/parse/tu.py`:
  - Load libclang once per process, from `ANALYZER_LIBCLANG_PATH` when set, else the one the Python
    package brings.
  - Arguments: `-x c++ -std=<clang.std>`, then `clang.args`, then `-isystem <ANALYZER_CLANG_INCLUDE>` when
    set, then `-I<folder>` for every include folder. A header parsed on its own uses `c++-header`.
  - Parse options: detailed preprocessing record, and keep going after an error (`0x200`, which the Python
    bindings do not name), so a missing header does not stop the rest of the file.
  - A file libclang cannot load at all raises `ParseError`, naming the file.
- `analyzer/parse/extract.py`, per translation unit:
  - Definitions only, and only those whose file lies in a component.
  - Functions: cursor kinds `FUNCTION_DECL`, `CXX_METHOD`, `CONSTRUCTOR`, `DESTRUCTOR`,
    `FUNCTION_TEMPLATE`. For each: name, qualified name, parameters (name and type), return type, the
    first and last line of its extent, `class_name` (the qualified name of its class, for a method), and
    `returns_value` (the canonical return type is not `void`).
  - Globals: `VAR_DECL` whose semantic parent is the translation unit, a namespace, an `extern "C"`
    block, or a class, struct, union or class template (a static member). Name, qualified name, type,
    line.
  - Walk into namespaces, `extern "C"` blocks and classes to find them.
  - Keyed by libclang's USR at this stage.
- `analyzer/parse/build.py`: every translation unit's results into one `Model`:
  - A function seen in several translation units (an inline function in a header) is kept once, by USR.
  - USRs become keys. Two definitions that make the same key: the second is left out, with a diagnostic
    `a second definition of <key> is ignored`.
  - Units: every source and header file of every component, grouped by component and file stem, files
    sorted. A header with no source file is a unit too.
  - Every dict sorted by key.
- `analyzer/parse/run.py`: `parse_project(root, document, toolchain) -> Model`. Parse every source file of
  every component, sorted. Then parse, on its own, each component header that no source file includes.
  Diagnostics: libclang's errors and worse whose file lies under the source root: file, line, message;
  duplicates removed; sorted.
- The CLI: `model --source DIR --config FILE --out FILE.json` parses and writes the model as JSON: UTF-8,
  LF, keys sorted, two-space indent. `units`: key to its files; `functions`: key to
  `{params: [[name, type], ...], return_type, returns_value, lines: [file, start, end], class_name}`;
  `globals`: key to `{type, line: [file, line]}`; `diagnostics`: `[[file, line, message], ...]`. No path
  outside the source root appears in it. A `ParseError` prints `error: ...` and exits 1. A `--source` that
  is not a folder prints `error: no source folder at <path>` and exits 2.
- `AGENTS.md`: under `## Commands`, add
  `python -m analyzer model --source samples/SampleCppProject --config samples/sample.config.json --out out/model.json`
  with a comment `# the parsed model as JSON`; under `## Layout`, add `analyzer/model.py` (the model's
  data), `analyzer/parse/` (reading the C++ code with libclang) and `tests/e2e/` (tests on the sample
  project).

## Reference

In the analyzer folder, `engine/parser.py` reads C++ with libclang the same way:

- loading libclang from a given file: around `cindex.Config.set_library_file`;
- the parse options, with keep-going: `_TU_PARSE_OPTIONS`, and `PARSE_KEEP_GOING` in
  `engine/core/clang_options.py`;
- qualified names: `get_qualified_name`;
- definitions and USRs: where it calls `is_definition()` and `get_usr()`.

That file does much more than this task: take only what the Build section asks for, in this
repository's own layout.

## Tests

`tests/e2e/test_sample_model.py` parses `samples/SampleCppProject` with `samples/sample.config.json`
once per test session (a fixture), with `ANALYZER_CLANG_INCLUDE` unset, and checks:

- 72 units, 64 of them with a `.cpp` file. `Layer1.Sample-Core|Core` has `Layer1/Sample/Core/Core.cpp` and
  `Layer1/Sample/Core/Core.h`; `Layer1.Sample-Core|SharedDefs` only its header.
- 359 functions. Per component: Access 35, App 19, Cross 40, Diag 62, Iface 134, Lib 15, Math 7,
  Outer 2, Sample-Core 28, Signal 4, Util 13.
- Overloads are kept apart: `Layer1.Cross|Overloads|ovlScale(int)`, `ovlScale(int, int)`,
  `ovlScale(float)`, `OvlShape::resize(int)`, `OvlShape::resize(int, int)`.
- One name in two namespaces: `Layer1.Cross|Overloads|fastpath::ovlInit(int)` and
  `slowpath::ovlInit(int)`.
- 70 globals. Sample-Core's are `g_count`, `g_result` and `g_sharedTick`, in unit `Core`. A static class
  member is a global: `Layer1.Access|NestedTypes|NestedOwner::s_publicCount`.
- The emulator file `Layer1/Signal/SignalEmul.cpp` is not read: no key contains `Emul`.
- The nested folder `Outer/Inner` is the component `Layer1.Outer`, with 2 functions.
- 10 diagnostics, all in `Layer1/Diag/ArmCompilerHeaders.cpp`, `Layer1/Diag/MissingHeaderSwitch.cpp`
  and `Layer1/Direction/VoidReturn.h`. The parse does not stop at them.
- Two runs give the same JSON.

`tests/unit/test_cli.py`: `model` writes a JSON file with the four top-level keys; a source folder that
does not exist exits 2 with its message.

## Done when

- `python -m analyzer model --source samples/SampleCppProject --config samples/sample.config.json --out out/model.json`
  exits 0 and writes the model.
- `python -m pytest -q` passes; the checks pass, or are missing.

## Commit

`feat(parse): components, units, functions and globals with libclang`

## Report

End with these five lines and nothing more (a check not installed here is `missing`):

```
TASK 04: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```
