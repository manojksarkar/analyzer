# 0.12 CLI v0

**Release:** R0 · **Depends on:** 0.3, 0.6, 0.7, 0.8 · **Covers:** F-11 (part) · **Estimate:** 2 days

## Goal
The `analyzer` command with `setup`, `user`, `onboard`, `generate` and `status`, calling the same functions
the API uses.

## Context — read first
- `analyzer/db/setup.py`, `analyzer/accounts.py`, `analyzer/projects.py`, `analyzer/runner/jobs.py`, `analyzer/config/loader.py`
- `OLD_REPO/docs/CLI_COMMANDS.md` (names and behaviour to keep)

## Files
- create `analyzer/cli/__init__.py`, `analyzer/cli/main.py`; add `[project.scripts] analyzer = "analyzer.cli.main:main"` to `pyproject.toml`
- create `tests/unit/test_cli.py`

## Steps
1. Use `argparse` with one subparser per command. Unknown options and stray arguments exit 2 with a message.
2. Global options: `--server-config PATH` and `--document-config PATH` (defaults `config/config.local.json`,
   `config/config.defaults.json`). Config errors print `ConfigError` text and exit 2.
3. Commands:
   - `setup` -> runs `setup_database`, prints created/upgraded with revisions
   - `user create --email --name [--superuser]` -> password read with `getpass`, or from `ANALYZER_NEW_PASSWORD`
   - `onboard --name --folder --project-config PATH`
   - `generate --project NAME --version NAME [--wait]` -> enqueues; with `--wait` follows the run, printing new log lines, exits 0 on success, 1 on failure
   - `status --project NAME` -> newest runs as a plain table
4. Exit codes: 0 success, 1 the operation failed, 2 bad usage or config.

## Do not
- duplicate logic from `analyzer`; the CLI only parses arguments and prints.
- print a password or token.

## Passing criteria
1. `pytest tests/unit/test_cli.py -q` passes, covering each command on SQLite with the sample project, an unknown option exiting 2,
   and a config error exiting 2 with the key named.
2. `analyzer --help` and `analyzer <command> --help` work for each command (show one).
3. `analyzer generate --project Sample --version v1 --wait` with a worker running locally exits 0 and prints the parse summary line.
4. `mypy analyzer` passes.
