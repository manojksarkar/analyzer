# 5.1 Git repositories

**Release:** R5 · **Depends on:** 0.7 · **Covers:** I-01 (rest) · **Estimate:** 4 days

## Goal
Projects whose code comes from a Git remote (including Bitbucket), cloned and checked out per version,
with tokens that never appear in a URL, a log or a process list, and git commands that can never hang.

## Context — read first
- `analyzer/repos/local.py`, `analyzer/projects.py`, `analyzer/config/models.py` (`repositories`, `paths`)
- `OLD_REPO/docs/design/BITBUCKET_SUPPORT.md`, `OLD_REPO/engine/incremental/clone.py` (`git_auth`)
- `OLD_REPO/project-context/history/11-2026-09-29e.md` entries 2026-10-04d and 2026-10-04f (token in URL; git hangs)

## Files
- create `analyzer/repos/git.py`, `analyzer/repos/urls.py`; migration `0008_project_remote.py`
- create `tests/unit/test_git_repos.py`

## Steps
1. `run_git(args, cwd, token: str | None, timeout_s: int) -> CompletedProcess`: env sets `GIT_TERMINAL_PROMPT=0`,
   `GIT_ASKPASS` to an empty script, and passes the token as an HTTP header via `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0=http.extraHeader`/
   `GIT_CONFIG_VALUE_0=Authorization: Bearer <token>` (Bitbucket server: `Authorization: Bearer`; Bitbucket cloud app passwords:
   `Basic` of `x-token-auth:<token>`). On timeout kill the whole process tree. Output scrubbed of the token before logging.
2. `urls.py`: `clone_url(user_input: str) -> str` turns a Bitbucket or GitHub page address into its clone URL; refuses URLs
   with embedded credentials (`https://user:pass@`).
3. Clone once per project into `paths.workspaces/<project_id>/repo` (`--filter=blob:none`); per run, `git worktree add` at the
   version's commit into a run folder; remove the worktree after the run.
4. `list_branches`, `resolve_commit(branch)`; tokens stored encrypted with the server's secret key (Fernet; add `cryptography`).

## Do not
- put a token in a URL, an argument list or a remote's config.

## Passing criteria
1. `pytest tests/unit/test_git_repos.py -q` passes, using a local bare repository and a tiny HTTP git server fixture (or `git daemon`): clone, branch list, worktree at a commit;
   a hanging command (a fake `git` that sleeps) is killed at the timeout; a captured log contains no token; a URL with credentials is refused.
2. `ps`-style check: a test reads the spawned process's command line and asserts it does not contain the token.
3. `mypy analyzer` passes.
