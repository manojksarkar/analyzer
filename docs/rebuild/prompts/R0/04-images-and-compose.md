# 0.4 Container images and compose

**Release:** R0 · **Depends on:** 0.3 · **Covers:** O-01 (part) · **Estimate:** 3 days

## Goal
Build the `api` and `worker` images and a compose file that starts them with PostgreSQL, so a clean
machine serves the web app's sign-in page.

## Context — read first
- `pyproject.toml`, `web/package.json`, `analyzer/db/setup.py`
- `docs/rebuild/PREAMBLE.md` section 2

## Files
- create `deploy/api.Dockerfile`, `deploy/worker.Dockerfile`, `deploy/compose.yaml`, `deploy/.env.example`,
  `deploy/README.md`
- create `api/main.py` with `create_app()` and `GET /health` (returns `{status: ok, version: <package version>}`) if not present
- create `tests/api/test_health.py`

## Steps
1. `api.Dockerfile`: multi-stage. Stage 1 builds the web app (`node:22-slim`, `npm ci`, `npm run build`).
   Stage 2 `python:3.12-slim`, installs the package, copies `web/dist` to `/app/static`, runs `uvicorn api.main:app`
   as a non-root user on port 8000. The API serves `/app/static` at `/` with an index.html fallback.
2. `worker.Dockerfile`: `python:3.12-slim` plus `clang`/`libclang` from Debian packages matching the pinned
   `libclang` major version, `graphviz`, and `chromium`; runs `python -m analyzer.runner.worker` (until task 0.8
   exists, write a placeholder module there that logs `worker ready` and sleeps; 0.8 replaces it).
3. `compose.yaml`: services `db` (postgres:16, volume), `setup` (runs `python -m analyzer.db.setup` once, then exits),
   `api` and `worker` (both depend on `setup` completing successfully), config files mounted read-only from
   `./config`, secrets from `.env`.
4. `deploy/README.md`: the five commands to start and stop on a clean machine.

## Do not
- bake `config.local.json` or any secret into an image.
- run any service as root.

## Passing criteria
1. `docker compose -f deploy/compose.yaml build` succeeds.
2. `docker compose -f deploy/compose.yaml up -d` then `curl -fs localhost:8000/health` returns status ok within 60 s.
3. `curl -fs localhost:8000/` returns the web app's `index.html`.
4. `docker compose -f deploy/compose.yaml exec worker dot -V` and `... exec worker python -c "import clang.cindex as c; c.Index.create()"` both succeed.
5. `docker compose ... exec api id -u` prints a non-zero id.
6. `pytest tests/api/test_health.py -q` passes.
