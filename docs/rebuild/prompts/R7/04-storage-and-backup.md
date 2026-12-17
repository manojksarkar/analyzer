# 7.4 Storage and backup

**Release:** R7 · **Depends on:** 1.4, 5.1 · **Covers:** O-06, O-07 · **Estimate:** 4 days

## Goal
Workspaces can move, old run folders and unreferenced results are cleaned up safely, and the whole system
(database and blobs) can be backed up and restored on a fresh host.

## Context — read first
- `analyzer/store/*.py`, `analyzer/repos/git.py`, `analyzer/config/models.py` (`paths`)
- `OLD_REPO/project-context/history/16-2026-10-30.md` entry 2026-10-31c (movable workspaces)

## Files
- create `analyzer/maintenance.py`; CLI commands `clean`, `backup`, `restore`; `tests/unit/test_maintenance.py`

## Steps
1. Store every path in the database relative to `paths.workspaces`; moving the folder and changing the setting keeps everything readable.
2. `clean --dry-run`: lists run worktrees of finished runs, results and blobs no version links to (older than 7 days); without
   `--dry-run` deletes them. Never deletes anything a version links to.
3. `backup OUT`: `pg_dump` (or SQLite file copy) plus the blob folder into one archive with a manifest; `restore ARCHIVE` onto an empty database and folder, then `setup`.

## Do not
- delete a result or blob linked to any version.

## Passing criteria
1. `pytest tests/unit/test_maintenance.py -q` passes: moving the workspace keeps documents downloadable; clean removes only unlinked items; backup then restore into a fresh database shows every version and document (doccheck equal).
2. `mypy analyzer` passes.
