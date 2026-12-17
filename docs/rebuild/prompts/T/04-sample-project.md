# T.4 Sample C++ project

**Release:** rule-book track · **Depends on:** — · **Covers:** C-05 · **Estimate:** 5 days

## Goal
Create `samples/SampleCppProject/`: a small C++ code base in which every hard case the analyzer must
handle appears at least once, with a list saying which rule each case tests.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`
- `OLD_REPO/SampleCppProject/` (reuse its structure and cases; you may copy its C++ files)
- `OLD_REPO/project-context/ARCHITECTURE.md`, section 15 (the fixture, and why the Layer2 twin exists)

## Files
- create `samples/SampleCppProject/**`: C++ sources; per core a `compile_commands.json`, a macros JSON and a
  data dictionary CSV; `CASES.md`
- create `samples/sample.config.json` (layers, groups, components, cores), `samples/check_sample.py`,
  `tests/unit/test_sample_cases.py`

## Steps
1. Layers `Layer1` and `Layer2`. `Layer2/Sample/` repeats Layer1's group, component, unit, function and global
   names with different bodies and no include of Layer1.
2. Include at least: a unit split over `.h` + `.cpp`; two overloads; one function name in two namespaces; a
   header-only inline function; a header that does not compile alone; `#if`/`#else` regions; a macro hiding a
   declaration; virtual dispatch; calls through a function-pointer table; a static member used through an
   object; a write through a pointer parameter; a method writing its own members; one `#include` of a missing
   file; a switch with fall-through; `continue` inside a switch inside a loop; an early `return` in nested
   blocks; ASSERT macro calls; units `Uart1` and `Uart2`.
3. Two cores, `core1` and `core2`, each with `compile_commands.json` (relative `directory` values), a macros
   JSON and a data dictionary CSV. One type appears in both dictionaries with different ranges.
4. `CASES.md`: table `Case | File:line | Rule id(s) | Expected result`.
5. `check_sample.py`: for each core, runs `clang -fsyntax-only` with that core's flags on every translation
   unit, prints `<file>: OK` or the errors, and exits 1 if any file fails other than the one deliberate
   missing-include file.

## Do not
- add a case without a CASES.md row.
- make anything in Layer2 include Layer1.

## Passing criteria
1. `python samples/check_sample.py` exits 0 and names the missing-include file as the only expected failure.
2. `pytest tests/unit/test_sample_cases.py -q` passes: it opens every `File:line` in CASES.md and checks the line exists.
3. `grep -rl Layer1 samples/SampleCppProject/Layer2` prints nothing.
4. The report lists every case from Step 2 with its CASES.md row.
