# 5.3 Versions

**Release:** R5 · **Depends on:** 5.1 · **Covers:** I-03, F-03 (rest) · **Estimate:** 2 days

## Goal
Each version is one model of one commit, with a project-scoped id, and records how it was made (branch,
commit, scope, document settings, server settings used) without any secret.

## Context — read first
- `docs/rebuild/GROUND_RULES.md` (version ids), `analyzer/db/schema.py`, `analyzer/runner/jobs.py`, `analyzer/derive/ids.py`
- `OLD_REPO/project-context/history/15-2026-10-07h.md` entry 2026-10-28b (server settings recorded without secrets)

## Files
- migration `0009_versions_full.py`; edit `analyzer/runner/jobs.py`; create `analyzer/versions.py`, `tests/unit/test_versions.py`

## Steps
1. Version columns: branch, commit, created_by, document_config (JSON), and per run: server settings used with secrets removed.
2. Version ids: CLI names `<project>.<name>`; API ids `ver` + 8 hex; lookups always filter by project.
3. `versions.py`: `create_version`, `get_version(project_id, ref)` accepting either form, `list_versions(project_id)`.

## Do not
- store any key named like `*key*`, `*token*`, `*password*`, `*secret*` in a recorded setting (filter and test).

## Passing criteria
1. `pytest tests/unit/test_versions.py -q` passes: two projects can both have version `v1`; looking up another project's version id returns not found; recorded settings contain no secret.
2. `setup_database` upgrades a database from the previous release (test with a fixture database).
3. `mypy analyzer` passes.
