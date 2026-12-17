# 1.9 Flowcharts from code

**Release:** R1 · **Depends on:** 1.6, 1.8 · **Covers:** V-05, V-06, V-08 · **Estimate:** 14 days

## Goal
Build each printed function's control-flow graph from libclang, give every box the code it stands for,
and draw it with Graphviz as SVG (web) and PNG (Word). No LLM yet: boxes show code text.

## Context — read first
- `docs/rules/SWE3_RULES.md` section FD; `samples/SampleCppProject/CASES.md` (the flowchart cases)
- `analyzer/views/printed.py`, `analyzer/parse/records.py`
- `OLD_REPO/engine/flowchart/ast_engine/cfg_builder.py` and `OLD_REPO/project-context/VIEWS_AND_EXPORT.md` section 13
- `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md` Risk 4 (ASSERT by source position, never expansion location)
- `OLD_REPO/project-context/history/16-2026-10-30.md` entries 2026-11-12d/e/f and `17-2026-11-26b.md` 2026-11-28/28b (fixed defects)

## Files
- create `analyzer/flowchart/__init__.py`, `cfg.py`, `boxtext.py`, `dot.py`, `task.py`; `analyzer/render/dot.py`
- create `tests/unit/test_cfg.py`, `tests/unit/data/cfg_expected/*.yaml` (one per sample flowchart case)

## Steps
1. `cfg.py`: `build_cfg(cursor, source: str, if_regions) -> Cfg`. `Node(id, kind, start_line, end_line, code)` with kinds
   start, end, action, decision, loop, switch, case, return, call; `Edge(src, dst, label)`. Node ids are `n<order of first visit>`.
   Handle: if/else and else-if chains; switch with fall-through and default; `continue` inside a switch inside a loop goes to
   the loop; `break`; `return` inside nested blocks ends its branch; an empty branch keeps its edge; for, while, do-while;
   lines inside a `#if` branch the build leaves out are not in any node; ASSERT-like macro calls skipped by source position.
2. `boxtext.py`: a node's code text from libclang extents, comments removed, `#if` lines removed, whitespace collapsed;
   calls written `Name()`. Mark nodes `simple` when the text alone is a good label (single call, assignment, return, loop header).
3. `dot.py`: DOT source from a `Cfg`: word-wrapped labels (max 32 characters per line), stable node order, light and dark styles.
4. `render/dot.py`: `render(dot: str, fmt: 'svg' | 'png') -> bytes` with the `dot` binary, 30 s timeout; very large graphs
   (over 400 nodes) rendered at lower DPI instead of failing; result stored in `BlobStore`.
5. One flowchart task per printed function (each overload separately); key = function body hash + if-region hash + settings.

## Do not
- use `get_expansion_location()` for the ASSERT skip.
- call the LLM.

## Passing criteria
1. `pytest tests/unit/test_cfg.py -q` passes: every file in `cfg_expected/` (nodes by kind, edges with labels) matches.
2. Tests for each case named in Step 1, each with a tiny C++ snippet in `tmp_path`.
3. A 500-node generated function renders to PNG in under 5 s and the PNG is not blank (check image size and that it has non-background pixels).
4. Two runs produce byte-identical DOT.
5. `mypy analyzer` passes.
