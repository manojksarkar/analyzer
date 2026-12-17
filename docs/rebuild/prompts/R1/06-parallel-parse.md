# 1.6 Parallel parse and merge

**Release:** R1 · **Depends on:** 1.1, 1.5 · **Covers:** P-06, P-07, P-08, P-09 · **Estimate:** 10 days

## Goal
Extract everything the documents need from each file in one AST walk, in parallel, then merge the file
records in a fixed order and resolve calls, global accesses, virtual and pointer calls once all definitions
are known.

## Context — read first
- `analyzer/parse/*.py`, `analyzer/runner/graph.py`, `analyzer/derive/ids.py`
- `samples/SampleCppProject/CASES.md`, `docs/rebuild/GROUND_RULES.md` (direction, static members)
- `OLD_REPO/engine/parser.py` (visitors to merge into one walk), `OLD_REPO/engine/incremental/virtual_dispatch.py`,
  `OLD_REPO/engine/incremental/pointer_calls.py`
- `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md` section 18 (the wrong visited-set bug)

## Files
- edit `analyzer/parse/records.py`, `analyzer/parse/extract.py`; create `analyzer/parse/merge.py`, `analyzer/parse/report.py`
- create `tests/unit/test_parse_full.py`, `tests/unit/data/sample_expected_edges.yaml`

## Steps
1. Extend `FileRecord` with: types (struct, class, union, enum, typedef, `using`; size from libclang; fields; file
   and line range), macros (name, value as written incl. multi-line, file, line), `#if` regions (file, start, end,
   taken: bool), includes, call candidates (caller key, callee USR, kind direct|virtual|pointer, line, code text),
   access candidates (function key, target USR, read|write, via: global|pointer_param|ref_param|own_member|static_member, line),
   address-taken functions, function body line range and parameter lines.
2. One traversal per file in `extract_file`. Each kind of candidate has its own visited set.
3. The parse planner makes one task per file (key: file hash, hashes of included project headers, clang args) and one
   `merge` task. `merge.py`: `merge_records(records) -> ParsedModel` in sorted file order; when two files define the
   same entity, the first in that order wins.
4. Resolution in merge: a direct call resolves by USR; a virtual call resolves to the declared method plus every
   override in the project; a pointer call resolves to every address-taken function whose type matches. Unresolved
   calls are kept with their name.
5. `report.py`: files, functions, globals, types; missing headers with how many files asked for each; files with errors.
6. Store the merged model through `ResultStore` and link it to the version.

## Do not
- run more than one traversal per file.
- depend on worker count or file discovery order.

## Passing criteria
1. `pytest tests/unit/test_parse_full.py -q` passes; it checks the calls and accesses in `sample_expected_edges.yaml`
   (write it from CASES.md and the code), including virtual dispatch, the pointer table, the static member through an
   object, the pointer-parameter write and the own-member write.
2. A test proves the merged model is byte-identical (canonical JSON) for 1, 4 and 8 workers.
3. A second run with no file change makes zero parse tasks run (all `cached`).
4. The parse report names the deliberate missing header and the number of files that asked for it.
5. `mypy analyzer` passes.
