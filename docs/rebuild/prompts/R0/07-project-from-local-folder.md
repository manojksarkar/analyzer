# 0.7 Project from a local folder

**Release:** R0 · **Depends on:** 0.2, 0.3, 0.6 · **Covers:** I-01 (part), I-02 (part) · **Estimate:** 2 days

## Goal
Create a project whose code is a folder on the server, under one of the allowed roots, with its layers
and one core read from an uploaded project config file.

## Context — read first
- `analyzer/config/models.py` (`repositories.local_roots`, `layers` in DocumentConfig), `analyzer/db/schema.py`
- `samples/sample.config.json` (from T.4; if T.4 is not merged, stop and report)
- `OLD_REPO/project-context/API_AND_FRONTEND.md`, section "Repositories" (local path rules)

## Files
- create `analyzer/repos/__init__.py`, `analyzer/repos/local.py`, `analyzer/projects.py`
- create `tests/unit/test_projects.py`

## Steps
1. `local.py`: `resolve_local_folder(path: str, allowed_roots: Sequence[Path]) -> Path`. Resolve symlinks; refuse
   with `RepositoryError` when the folder does not exist, is not a directory, or is not inside an allowed root
   (use `is_relative_to` after `resolve()`). The message names the allowed roots.
2. `projects.py`: `create_project(conn, name: str, folder: Path, project_config: Mapping[str, object], creator_id: str) -> str`.
   Validates the project config with `DocumentConfig` (layers required, each layer's path must exist under the
   folder), stores the project, its layers and the creator as `admin` member. Names are trimmed, 1-120
   characters, unique; violations raise `ProjectError` with a code (`NAME_TAKEN`, `NAME_INVALID`, `LAYER_PATH_MISSING`).
3. Store the folder path and the validated project config on the project row (add columns via a new migration
   `0002_project_source.py`).

## Do not
- accept a path that escapes a root through `..` or a symlink.
- copy the folder; read it in place.

## Passing criteria
1. `pytest tests/unit/test_projects.py -q` passes with tests for: the sample folder accepted; a folder outside the roots refused;
   a `..` escape refused; a symlink pointing outside refused; a missing layer path refused with `LAYER_PATH_MISSING`; a duplicate name refused.
2. `setup_database` on a database created by 0.3 upgrades it to include the new columns (test).
3. `mypy analyzer` passes.
