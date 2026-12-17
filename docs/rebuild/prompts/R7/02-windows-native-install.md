# 7.2 Windows native install

**Release:** R7 · **Depends on:** 7.1 · **Covers:** O-04 · **Estimate:** 3 days

## Goal
For sites that cannot run containers: install and run the application natively on Windows, with one
command to start everything.

## Context — read first
- `OLD_REPO/docs/SETUP.md`, `OLD_REPO/project-context/RISKS_DECISIONS_LESSONS.md` section 18 (Windows console encoding, shell quirks)
- `deploy/*`, `analyzer/cli/main.py`

## Files
- create `deploy/windows/install.ps1`, `deploy/windows/start-app.ps1`, `deploy/windows/README.md`
- add `analyzer start-app` (starts API, broker, workers; stops them together) in `analyzer/cli/main.py`

## Steps
1. `install.ps1` (Windows PowerShell 5.1 compatible): checks Python 3.12, Node 22, LLVM (libclang path), Graphviz, Chrome,
   PostgreSQL connectivity; creates a venv; installs from wheels in a folder (offline-capable); builds or copies the web app; runs setup.
2. `analyzer start-app`: starts the processes, writes their PIDs, forwards Ctrl+C to all, and on start kills leftovers from a
   previous crash (by PID file). Console output is ASCII only and UTF-8 safe.
3. All paths in config accept `/` or `\\`.

## Do not
- require administrator rights except for installing prerequisites the README lists.

## Passing criteria
1. On Windows, `install.ps1` then `analyzer start-app` serves the sign-in page and `pytest tests/e2e -q` passes (report the Windows version used).
2. Ctrl+C stops all processes (check with `Get-Process`).
3. A path with backslashes in `config.local.json` works (test on Windows).
