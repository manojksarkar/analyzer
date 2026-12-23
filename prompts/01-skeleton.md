# 01 Project skeleton

Read `AGENTS.md` first.

## Goal

An empty Python project that runs as `python -m analyzer` from the repository folder, with lint, type
check and tests, and a CI workflow that runs them on every push.

## Build

- `requirements.txt`, one package per line with a short comment saying what it is for:
  - `libclang>=17.0.6`: reads the C++ code. 17 is the lowest version: older ones lack
    `clang_getCursorBinaryOperatorKind`, which task 05 needs.
  - `python-docx>=1.0`: writes the Word files.
  - `Pillow>=11.0`: cuts tall flowchart pictures into page-sized parts.
  - `pydantic>=2.9`: checks the settings.
  - `pytest>=8.0`: the tests.
  - A comment at the top: Python 3.12 or newer; nothing is installed from this folder; ruff and mypy are
    only for the checks.
- `pyproject.toml` with tool settings only (no build system, no project table):
  - ruff: line length 110, target `py312`, exclude `samples`; lint rules `E F I B UP SIM PL`, ignore
    `PLR2004`.
  - mypy: `strict = true`, `python_version = "3.12"`, `packages = ["analyzer"]`, plugin `pydantic.mypy`,
    and `ignore_missing_imports` for `clang.*`.
  - pytest: `testpaths = ["tests"]`, `pythonpath = ["."]`, `addopts = "-ra"`.
- `.gitignore`: Python caches, `.venv/`, `.env` and `.env.*` (but not `.env.example`), `out/`, `cache/`,
  `*.docx` (but not under `samples/`), `node_modules/`.
- `.gitattributes`: `* text=auto eol=lf`, `*.docx binary`, `*.png binary`.
- `.editorconfig`: UTF-8, LF, final newline, 4 spaces; 2 spaces for JSON, YAML and Markdown.
- `analyzer/__init__.py`: a one-line docstring saying what the tool does, and `__version__ = "0.1.0"`.
  An empty `analyzer/py.typed`.
- `analyzer/__main__.py`: calls `analyzer.cli.main.main()` and exits with its return value.
- `analyzer/cli/__init__.py` and `analyzer/cli/main.py`: `main(argv: Sequence[str] | None = None) -> int`
  with argparse, program name `analyzer`. `--version` prints `analyzer 0.1.0`. Exit codes: 0 success,
  1 the operation failed, 2 bad usage or a bad setting; name them as constants.
- `.github/workflows/ci.yml`: on push and pull request; `ubuntu-latest`; Python 3.12 with pip cache;
  install `pip install -r requirements.txt ruff mypy`; then four steps: `ruff check .`,
  `ruff format --check .`, `mypy`, `pytest -q`.
- `AGENTS.md`: add the two sections it asks for.
  - `## Commands`, a code block:
    ```
    python -m pip install -r requirements.txt     # once
    python -m analyzer --version
    python -m pytest -q                            # every test
    ruff check . && ruff format --check . && mypy  # lint, format, types
    ```
    and below it: there is no install step, the tool runs from the repository folder with
    `python -m analyzer`; where `ruff` or `mypy` is not installed, CI runs them.
  - `## Layout`, a table `Path | Holds`: `analyzer/` the tool's code, `analyzer/cli/` the command line,
    `tests/unit/` unit tests, `.github/workflows/` CI.

## Tests

- `tests/unit/test_smoke.py`: `analyzer.__version__` has three dot-separated parts.
- `tests/unit/test_cli.py`: `--version` prints `analyzer 0.1.0` and exits 0; an unknown option exits 2.

## Done when

- `python -m analyzer --version` prints `analyzer 0.1.0`.
- `python -m pytest -q` passes.
- `ruff check .`, `ruff format --check .` and `mypy` pass, or are missing.

## Commit

`chore: project skeleton with lint, type check, tests and CI`

## Report

End with these five lines and nothing more (a check not installed here is `missing`):

```
TASK 01: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```
