# AGENTS.md

Instructions for the AI agent that builds and maintains this repository. Read this file whole before any
task; it wins over habit and over any other file.

## The project

A command-line tool that reads a C++ code base and writes two ASPICE documents for each component, as
Word files:

- **SWE.3 Software Detailed Design**: interface tables, one flowchart per function, descriptions.
- **SWE.4 Software Unit Test Specification**: one test specification per published function, its steps
  read out of the function's flowchart.

A web app comes later, in its own tasks.

**The code decides the structure; the LLM writes only words.** Ids, table rows, arrows, flowchart
shapes and test steps come from the code, every time the same. Descriptions and flowchart box labels
come from the LLM. A text the checks refuse falls back to what the code gives, and never blocks a run.

## How work is given

- Each task is a file `prompts/NN-<name>.md`, done in number order. A prompt is committed before the
  work it drives.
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
CHECKS: ruff ok|fail|missing, mypy ok|fail|missing
PROBLEM: <the first error, one line, or none>
FILES: <how many created>, <how many changed>
```

## Commands

```
python -m pip install -r requirements.txt     # once
npm install                                    # once; on a closed network: PUPPETEER_SKIP_DOWNLOAD=1
python -m analyzer generate --source samples/SampleCppProject --config samples/sample.config.json --out out --no-llm
python -m pytest -q                            # every test
ruff check . && ruff format --check . && mypy  # lint, format, types
```

There is no install step: the tool runs from the repository folder with `python -m analyzer`. The commands
above work once the tasks that build them are done. Where `ruff` or `mypy` is not installed, say
`missing` in the report and go on: CI runs them.

## Layout

| Path | Holds |
|---|---|
| `analyzer/` | The package: `config/`, `parse/`, `flowchart/`, `views/`, `export/`, `llm/`, `cli/` |
| `tests/unit/`, `tests/e2e/` | Unit tests; end-to-end tests on the sample, against golden files |
| `samples/` | The sample C++ project and its config: the only code this repository ever holds |
| `tools/` | Benchmark, test report, demo, golden-file update |
| `deploy/` | The Docker image |
| `docs/` | Test plan, datasets, impact, and the saved results |
| `prompts/` | The tasks, one file each |

## Rules

**Stack.** Python 3.12 or newer, with only the packages in `requirements.txt`; Node.js with only the
packages in `package.json`. A new package, tool or service needs the user's yes. Prefer what is already
here, even when something newer exists.

**Code.**
- Type hints everywhere; `mypy --strict` and `ruff` (line length 110) pass.
- Small modules with one job each; dataclasses for data; no global state.
- Determinism: the same code and config give the same documents, byte for byte apart from Word's own
  timestamps. Sort what comes out of a set or a dict before it is written.
- Errors name the file, the key or the function they are about, and say what to do.

**Tests.**
- Every change comes with its tests. A fixed bug gets the test that would have caught it.
- Tests need no network, no LLM server, no database server and no target code: the LLM is the stand-in
  (`ANALYZER_LLM_PROVIDER=standin`) and the code is the sample.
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
- Target code is never committed, copied into tests or sent anywhere but the configured LLM server.
  `docs/DATASETS.md` describes what was used.

**Docs.** The README says how to use, extend and deploy, with the architecture and one function traced
from input to output. `docs/TEST_PLAN.md` lists what must hold and the tests that check it. Numbers in
the docs come from a run, never from an estimate.

## Commits

- Small, one change each: `type(scope): what changed`, in plain words. Types: `feat`, `fix`, `test`,
  `docs`, `build`, `ci`, `chore`.
- The body, when there is one, says why.
- Never commit `.env`, output folders, caches or anything under `node_modules/`.

## Done

A task is done when its prompt's "Done when" holds, every test passes, lint, format and types pass (or
are missing on this machine), and the docs it touches say what the code now does. A test from an earlier
task that now fails means the task is not done.
