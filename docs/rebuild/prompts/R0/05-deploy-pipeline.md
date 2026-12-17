# 0.5 Deploy pipeline

**Release:** R0 · **Depends on:** 0.4 · **Covers:** new · **Estimate:** 2 days

## Goal
On every merge to `main`, build the images, run the tests, deploy to the staging server, run
the database setup (the compose `setup` service) against staging's database, and run a smoke test. No manual step.

## Context — read first
- `.github/workflows/ci.yml`, `deploy/compose.yaml`, `deploy/README.md`
- Ask the human for: the staging host name, the SSH user, and the name of the CI secret holding the SSH key.
  Do not proceed without them; use placeholders only in the report's questions.

## Files
- create `.github/workflows/deploy.yml`, `deploy/staging.sh`, `deploy/smoke.sh`
- edit `deploy/README.md` (a "Staging" section)

## Steps
1. `deploy.yml`: on push to `main` after `ci.yml` succeeds. Build images, tag them with the commit sha,
   push to the registry the human names, then SSH to staging and run `deploy/staging.sh <sha>`.
2. `staging.sh <sha>`: pull the tagged images, `docker compose up -d` with `IMAGE_TAG=<sha>`, wait for the
   `setup` service to exit 0, wait for `/health`, then run `smoke.sh`. Exit non-zero on any failure.
3. `smoke.sh <base_url>`: checks `/health` returns ok and the reported version equals the deployed sha;
   checks `/` returns HTML. Later releases append checks here.
4. Keep the previous tag; on a failed smoke test `staging.sh` redeploys the previous tag and exits 1.

## Do not
- put host names, keys or passwords in the repository.
- deploy from a pull request.

## Passing criteria
1. `shellcheck deploy/*.sh` reports nothing.
2. `bash deploy/smoke.sh http://localhost:8000` passes against a local `compose up`.
3. Running `staging.sh` locally with a deliberately broken image tag rolls back and exits 1 (show the output).
4. The report shows the workflow run that deployed a merge to staging, or explains which secret was missing.
