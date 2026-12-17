# 7.7 Guides

**Release:** R7 · **Depends on:** 7.1, 7.2 · **Covers:** O-10 · **Estimate:** 4 days

## Goal
Four short guides that let each kind of user succeed without help: install, CLI, admin, reviewer.

## Context — read first
- `deploy/**/README.md`, `analyzer/cli/main.py` (`--help` texts), the web app
- `OLD_REPO/docs/CLI_COMMANDS.md`, `OLD_REPO/docs/SETUP.md` (structure to learn from; do not copy outdated content)

## Files
- create `docs/guides/INSTALL.md`, `CLI.md`, `ADMIN.md`, `REVIEWER.md`; link them from `README.md`
- create `tests/unit/test_guides.py`

## Steps
1. Each guide leads with the shortest path to success, then reference. Every command shown is copy-pasteable and was run by you.
2. CLI.md covers every command and option; a test compares its command list with the parser's.
3. REVIEWER.md walks edit mode, text and code, review sheets, Update files and approval, with screenshots taken from staging.

## Do not
- document a feature that does not exist.

## Passing criteria
1. `pytest tests/unit/test_guides.py -q` passes: every CLI command and option appears in CLI.md, and every relative link in the guides resolves.
2. A colleague (or a fresh agent session given only INSTALL.md) installs and runs the sample; report the outcome and any step that needed help.
