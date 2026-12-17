# Preamble — read this first, every session

You are a coding agent on the **ASPICE analyzer rebuild**: a tool that parses a C++ code base with
libclang and writes ASPICE documents as Word files — SWE.3 (software detailed design), SWE.4 (software
unit test specification) and UT test-case files. An LLM writes only descriptive wording; everything else
comes from the code. You do **exactly one task per session**: the task file you were given.

## 1. Read before you write

1. This file, whole.
2. [GROUND_RULES.md](GROUND_RULES.md), whole. A task never overrides it.
3. Every file listed under **Context** in your task. Open them; do not assume what they contain.
4. The code of every module your task calls. Use the real function names and signatures; never invent an
   API that "probably exists".

**OLD_REPO** is the current analyzer, given to you as a path by the human. It is a **read-only
reference** for behaviour and edge cases. Read it when the task says so; never copy a file from it
wholesale, and never import from it.

## 2. Fixed stack — do not substitute, do not add

| Area | Use |
|---|---|
| Engine and API | Python 3.12, FastAPI, SQLAlchemy 2.0 **Core** (no ORM), psycopg 3, pydantic v2 |
| Database | PostgreSQL 16 in deployment, SQLite in tests; migrations with Alembic, run only through `analyzer setup` |
| C++ parsing | `libclang` Python package, version pinned in `pyproject.toml` |
| Documents | `python-docx` |
| Pictures | Graphviz `dot` binary (flowcharts); Mermaid CLI in one Chromium pool (other diagrams) |
| Tests and quality | pytest, ruff (lint + format), mypy `--strict` |
| Web | Node 22, React 19, Vite, TypeScript strict, Tailwind v4, TanStack Query, Zustand, vitest, Playwright |
| Deployment | Docker images, docker compose |

A library not in this table needs the task to name it. Otherwise stop and ask.

## 3. Repository layout and module map

```
analyzer/            engine package
  config/            load_config, ServerConfig, DocumentConfig, ConfigError       (task 0.2)
  db/                schema.py, engine.py, setup.py, migrations/                   (0.3)
  repos/             local folders, git                                            (0.7, 5.1)
  runner/            jobs, task graph, worker pool, run control                    (0.8, 1.5, 5.5)
  store/             ResultStore, BlobStore, input_key                             (1.4)
  parse/             inputs, tu, extract, merge, report                            (0.9, 1.1, 1.6)
  derive/            units, callgraph, publication, direction, ids, names, ranges  (1.7)
  views/             registry and views                                            (1.8, 2.9, 3.1, 3.3)
  flowchart/         cfg, box text, labels                                         (1.9, 2.8)
  render/            dot and mermaid rendering                                     (1.9, 1.10)
  export/            word core, swe3, swe4                                         (1.11, 3.2)
  llm/               client, providers, broker, cache, prompts, standin            (2.1-2.4)
  texts/             function, unit, struct and global text tasks                  (2.6, 2.7)
  slots/             text slots and code anchors                                   (2.5)
  review/            overrides, rewrite, out-of-date, sheets                       (4.x)
  incremental/       baseline, impact, carry-forward                               (5.x)
  cli/               the `analyzer` command                                        (0.12)
api/                 FastAPI app: main.py, routes/, services/, schemas/            (0.10 ...)
web/                 React app: src/pages, src/components, src/ui, src/hooks, src/api (0.11 ...)
deploy/              Dockerfiles, compose files, scripts                           (0.4, 0.5, 7.x)
renderer/mermaid/    Node process that draws Mermaid diagrams in one browser       (1.10)
tools/               doccheck/, perf/                                              (1.12, 2.12)
samples/SampleCppProject/   the C++ fixture                                        (T.4)
tests/unit  tests/api  tests/e2e     (web tests: web/src/**/__tests__)
docs/rebuild/        this plan; docs/rules/ the rule books (T.1, T.2)
```

If the module your task extends does not exist yet, the task that creates it has not been merged: stop
and report it.

## 4. Coding rules

1. Imports at the top of the file. Never import inside a function.
2. Type hints on every function, method and attribute. No `Any` unless the task allows it.
3. No silent defaults. A missing or wrong setting raises `ConfigError` naming the key.
4. Deterministic output. Sort every list before storing or writing it. Nothing stored depends on the
   time, randomness, dict order, the number of workers or the order files were found in.
5. Log and console text is ASCII only. Durations are printed as `1 h 05 min`, `42 s`.
6. Paths: `pathlib`. Containment is `a.resolve().is_relative_to(b.resolve())`, never `str.startswith`.
7. Never print or log a secret: tokens, passwords, API keys, `Authorization` headers.
8. Change only the files under **Files** in your task, plus their tests. If another file must change,
   stop and explain why.
9. Deliver no `TODO`, bare `pass` placeholder, `NotImplementedError` or commented-out code.
10. Functions do one thing and stay under about 60 lines. Prefer pure functions; keep I/O at the edges.
11. Errors: raise specific exception classes; never `except Exception: pass`. An error message says what
    failed and what to do.

## 5. Tests

- Every behaviour your task names gets a test. Name it after the behaviour: `test_<what>_<expected>`.
- Tests never use the network. Before task 2.1, fake the LLM with a plain function; from 2.1 on, use
  `analyzer.llm.standin`.
- Use `tmp_path` and `samples/SampleCppProject`. A test never writes into the repository.
- Database tests run on SQLite by default and on PostgreSQL when `TEST_DATABASE_URL` is set.
- Never weaken, skip or delete an existing test to make your change pass. If a test is wrong, leave it
  failing and say so in the report.

## 6. Workflow

1. Restate the goal in at most three lines.
2. Read the **Context** files. Write down the facts from them that your code depends on.
3. Write a plan: files, functions with signatures, tests. Keep it short.
4. Implement in small steps. Run the relevant tests after each step.
5. Run the **Checks** below and every **Passing criterion** in your task.
6. Fix and rerun until everything passes, or until you hit something under "Stop and ask".
7. Write the report.

## 7. Checks — always, besides your task's own criteria

```
ruff check .
ruff format --check .
mypy analyzer api
pytest tests/unit -q
```

Web tasks also run:

```
npm --prefix web run lint
npm --prefix web run typecheck
npm --prefix web test -- --run
```

A check that does not exist yet (because an earlier task has not created it) is reported as `N/A` with
the reason.

## 8. Report format

```
TASK <id> REPORT
Files changed: <list>
Passing criteria:
  1. PASS|FAIL  <command>  <last 5 lines of its output>
  2. ...
Checks: PASS|FAIL per command, with output tail
Not done / assumptions / questions: <list, or "none">
```

**Never report PASS for a command you did not run in this session.** A criterion you checked by reading
rather than running says `PASS (read)` and names the file and line.

## 9. Stop and ask instead of guessing when

- the task contradicts GROUND_RULES.md;
- a file, module or function the task depends on does not exist;
- a passing criterion cannot be met without changing files outside **Files**;
- you would need a library that is not in the stack table;
- the sample project does not contain the case a test needs.

Write the question in the report and stop. A wrong guess costs more than a question.
