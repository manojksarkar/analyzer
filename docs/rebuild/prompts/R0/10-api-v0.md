# 0.10 API v0

**Release:** R0 · **Depends on:** 0.6, 0.7, 0.8, 0.9 · **Covers:** A-01 (part), A-03 (part), A-04 (part) · **Estimate:** 3 days

## Goal
The HTTP routes the first web app needs: projects, starting a run, run status and logs, and the list of
functions a run found. Published as OpenAPI.

## Context — read first
- `api/main.py`, `api/deps.py`, `api/routes/auth.py` (error shape, `current_user`)
- `analyzer/projects.py`, `analyzer/runner/jobs.py`, `analyzer/db/schema.py`

## Files
- create `api/routes/projects.py`, `api/routes/runs.py`, `api/routes/functions.py`, `api/schemas/` (pydantic response models)
- create `api/errors.py` (exception handlers mapping domain errors to the error shape)
- create `tests/api/test_projects_runs.py`

## Steps
1. Routes (all need a signed-in user; a user sees only projects they are a member of):
   - `GET /projects` -> list; `POST /projects` (multipart: name, folder, config file) -> 201 project
   - `GET /projects/{pid}` -> project with layers
   - `POST /projects/{pid}/runs` (body: version_name) -> 202 run; `GET /projects/{pid}/runs` -> newest first
   - `GET /runs/{rid}` -> status, timings, error; `GET /runs/{rid}/logs?after=<seq>` -> log lines after seq
   - `GET /versions/{vid}/functions?unit=&q=&limit=&offset=` -> paged, sorted by key
2. Every route checks that a nested id belongs to the project in the path or the user's projects; otherwise 404 `NOT_FOUND`
   (not 403, so ids are not probed).
3. Domain errors map to 4xx with codes (`NAME_TAKEN` 409, `LAYER_PATH_MISSING` 422, ...). Any other exception is 500
   `INTERNAL` with a generic message; the detail goes to the log only.
4. Response models are explicit pydantic classes; no dicts returned from routes.

## Do not
- return database error text to the caller.
- put business logic in route functions; call `analyzer` functions.

## Passing criteria
1. `pytest tests/api/test_projects_runs.py -q` passes with tests for: create and list a project; another user cannot see it (404);
   start a run and read its status; logs paged with `after`; functions paged and filtered; a database error gives 500 without its text.
2. `python -c "from api.main import app; import json; print(len(app.openapi()['paths']))"` prints the route count and the report lists the paths.
3. `mypy api` passes.
