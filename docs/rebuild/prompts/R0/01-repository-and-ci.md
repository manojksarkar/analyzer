# 0.1 Repository and CI

**Release:** R0 · **Depends on:** — · **Covers:** F-01 · **Estimate:** 2 days

## Goal
Create the empty, working skeleton of the repository: Python package, API package, web app folder,
tooling, and a CI workflow that runs every check on each pull request.

## Context — read first
- `docs/rebuild/PREAMBLE.md` sections 2, 3, 7 (stack, layout, checks)

## Files
- create `pyproject.toml` (project `analyzer`, Python `>=3.12,<3.13`; dependencies: fastapi, uvicorn,
  sqlalchemy>=2, psycopg[binary]>=3, alembic, pydantic>=2, libclang, python-docx, pyyaml, jsonschema;
  dev: pytest, ruff, mypy, httpx, types-PyYAML)
- create `analyzer/__init__.py`, `api/__init__.py`, `tests/unit/test_smoke.py`, `tests/api/.gitkeep`, `tests/e2e/.gitkeep`
- create `web/` with `npm create vite` (React + TypeScript), Tailwind v4, vitest, ESLint; scripts `lint`, `typecheck`, `test`, `build`
- create `.github/workflows/ci.yml`, `.gitignore`, `.editorconfig`, `README.md`
- copy `docs/rebuild/` into the repository unchanged if it is not there

## Steps
1. Configure ruff (line length 110, rules E, F, I, B, UP, SIM, PL), ruff format, and mypy `strict = true` for
   `analyzer` and `api` in `pyproject.toml`.
2. Add a ruff rule or a test that fails on an import inside a function (`PLC0415`).
3. `.gitignore` includes `config.local.json`, `.venv/`, `node_modules/`, `web/dist/`, `workspaces/`, `*.docx` outside `samples/`.
4. CI job `python`: install, `ruff check .`, `ruff format --check .`, `mypy analyzer api`, `pytest tests/unit -q`.
   CI job `web`: `npm ci`, lint, typecheck, test, build. Both run on pull requests and on pushes to `main`.
5. `README.md`: what the project is (two lines), how to install for development, how to run the checks.

## Do not
- add application code beyond the smoke test.
- pin versions with `*`; use lower bounds with a major cap (`fastapi>=0.115,<1`).

## Passing criteria
1. `pip install -e .[dev]` succeeds in a fresh virtual environment.
2. The four Python checks in PREAMBLE section 7 pass locally.
3. `npm --prefix web ci && npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test -- --run && npm --prefix web run build` passes.
4. A file containing an import inside a function makes `ruff check .` fail (show the output, then delete the file).
5. `.github/workflows/ci.yml` contains both jobs (quote them in the report).
