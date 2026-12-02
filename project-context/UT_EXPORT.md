# UT export — the `utExport` view (SWE.4)

> **Project context — topic file.** Start at [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md), the index.
> The fifth view of Phase 3 ([VIEWS_AND_EXPORT](VIEWS_AND_EXPORT.md) §12), kept here because that file
> is full. Contract [UT_EXPORT_SPEC](../docs/spec/UT_EXPORT_SPEC.md), status
> [UT_EXPORT_READINESS](../docs/spec/UT_EXPORT_READINESS.md), templates `docs/spec/ut_templates/`,
> checker `tools/check_ut_json.py`. History: 2026-10-15, 2026-10-15b (the first build, branch
> `feat/ut-export`), 2026-12-01b (`feat/ut-export-v2`, from develop), 2026-12-02 (in develop).

## What it writes

[engine/views/ut_export.py](../engine/views/ut_export.py) reads the `test_specs.json` the testSpecs view
just wrote and writes two outputs:

- **`output/<group>/ut_export.json`** — ours: one case per return path, each with
  `solve {status, inputs, expected, notes}`.
- **`output/ut/`** — the target format, with `views.utExport.targetFormat` (default true), ONE folder for the
  project: one `<LAYER>_<COMPONENT>_<UNIT>_TS.json` per unit ([ut_target.py](../engine/views/ut_target.py))
  and one `hierarchy.json` (layers, cores, environments), rebuilt whole from every group folder's specs.
  Config: `views.utExport.targetFormat`, `libraryDirectories` (per layer), `environments` (per test
  environment).

Input values are solved from the control-flow graphs and each layer's macros
([ut_paths.py](../engine/views/ut_paths.py)); what is not solved stays null and says why in `solve.notes`.
An overload's cases are named by its `headingName`. A return inside a spliced callee (dynamic-behaviour
specs) is told apart by its step's place, never its node id (`ut_paths.splice_of`), and solved by running
the function until the callee takes it; the case expects the function's own return (REQ-UE-11).

## One builder, run and save alike

`build(test_specs, dd, config, cfgs, macros_by_layer)` is the one builder. A review save re-derives the
SWE.4 rows through `review/swe4_rederive.py`, and the UT row through `build`, with the stored
flowcharts' graphs and the macros Phase 3 recorded: `clangMacros` in the derivation context, from
`<model>/clang_macros.json` (`run_views._clang_macros`) -- recorded only when the UT export ran, so a run
without it records what it always did. A save then writes what a run writes.

## It never costs SWE.3 or SWE.4 anything

The UT export rides on every SWE.4 run, so:

- **A failure is a warning** (`utExport` logger), never a failed run: `run` wraps `_run`. Values are solved
  and every case built (`target_files`) before the first UT file is written, so a failure writes none.
- **A failure at save** keeps the stored UT row, re-derives the SWE.4 specs all the same, and reports the
  UT export not rebuilt (the export guard keeps calling it stale).
- **`views/test_specs.py` is not touched.** The write-back walk the stubs need (which mocked callee writes
  a field, through which parameter) is UT's own copy, `ut_export.mock_writeback_sources`;
  `test_ut_export` checks it lists what `test_specs._mock_writeback_entries` lists.
- **`ut/` is not a group:** `api/services/output_reader.groups()` leaves it out, so the web app's component
  lists and version compares do not see it.

Tests: `test_ut_export.py`, `test_ut_paths.py`, `test_ut_target.py`, `test_check_ut_json.py`,
`test_review_swe4_rederive.py` (`TestAUtFailure`), `tests/api/test_output_reader.py`,
`tests/e2e/test_ut_export.py` (real pipeline).
