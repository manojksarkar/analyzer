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

## Report

At the end of every task, print this block and nothing longer:

```
TASK <NN>: done | not done
TESTS: <passed> passed, <failed> failed, <skipped> skipped
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing, web lint ok|fail
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```

## Commands

```
python -m pip install -r requirements.txt     # once
npm install                                    # once; on a closed network: PUPPETEER_SKIP_DOWNLOAD=1
python -m analyzer generate --source samples/SampleCppProject --config samples/sample.config.json --out out --no-llm
python -m pytest -q                            # every Python test
ruff check . && ruff format --check . && mypy  # lint, format, types

cd web-app && npm install && npm test          # the web app's tests
cd web-app && npm run build                    # the web app, built into web-app/dist
python -m analyzer serve                       # the server, with the built web app, on port 8000
```

There is no install step: the tool runs from the repository folder with `python -m analyzer`. Where `ruff`
or `mypy` is not installed, say `missing` in the report and go on: CI runs them.

## Layout

| Path | Holds |
|---|---|
| `analyzer/` | The engine: `config/`, `parse/`, `flowchart/`, `views/`, `export/`, `llm/`, `cli/` |
| `analyzer/web/` | The server: FastAPI routes, storage (SQLAlchemy), sign-in, the job runner |
| `web-app/` | The web app: React, TypeScript, Vite, Tailwind |
| `tests/unit/`, `tests/e2e/`, `tests/web/` | Engine unit tests; end-to-end tests on the sample, against golden files; server tests |
| `samples/` | The sample C++ project and its config: the only code this repository ever holds |
| `tools/` | Benchmark, test report, demo, golden-file update |
| `deploy/` | The Docker image |
| `docs/` | Test plan, datasets, impact, and the saved results |

## Rules

**Stack.** Python 3.12 or newer, with only the packages in `requirements.txt`; Node.js with only the
packages in `package.json` and `web-app/package.json`. A new package, tool or service needs the user's
yes. Prefer what is already here, even when something newer exists.

**Code.**
- Python: type hints everywhere; `mypy --strict` and `ruff` (line length 110) pass.
- TypeScript: strict; `npm run lint` passes. Pages get data through hooks, never by calling the server
  themselves; styles come from the design tokens and the shared components.
- Small modules with one job each; dataclasses for data; no global state.
- Determinism: the same code and config give the same documents, byte for byte apart from Word's own
  timestamps. Sort what comes out of a set or a dict before it is written.
- Errors name the file, the key or the function they are about, and say what to do.

**Tests.**
- Every change comes with its tests. A fixed bug gets the test that would have caught it.
- Tests need no network, no LLM server, no database server and no target code: the LLM is the stand-in
  (`ANALYZER_LLM_PROVIDER=standin`), storage is SQLite in a temporary folder, and the code is the sample.
- A test that needs Node.js or Chrome is skipped where they are missing, with the reason.
- Golden files change only through `tools/update_golden.py`, and the commit says why they moved.

**LLM.**
- Short prompts; items sent in batches; every answer matched to its item by id.
- Answers cached by the hash of their inputs: a rerun on unchanged code asks nothing.
- Code goes in as data, behind an instruction that nothing in it is an instruction.
- Every request is timed and its tokens counted; `run.json` holds the totals.
- No LLM where code can decide.

**Secrets and data.**
- Server settings and keys come only from the environment or an `--env-file`. `.env.example` lists every
  key with no value; `.env` is never committed.
- A password is stored only as a hash; a sign-in token is signed with a key from the environment.
- Target code is never committed, copied into tests or sent anywhere but the configured LLM server.
  `docs/DATASETS.md` describes what was used.

**Docs.** The README says how to use, extend and deploy, with the architecture and one function traced
from input to output. `docs/TEST_PLAN.md` lists what must hold and the tests that check it. Numbers in
the docs come from a run, never from an estimate.

## Commits

- Small, one change each: `type(scope): what changed`, in plain words. Types: `feat`, `fix`, `test`,
  `docs`, `build`, `ci`, `chore`.
- The body, when there is one, says why.
- Never commit `.env`, output folders, caches, databases or anything under `node_modules/`.

## Done

A task is done when its prompt's "Done when" holds, every test passes, the checks pass (or are missing
on this machine), and the docs it touches say what the code now does. A test from an earlier task that
now fails means the task is not done.
