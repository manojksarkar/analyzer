# 01 Flowchart renderer: errors, and a note for a closed network

Read `AGENTS.md` first.

## Goal

Two faults seen on a machine where the renderer could not start:

1. The warning showed only the last line the renderer printed, `Node.js v24...`, not the error.
2. After the batch failed, every chart was tried again on its own, one renderer start per chart: the run
   looked stuck for minutes.

And one in the pictures themselves: a box with no LLM label shows its code cut at 60 characters, with no
sign that the rest is missing.

## Build

- `analyzer/export/pictures.py`:
  - Once a run of the renderer has failed as a whole (it did not start, exited with an error, or wrote no
    results), no later chart starts it again in the same run. Those charts are listed as not drawn.
  - The error kept is the renderer's first line that holds `Error` (for example
    `Error [ERR_MODULE_NOT_FOUND]: Cannot find package '@viz-js/viz' ...`), else its last line.
- `analyzer/flowchart/dot.py`: a box that shows code because it has no label ends in `…` when the code
  was cut. The limit stays 60 characters.
- The golden flowcharts change with it: run `python tools/update_golden.py`, then check with `git diff`
  that only boxes that were cut changed (37 charts of the sample), each now ending in `…`.
- `README.md`, Quick start: where it says to copy a `node_modules` folder instead of `npm install`, say
  instead: on a machine with Chrome installed and no open internet, run `npm install` with
  `PUPPETEER_SKIP_DOWNLOAD=1` (PowerShell: `$env:PUPPETEER_SKIP_DOWNLOAD="1"; npm install`), so puppeteer
  uses that Chrome instead of downloading its own; if npm cannot reach its registry either, copy a
  `node_modules` folder from a machine that has one.

## Tests

- `tests/unit/test_views.py`:
  - With a renderer that fails at once, `draw_all` of three charts then `draw` of each starts the
    renderer once, and all three are listed as not drawn.
  - The kept error is the `Error` line, not the last line.
- `tests/unit/test_flowchart.py`: a box whose code is longer than the limit ends in `…`; a shorter one
  is shown whole.

## Done when

- The tests above pass, and every earlier test still passes.
- The checks pass, or are missing.

## Commit

Three commits:

1. `fix(export): the renderer's real error, and no retry per chart after it failed`
2. `fix(flowchart): a box cut to its first 60 characters ends in …`, with the body
   `The golden flowcharts move: the boxes that were cut now end in ….`
3. `docs: npm install without puppeteer's Chrome download on a closed network`
