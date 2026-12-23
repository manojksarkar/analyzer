# 03 Sample project and the `config` command

Read `AGENTS.md` first.

## Goal

The test project every later task is checked on, and the first command of the tool.

## Build

- `samples/`, in the folder this prompt is in (one level up from `prompts/`): copy it into the
  repository as it is. It holds:
  - `SampleCppProject/`: a small C++ code base made as a test fixture. Every case the tool must handle
    appears in it at least once: overloads, one name in two namespaces, `#if` regions, virtual calls,
    calls through function pointers, writes through pointer parameters, loops, `switch` with
    fall-through, early returns, headers that do not compile alone.
  - `sample.config.json`: its document settings: one layer `Layer1` with six groups and eleven
    components, and clang arguments for an Arm bare-metal target.
  - `README.md`: what each folder tests.

  Do not change a file under `samples/`; later tasks count on it exactly as it is.
- `analyzer/cli/main.py`:
  - A global option `--env-file PATH`: `KEY=VALUE` lines whose values win over the process environment.
    A missing env file is a `ConfigError`.
  - Subcommands are required. The first one: `config --config FILE` loads the settings (environment plus
    the project's config file) and prints the banner.
  - A `ConfigError` from any command prints `error: <the error>` to stderr and exits 2.
  - Keep `main` short: parse the arguments, call one handler per command, map errors to exit codes. A
    helper `environment(env_file) -> dict[str, str]` gives the process environment with the env file on
    top; later tasks reuse it.
- `AGENTS.md`: under `## Commands`, add
  `python -m analyzer config --config samples/sample.config.json   # the settings, no secret shown`;
  under `## Layout`, add `samples/` (the sample C++ project and its config: the only C++ code this
  repository holds).

## Tests

- `tests/unit/test_sample_config.py`: the sample config loads and has the one layer `Layer1`; every
  component folder it names exists under `samples/SampleCppProject/Layer1/`.
- `tests/unit/test_cli.py`, added to task 01's tests:
  - `config --config samples/sample.config.json` exits 0 and prints the `layer Layer1:` line with
    `groups=6 components=11`.
  - A value from `--env-file` reaches the settings (the banner shows its model name).
  - A bad setting exits 2 and the error names the key.
  - A missing env file exits 2.
  - Bad usage exits 2: no command; `config` without `--config`.

## Done when

- `python -m analyzer config --config samples/sample.config.json` prints five lines, the last
  `layer Layer1: path=Layer1 groups=6 components=11`, and no secret.
- `python -m pytest -q` passes; the checks pass, or are missing.

## Commit

Two commits: `test: sample C++ project and its config`, then
`feat(cli): the config command, env file and exit codes`.

## Report

End with these five lines and nothing more (a check not installed here is `missing`):

```
TASK 03: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```
