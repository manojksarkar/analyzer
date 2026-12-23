# Backlog

> **Every open item, one table per area** — the one list of open work (the forward plans that lived in
> `engine/`, `api/` and `web-app/` `PLAN.md` are folded in here, 2026-10-30). A done item leaves its
> table; the project-context history keeps it. Leadership view: [planning/ROADMAP.md](planning/ROADMAP.md).
> Longer text: [Details](#details), by id.
>
> **Type** `issue` wrong today · `enhance` better later · `input` needs outside input · `debt` · `perf` ·
> `risk` — **Pri** P1–P3, `—` not set — **Effort** S ≤ 1 day · M 2–4 days · L a week or more, `—` not
> estimated — **Status** `open` · `blocked` · `decide` (waits on an answer) · `deferred` · `parked` ·
> `to verify` (done; waits on the review's check — only the review marks an item fixed).

## Next work (closed 2026-11-05)

The NW-1 … NW-8 list of 2026-10-29 is closed: the done items are in the project-context history (2026-10-31 … 2026-11-04d); the open ones moved to their areas, in their order then — NW-2 → [RA-5](#review-and-approval-word-files), NW-8 → [LG-3](#logs-and-llm), NW-1 → [SG-8](#staged-generation).

## Logs and LLM

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| LG-1 | Full logs: every request, parsed file, LLM call and command in the log files, with thread, time and outcome; one run's log as text (`analyzer.py logs`); UI unchanged | enhance | — | S–M | — | open | `logging_setup.py`, `request_log.py`, `tu_prefetch.py`, `client.py` |
| LG-2 | The struct-description prompt has no cap (name + whole field list) | issue | — | S | — | open | `llm_enrichment.py` `get_struct_description` |
| LG-3 | Parse workers and several LLM calls at once as the default (was NW-8) | enhance | P2 | S | a review-site run with them on; LG-2 | open | `core/config.py` `speedup_settings` |

## Shared

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| SH-1 | Requirements / linked work items source (Polarion / SWE.1) | input | — | — | the source | blocked | SWE.2, SWE.4 |
| SH-4 | An array global (`int[6]`) reports range `NA` | enhance | — | — | a rule | open | `utils.py` |
| SH-5 | Type hashes are bare names while the dictionary is keyed by layer | issue | — | — | — | open | `parser.py`, `incremental/impact.py` |
| SH-7 | Nothing writes `versions.commit_sha` after a generate | issue | — | — | — | open | `core/model_store.py` |
| SH-8 | A flowchart over PIL's 179M px is left unsliced, silently | issue | — | — | — | open | `views/flowcharts.py` `_maybe_slice_tall_png` |
| SH-9 | An `-I` folder of `compile_commands.json` outside the firmware tree (a third-party SDK, `D:/ThirdParty/CMSIS/...`) is left out even when it is on this machine: the log counts it `unmapped`, and no setting says where it is here | issue | — | S | — | open | `core/compile_commands.apply_root_prefix` |
| SH-10 | A file the build compiles twice with other settings (bootloader and main image) is parsed once, with the `-D` values and target flags most files of its layer use; which build the documents describe is not decided | decide | — | — | the firmware team | decide | `core/compile_commands.load_flags`, `entry_defines` |
| SH-11 | A `__attribute__((weak))` default and the strong function that replaces it (same name, another unit): the model keeps the definition parsed FIRST, by file order -- measured 2026-11-26, weak first: its empty body, its unit, no writes; the strong body the linker keeps is lost. Fix: a strong definition replaces a weak one | issue | — | S | — | open | `parser.visit_definitions` |

## Incremental reuse

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| IN-4 | A global with more than 5 readers / writers is regenerated more than needed | perf | — | — | a real project with such globals | open | `llm_enrichment.py` `enrich_globals_rich` |
| IN-5 | A Phase 3 resume on another machine has no `knowledge_base.json` | issue | — | — | — | open | `hydrate_model` |
| IN-6 | An incremental run misses a new function's callers in unchanged files | issue | — | — | — | open | narrowed parse |
| IN-7 | After an analyzer update, an incremental run keeps the old flowcharts of unchanged functions: reuse is keyed by the code, not by how charts are drawn. A drawing-rules version in the code, compared with the baseline's, would redraw them by itself — then Fresh run (NW-3) is rarely needed | issue | — | S–M | — | open | `views/flowcharts.py` carry-forward, `incremental/fingerprint.py` |
| IN-8 | After a parser fix, an incremental run keeps the old parse facts (Direction, writes, calls) of the files it does not re-parse: the parse fingerprint holds the clang arguments and macros, no parser version. As IN-7, for the parse: a parser version in the fingerprint would force a full parse by itself | issue | — | S | — | open | `parser._fingerprint_args` |

## SWE.3

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| S3-2 | Flowchart: if / else drawing | issue | — | — | a repro (3.8) | open | `engine/flowchart/` |
| S3-3 | Flowchart: bending, overlapping edges (3.9) | issue | — | — | — | open | `engine/flowchart/` |
| S3-4 | Dynamic-behaviour issue | issue | — | — | a repro (3.10) | blocked | `behaviour_diagram/` |
| S3-5 | A header inline function with a sibling `.cpp` has a row but no flowchart | issue | — | — | — | open | — |
| S3-6 | The flowchart Layer-2 test counts Mermaid shapes; the output is DOT | debt | — | S | — | open | `tests/unit/test_cfg_topo.py` |
| S3-10 | Unit header: list a unit's own symbol only when a unit of its own component uses it; another component's use does not count (decided 2026-11-05) | enhance | — | M | — | open | SWE3-UH-01, `views/unit_headers.py` |
| S3-11 | A Dynamic Behaviour row carries the wrong caller | issue | — | — | — | open | `views/behaviour_diagram.py`, `behaviour_diagram/selector.py` |
| S3-12 | A review's comments judged against the numbered rules (SWE3-UH-01, SWE3-UI-05, …), with a score per section; the rule tables are done (2026-11-05) | enhance | — | S | the review's sheet (stays with the team) | open | SWE3_WIKI |
| S3-13 | A file with an upper-case extension (`Main.CPP`) was never parsed, and a unit whose source is `.cc` / `.cxx` got no section: the extension tests disagreed. Fixed 2026-11-05h | issue | P1 | S | — | to verify | `core/component_files.py` |
| S3-14 | File dependency diagram: `#include "…"` is looked up only from the including file's folder, so a header reached through an include path is not drawn | issue | P2 | S | — | open | `model_deriver._read_local_includes` |
| S3-15 | Read `.c` files, parsed as C (decided 2026-11-05): the source-file list, the parser and the flowchart engine stop forcing C++ for them (SWE3-DOC-04) | enhance | P1 | M | `fix/file-extension-case` merged | open | `core/component_files.py`, `parser.py`, `flowchart/` |
| S3-16 | Interface IDs: two names that shorten alike (`Map`, `Map2` both give `MAP`) must not share an ID part (decided 2026-11-05). Simplest: keep the digits in every part (`MAP2`); `Ftl_Map` / `FtlMap` would still meet. The IDs of those units change once | enhance | P3 | S | how: digits kept, or an agreed list of codes | decide | SWE3-UI-02, `model_deriver` interface ids |
| S3-17 | Direction: `isSet` / `hasGet` match the word `set` / `get`; a function that returns a value **and** writes a global is `Out`. Kept as is (2026-11-05): no review comment yet | enhance | P3 | S | a review comment on it | parked | SWE3-UI-05 |
| S3-18 | Flowcharts: a private function called only by another private function gets none -- print it under its caller's caller too? Kept as is (2026-11-05) | enhance | P3 | S | a review comment on it | parked | SWE3-FD-01 |
| S3-19 | Fixed values to settle later (2026-11-05): Note; links to requirement IDs (SWE.1 / Polarion); the Introduction wording and the abbreviation list; Code Metrics and the Appendix; whether LLM text is part of the acceptance check | input | P3 | — | the teams | parked | SWE3-FX-01 |
| S3-20 | Direction editable in the app: a correction (In / Out) that also changes the unit diagram's arrow, in the web page and the Word file; dropped when the function's code changes. For what SWE3-025's rule change misses. Built with WA-1 | enhance | P3 | in WA-1's 5 d | SWE3-025 built first | decide | `engine/review/`, `views/unit_diagrams.py`, web app |
| S3-21 | Writes the parser does not see, for globals and members alike: an assignment inside a macro (`SET_FLAG(m_x)`), a whole-struct `=` (`m_info = info;`, an `operator=` call). Such a function reads Out (SWE3-UI-05) | issue | — | — | — | open | `parser._is_assign_op`, `visit_global_access` |
| S3-22 | Calls that write: `memset` / `memcpy` into a variable, a method called on a member object (`m_list.clear()`), a variable or parameter passed to a function that writes it (`fill(m_x)`, `clear(pNode)`). Decided 2026-12-07: yes, a call that writes is a write (the function is `In`; SWE.4 lists the variable like any write). SWE3-001 at V6: 5 points, `f(&x, N);` (pattern check 2026-12-07) | enhance | P1 | M | — | open | SWE3-UI-05, `parser.visit_global_access`, `views/test_specs.py` |
| S3-23 | A return type that is a typedef of void (`typedef void VOID;`) reads as a value to SWE3-UI-05 rule 2: `Out: returns a value (VOID)`, before any write is read. The same misread names a `VOID` function's static Output Name from the word VOID, not from the global it writes (SWE3-FD-03 row 2: `VOID` is not in the basic-type list). libclang: a typedef is spelled `VOID` (canonical `void`), `#define VOID void` is spelled `void`, an undefined `VOID` is `int`: only a typedef gives `returns a value (VOID)`. In the direction package (2026-12-07), plan with the user. Answered 2026-12-07: the reviewed code has `#define VOID void` and its header is found, so libclang reads `void` there and this misread is not the review's (S3-28); still right for a typedef | issue | P1 | S | — | fixed on `fix/review-v6` (`4c96b44`, not pushed), to verify | `model_deriver.derive_directions`, Output Name |
| S3-25 | SWE3-001 at V6, 6 points: a write to a class's `static` member is not seen when the class is outside the component map (its file is in no mapped component, so the member is no global of the model). A `static` member is a global wherever its class is (SWE3-UI-05 row 4). Pattern check 2026-12-07: these points write through a local pointer into the static member (S3-31); this item stays for a class outside the map, to check once S3-31 has a repro. Direction package | issue | P1 | S–M | a review case | parked: fix check 5 (2026-12-10) found all 10 local-pointer points' members defined inside the map, so no review point needs it | `parser.visit_global_access` |
| S3-26 | SWE3-001 at V6, 4 points: the only write is inside a callee in another file, and the caller stays Out: the write through a call (SWE3-UI-05 row 4) is lost across files. To check why: the callee outside the map, or the call not linked. Pattern check 2026-12-07: the shape is a variable's address passed to a function, `f(&x, N);` (5 points): S3-22. Direction package | issue | P1 | S–M | a repro | open | `model_deriver` transitive writes |
| S3-27 | SWE3-006 at V6, 3 points: a class `static` member defined out of line (`int Foo::s_x = 0;` in the `.cpp`) is not in the unit header table (SWE3-UH-01) | issue | P1 | S | — | **fix built 2026-12-10** (`22b0ebe`, pushed): fix check 5 found all 3 classes declared outside the component map (no class row anywhere), so the definition is now listed there, with its value; a class in the map keeps the member in its row (SWE3-UH-01 row 5, one sentence added) | `views/unit_headers._class_has_row` |
| S3-28 | SWE3-001 at V6, 11 points typed back as "returns a value, so Out before the writes are read"; the reviewers expect In. Checked 2026-12-07: 1 returns a real value (SWE3-UI-05 row 2 before row 3, as per rule). 10 are declared `VOID`; the reviewed code has `#define VOID void`, so libclang reads `void` and row 2 never fired. Of the 10: 6 are already In in the V6 document (3 "writes global(s) transitively", 3 "writes through parameter(s)"): Fixed, the checklist had them wrong. 4 are Out ("reads global(s) … but writes none"); the writes of the 10 were static member 2, macro 1, callee 3, pointer 4, and 7 of the written variables are outside the component map, so the 4 are likely static member of a class outside the map 2 (S3-25), macro 1 (S3-21), a pointer that is not a parameter 1 (to check). Read 2026-12-07: `parser._lvalue_root` follows `.`, `->`, `[]` and `*` down to a global, a parameter or a local, so `g_p->a = 1` is a write to the global `g_p`; casts are stripped first (`_LVALUE_WRAPPERS`), so `((T *)p)->a = 1` reaches `p`. It gives up (None) only on a pointer returned by a call (`GetCtx()->a = 1`) or a cast of a constant address (`((T *)0x4000)->a = 1`; no variable to record, arguably "writes no global" for rule 3). Which form the review case is: asked (FIX_CHECKS) | issue | P1 | S | the pointer case: its form, then a repro | open | `parser.visit_global_access` |
| S3-29 | A project setting per disputed rule, so the tool does it the reviewers' way for every function and version (automated, not a click per function): which functions get an interface row and an FD entry (SWE3-UI-01, SWE3-FD-01: used from another unit / from another component / every non-static one) and where a global used by other units is listed (SWE3-UH-01 / SWE3-UI-01: both tables / the interface only). Default = today's rule. Covers UI 26, FD 9, UH 10 points at V6 (up to about +11 points of Automated overall); WA-1 Show / Hide stays for one-off exceptions. Proposal for the SWE.3 meeting 2026-12-07 | enhance | P1 | M | which variants the reviewers want | open | `views/interface_tables`, `views/unit_headers`, exporter, `config.defaults.json` |
| S3-30 | A draft data dictionary from the code: every type in an interface table with the range the tool derives (typedef chain, enum values, basic types) and the list of types it cannot range, as a CSV the project reviews once and loads as its data dictionary. For SWE3-018 / SWE3-UI-04 (21 UI points at V6) without waiting for their dictionary; edits then via WA-20. Proposal for the SWE.3 meeting 2026-12-07 | enhance | P1 | S–M | the data range check's result | open | `utils.get_range`, parser builtin ranges |
| S3-31 | A write through a local pointer into a global is not seen: `T *p = &C::s_x.a[i]; p->f = v;`, `p = obj.Get(); p->f = v;`. `parser._lvalue_root` stops at the local `p`, so the function reads Out (SWE3-UI-05). SWE3-001 at V6: 10 of the 15 open points (pattern check 2026-12-07). Fix: per function, remember what each local pointer was set from (the address of a global, or of a part of one) and count a write through it as a write to that global; a pointer returned by a call (`obj.Get()`) is to decide (the object `obj`, or unknown). A static member of a class outside the component map needs S3-25 too. Direction package | issue | P1 | M | a repro in the sample | open | `parser._lvalue_root`, `visit_global_access` |
| S3-32 | SWE3-003 at V6, 7 points: the unit diagram draws 1 of the 6 units the reviewers expect (fix check 2, 2026-12-07). The missing ones are none of: no arrow, header only, not used by other units. To find (fix check 3): does each call this unit, or does this unit call it (the diagram draws callers only, SWE3-SD-03, Task 3.15), only through a pointer, which component, and has the called function an interface row. Fix check 3: same component; no call either way, direct or through a pointer, as the tool sees it; the function between them has no interface row: a call the tool does not see (kind: fix check 4), else SWE3-SD-04 row 2 answers it | issue | P1 | to size | fix check 4 | open | `views/unit_diagrams.py` |
| S3-33 | SWE3-004 at V6, 2 points: a derived class's unit header row prints its base class's members; the reviewers want the class's own only (fix check 2, 2026-12-07). Shape: `class X : public X { typedef enum X {X = N, ...} }` | issue | P1 | S | a repro in the sample | **fix built 2026-12-10** (`e382e57`, pushed): a `{` in each `#if` branch held the class open and its cell ran on (`_read_decl_snippet`); fix check 5 confirms it is the review's case | `views/unit_headers.py` |
| S3-24 | The sample never defines `VOID`: since macros moved to JSON (2026-08-07) `-DVOID=void` is no longer passed, so `SignalProcessor::reset(VOID)` is stored as `int reset(int)` (the Diag files alike). The comments in the sample and in `core/config.default_clang_macro_defs` still say it is passed. Not part of S3-23. Fix by a `typedef void VOID;` in a header Signal and Diag include, NOT by `-DVOID=void`: S3-23's fixture `Direction/VoidReturn.h` holds `typedef void VOID;` (the case S3-23 fixes; the reviewed code has `#define VOID void`), which a macro would turn into `typedef void void;` | issue | — | S | — | open | `SampleCppProject`, `core/config.py` |

## SWE.3 — review round 1 (received 2026-09-23; in develop)

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| RV-6 | Unit diagram: the unit's In/Out globals inside the unit, no edges | issue | — | — | the review's check | to verify | `views/unit_diagrams.py` |

## SWE.3 — review SWE3_V4 (2026-11-11), SWE3_V5 (2026-11-18)

How each issue is fixed and what is left to verify: [review/FIX_PLAN.md](review/FIX_PLAN.md) --
32 issues, V4's and V5's in one list; at V6 (2026-12-02, the review team's final review): 18 fixed (13 verified at the review site, 5 to verify), 6 partly fixed, 7 as per rule, 1 no rule yet. WA-1 and S3-20 (Show / Hide per function, edit direction) are the planned workarounds of 019, 021 and 025; RU-11 the one of 015 and 024. The items for the final meetings: [review/RULE_DECISIONS.md](review/RULE_DECISIONS.md).

## SWE.4 and UT export

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| S4-1 | Table B metadata: Alias Test ID · Risk · Test Method · Test Environment · Linked Work Items | input | — | — | SH-1 | blocked | SWE4_WIKI Table B |
| S4-2 | §3 Code Metric / Coding Rule / Test Coverage | input | — | — | a metrics / coverage source | open | SWE4_WIKI |
| S4-3 | Equivalence Class and Boundary Value analysis (today: Analysis of Requirements only) | enhance | — | — | — | deferred | `views/test_specs.py` |
| S4-4 | `tools/swe4_audit.py` reads `model/*.json`, which no longer exists | debt | — | S | — | open | `tools/swe4_audit.py` |
| S4-5 | A typedef pointer parameter (`P_Node p`) is an Input, and its update is missing from Expected Results: `_is_out_parameter` reads the type's spelling | issue | — | S | — | done (`3a0e604`, `fix/review-v6`; to verify at the review site) | `views/test_specs.py` `_is_out_parameter` |
| S4-6 | The SWE.4 review: 30+ comments (about 6 on flowcharts, several on direction: the same areas as SWE.3, new edge cases) sorted by cause into an issue list `SWE4-NNN` with verdicts, like SWE.3's | input | P1 | — | the SWE.4 review file | open | `docs/review/` |
| S4-7 | A method's member variables in Precondition, Input and Expected Results, like globals: SWE3-025's SWE.4 half (SWE3-UI-05 rows 3–4 are agreed for SWE.3) | enhance | P1 | M | the SWE.4 meeting | open | `views/test_specs.py`, SWE4_WIKI |
| S4-8 | The UT export tells a pointer by its spelling (`ut_paths.is_pointer`), so a typedef pointer is not a pointer to the UT solver; S4-5's rule not followed there (the UT files did not change in S4-5's proof) | issue | — | S | — | open | `views/ut_paths.py` `is_pointer` |
| S4-9 | To check: a mock's write-back Input may be missed when the local's typedef name differs from the callee parameter's (`TpEntry_t e` passed to `P_TpEntry`): `readsFields` keys the local's spelling. From reading the code, not reproduced | issue | — | S | a repro | open | `views/test_specs.py` |
| S4-10 | A pointer typedef from an outside header (SDK, compiler) is read by its spelling and stays an Input: the parser records typedefs from project files only (`visit_type_definitions`). Stated in SWE4_WIKI Input; fix only if the review hits it | issue | — | S | the review | open | `engine/parser.py` |
| S4-11 | To check: the UT export's mock stub compares the return type to exactly `void` (`ut_target._stub_entry`), so a mocked `VOID` function takes the returns-a-value branch. Next to S4-8 | issue | — | S | a repro | open | `views/ut_target.py` `_stub_entry` |
| UE-1 | Precise test cases: one case per path, input values, structural path conditions | enhance | — | — | `feat/ut-export` (partly there) | open | UT_EXPORT_SPEC REQ-UE-04 |
| UE-2 | Format questions: `CoreType`, the `Macros` split, `format_version`, one file or two, the id scheme, a dynamic spec's steps | input | — | — | the target format's owner | decide | UT_EXPORT_SPEC |
| UE-3 | Global linkage (`static` vs `extern`) for the UT export | enhance | — | — | — | open | `parser.py` |

## Views — each view belongs to one document (agreed 2026-09-25, parked)

> A run ignores the views of a document it is not writing; a view that is on builds only the part it needs
> of a view that is off; the switches stay in the config.

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| VW-1 | A view belongs to one document; a run ignores the other document's views | enhance | — | — | config shape: `views.swe3` / `views.swe4` or flat | parked | `views/registry.py` `DOC_TYPE_VIEWS` |
| VW-2 | Views declare what they need; the runner builds only that part | debt | — | — | — | parked | `views/__init__.py`, `views/test_steps.py` |
| VW-3 | Split `testSpecs`: `functionSteps` / `dynamicSteps` fill the slow columns | enhance | — | — | the names | parked | `views/test_specs.py` |
| VW-4 | Remove `functionTestSpecs` / `dynamicBehaviourSpecs` | debt | — | — | — | parked | `config.defaults.json` |
| VW-5 | An SWE.4 switch narrows the SWE.3 flowcharts, without a warning | issue | — | — | VW-4 | parked | `views/flowcharts.py` `_spec_scope_function_ids` |
| VW-6 | `"utExport": false` is ignored under `--doc-type swe4` / `all` | issue | — | S | — | parked | `views/ut_export.py` |
| VW-7 | `generate` defaults to `--doc-type all` (CLI only) | enhance | — | — | — | parked | `analyzer.py` |
| VW-8 | Pre-parse summary: the views on or off, and what is built only because another view needs it | enhance | — | — | — | parked | `incremental/report.py` |
| VW-9 | `config.defaults.json` ships the development profile | enhance | — | — | complete or fast as the default | parked | `config.defaults.json` |

## Review & update

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| RU-1 | `Map` and `Map2` share one interface-id count | issue | — | — | the develop owner | decide | `model_deriver.py` `_iface_scope_key` |
| RU-2 | A function called only from another layer reads as private in a group run | issue | — | — | the develop owner | decide | SWE3_WIKI, `review/catalog.py` |
| RU-3 | The default `filterMode` draws few behaviour rows | enhance | — | — | the develop owner | decide | `behaviour_diagram/generator.py` |
| RU-4 | mmdc hung once for 61 min on one unit diagram | issue | — | — | — | open | `utils.py` `_run_mmdc` |
| RU-5 | Unit and struct descriptions generated in Phase 2 and stored | debt | — | — | the develop owner | decide | `model_deriver.py` |
| RU-6 | doccheck's pair check reads calls from reviewer-editable bullets | issue | — | — | the develop owner | decide | `tools/doccheck/pairing.py` |
| RU-7 | Edit mode gaps: an orphaned correction cannot be deleted, no bulk write, SWE.4 read-only | enhance | — | — | — | open | REVIEW_UPDATE_API_SPEC §17 |
| RU-8 | Small web gaps: `shownIn` unused, R8 `dot` fallback unused, no history for label corrections, `outline.ts` splits keys by prefix | debt | — | — | — | open | `pages/DocumentInspectorPage/` |
| RU-9 | A huge document's render payload carries every flowchart's DOT | perf | — | — | a measure on a review-site document | open | `api/services/doc_render.py` |
| RU-10 | Undo (and edit mode's Cancel) cannot put back a text that was empty before it was corrected: 409, REQ-ST-06 -- seen in a Skip LLM run, where descriptions are empty | issue | P3 | S | — | open | `review/override_service.py` undo, `editSession.ts` |
| RU-11 | Corrections import: a CSV (component, function, kind, current text, new text) becomes the app's corrections (later: the corrections as examples in the LLM prompts, so fewer are needed) -- flowchart labels, input and output names, descriptions; unmatched rows listed. The workaround of SWE3-015 and SWE3-024 at scale, and how corrections reach a `--full` run (RU-12) | enhance | P1 | S | — | open | `engine/review/`, `tools/` |
| RU-12 | A `--full` run carries no corrections: only the incremental path calls `_carry_review_overrides` (`engine/incremental/engine.py`); `generate_full` has no such step, so a fresh version starts without the previous version's corrections. Read in the code 2026-12-02, to confirm on the sample. Carry them on `--full` too, or import them after (RU-11)? | issue | P1 | S | — | decide | `incremental/generate.py` `generate_full` |
| RF-2 | Flowchart pictures: 50 renders per capture, copied baseline PNGs, renders after the job is done, not carried | issue | — | — | — | open | `review/render_queue.py`, `views/flowcharts.py` |
| RF-3 | Cross-version reuse copies human text as LLM text | issue | — | — | — | open | `incremental/engine.py` |
| RF-5 | A save takes two pooled connections and loads the whole model | perf | — | — | — | open | `review/override_service.py` |
| RF-7 | Unit and struct descriptions made when nothing prints them | perf | — | — | — | open | `model_deriver.py` |
| RF-8 | Upgrade-order release note (0009, 0014) | debt | — | S | — | open | `core/model_store.py` |
| RF-11 | Review docs volume and duplication | debt | — | — | — | open | `docs/` |
| RF-12 | `with TestClient(app)` runs startup on the configured database; 401 passes | issue | — | — | — | open | `tests/unit/test_review_api_contract.py` |
| RF-13 | Two racy or slow tests | issue | — | S | — | open | `tests/unit/` |
| RF-14 | About 80 source-grep checks break on renames | debt | — | — | — | open | `tests/` |
| RF-15 | Nits from the PR #70 review | debt | — | — | — | open | see details |

## Review and approval, Word files

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| RA-1 | Empty documents in the review queue | enhance | — | — | what "empty" means; hide, label or auto-approve | decide | `api/services/review_workflow.py` |
| RA-2 | Design open questions 1–4 | input | — | — | answers | decide | REVIEW_APPROVE_DESIGN |
| RA-3 | "My reviews" shows only the version on screen (`GET /reviews/mine` unused) | issue | — | S | — | open | web app |
| RA-4 | In-process re-export quirks; `/runs` answers 403 where its neighbours answer 404 | debt | — | — | — | open | `pipeline_runner.py` |
| RA-5 | Approve a document only when its base document is reviewed (was NW-2) | enhance | P1 | S–M | what "base" means | decide | `review_workflow.py` `approve()` |
| WF-1 | `GET /jobs/{id}` has no `componentsFailed` | issue | — | S | — | open | `routes/jobs.py` |
| WF-2 | Some Word-file messages are not in the mockup | input | — | — | wording | decide | `web-app/` |
| WF-3 | A generation, resume's close or an unscoped re-export still store the whole version | issue | — | — | — | open | `engine/review/word_files.py` |
| WF-4 | While one update runs, the banner shows only that row | enhance | — | — | a design answer | decide | `ReviewBars.tsx` |
| WF-5 | Update time after each correction kind at review-site scale | perf | — | — | a measure | open | `engine/review/rewrite.py` |

## Staged generation

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| SG-1 | Web Resume button on the Components panel | enhance | — | S | — | deferred | `ComponentsPanel`, `routes/version_components.py` |
| SG-2 | The requested components' documents wait for Phase 2 on every layer | enhance | — | — | — | parked | `model_deriver.py` |
| SG-3 | Frozen code copies under `runs/` stay while their project lives (deleted with it since NW-4) | debt | — | S | — | open | `core/frozen_run.py` |
| SG-4 | A web re-export runs as the API's child and dies with it | issue | — | — | — | open | `pipeline_runner.py` `_run_reexport` |
| SG-5 | `--detach` not proved on Linux (systemd, containers) | risk | — | — | — | open | CLI_COMMANDS "A run that lasts days" |
| SG-6 | Adding a layer re-parses every layer; `--llm-summarize` re-summarises the old ones | perf | — | — | — | open | `parser.py`, `tu_includes` |
| SG-7 | Adding a layer marks components of the other layers out of date (`stale`), though in the reviewed code no layer calls another directly | issue | — | — | — | open | `incremental/extend.py` `fingerprints`, `changed_components` |
| SG-8 | Pause and resume a run: instant, any phase, done 2026-11-04; left: pause by itself after N LLM failures in a row, a CLI `pause`, sub-phases, a Pause in the run's first ~30 s (was NW-1) | enhance | P2 | M | — | part done | `pipeline_runner.py`, `llm_core/client.py` |

## Repositories

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| BB-1 | Bitbucket check T0 at the review site | input | — | — | the review site | blocked | BITBUCKET_SUPPORT |
| BB-2 | Bitbucket later: replace a token (T7), a CA bundle (T8), a CLI token from the environment (T9) | enhance | — | — | BB-1 | open | BITBUCKET_SUPPORT |
| BB-3 | A GitHub / GitLab token sits on git's command line (seen in the process list); Bitbucket already uses a header | issue | — | S–M | a test on a real repository | open | `git_cli._auth_url`, `incremental/clone.py` |

## Web app

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| WA-1 | Function visibility end to end. Plan: one setting per function, Auto (the rule) / Show / Hide, kept as a review correction (carried to the next version, dropped when the code changes), read by the Word file and the web page. Show: the interface row and the entry; Source/Destination `-`, no arrow -- no links are made. Hide: no row, no entry, no arrows of its own; calls to it in other functions' flowcharts stay. For a function other units use without calling it by name (how: to check) and one nobody wants shown: SWE3-021, SWE3-019. The rule goes under SWE3-UI-01 once agreed. Globals too (proposal for the SWE.3 meeting 2026-12-07): Show / Hide a global's row in the unit header or the interface table, the workaround for SWE3-020 (10 UH points, globals in both tables). Built with S3-20. Today: three stores, none feeding the next; "Manage" disabled; the run dialog's "Pause after Phase 1" removed 2026-11-03 (never used) — back only with this; their clean-up later | issue | P3 | 5 d with S3-20 | how such a function is called; the rule agreed | decide | `job_functions`, `entity_versions.is_visible`, exporter `hidden` |
| WA-2 | No user creation in the web app (CLI `analyzer.py user` only); a pending invite never becomes active | enhance | — | — | — | open | `api/routes/users.py` |
| WA-3 | Project discovery, Profile, Help, SSO, forgot password | enhance | — | — | — | open | shell |
| WA-20 | Data dictionary entries from the app: add or update a type's range in the web app, per layer, used by the next run and a re-export (a workaround for SWE3-018 / SWE3-UI-04, 21 UI points: a type missing from the dictionary, or a range they want different). First: check the dictionary the V6 run used against the 21 points (proposal for the SWE.3 meeting 2026-12-07). With WA-4 | enhance | P2 | M | the check's result; how an entry is stored per layer | open | data dictionary upload, `utils.get_range` |
| WA-19 | **Archive, then a soft delete** -- Archive is needed before the first deployment with real projects; today Delete removes everything at once | enhance | — | M | — | open | `api/routes/projects.py`, Projects page |
| WA-4 | A project Settings page: architecture, build config and data dictionary cannot change after creation | enhance | — | L | — | open | `pages/` |
| WA-5 | Config import keeps the first core's files only; no `compileCommands` field | enhance | — | — | — | open | wizard |
| WA-6 | Overview: no activity log | enhance | — | — | — | open | Overview |
| WA-7 | A scoped run's version: Compare shows every other component as removed | enhance | — | — | carry the rest, or compare the scope only | decide | `routes/compare.py` |
| WA-8 | Tagging a commit makes an empty draft version | issue | — | — | should a run adopt the tag | decide | versions |
| WA-9 | Excel data dictionaries accepted, the engine reads CSV only | issue | — | S | convert on upload, or CSV only | decide | upload |
| WA-10 | Run options: `no_llm` and a data dictionary in the run dialog (`mode`: NW-3) | enhance | — | S | — | open | `RunAnalysisModal.tsx` |
| WA-11 | Duplicate project names allowed; a rename is not recorded | enhance | — | — | refuse duplicates? | decide | `routes/projects.py` |
| WA-12 | `swagger.json` behind the code | debt | — | S | — | open | `api/` |
| WA-13 | "Run analysis" banner on a model-first version; Phase 3 progress drops back per component | issue | — | — | — | open | Documents, run card |
| WA-14 | The Subbar chip does not follow an older version's document | issue | — | S | — | open | `components/shell/Subbar` |
| WA-15 | Lint debt (8 errors) | debt | — | S | — | open | `NewProjectPage`, `ProjectDetailPage`, `ui/` |
| WA-16 | UI review 2026-09-30 leftovers: #6, #20, #22–24, #34–35, #42, #43, #48–50 | debt | — | — | a check against the review list | open | `web-app/` |
| WA-17 | Mockups: only `projects-empty.html` carries the product name | debt | — | S | — | open | `docs/ui-mockups/` |
| WA-18 | Feature folders (`src/features/<domain>/`) | debt | — | — | the global vs local split settles | deferred | `ui-dev` skill |

## SWE.2

| Id | Item | Type | Pri | Effort | Waits on | Status | Where |
|---|---|---|---|---|---|---|---|
| S2-1 | Feature-list derivation (§2.2.1) | enhance | — | — | — | open | SWE2_PLAN |
| S2-2 | Resource / Config / Calibration data | input | — | — | the source | blocked | SWE2_PLAN |

---

## Details

**SG-7** (noted 2026-11-04, to look at later) The user: there are no direct calls between layers in the reviewed
code, so adding or running a component of another layer should not make the old layers' components out of date.
`analyzer.py export` (add a layer) marks `stale` every documented component whose `extend.fingerprints` hash moved.
Suspects, unverified: the hash takes in the units of OTHER components that include the same header (the orphan-
header owner pick), so a new layer's unit including a common header moves every old unit that includes it, even when
the owner does not change; and any structural field the all-layer re-parse changes (macros per layer, `unknown`).
First step: on a review-site add, print which fingerprint part moved for one stale component.

**SG-8** (was NW-1) Done 2026-11-04: Pause (admins) stops the run at once, in any phase (`pause.json` in the run folder,
then the run's processes stopped); the job waits `paused` at the phase it was in, through an API restart, and
Resume runs `resume` as the same job -- that phase starts again, the LLM cache answering what was written (lost:
the parse so far in Phase 1; the last minute's LLM answers in Phase 2; the component at work in Phases 3-4).
Left: (1) pause by itself after N LLM failures in a row (proposed N = 5, "the LLM stopped answering") -- the API
can count the run's LLM failure lines and pause as an admin would; (2) a CLI `pause --version-id`; (3) sub-phases,
so a pause in a long phase keeps more; (4) Pause in a run's first ~30 s (its code copy) answers 409 "not in the
background yet, try again in a moment" -- the API could keep the ask and pause the run once it has started. Open with the user: a paused run blocks a new one (as built), N.

**LG-1** Today the files take DEBUG already (`logs/run_<date>.log`, the live log), but a web run's text
copy sits inside its frozen code copy, a successful GET leaves no line, the parse has no line per file and
no line names its thread. Plan: thread, date and ms on every file line; `analyzer.py logs --version-id X
[--job J] [--out file]` from the live log; a DEBUG line per request, parsed file, LLM call (stage, lane,
thread, prompt chars, seconds, outcome) and command started (exit code). Never logged: keys, tokens,
prompt text, source code. Doubts: log polling GETs? keep a run's log past `logs.keepDays`?

**LG-2** Unit descriptions, input / output names and flowchart labels are fitted to
`llmServer.maxContextTokens`; the struct prompt is not. Approach: the fields up to the limit, then "… and
N more". Note: at 127,488 tokens (≈ 500k characters) no cap cuts anything; if the 502 lines show big
prompts, lower it to about the smallest failing size ÷ 4 × 0.8.

**LG-3** (was NW-8) Each speed-up is proved to give the same output (PIPELINE_SPEED_PLAN). Doubts: lanes stable at
the review site now the prompts are capped? `parseWorkers` against memory? several calls on one lane
against `rateLimitSeconds`? an off switch once they are the defaults (today an empty block is the old
path). Approach: after one review-site run with them on and the same output, make them the defaults.

**SH-5** `entity_hashes` / `_type_keys` stay bare qualified names while the dictionary is layer-keyed: two
layers defining one type share a hash (the last wins), so a narrowed parse can miss a change in the
other. Needs `typeUsers` keyed by layer too — `impact_set` joins hash keys to it.

**SH-7** `--create-version` is the only writer, so `commit_sha` is NULL for most versions; `generate`
demands `--commit` and `reexport` resolves the checkout without it. Fill it in `persist_run_outcome`.

**SH-8** PIL raises above 179M px; `_maybe_slice_tall_png` catches that as "cannot open" and skips — the
picture too big to slice is the one that needs it.

**IN-4** The prompt includes the top 5 users only, so a change to the 6th still regenerates. Harmless
with 1–2 users per global; tying invalidation to the prompt's slice would be fragile.

**IN-6** Sample, project B: `3ee7fe0` → `9d4dd0f` adds `multiply` (Math/Utils.cpp); the unchanged
App/Main.cpp calls it. The incremental v1.1 publishes no Math function, a full run does. Suspect the
narrowed parse: Main.cpp's call is not re-resolved. Repro: `v1.1` vs `v1.1-full`, `analyzer_ui` project
`p9d1d0c4f`.

**S3-10** A symbol declared in a unit's own files is listed whether or not the unit uses it; the usage
test applies only to orphan-header symbols. The review said "of the unit AND used by the unit"; decided
2026-11-05: listed when a unit of its component uses it. Build: the shared-header use test
(`_orphan_uses`: a function's macro / type / global use, the name in the source outside comments and
quotes) run over the component's units, not counting the symbol's own declaration line.

**S3-11** `views/behaviour_diagram.py` pairs the diagrams with the DIRECT external callers by position,
but the selector also counts callers of callers: row `coreAdd <- Cross|Hub|hubCompute` carries
runNestedFolderTests's diagram. Fix: return the caller each diagram was drawn for and key the row on it.

**S3-12** (noted 2026-11-05) A review scores each section and counts every comment as an issue; many
follow our rules. To answer with data:
1. Done 2026-11-05: each SWE3_WIKI section has one rule table, `ID | Rule | Details`, ids DOC, SD, UH,
   UI, FD, DB, FX; 135 rules merged to 28, the drift fixed on the way.
2. Done 2026-11-05: SWE3_SPEC folded into the wiki and removed; TEST_INVENTORY lists the tests by the new rule ids.
3. Each comment gets a section and one Issue ID (`SWE3-011`); the issue list gives each issue its
   verdict (Defect, Gap, Expected, Incorrect observation) and rule, and Defect and Gap count against -- [REVIEW_TRIAGE_SPEC](spec/REVIEW_TRIAGE_SPEC.md) (2026-11-09).
4. Per section: the review's score, the count per verdict, and the score with the comments that are not
   counted against given back -- the formula is in the same spec.
Steps 3–4 are done with the review's sheet, which stays with the team; a triage tool is being built.

**RV-6** The unit's published globals as boxes inside the component, no edges (SWE3-SD-04).

**S4-3** Table B's Generation Method today is `Analysis of Requirements` only; Equivalence Class and
Boundary Value analysis, and input sizing for branch coverage, are the deferred pass.

**UE-1** The target's `cases` array is one object per test case; v1 emits one per function. Needs the
per-path split (`expected.returns[].step` is the bridge), input values rather than ranges, and
structural path conditions.

**RU-1 … RU-6** What to do either way: [REVIEW_UPDATE_HANDOVER §8](design/REVIEW_UPDATE_HANDOVER.md#8-waiting-on-the-develop-owner).

**RF-n** The PR #70 review's `Fn`, at `9b1f3c9`. RF-2: at most 50 renders per capture; an incremental
Phase 3 copies the baseline PNG; `_draw_pending_pictures` runs after the job is done; `render_jobs` are
not carried. RF-3: v1 corrected, v2 orphaned, v3 reverted — breaks HANDOVER §4.8. RF-5: the lock holder
can time out on a full pool; `patch_interface_tables` parses every file. RF-11: drop
`REVIEW_UPDATE_REQUIREMENTS.md`, fold the HANDOVER, trim DESIGN and API_SPEC. RF-13:
`test_render_timeout_stops_the_tree.py` racy, `test_runner_never_hangs.py` needs `slow`. RF-15:
`render_queue` without `begin_nested()` on PG; `set_entity_field` without a `project_id` filter;
`schema.py` defaults differ from 0010; 2 redundant indexes; `DB_SCHEMA.md` ER errors; `clone.py` without
`--end-of-options` and a hex check; `grant_access --all` defaults to admin; `cascade._drop_overridden`
counts orphans; `rerender` patches the first copy only; `carry_forward` keeps a stale `llm_text`;
`onboard --owner <unknown>` exits 2; `--sqlite` setup skips the column repair.

**WA-19** Agreed 2026-11-02. Today an admin's Delete (type the name) removes the project at once
-- fine while every project is a test one. Before real projects: (1) **Archive** -- hidden, read-only,
everything kept, Unarchive; a developer sees it under an Archived filter, an admin or superuser
archives. (2) **Delete** only from Archived: the dialog lists what goes (approved documents counted,
with a download of them), the name typed; the project is marked deleted and kept for a grace period
(e.g. 30 days), Restore by its admin or a superuser. (3) **Purge** after the grace period (or a
superuser's Purge now): what Delete does today. An audit record of who archived, deleted, restored,
purged survives the purge. A running job blocks each step; the server checks each one. Must-have
before deployment: (1); (2)-(3) can follow.

**RA-5** (was NW-2) Today `approve()` checks the state and the Word file only; bulk approval goes through it.
Doubts: base = the previous version's document, SWE.3 before its SWE.4, or both? "reviewed" = approved?
admin override? bulk: skip or refuse? a run with no baseline? Approach: one check in `approve()`, 409
`BASE_NOT_REVIEWED` naming the base; the web disables Approve with the reason.

**WF-2** "Open <doc> to try again.", "Open X to update it.", "Can't tell if this Word file is up to
date.", "Checking its Word file…", "2 pictures being drawn", "Update after the run on v1.2.0 ends.", the
rename's "…keep their name until their Word files are rebuilt."
