# 1.10 Mermaid picture service

**Release:** R1 · **Depends on:** 1.8, 1.4 · **Covers:** V-10 · **Estimate:** 2 days

## Goal
Render Mermaid diagrams (static, unit, later sequence diagrams) to PNG and SVG with one long-lived
headless browser per worker, instead of a new browser per picture.

## Context — read first
- `analyzer/views/diagrams.py`, `analyzer/store/blobs.py`
- `OLD_REPO/engine/config/render_mmd_batch.mjs` and `OLD_REPO/docs/design/PIPELINE_SPEED_PLAN.md` section 4.3 (batching, timeouts, fallbacks)

## Files
- create `renderer/mermaid/package.json`, `renderer/mermaid/server.mjs` (Node, `@mermaid-js/mermaid-cli` + `puppeteer-core`)
- create `analyzer/render/mermaid.py`, `tests/unit/test_mermaid_render.py`
- edit `deploy/worker.Dockerfile` (Node 22 and the render package)

## Steps
1. `server.mjs`: starts Chromium once; reads one JSON request per line on stdin (`id`, `source`, `format`, `theme`), writes one
   JSON response per line on stdout (`id`, `ok`, base64 `data` or `error`). Diagnostics go to stderr only. 90 s timeout per
   diagram. If the browser dies, relaunch it and retry that diagram once.
2. `mermaid.py`: `MermaidRenderer` context manager owning the subprocess; `render(source, fmt, theme) -> bytes`. A failure raises
   `RenderError` with the Mermaid error text. One renderer per worker process, created lazily.
3. Diagram tasks render through it and store blobs; key = source hash + format + theme + renderer version.

## Do not
- print anything to stdout from the Node side except responses.
- start a browser per diagram.

## Passing criteria
1. `pytest tests/unit/test_mermaid_render.py -q` passes (skips with a clear message when Chromium is absent) with tests for:
   a valid diagram renders; a syntax error returns its message; killing the browser mid-batch still renders the rest.
2. 20 diagrams render in under 20 s in the worker container (show timing).
3. The same source renders to identical bytes twice.
4. `mypy analyzer` passes.
