# 4.7 Review API

**Release:** R4 · **Depends on:** 4.1…4.6, 0.10 · **Covers:** A-08 · **Estimate:** 3 days

## Goal
The HTTP routes for review and update, all returning the one slot shape.

## Context — read first
- `analyzer/review/*.py`, `api/routes/*.py`, `api/errors.py`
- `OLD_REPO/docs/spec/REVIEW_UPDATE_API_SPEC.md` (routes R1-R12 and their bodies; reuse the semantics, not the numbering)

## Files
- create `api/routes/review.py`, `api/schemas/review.py`; create `tests/api/test_review_routes.py`, `tools/review_api_test/run.py`

## Steps
1. Routes under `/versions/{vid}`: `GET /documents/{did}/slots` (catalogue), `GET /slots/{key}`, `PUT /slots/{key}`
   (body: text, expected_updated_at), `POST /slots/{key}/undo`, `GET /slots/{key}/history`,
   `PUT /flowcharts/{function_key}/labels/{node_id}` (returns the slot and the new SVG blob sha),
   `GET /out-of-date`, `POST /update-files` (202 with job id).
2. Errors: `NOT_EDITABLE` 422, `CONFLICT` 409, `NOT_FOUND` 404; every id checked against the project.
3. `tools/review_api_test/run.py BASE_URL`: signs in, walks the whole flow against a running server and prints each step's
   result; exits 1 on the first failure.

## Do not
- return a different shape for a slot from any route.

## Passing criteria
1. `pytest tests/api/test_review_routes.py -q` passes, covering every route, each error code and a user from another project getting 404.
2. `python tools/review_api_test/run.py http://localhost:8000` passes against `compose up` with the sample generated.
3. `mypy api tools` passes.
