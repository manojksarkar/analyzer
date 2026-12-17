# 0.3 Database v0 and `setup`

**Release:** R0 · **Depends on:** 0.2 · **Covers:** F-03 (part), F-04 · **Estimate:** 4 days

## Goal
Define the first database tables with SQLAlchemy Core and a `setup_database` function that creates a
fresh database or upgrades an existing one, on PostgreSQL and SQLite.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`, rows "Storage" and "Version ids"
- `OLD_REPO/docs/design/DB_SCHEMA.md` (current tables; reference only)
- `OLD_REPO` history note: `alembic upgrade head` could not build a fresh database (search `project-context/` for 2026-09-01)

## Files
- create `analyzer/db/__init__.py`, `analyzer/db/schema.py`, `analyzer/db/engine.py`, `analyzer/db/setup.py`
- create `analyzer/db/migrations/` (Alembic env and `0001_initial.py`), `alembic.ini`
- create `tests/unit/test_db_setup.py`

## Steps
1. Tables (all ids are text primary keys unless stated): `users` (id, email unique, name, password_hash,
   is_superuser, created_at); `projects` (id, name unique, created_at); `project_members` (project_id, user_id,
   role); `layers` (project_id, name, path, core); `versions` (id, project_id, name, commit, created_at; unique
   project_id+name); `runs` (id, version_id, status, started_at, finished_at, error); `run_logs` (run_id, seq,
   level, message); `source_files` (version_id, path, content_hash); `functions` (version_id, key, unit,
   component_id, qualified_name, file, start_line, end_line, data JSON); `globals` (version_id, key, unit,
   component_id, name, file, line, data JSON).
2. Every foreign key has `ondelete='CASCADE'` so deleting a project removes all its rows.
3. `engine.py`: `get_engine(url: str) -> Engine`; enable foreign keys on SQLite (`PRAGMA foreign_keys=ON`).
4. `setup.py`: `setup_database(url: str) -> SetupResult` (`created` or `upgraded`, from and to revision). A database
   with no Alembic version table and no tables: `metadata.create_all` then stamp head. Otherwise `alembic upgrade head`.
   A database with tables but no version table: raise `SetupError` explaining it.
5. `0001_initial.py` creates exactly the tables in `schema.py`.
6. `python -m analyzer.db.setup` reads the database URL from `ANALYZER_DB_URL` and runs `setup_database`, printing
   the result. (Task 0.12 later wraps it as `analyzer setup`; containers use the module form until then.)

## Do not
- use the ORM.
- run migrations from anywhere except `setup_database`.

## Passing criteria
1. `pytest tests/unit/test_db_setup.py -q` passes: fresh SQLite is created; running setup twice reports `upgraded` with no change;
   a migration-built database and a `create_all` database have the same tables and columns (compared with the inspector);
   deleting a project removes its versions, runs and functions.
2. With `TEST_DATABASE_URL` pointing at PostgreSQL 16, the same tests pass (report whether you ran them, and how).
3. `mypy analyzer` passes.
