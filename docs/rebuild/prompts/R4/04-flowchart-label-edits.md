# 4.4 Flowchart label edits

**Release:** R4 · **Depends on:** 4.2, 2.8 · **Covers:** R-04 · **Estimate:** 2 days

## Goal
After a flowchart label is corrected, redraw that flowchart's SVG at once for the web reader and its PNG
for the next Word update.

## Context — read first
- `analyzer/flowchart/dot.py`, `analyzer/render/dot.py`, `analyzer/review/overrides.py`, `analyzer/store/blobs.py`
- `OLD_REPO/engine/review/redraw.py`

## Files
- create `analyzer/review/redraw.py`; create `tests/unit/test_redraw.py`

## Steps
1. `redraw(version_id, function_key) -> RedrawResult(svg_sha, png_sha, dot)`: rebuild DOT from the stored CFG with
   `text_of` for every node slot, render SVG and PNG, store blobs, update the flowchart view result's picture references.
2. Called synchronously after a `flowchart_label` save; must finish in under 2 s for a 100-node chart.

## Do not
- rebuild the CFG.

## Passing criteria
1. `pytest tests/unit/test_redraw.py -q` passes: the new SVG contains the corrected label; the old label is gone; other functions' pictures unchanged; undo restores the old SVG bytes.
2. A 100-node chart redraws in under 2 s (timed test).
3. `mypy analyzer` passes.
