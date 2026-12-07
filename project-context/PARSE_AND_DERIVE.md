# Phases 1 and 2 — parse and derive

> **Project context — one part of it.** Start at [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md),
> the index: current state, how to read the context, every file. The sections below moved here
> from the single-file context on 2026-09-28, unchanged except link paths, and keep their numbers —
> "PROJECT_CONTEXT §N" still finds them. Some of it has drifted since: read the index's [What changed
> after the numbered sections](../PROJECT_CONTEXT.md#what-changed-after-the-numbered-sections) first.

**Sections:** [10. Phase 1 — `engine/parser.py`](#10-phase-1--engineparserpy) · [11. Phase 2 — `engine/model_deriver.py`](#11-phase-2--enginemodel_deriverpy)

## 10. Phase 1 — `engine/parser.py`

### Initialization

- Reads `core.config.app_config()` and `clang_config()`.
- Loads libclang from `llvm.libPath` (this machine's, config.local.json —
  `core.config.llvm_paths`; unset: `clang.cindex` finds one itself). On Windows, calls
  `os.add_dll_directory(<llvm/bin>)` so dependent DLLs are found, with a
  `PATH`-extension fallback.
- Builds `_FILE_COMPONENT_MAP` via `_build_file_component_map` from merged `layers` groups via `get_flat_groups` (or `components`/`modules` top-level fallback). Component name values are stored normalized (spaces → `-`) so all model keys use the identifier form.
- Reads `model/clang_include_paths.json` (written by `run.py` before any phase)
  and extends `CLANG_ARGS` with `-I<dir>` for every directory in every layer.
- Sets `CLANG_ARGS`:
  - `-std=c++14`
  - `-I<MODULE_BASE_PATH>`, `-I<llvm.includePath>` (only when set)
  - `-I<every dir from clang_include_paths.json>` (all layer subdirectories)
  - `-DPRIVATE=` `-DPROTECTED=` `-DPUBLIC=` `-D__OVLYINIT=` (visibility macros via `default_clang_macro_defs()`)
  - **Auto-derived layer paths** — reads `model/clang_include_paths.json`
    (written by `run.py` before Phase 1) and appends `-I<dir>` for every
    directory across all layers. No manual listing in `clang.clangArgs` needed
    for directories already declared in `layers` config.
  - **The layer's target args** (2026-11-25, "Target args" below) -- between the fixed args
    (`_CLANG_BASE`: `-x c++ -std=c++14 -I…` and the visibility `-D`s) and the next item, so a
    project's own flags win.
  - Any extras from `config.clang.clangArgs` (`_CLANG_EXTRA`).
  - **User macros** (`--macros <path>` global, `--macros-layer <layer> <path>` per
    layer, or `clang.macrosFile` / `clang.macrosByLayer` in config) — read by
    `core/macro_input.py` from CSV or any accepted JSON shape, then written to
    `model/clang_macros.json` **scope-keyed** (`{"*": [...], "Layer1": [...]}`) so
    `flowcharts.py` applies the same flags to the Phase 3 re-parser. Args are
    resolved **per TU** by `clang_args_for(path)` (file → component → layer), not
    baked into the global `CLANG_ARGS`. Sample: `engine/config/macros.csv`
    (`VOID,void`).

### Parse options — KeepGoing on every parse (2026-10-06)

Both parses of a TU (`parse_file`, `parse_calls_and_globals`) pass one value, `_TU_PARSE_OPTIONS` =
`PARSE_DETAILED_PROCESSING_RECORD | PARSE_KEEP_GOING`. `PARSE_KEEP_GOING` is `0x200`
(`CXTranslationUnit_KeepGoing`), named in [`engine/core/clang_options.py`](../engine/core/clang_options.py)
because the Python bindings (18.1.1) have no constant for it. The flowchart engine ORs the same
constant into its three parses: `ast_engine/parser.py` (`TranslationUnitParser._PARSE_OPTIONS` for
`get_tu`, and `get_tu_full`) and `project_scanner.py` (`_PARSE_OPTIONS`). So the model and the CFGs
come from the same AST. It is always on, with no config switch.

- **Why.** Without it, the first fatal error in a TU (a missing `#include`) stops template
  instantiation for the rest of the file. A call on a class-template member then comes back as a
  `CALL_EXPR` with an empty spelling and no `referenced` cursor, so `visit_calls` has neither a key
  nor a name to resolve. The edge is lost, the global read through it is lost too, and an `auto`
  return type stays `auto`. With it, the missing include is an error (severity 3) instead of a
  fatal one (4), clang carries on, and later missing includes are reported too. Plain functions,
  globals and calls come out the same either way. Measured on libclang 21.1.8.
- **What it moves.** On code with missing includes it adds call edges and global reads through
  templates. Source/Destination, publication, In/Out direction, unit and behaviour diagrams and
  SWE.4 can change, and the per-TU clang error counts in the parse report go up. On
  SampleCppProject nothing moves: its includes all resolve, and its only clang errors
  (`unknown type name 'VOID'`) are not fatal. The whole-sample before/after (28 components,
  56 documents; model, views and DOCX) was identical apart from `parseFingerprint`.
- **The fingerprint carries it.** `_fingerprint_args()` ends with `--parse-options=0x201`, so
  `parseFingerprint` changes and a narrowed parse never merges onto a baseline parsed without
  KeepGoing: the first incremental run after the change parses in full. A narrowed parse with no
  affected TU still runs the partial parse, over no files, to get this run's fingerprint
  (`incremental/engine.py` `_try_narrowed_parse`). Before, it reused the baseline skeleton without
  asking, so regenerating an unchanged commit kept the old parse.
- **The plan regenerates what moved.** `plan_incremental` adds to the impact every function whose
  `callsIds`, `readsGlobalIds` or `writesGlobalIds` differ from the baseline's
  (`dependencies_moved`, `plan["depsMoved"]`, logged). Without that, a full parse with new edges and
  unchanged source hashes carried descriptions, behaviour names and unit diagrams forward. On an
  ordinary run it adds nothing, because a call set that moved with its source is seeded already.
  Tests: `tests/unit/test_parse_keep_going.py`.

### Target args — the build's flags and the compiler's own (2026-11-25)

How code reads depends on more than `-I` and `-D`. The build's CPU sets `__ARM_ARCH` (measured:
`--target=arm-none-eabi` alone is an ARMv4T, `__ARM_ARCH` 4; the build's `-mcpu=cortex-m7 -mfpu=none
-mfloat-abi=soft` make it 7 and change 63 lines of the predefined macros), and the compiler that builds the code (armclang) brings the C/C++ library
headers (`stdio.h`, `<cstring>`; LLVM's `includePath` has only `stddef.h`, `stdint.h` …) and macros
of its own (`__ARMCC_VERSION`). `_settle_target_args`, first thing in `main()`:
1. **The build's flags** (`model/clang_build_flags.json`, run.py step 1c) are checked with libclang
   (`_flags_libclang_takes`): an empty file must parse without an error -- measured, an unknown
   `-mcpu=` or `--target` makes EVERY TU fail to load -- whole first, then one by one with the ones
   kept before it (`-marm` fails only after a Cortex-M `-mcpu`). A flag left out is logged.
2. **The compiler** (`armCompiler.path`, config.local.json; `core/toolchain.py`) is asked once per
   set of target flags -- the layer's, then `clang.clangArgs`' (`query_flags`) --
   `<path> <flags> -x c++ -std=c++14 -E -dM -v -` with empty input, no shell (Windows and Linux).
   Its `#include <...>` search list becomes `-isystem<dir>` (those on this machine), and its
   `#define`s that libclang does not define with the same flags (`_libclang_macro_names`: an empty
   parse's macro definitions from no file) become `-D` -- one both define keeps libclang's value.
   A compiler that is not there, times out (60 s) or prints no search list (armcc) adds nothing;
   the log says why. One that is there but fails (a copy without its license, 2026-11-27) gives
   its install's `include/libcxx` and `include` (`ask_or_read_install`); `armCompiler.defines`
   joins either answer, the compiler's own value winning. A layer the build gave no flags takes the `"*"` answer.
   The compiler named in `compile_commands.json` is never started: that file comes with a project
   (a web upload, a repository), so it could name any program on the server; only the server's
   own setting names one. run.py logs the name, to say what to set.
3. `_TARGET_ARGS_BY_LAYER` (`{layer|"*": [arg]}`) goes into every TU's args (`target_args_for_layer`;
   a file with no layer takes the first layer's by name), into `_fingerprint_args` (as
   `--layer-target=<layer>` + its args: none, no change, so a project without build flags keeps
   its fingerprint), and to `model/clang_target_args.json`, which the flowchart view puts before
   `clang.clangArgs` (`views/flowcharts._target_args_for_layers`). Every arg is one argument
   (`-isystem<dir>`, `-include<file>`), so no reader that dedupes args can split a pair.

Tests: `tests/unit/test_toolchain.py`, `test_compile_commands.py` (flags), `test_flowcharts_macro_scope.py`.
Fixture `SampleCppProject/Layer1/Diag/ArmTarget.cpp`: `ArmV7Barrier` exists only for a v7 CPU,
`ArmCompilerOnly` only with armclang asked (else `ArmOtherCompiler`).

**What a missing compiler header costs** (measured 2026-11-26, Phase 1's own passes, KeepGoing on).
`#include <arm_compat.h>` not found: one error, and every call that names something from the
header loses its callee -- `__disable_irq()`, and a PROJECT call whose argument does,
`DiagLogLength(strlen(s))` (`string.h`): recorded as unresolved, "a callee the parse cannot see",
so no edge, no arrow, no caller, and the callee is not published unless another call reaches it.
Calls that name nothing from it are linked, and a project header included after the missing one
is still read. Functions are recorded either way; inline assembly and armclang's attributes
(`section`, `used`, `naked`, armclang-only `zero_init`: a warning) parse. Fixture
`Layer1/Diag/ArmCompilerHeaders.cpp` (+ `ArmLog`, `ArmCompilerHeadersUser`); test
`test_toolchain.TestAHeaderOnlyTheCompilerHas`, both ways, with stand-in headers.

### Visibility detection (`_detect_visibility`, `_function_visibility`, `_global_visibility`)

Two sources, annotation first. **Phase 1 is the only place visibility is recorded**, and so the
only place this policy lives.

1. `_detect_visibility` scans **backwards up to 5 source lines** from a declaration line for a
   first token of `PRIVATE`, `PUBLIC`, or `PROTECTED`, and maps it through
   `_MACRO_TO_VISIBILITY`. Required because the macros are expanded to nothing by `-DPRIVATE=`
   and Clang doesn't surface them.
2. With no macro, `_function_visibility` gives a **method** its C++ access specifier and
   `_global_visibility` gives a **static data member** its own, both through
   `_ACCESS_TO_VISIBILITY`. Read off the visited cursor — Clang reports access on an out-of-line
   definition (`int Foo::bar()` in the .cpp), so no `canonical` resolution is needed. A free
   function has no access specifier and falls through to unmarked.

**Recorded values are `public` and `private`, and nothing else.** An unmarked declaration records as
`public` via `_as_recorded`; `"default"` is only the lookup's internal sentinel. Both maps send
`PROTECTED` / `protected:` to `"private"`: a protected item is reachable from another unit only
through inheritance, and no later phase distinguishes it from private. Collapsing here is what
lets `_fn_is_private`, the five view filters and the two exporter filters all test one string.
Lossy by design — see the 2026-09-20 entry.

**Since 2026-10-14g the recorded value decides nothing.** Publication is ONE rule in Phase 2 —
used from another unit, or not (`_fn_is_private`, `_glb_is_private`, §11) — and
`_enrich_interfaces` writes its answer over this field, in both directions. Phase 1 still records
the marking, as a fact about the source.

Clang reports the **effective** access, so an unlabelled `class` member is `private` and an
unlabelled `struct` member `public`. Both are taken at face value: private-by-default binds
another unit exactly as a written label does.

### File filtering (`is_project_file`)

Rejects anything outside `MODULE_BASE_PATH` and (when `_COMPONENT_FOLDERS` is
non-empty) anything whose relative path doesn't start with one of the
configured folder prefixes (case-insensitive after `os.path.normcase`).

> **Known risk** — uses `startswith` rather than `path_is_under()`, so
> `C:\foo` and `C:\foobar` would alias. The fix is in `utils.path_is_under`;
> migrating `is_project_file` to use it is open work.

### Three traversal passes (`main`)

Two parses per TU: `parse_file` (pass 1), then `parse_calls_and_globals`, which runs passes 2 and 3
on one parse. Both use `_TU_PARSE_OPTIONS` (see Parse options above).

1. `parse_file` → `visit_definitions` + `visit_type_definitions` — collects
   functions, globals, and type declarations.
2. `parse_calls` → `visit_calls` — builds `call_graph` (caller → callees) and
   `reverse_call_graph` (callee → callers) by walking `CALL_EXPR` cursors
   inside function bodies. Tries `cursor.referenced` first, falls back to
   name match in known functions.
3. `parse_global_access` → `visit_global_access` — for each function body,
   walks `DECL_REF_EXPR` cursors that point at global `VAR_DECL`s. Distinguishes:
   - Pure write (`=`) → adds to `global_access_writes`
   - Compound op (`+=`, `-=`, …) → both reads and writes
   - `++` / `--` → writes
   - Otherwise → reads
   Uses its own `_visited_global_access_keys` set (separate from `visit_calls`)
   so function bodies are not skipped. When a nested `FUNCTION_DECL` or
   `CXX_METHOD` (e.g. a lambda) is encountered inside an outer function, its
   children are visited under the inner key and any writes are propagated back
   to the outer function's `global_access_writes`.
   Also captures the first `RETURN_STMT` token sequence as `returnExpr`.

### Function collection (`visit_definitions`)

- Cursor kinds: `FUNCTION_DECL`, `CXX_METHOD`. Forward decls are kept with
  `declarationOnly: True`.
- Internal key during collection: mangled name, or `qualified@file:line`.
- Captures `parameters` via `cursor.get_arguments()`, records `extent.end.line`
  as `endLine`.
- Handles `_var_decl_should_record_as_function_not_global` — when Clang emits
  a `VAR_DECL` for `TYPE FuncName(id1)` because a `__OVLYINIT`-style macro
  expanded to nothing, it's reclassified as a function with
  `syntheticFromVarDecl: True` and parameters reconstructed from the
  `DECL_REF_EXPR` children.

### Global variable collection

Only globals at translation-unit or namespace scope (excludes class members).
The initializer value is extracted by scanning the source line for `=`.

### Type collection (`visit_type_definitions`)

Builds `data_dictionary`:
- `STRUCT_DECL` / `CLASS_DECL` with field list
- `ENUM_DECL` with enumerators and computed range
- `TYPEDEF_DECL` with underlying type (`_typedef_underlying`) and range lookup

**`_typedef_underlying(cursor)` (2026-08-03).** `cursor.type` on a `TYPEDEF_DECL` is
the typedef type *itself*, so its spelling is the alias's own name — never what it
aliases. Reading it (the pre-2026-08-03 behaviour) made **every** typedef
self-referential with `range: "NA"`, so every typedef'd parameter printed `NA` in the
Data Range column. Now uses `cursor.underlying_typedef_type`, then strips elaborated
keywords (`struct `/`enum `/`union `/`class `) via `_ELABORATED_RE` so the value works
as a dataDictionary key:

| source | before | after |
|---|---|---|
| `typedef unsigned char UINT8;` | `UINT8` | `unsigned char` |
| `typedef int UNIT;` | `UNIT` | `int` |
| `typedef enum {…} Mode_t;` | `Mode_t` | `Mode_t` (from `enum Mode_t`) |
| `typedef struct {…} Widget_t;` | `Widget_t` | `Widget_t` (from `struct Widget_t`) |

The anonymous enum/struct forms stay self-referential **on purpose** — the unit header
table looks `underlyingType` up in the dictionary to print the enumerator list
(`docx_exporter._build_unit_header_table`, `api/services/doc_render.py:281`), and an
elaborated `"enum Mode_t"` would miss.

`_maybe_add_typedef_for_struct` stores `range: "NA"` rather than
`get_range_for_type(qn)` — its `underlyingType` is the type's own *name*, so deriving a
range from it reads a range out of a type name (`"size_t" in "Size_t"` stamped
`0-0xFFFFFFFFFFFFFFFF` on a `{int width; int height;}` struct).

### Where a data range comes from (precedence, 2026-08-03; layer scoping 2026-08-18)

**Scope is resolved before precedence.** `get_range(type, dd, layer)` first decides *which
entries may answer at all*: the layer's own (`name@<layer>`, or a bare entry stamped with
that layer) and the global tier (`layer: None` — builtins, `PRIMITIVES`, the project-wide
CSV). **Another layer's entry is never eligible**, at any of the three lookup paths. Only
among the eligible entries does the order below apply. `layer=None` disables the filter
entirely, which is what keeps every layer-unaware caller behaving as before.

Highest wins. The order is enforced by *when* each source runs in Phase 1, not by
branching logic:

1. **External CSV** — merged last (`_merge_dd_rows`), so it overrides everything *within its
   scope*. This is why ranges must NOT be frozen onto each parameter in `functions.json`:
   parameters are collected before the merge, and a baked parameter range would make
   `--data-dictionary` unable to override anything.
2. **libclang** — `_range_from_clang_type(ctype)`: `get_canonical()` walks the typedef
   chain to the real builtin, `get_size()` gives its width **for the parsed target**
   (`long` = 4 bytes on Windows, 8 on Linux — the table below cannot express that).
   `VOID` for void, `0-1` for bool, `NA` for structs/enums/pointers/floats.
   `_register_builtin_range(ctype)` runs for every parameter / return type / global /
   field and records the range under the type's **canonical** spelling
   (`unsigned char`, `long`) — never the written spelling, which would let a `UINT8`
   parameter overwrite the `UINT8` *typedef* entry with a primitive one and lose the
   location the unit header table needs. It also refuses to shadow a non-primitive.
3. **`PRIMITIVES` table** — seeded with `setdefault` (not assignment), so it fills gaps
   without overwriting a measured value.
4. **`get_range_for_type(name)`** — last resort for CSV-authored or unparsed types.
5. `NA`.

Consequence: the **dataDictionary is the single registry**; views keep resolving by type
name (`get_range(p["type"], dd)`) and need no libclang, no schema change, and no
`functions.json` churn.

**Coverage log.** `interface_tables.run()` logs one line per group —
`data ranges: 64/65 resolved, 1 NA (int[6] x1)` — via the pure helpers
`_range_coverage` / `_format_range_coverage`. Deliberately a log, **not** a per-entry
`rangeSource` field: nothing renders `directionReason` into the DOCX either, so a
provenance field would ride on every row and churn the snapshot for an audit aid with no
reader. To trace one type, see the precedence above or query `model/dataDictionary.json`
directly.

Tests: `tests/unit/test_typedef_underlying.py`.
- Special pattern: `_maybe_add_typedef_for_struct` adds a typedef entry when
  the source uses `typedef struct { ... } Name;`

### Define scanning (`_scan_defines`)

Plain text scan of every file the parse reads -- `.cpp`, `.cc`, `.cxx`, `.h`, `.hpp`, `.hxx`, in any
case (`core.component_files.is_source_file` / `is_header_file`, 2026-11-05h) -- for `#define` lines. Honours
backslash continuation. Stores `name`, `value`, full macro text, and
`location`.

### Direction assignment (`build_metadata`)

Based on direct global access recorded by `visit_global_access`. A static data member counts in both
spellings clang gives it — DECL_REF_EXPR (`Foo::s_x`, bare `s_x`) and MEMBER_REF_EXPR (`this->s_x`,
`obj.s_x`, `p->s_x`) — through one gate, `_record_global_use`; the object in the member form is neither
read nor written (2026-09-25b):
- writes any global (including via nested lambda) → `direction = "In"`
- reads globals, writes none → `direction = "Out"`
- no global access → `direction = "Out"` (pure function)

Phase 2 forces every function's direction to `"In"` or `"Out"` (never empty)
and every global to `"In/Out"`.

**Phase 2 direction precedence (roadmap 3.17).** The finalize loop in `model_deriver`
(after `_propagate_global_access`) decides each function's direction by the first rule
that applies — the parser's `build_metadata` value above is only the rule-3 fallback:
1. **Name match.** Tokenize the function's short name into words (camelCase + snake_case
   aware, via `_name_words`/`_WORD_RE`). If a whole word equals `set` → **In** (tested
   first: write intent dominates, mirroring the both-read-and-write → In fallback); else
   if a whole word equals `get` → **Out**. Whole-word matching catches `SetX`/`setX`/
   `Module_SetX`/`coreSetResult` (infix camelCase) while excluding `Setup`/`Settings`/
   `Setter`/`Reset`/`offset`/`target`. Known edge: predicate names like `isSet` match.
2. **Non-void return** (`returnType` present and ≠ `"void"`; `void *` counts as a value)
   → **Out** (data flows out through the return value).
3. **Global-access fallback (the 3.4 rule).** Writes a global directly or transitively
   → **In**; else writes a member variable of its own object (below) → **In**; else writes
   through a pointer or reference parameter (below) → **In**; else reads
   a global → **Out**; else **Out** (pure). Reuses
   `writesGlobalIdsTransitive`/`readsGlobalIdsTransitive`.

**Member variables (review SWE3-025, 2026-11-24).** The rule lives in `derive_directions`
(moved out of `main()` so `tests/unit/test_class_static_field_writes.py` can call it). The
parser records two facts per method, both in `model_store._FN_PAYLOAD_FIELDS`:
- `writesMembers` — `"Class::field"` of each member of its OWN object the body writes:
  `m_x = …`, `this->m_x++`, `m_tab[i] = 0`, `m_obj.f = 1`, `Base::m_x.a++`, `m_ptr->f = 1`
  (the same "root of the left side" a global write already used). `other.m_x` and a
  parameter's `p->m_x` are another object's. Found by `parser._lvalue_root` through `.`,
  `->`, `[]`, `*` and casts, called at `=`, compound `op=`, `++`/`--`.
- `selfCallIds` — the methods it calls on its own object (`f()`, `this->f()`, `Base::f()`;
  a dispatching virtual one adds the overrides below it). `helper.f()` is not one.
Phase 2 closes `writesMembers` over `selfCallIds` (a fixpoint) and the reason names the
member and the method it came through.

**Local pointers and references.** `parser._local_aliases` remembers what a local pointer
or reference points at when it is set from `&x`, an array (`int* q = m_tab;`), a reference
binding (`T& r = m_rows[i];`) or another such local (`q = p`). A write through it (`p->a`,
`*p`, `p[i]`, `r.a`, `r = …`) writes that global or member; moving the pointer (`p = q`,
`p++`) does not. A pointer a function returns (`p = find(id)`) and a copy of a pointer
member (`p = m_ptr`) are not followed. A global written this way goes into
`writesGlobalIds`, so it also reaches Input/Output Name and the LLM's prompts; publication
does not move, because taking the address already counted as a read.

**Parameters (2026-11-25).** `writesParams` — the parameters a function writes THROUGH:
`p->a = …`, `*p = …`, `p[i] = …`, `*(p + i) = …`, `*p++ = …`, `r = …` / `r.a = …` for a
reference, and through a local copy (`T* q = p; q->a = 0;`, `T& r = *p;`). Recorded by
`_note_object_write` from `_lvalue_root`'s `("param", var, through)` root, so the type is
read, not its spelling (`P_Node p` is a pointer), and `p = p->next` (moves the copy) or a
write to a by-value parameter is not one. Before, the DECL_REF walk recorded any write
reaching a `*`/`&`-SPELLED parameter: it missed typedef pointers and counted pointer moves.
`build_metadata` keeps the function's own parameters only (a lambda's are walked in its
body). Rule 3 reads it after globals and members: `In: writes through parameter(s) …`.
Not followed: a parameter passed on to a function that writes it (`clear(p)`), and a copy
of a pointer read from the object (`T* q = p->next;`). SWE.4's Expected Results reads the
same field (`test_specs._out_parameter_entries`); since 2026-12-02 (S4-5) its
`_is_out_parameter(param, dd)` follows a typedef down the data dictionary
(`_typedef_chain`), so a typedef-pointer parameter is an output there too, and Test Steps'
mock side (`test_steps._is_out_param_type`) reads the same rule. Fixture
`Direction/ParamWrites.{h,cpp}`; `MwTable::mwCopyTo(MwTable& other)` is now In.

Limits: a constructor is not walked (as for globals); `memset(&m_x, …)` and a class-typed
`operator=` are calls, not writes; an assignment inside a macro (`SET(m_x)`) is not seen,
for globals too (measured 2026-11-25; why is to check -- `_is_assign_op` and
`_is_inc_dec_op` read tokens). A version made before 2026-11-24 has neither member field,
and one made before 2026-11-25 the old `writesParams`: an incremental run keeps them for
the files it does not re-parse (the parse fingerprint holds no parser version) until a
Fresh run.

**A `VOID` return (2026-12-07, S3-23).** libclang spells a return as written, so
`typedef void VOID;` gives `returnType` `VOID`, which rule 2 read as a value (`Out: returns a
value (VOID).`, before any write) and the static Output Name (`_enrich_behaviour_names`) as a
type name. The parser now records `returnsVoid: true` where the canonical return type is
`void` and the spelling is not (`VOID`, a typedef of it); `model_deriver._returns_void` is
what both read. `#define VOID void` needs no flag (spelled `void`), so the review's VOID
points (SWE3-001, code that uses the `#define`) have another cause, still to check; `VOID *` is a value.
`returnType` keeps the spelling, so Data Type still prints `VOID`. Carried by
`_FN_PAYLOAD_FIELDS`; a version parsed before it reads the spelling as before, for the files
an incremental run does not re-parse, until a Fresh run. SWE.4 (`test_specs`,
`swe4_exporter`) and the DOCX Data Type already compare `.lower()` to `void`;
`ut_target._stub_entry` compares exactly (BACKLOG S4-11). Fixture `Direction/VoidReturn.{h,cpp}`.

**`directionReason` (audit trail).** Alongside `direction`, the same loop writes a
human-readable `directionReason` on every function and global so the decision is
verifiable in the interface tables (which surface `f["directionReason"]` as the `reason`
field). Forms:
- `In: function name '<n>' contains 'Set' (writes/updates state).` — rule 1 set.
- `Out: function name '<n>' contains 'Get' (reads/returns state).` — rule 1 get.
- `Out: returns a value (<type>).` — rule 2.
- `In: writes global(s) <names> directly.` — rule 3, direct write.
- `In: writes global(s) transitively: <g> (via <callee(s)>); …` — rule 3, transitive-only
  write; names the direct callee(s) that actually write each global, so the chain
  is auditable.
- `In: writes member variable(s) <names> directly.` — rule 3, own members.
- `In: writes member variable(s) through its own methods: <m> (via <method(s)>); …` — rule 3,
  own members written only by methods it calls on its own object.
- `In: writes through parameter(s) <names>.` — rule 3, through a pointer or reference
  parameter.
- `Out: reads global(s) <names> but writes none.` — rule 3.
- `Out: accesses no globals (reads none, writes none).` — rule 3, pure function.
- Globals: `In/Out: global variables are bidirectional interfaces.`

### Final keying (`build_metadata` + `utils.make_function_key`)

Final model key: `component|unit|qualifiedName|paramTypes`.

- `component` from `get_component_name(file_path, base_path)` → `_resolve_component_from_rel`.
- `unit` from filename without extension.
- `qualifiedName` includes namespace + class.
- `paramTypes` is the comma-joined list of normalised parameter type strings.

> **Never change `get_qualified_name`.** Every fid is built from it, so any change re-keys
> the whole model — breaking interface IDs, the fid-keyed hidden-function rows in
> `api/db/json_db.py`, and every incremental baseline. To surface more of a symbol's scope,
> add a separate field (see `className` below), never widen `qualifiedName`.

### `className` — class scope for display (2026-08-08)

Interface tables built every Name cell with `short_name()`, which keeps only the last `::`
segment. `AddOperation::apply` and `MultiplyOperation::apply` — two real methods in unit
`Cross|Dispatch` of SampleCppProject — both rendered as `apply`, indistinguishable.

The class *is* in `qualifiedName`, but that string cannot be split back into namespace vs
class parts (`pos::QosEventManager::_RateLimit` — is `pos` a namespace or an outer class?).
So the class is captured separately at parse time, where the cursor's `semantic_parent`
kinds are still known:

- `parser.get_class_scope(cursor)` — walks `semantic_parent` keeping only `CLASS_DECL`,
  `STRUCT_DECL`, `CLASS_TEMPLATE` and its partial specialization. Namespaces and
  empty-spelling parents are dropped. Nested classes join as `Outer::Inner`; `""` for free
  functions. Stored as `className` on functions and globals.
- `utils.scoped_name(qualifiedName, className)` — the display form, `ClassName::foo`.
  Falls back to `short_name()` when `className` is absent, so models parsed before this
  existed render as they did rather than half-qualified.

**`CLASS_TEMPLATE` is matched here but not by `get_qualified_name`** — a template class's
method therefore has a *bare* `qualifiedName` (`run`, not `Foo::run`), with the class
already lost upstream. `get_class_scope` recovers it, so the rendered name is still
`Foo::run`. Template arguments are not in the spelling, so `Foo<int>::run` and
`Foo<char>::run` both read `Foo::run`; mangled names still keep them apart in the model.

**Where it shows:** interface-table cells, DOCX per-function headings, flowchart table
titles + signatures, behaviour subheaders, and the API's `class_name` field for the hide
list. **Where it does not:** flowchart diagram nodes and behaviour message arrows stay
short — qualifying every arrow re-creates the label crowding the static diagram already
suffers from.

**`name` vs `interfaceName`.** Interface-table entries keep `name` **short**, because
downstream code uses it as a lookup key (flowchart stems, behaviour rows); `interfaceName`
carries the qualified display form. Don't collapse the two.

Three genuine short-name collisions were fixed alongside (wrong-function bugs, not
cosmetics): `doc_render` looked flowcharts up by short name although they are keyed by
`qualifiedName`, so **class methods silently got no flowchart in the web preview**;
Input/Output names were resolved by first short-name match within a unit, so
both `apply` sections got the first one's labels; and hiding was matched against a
short-name-per-unit set, so hiding one `apply` suppressed every `apply` in the unit. All
three now key on the fid or `qualifiedName`. Behaviour rows carry `currentFunctionId` and
`currentFunctionDisplay` for this, with the old short-name path kept as a fallback for
artifacts written before those fields existed.

### Address-taken functions are public (2026-08-08)

`_fn_is_private` (`model_deriver.py`) equates "public" with "has a caller in another file".
A layered-firmware entry point reached only through a registration table has
`calledByIds == []`, so it was relabelled `visibility: "private"`, given a `PIF_` id, and
dropped from the interface table (`views/interface_tables.py`) and behaviour diagrams —
missing from the very ASPICE artifact it belongs in. The parser detected **no** address-of-
function usage at all.

**Rule: a function named in a file-scope array/struct initializer is public.**

```c
static const fp_t table[] = { fn1, fn2 };   // detection point
table[0]();                                 // the reason -- linked to EVERY entry since 2026-11-18
```

Which entry `table[0]()` reaches is statically unknowable. Membership in the table is sufficient
evidence on its own; since 2026-11-18 the call is also linked to every entry (next section).

The rule is by **shape, not by file**: a file-scope initializer counts even when the table
sits in the same `.c` as the function — the canonical firmware pattern, which a cross-file
rule would have missed entirely. An **in-body** take (`p = &helper;`) is different: it
becomes an ordinary `call_graph` edge, so the existing cross-file caller rule applies
unchanged and a locally-used comparator stays private.

- `parser._walk_address_taken(cursor, on_hit, in_callee=False)` — a bare function name used
  as a value is a take; the same name in **callee position** is not. clang wraps a call's
  callee as `CALL_EXPR → UNEXPOSED_EXPR → DECL_REF_EXPR`, so the suppression flag propagates
  through `_CALLEE_WRAPPER_KINDS`. **If it ever stops propagating, every direct call reads
  as an address-take.** The exposure is the file-scope path (which ignores the file rule):
  `static int g = compute();` would wrongly publish `compute`. Guarded by a fixture and a
  test; only *resolved* `referenced` cursors count — never the spelling-match fallback used
  for calls, or any identifier sharing a function's name would qualify.
- Hooked in `visit_definitions` (both the file-scope `VAR_DECL` branch and each function
  body) rather than `visit_calls`, so the rule lives in one place and the call visitor's hot
  loop is untouched. `_get_var_init_value` only slices one declaration line, so a multi-line
  table is invisible to it — the AST walk is what actually sees these.
- `addressTakenByUnits` on the function = the registering unit **plus the units that read
  the table**. The consumers matter more: the table usually lives in the same unit as the
  function it publishes, and `_keep_unit` filters the own unit out of Source/Destination.
  Readers are matched by the global's **qualified name**, not var id, so an `extern`
  redeclaration in the consuming file (its own cursor, its own var id) still resolves.
- `_fn_is_private` gains a third escape clause, ranked **below** the explicit `PRIVATE`
  annotation — a source-level marking stays authoritative. (Since 2026-10-14g no marking is
  consulted any more, so a function in a table is published whatever it is marked.)
- Consumed by `interface_tables` (Source/Destination) and `unit_diagrams` (edge).
- Persisted to `model/address_taken.json` (`ADDRESS_TAKEN`, not in `ALL_MODEL_NAMES`) and
  replayed by `incremental/parse_merge._merge_address_taken` + `_apply_address_taken`,
  mirroring `override_pairs`. **Also added to `_PARSE_ARTIFACTS` (`incremental/engine.py`)
  and `_PARSE_SNAPSHOT_FILES` (`incremental/generate.py`)** — miss either and a narrowed
  parse silently demotes the function back to private, so the same source produces a
  different document run to run.

**Known consequence:** `_build_interface_index` numbers public and private separately, so
each function flipped private→public shifts `IF_*_NN` for the rest of its unit. Client docs
cite those IDs; a version diff will show the renumbering.

Fixture: `SampleCppProject/Layer1/Poly/OpsTable.cpp` (table + ops, deliberately plain
`static` not `PRIVATE`, plus an `opsSeed()` call-in-initializer false-positive guard) and
`OpsClient.cpp` (a different unit consuming the table via `extern`). Verified: `opsAdd`/
`opsSub` get `IF_` ids with Source/Destination `Cross/OpsClient`; `opsSeed` stays private.

### Calls through a function pointer (2026-11-18, review SWE3-027)

A call through a pointer names a **slot**, not a function: libclang resolves `o->read(x)` to
the FIELD `read`, `fp(x)` to the variable, `cb(x)` to the parameter, `table[i](x)` to nothing.
Such a call had no edge -- and worse, the name fallback in `visit_calls` matched the slot's
spelling against every function, so a field `add` linked the call to the first function
anywhere called `add`. Rule (SWE3_WIKI SWE3-UI-01.6, not agreed yet): **a call through a
function pointer is a call to every function stored in it anywhere.**

- Slots: `f:<field USR>`, `v:<qualified name>` for a variable outside a function (by name, as
  the tables are: an `extern` and a C++ `const` definition carry two USRs), `v:<USR>` for a
  local, `p:<function key>#<index>` for a parameter (by position: the parameter's own USR
  names the declaration it sits in). `_ptr_slot`, `_var_slot`, `_param_slot`.
- Stores, `_walk_ptr_stores` (each body + each file-scope initializer, in `visit_definitions`):
  `slot = value` (pure `=` only, `_is_assign_op`), a variable's initializer (a struct's
  positional and designated `{ .read = fn }` initializers, arrays, nested lists), and an
  argument passed for a function-pointer parameter. A value is a function (`fn:<key>`, under
  casts, `&`, `*`, `?:`) or another slot (`slot:<slot>`, `o->read = d.k`), followed to a fixpoint.
- Calls, `visit_calls`: a CALL_EXPR whose `referenced` is a field / variable / parameter, or
  nothing, is recorded against its slot and **never** name-matched.
- `incremental/pointer_calls.py` (pure): `slot_contents`, `link_pointer_calls`, `strip_edges`.
  `build_metadata` links before the virtual spread; by slot, not by object (every `ops->read`
  is one slot) -- over-approximate, like D7.
- Persisted: `model/pointer_calls.json` (`POINTER_CALLS`) = stores, calls, and the `edges` the
  parse added. In `DB_BACKED_PARSE`, `_PARSE_ARTIFACTS`, `_PARSE_SNAPSHOT_FILES`.
  `parse_merge._merge_pointer_calls` keeps the baseline's facts of files not re-parsed, takes
  each function's own parse's pointer edges back out (`stale_pointer_edges`), and links again;
  a direct call to a function the pointer also reaches is never removed (only ADDED edges are
  recorded). A baseline without the artifact logs that it links only re-parsed stores.
- Not followed: a pointer returned by a function, `void*` / casts through other types,
  constructor member-initializer lists, member-function pointers.
- A call that reaches no function is listed at the end of Phase 1 (review SWE3-026):
  WARNING count by reason, each `call not linked: file:line text -- reason` at INFO (200, then
  DEBUG): a member call on a class the parse cannot see, a callee it cannot see, a function
  pointer no parsed code stores a function in (full parse only), a call through a field or
  variable that is not a function pointer. `_diag_unresolved_calls`, `_log_unresolved_calls`.

Fixture: `SampleCppProject/Layer1/Poly/Callbacks.cpp` + `CallbackUser.cpp` (a registered
handler kept in a static, a struct of two pointers, a field named `add` like Math's). Sample
effect, measured: `cbFire -> cbUserOnRead`, `cbApply -> cbUserOnRead, cbUserDouble` (not Math
`add`), `opsDispatch` and `opsClientApply -> opsAdd, opsSub`, `applyWithCallback -> add,
subtract` (App/Main passes them). Tests: `tests/unit/test_pointer_calls.py`. Whole sample, before/
after (2026-11-18, `--no-llm`, all 56 documents): only Cross and Math moved -- Source/Destination
(`cbUserOnRead`, `cbUserDouble` get `Cross/Callbacks`; Math `add` loses it, `subtract` gains
`Cross/Dispatch`), their unit-diagram arrows, SWE.4 mocks (`cbFire`, `cbApply`, `applyWithCallback`),
and `applyWithCallback`'s Output Name, which falls through to the global its new callees write
(`UtilsCounter`, SWE3-FD-03.2). Dynamic behaviour (review SWE3-026): App's `runCallbackTests`
calls `cbDispatch`, which reaches CallbackUser only through `s_ops->onRead`. With develop's code
`cbDispatch`, `cbFire` and `cbApply` have no entry (they call nothing); with the link each gets one,
and `cbUserRun`'s entry gains the pointer-reached arrows (measured in-process on both models).

### Virtual calls (2026-11-24b, review SWE3-028)

A call to a virtual method reaches the method it names and every override below it, never one
found by name. `visit_calls` records each dispatching call in `_virtual_calls` (caller key,
method named) and links the method named when it is defined; a call naming its class
(`Base::f()`, `this->Base::f()`; `_names_its_class`, `::` before the name in its tokens) does
not dispatch and reaches that one only. `build_metadata` runs
`incremental/virtual_dispatch.spread_virtual_calls` (over `overrides_below(_override_pairs)`)
before the ids mapping. D7's `spread_virtual_families` linked every caller of any member of a
family to all of them -- the base and the siblings too; it is kept only for a baseline whose
`pointer_calls` artifact has no `virtual` key (`parse_merge._recompute_call_edges`). The
artifact keeps the calls at fid level (`virtual`), merged by caller file in a narrowed parse.
Fixture `Layer1/Poly/{Devices.h, Device.cpp, NandDevice.cpp, NorDevice.cpp, DeviceUser.cpp}`:
`devReadAny` (through `Device*`) reaches Device, Nand and Nor; `devReadNand` (through
`NandDevice&`) Nand only; `NandDevice::read`'s `Device::read()` Device only. A pure virtual
method (`portSend`) reaches its overrides, not the free function `send`. Tests:
`tests/unit/test_incremental_virtual_dispatch.py`.

### External data dictionary merge

After `_scan_defines()` and before writing `dataDictionary.json`, every source in `_dd_sources` is merged by `_merge_dd_rows(path, layer)` (`_merge_external_data_dictionary(path)` is the thin project-wide wrapper the tests drive). Sources in order — **config first, CLI second**, matching the macro block:

1. `layers.<L>.dataDictionary` — config, scoped to that layer
2. `--data-dictionary <path>` — CLI, project-wide
3. `--data-dictionary-layer <layer> <path>` — CLI, repeatable, scoped

**The project-wide dictionary is CLI-only — it has no config key, by design.** Every entry point already passes it as a flag: `run.py` from `--data-dictionary`, and the API/incremental path from `currentDataDictId` → `ws.datadict_path(...)` → `--data-dictionary` (`incremental/generate.py:214`). A config key would be a second, silent source for the same input. Config carries **per-layer** dictionaries only.

A layer's rows never touch another layer's entries: `_dd_target_key()` writes the bare name only when the slot is free or already that layer's, and `name@<layer>` when the global tier or another layer holds it. So "last wins" applies **within one scope only**. In the API/incremental path the project-wide CSV still arrives from `currentDataDictId` → `ws.datadict_path(...)`. Because the merge happens inside Phase 1, these are a **silent no-op with `--from-phase 2+` or `--use-model`**; changing a CSV requires a re-parse.

- Reads a CSV with columns: `Name, Kind, EntryName, Range, Comment`.
- **Top-level rows** (non-empty `Name`): copy existing auto-parsed entry, overwrite `kind`/`range`/`comment` from CSV, reset `enumerators`/`fields` list if the kind uses them.
- **Child rows** (empty `Name`, Kind=`enumerator` or `field`): carry forward the last non-empty `Name` as parent key and append `{name: EntryName, value/range, comment}` to the parent's list. Empty `Name` matches Excel merged-cell CSV exports.
- External entries win on conflict. New entries (not in parsed source) are added as-is.
- `location` and other auto-parsed fields are preserved on updated entries via `dict(existing)` copy.
- A range set here reaches the interface tables through `utils.get_range`, including via an alias whose own range was baked `"NA"` — see [§9 `get_range` resolution order](CORE_AND_LLM.md#get_range-resolution-order-2026-08-03). `fields[].range` inside a struct entry is **re-answered after every CSV** by `_reresolve_struct_field_ranges()` — it is baked during the parse from the canonical clang type, long before the CSV is read, so a `BOOL32` field kept `0-0xFFFFFFFF` while the CSV set the `BOOL32` *type* to `0-1`. Only two cases are re-answered: baked range is `"NA"`, or the field's base type was named by a CSV **visible to that entry's layer** (`_csv_top_level_names`, keyed by layer) — a measured width outranks anything name-derived. Derived spellings (`*`, `&`, `[`, `(`) are skipped unless CSV-named, so a `const char *` keeps `NA` instead of taking a signed-char range from its pointee. The lookup is layer-scoped (`get_range(ftype, dd, entry.layer)`).
- **Merge report** (`_format_csv_merge_report`): after the count, the parser prints which rows landed on a parsed type and which were **new, not found in source**. A typo'd or renamed type name is otherwise silently added as its own entry and looks identical to a successful override. Orphan child rows (no `Name` above them) are counted too, as are **duplicated Names** (last row wins, and the earlier entry's `enumerators`/`fields` are reset out from under it) and **rows dropped for an empty `Name` on a non-child `Kind`** — a merged-cell Excel export becomes a file of these, and they were previously counted in neither `merged` nor the orphan tally. matched-vs-new is decided against a snapshot taken **before** the row loop, so the second row of a duplicated Name cannot see what the first wrote and be mis-filed as a successful override. The function **returns** its lines as well as logging them, so the counting is assertable in tests. The line is prefixed `[<layer>]` for a layer-scoped source.
  ```
  data dictionary: merged 6 entries from data_dictionary.csv
      4 matched a parsed type: DB_TYPE, Status, Color, GG
      2 new, not found in source: MotorSpeed_t, Voltage_t
      1 name(s) appear on more than one row (last row wins): BOOL32
      3 row(s) dropped: empty Name on a row that is not Kind=enumerator/field
  ```

### Outputs

`metadata.json`, `functions.json`, `globalVariables.json`, `dataDictionary.json`
written to `model/` via `core.model_io.write_model_file`.

---

## 11. Phase 2 — `engine/model_deriver.py`

Loads via `core.model_io.load_model(METADATA, FUNCTIONS, GLOBALS)` and exits
with a clear "Run Phase 1 first" message on `ModelFileMissing`.

### `_build_units_components`

Groups all functions and globals by file path. Produces:
- `model/units.json` — one entry per file stem: a `.cpp/.cc/.cxx` and its same-name header are one
  unit; a header with no source of its own is an entry too, but only a unit whose `fileName` is a
  source (`core.component_files.is_source_file`, any case) gets tables, a diagram and a section.
  Each entry has `name`, `path`, `fileName`, `functionIds` (sorted
  by source line), `globalVariableIds`, `callerUnits` (set), `calleesUnits` (set),
  and `includedHeaders` (read from local `#include` directives).
- `model/components.json` — one entry per component containing its unit keys
  and `headerFiles` list. (Was `model/modules.json` in older versions.)

The unit key is `<componentId>|<basename without extension>`, where the component id carries
its layer (`Layer1.Core|Util`) — that is what keeps two layers' same-named components apart.
It carries **no directory**, so a
`.cpp` and its `.h` are one unit by design — and two files with the same stem in DIFFERENT
directories of one component fold into one unit too, carrying both files' functions and globals
but only the first's `path`/`fileName`. That is logged as a WARNING naming both files (compared
on the extension-stripped path, so the `.cpp`/`.h` pair is not flagged) and **not repaired**: the
key is the model's public identity, embedded in function/global IDs, snapshots and DB rows.
Dated entry 2026-09-04.

### `_build_interface_index` / `_enrich_interfaces`

Assigns a per-file sequential index and sets `interfaceId` on each function and global. Rules:

- **Functions are numbered first** (sorted by line), then **globals continue the same counter** — so globals always have higher indices than functions in the same file.
- **Public entries** use prefix `IF_` → `IF_<LAYER>_<GROUP>_<UNIT>_<NN>`
- **Private entries** use prefix `PIF_` → `PIF_<LAYER>_<GROUP>_<UNIT>_<NN>`, numbered in a separate independent sequence (so public IDs have no gaps).
- Private functions/globals are excluded from `output/interface_tables.json` (view filter unchanged).

`<LAYER>` is resolved per entry via `get_component_layer_name(config, component)` and processed by `_id_seg_layer` (keeps uppercase letters **and digits**, so "Layer1" → "LAYER1"). Falls back to `_id_seg(project_name)` for old-style configs without a `layers` key. `<GROUP>`, `<UNIT>` use the existing `_id_seg` (uppercase letters only). Example: `IF_LAYER1_FULL_READWRITE_01`.

**Function privacy rule (`_fn_is_private`)** — ONE rule since 2026-10-14g: private unless something
in **another unit** uses it. No marking is consulted.
1. `addressTakenByUnits` non-empty → public. Reachable through a file-scope pointer table even
   though no call names it. This is *evidence* of use, not an annotation.
2. Otherwise: private unless some `calledByIds` entry lives in a **different unit**
   (`_has_external_caller`; a unit is `Foo.h` + `Foo.cpp`).

History of the rule: `visibility == "public"` used to guarantee a row — removed 2026-09-20 (a marking
may not promote). `visibility == "private"` used to deny one whatever called the function (`PRIVATE`,
`PROTECTED`, `private:` / `protected:` methods) — **removed 2026-10-14g**: a private or protected
function another unit calls (a friend, a derived class in another file) is that unit's interface.

**The answer is written over `visibility`** by `_enrich_interfaces`, in both directions:
`"private"` on what is not published, and `"public"` on what is published though Phase 1 recorded
`"private"`. Every view and exporter filter tests `visibility == "private"`; leaving the marking on
a published function would publish it by the rule and drop it in every reader. Idempotent: the rule
does not read the field, so a re-derive from a stored model gives the same answer.

Rule 4 compares FILES, while a unit collapses `Foo.h` + `Foo.cpp` — so a helper defined inline in
the header and called from its own .cpp counts as externally called. Known, untouched.
Two helpers implement this:
- `_has_external_caller(f, functions_data, base_path)` — returns `True` if any caller lives in a different file.
- `_fn_is_private(f, functions_data, base_path)` — combines the two conditions above.

Globals: `_glb_is_private` — a declaration only (`isDefinition` false), or no function of another
unit reads or writes it (`_glb_used_outside`, 2026-09-24c). No marking and no C++ access of a static
member is consulted (2026-10-14g), and `visibility` is written the same way as for functions.

Also normalises `parameters` to `[{name, type}]`, dropping any extra fields the parser captured.

### `_propagate_global_access`

Fixed-point: each function's read/write set is unioned with each callee's
sets. Stored as `readsGlobalIdsTransitive` / `writesGlobalIdsTransitive`.
Used by behaviour-name heuristics so a wrapper function can be labelled by
what it ultimately touches.

### `_enrich_behaviour_names` (static heuristics)

**Input name** priority:
1. First parameter name (run through `_readable_label`: strip `g_`/`s_`/`t_`,
   underscores → spaces).
2. First written global name.
3. First read global name.
4. Fallback: `"<FunctionBaseName> input"`.

**Output name** priority:
1. First identifier-looking token of `returnExpr`.
2. Last word of `returnType` if non-primitive.
3. First written global name.
4. First read global name.
5. Fallback: `"<FunctionBaseName> result"`.

`_static_behaviour_name_is_poor` returns True if the name ends with ` input`
or ` result` (i.e. fell through to the fallback) — used to gate the LLM call.

### `_enrich_behaviour_names_llm`

When `config.llm.behaviourNames: true` and the static result is poor: calls
`llm_enrichment.get_behaviour_names(...)` with source, params, globals
read/written, return type, return expression, draft input/output names, and
abbreviations. The unified `LlmClient` runs the request through the
appropriate provider. The prompt fits the token window since 2026-10-14j
(`_fit_behaviour_prompt`, the budget table's `behaviour_names` profile): one that fits is sent
as built -- every prompt of the sample; one that does not loses, in turn, the globals'
descriptions, the globals past their section ("... and N more"), the source past its section,
the abbreviations. The globals are the TRANSITIVE ones: on a top-level firmware function,
thousands.

### `_enrich_from_llm` (version3 — rich path)

When `config.llm.descriptions: true`:

1. Tries to load `model/knowledge_base.json` (may not exist on first run —
   the rich path still works, just without repo-map / sibling context).
2. Calls **`enrich_functions_rich(functions_data, base_path, config, knowledge=…)`**
   from [engine/llm_enrichment.py](../engine/llm_enrichment.py) — the version3
   budget-aware function enrichment path. It:
   - Resolves `max_context_tokens` via `resolve_max_tokens(llm_cfg)`.
   - Builds `ContextBuilder`, `RepoMap`, `FewShotPool`, `EntityCache`.
   - Topologically orders functions (callees first) and skips any that
     already have a source `comment`.
   - **Pass 1 (always)** — bottom-up. Each function sees callee descriptions
     built at this pass. Uses `get_rich_description()` with budget-allocated
     sections: repo_map, function source, callees, types/globals, siblings,
     few_shot, abbreviations.
   - **Pass 2 (when `enrichment.twoPassDescriptions=true`, default true)** —
     re-runs in the same order. Now both callee AND caller descriptions from
     Pass 1 are available. Uses `_get_refined_description()` which compares
     the prior description against caller context.
   - **Self-review (when `enrichment.selfReview=true`)** — for functions with
     ≥20 non-blank lines, runs `_run_self_review()` which wraps
     `llm_core.review.self_review(client, draft, evidence)`. 3 LLM calls
     worst case per reviewed function.
   - Every result goes into `EntityCache` keyed on
     `sha256(source + sorted_callee_hashes + cache_version)[:16]`. Re-runs
     are 10× faster because unchanged functions (and functions whose callees
     are unchanged) hit the cache.
3. Calls **`enrich_globals_rich(...)`** when `enrichment.variableEnrichment=true`
   (default true). This replaces the old one-line declaration prompt with
   rich evidence: declaration + write-site 2–3-line snippets + read-site
   snippets + containing-file summary + related functions. Falls back to
   `enrich_globals_with_descriptions` (the old version2 path) when
   `variableEnrichment=false`.
4. A `ProgressReporter` reports `[idx/total]` progress for every pass -- and, since 2026-10-29b, for
   the unit and struct descriptions after them (`LLM-unit-description`, `LLM-struct-description`,
   `_enrich_unit_and_struct_descriptions`), which had none: a review run's Phase 2 sat hours without a line.
   The unit prompt is fitted to the window like Input/Output Names (`_fit_unit_prompt`, profile
   `unit_description`: first sentences, then "... and N more"; one that fits is unchanged); every answered
   LLM call is a DEBUG line, lanes or not.

### Domain anchoring + description blocklist (task 3.14)

Every description prompt — `get_description`, `get_global_description`,
`get_unit_description`, `get_struct_description`, `get_rich_description` —
routes through **`_call_llm(prompt, config, *, system, kind)`** in
[engine/llm_enrichment.py](../engine/llm_enrichment.py) with `kind="description"`.
Two guards apply there, and **only** for `kind="description"` (behaviour-name
and other calls are untouched):

- **Domain anchoring (root-cause fix).** `load_domain_context(project_root,
  config)` reads a free-text brief from `config.llm.domainContextPath` (default
  `engine/config/domain.txt` — was `config/domain.txt`, which never resolved, until 2026-09-29;
  `#` lines are comments) and `_call_llm` **appends it to
  the `system` message** — so the model is told the codebase's real domain and
  stops inventing unrelated vocabulary. The brief is memoized per path
  (`_get_domain_context`, project root resolved via `core.paths`) so the file is
  read once, not per description. It stacks on top of `get_rich_description`'s
  own `_RICH_DESCRIPTION_SYSTEM`. The shipped `config/domain.txt` describes the
  client's flash-storage firmware (FTL/HIL/FIL layers, explicitly *not*
  audio/video). Per-layer briefs are a future option.
- **Blocklist (deterministic backstop).** `_scrub_blocklist(text, config)`
  strips `config.llm.descriptionBlocklist` words (default `["audio", "video"]`)
  from the returned description — whole-word, case-insensitive, so identifiers
  like `videoDecoderId` are left intact; it also tidies the leftover
  whitespace/punctuation. Empty list = no-op. Stays on permanently even with
  anchoring, as a safety net.

Because both affect output, `llm.cacheVersion` was bumped **1→2** so
previously-cached descriptions regenerate. Offline runs are unaffected —
`_call_llm` returns `""` early when the client is `None`, before either guard.
Tests: [tests/unit/test_llm_scrub.py](../tests/unit/test_llm_scrub.py) (14 cases:
scrubber, loader, and prompt-only anchoring assertions).

### `_enrich_with_hierarchy_summaries`

Default-on (disabled by `--no-llm-summarize`). Uses the flowchart engine's
`HierarchySummarizer` (in `engine/flowchart/pkb/`) to produce a 4-level summary:

1. Function level — one-sentence summary for any undocumented function.
2. File level — 2–3 sentences per source file.
3. Module level — 2–3 sentences per module directory.
4. Project level — overall description (prefers a README if present).

The summarizer is fed a `ProjectKnowledge` object built from the parsed
`functions_data` (no extra libclang or scanning). The LLM client is built via
`_build_llm_client_from_config(load_llm_config(config))`, so provider
switching, custom headers, and retries all work.

After the run, `phases` and `comment` fields are written back into
`functions_data` so they're persisted in `functions.json`.

### `_generate_knowledge_base`

Writes `model/knowledge_base.json` in the format the flowchart engine's
`pkb.builder.ProjectKnowledgeBase` consumes:

```jsonc
{
  "functions": { qn: { qualifiedName, signature, file, line, comment, calls[], phases[] } },
  "enums":     { qn: { values: { name: { value, comment } } } },
  "macros":    { name@file:line: { value, text, comment } },
  "typedefs":  { qn: { underlyingType, comment } },
  "structs":   { qn: { fields: [...] } }
}
```

This file is what `views/flowcharts.py` passes to `flowchart_engine.py` via
`--knowledge-json` so the per-function LLM prompts get rich context.

### Final cleanup

- Direction forced to `"In"` or `"Out"` for all functions.
- Globals assigned `direction = "In/Out"`.
- `params` field dropped (replaced by normalised `parameters`).
- All four files (`functions.json`, `globalVariables.json`, `units.json`,
  `modules.json`) plus `summaries.json` and `knowledge_base.json` written via
  `core.model_io.write_model_file`.

---

