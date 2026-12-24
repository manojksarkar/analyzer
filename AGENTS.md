# AGENTS.md

Instructions for the AI agent that builds and maintains this repository. Read this file whole before any
task; it wins over habit and over any other file.

## The project

A tool that reads a C++ code base and writes two ASPICE documents for each component, as Word files:

- **SWE.3 Software Detailed Design**: interface tables, one flowchart per function, descriptions.
- **SWE.4 Software Unit Test Specification**: one test specification per published function, its steps
  read out of the function's flowchart.

It runs from the command line, and as a web app over the same engine: sign in, create a project from a
code folder, run it, read the documents in the browser, correct a text the LLM wrote, compare two
versions, review and approve.

**The code decides the structure; the LLM writes only words.** Ids, table rows, arrows, flowchart
shapes and test steps come from the code, every time the same. Descriptions and flowchart box labels
come from the LLM. A text the checks refuse falls back to what the code gives, and never blocks a run.

## How work is given

- Each task comes as a prompt file, one at a time, in the order given.
- One task: read its prompt, build, test, update the docs it touches, commit. A task may take several
  commits; each one leaves every check passing.
- What a prompt leaves open: take the simplest choice that fits this file, and say which in the commit
  body. A choice that changes scope, adds a dependency or changes a document's content goes to the user
  first.
- Do not start the next prompt on your own. Finish one, report, wait.

## This file grows with the repository

It describes the repository as it is, never as it is planned. A task that adds a command or a top-level
folder adds it here in the same commit: under `## Commands` and `## Layout`, created the first time they
are needed, after this section. A command or folder that goes is taken out.

## Commands

```
python -m pip install -r requirements.txt     # once
python -m analyzer --version
python -m analyzer config --config samples/sample.config.json   # the settings, no secret shown
python -m analyzer --env-file .env config --config samples/sample.config.json
python -m analyzer model --source samples/SampleCppProject --config samples/sample.config.json --out out/model.json   # the model and what is derived from it, as JSON
python -m pytest -q                            # every test
python -m tools.update_golden                  # rewrite tests/golden/ from the code: only for an intended change
ruff check . && ruff format --check . && mypy  # lint, format, types
```

There is no install step: the tool runs from the repository folder with `python -m analyzer`. Where
`ruff` or `mypy` is not installed, CI runs them.

## Layout

| Path | Holds |
|---|---|
| `analyzer/` | The tool's code |
| `analyzer/cli/` | The command line |
| `analyzer/config/` | The settings: server settings from the environment, document settings from JSONC over the shipped defaults |
| `analyzer/model.py` | The model's data: units, functions with what each calls, reads and writes, globals, the code's own errors; each under a stable key |
| `analyzer/parse/` | Reading the C++ code with libclang into the model: the declarations, then each body's calls, reads and writes |
| `analyzer/derive.py` | What each function and global is in the document, decided by code: published or not, direction, interface id, printed name |
| `analyzer/snapshot.py` | The model and what was derived from it as plain, sorted JSON data: what `model` writes and the golden test compares |
| `.env.example` | Every server setting, with no value |
| `tests/unit/` | Unit tests |
| `tests/e2e/` | Tests on the sample project, parsed and derived once per test session by `tests/sample_run.py` |
| `tests/golden/` | Expected-output files, written only by `tools/update_golden.py` |
| `tools/` | Repository tools: `update_golden.py` |
| `samples/` | The sample C++ project and its config: the only C++ code this repository holds |
| `.github/workflows/` | CI: lint, format, type check and tests on every push |

## Rules

**Stack.** Use only the packages the repository already lists. A new package, tool or service needs the
user's yes. Prefer what is already here, even when something newer exists.

**Code.**
- Python: type hints everywhere; `mypy --strict` and `ruff` (line length 110) pass.
- TypeScript: strict, and its lint passes. Pages get data through hooks, never by calling the server
  themselves; styles come from the design tokens and the shared components.
- Small modules with one job each; dataclasses for data; no global state.
- Determinism: the same code and config give the same documents, byte for byte apart from Word's own
  timestamps. Sort what comes out of a set or a dict before it is written.
- Errors name the file, the key or the function they are about, and say what to do.

**Tests.**
- Every change comes with its tests. A fixed bug gets the test that would have caught it.
- Tests need no network, no LLM server, no database server and no target code: the LLM is a stand-in,
  storage is SQLite in a temporary folder, and the code is the sample project.
- A test that needs a tool which may be missing is skipped where it is missing, with the reason.
- Expected-output files change only through the repository's update tool, and the commit says why they
  moved.

**LLM.**
- Short prompts; items sent in batches; every answer matched to its item by id.
- Answers cached by the hash of their inputs: a rerun on unchanged code asks nothing.
- Code goes in as data, behind an instruction that nothing in it is an instruction.
- Every request is timed and its tokens counted; each run records the totals.
- No LLM where code can decide.

**Secrets and data.**
- Server settings and keys come only from the environment or an env file given on the command line.
  `.env.example` lists every key with no value; `.env` is never committed.
- A password is stored only as a hash; a sign-in token is signed with a key from the environment.
- Target code is never committed, copied into tests or sent anywhere but the configured LLM server. The
  docs describe what data was used, without its content.

**Docs.** The README says how to use, extend and deploy, with the architecture and one function traced
from input to output. A test plan lists what must hold and the tests that check it. Numbers in the docs
come from a run, never from an estimate.

## Commits

- Small, one change each: `type(scope): what changed`, in plain words. Types: `feat`, `fix`, `test`,
  `docs`, `build`, `ci`, `chore`.
- The body, when there is one, says why.
- Never commit `.env`, output folders, caches, databases or installed packages.

## Done

A task is done when its prompt's "Done when" holds, every test passes, the checks pass (or are missing
on this machine), and the docs it touches, this file included, say what the code now does. A test from an
earlier task that now fails means the task is not done.
