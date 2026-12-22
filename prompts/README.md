# Tasks

One prompt per task, given to Code mate one at a time: `Read AGENTS.md, then do <this folder>\prompts\<file>`
(task 00: `Read <this folder>\prompts\00-setup.md and do it`). After each, type its 5-line report back; the
status here is updated and the next prompts are added.

Status: **next** (give this one now) · given · done · failed (a fix prompt follows) · not written yet.

| # | Task | File | Status |
|---|---|---|---|
| 00 | Setup: `git init`, copy `AGENTS.md` in, commit | [00-setup.md](00-setup.md) | **next** |
| 01 | Project skeleton: `python -m analyzer`, lint, types, tests, CI | [01-skeleton.md](01-skeleton.md) | after 00 |
| 02 | Settings: environment and JSONC | [02-config.md](02-config.md) | after 01 |
| 03 | Sample project and the `config` command | [03-sample-and-cli.md](03-sample-and-cli.md) | after 02 |
| 04 | Parse: components, units, functions, globals | [04-parse-declarations.md](04-parse-declarations.md) | after 03 |
| 05 | Parse: calls, global reads and writes, writes through parameters and members | | not written yet |
| 06 | Derive: publication, direction, interface ids, names; the golden model | | not written yet |
| 07 | Flowcharts from the control flow | | not written yet |
| 08 | SWE.3 Word files and flowchart pictures | | not written yet |
| 09 | Data range | | not written yet |
| 10 | LLM client: providers, stand-in, cache, stats | | not written yet |
| 11 | LLM texts: descriptions and labels, with guardrails | | not written yet |
| 12 | SWE.4 Word files | | not written yet |
| 13 | Run record and benchmark | | not written yet |
| 14 | Docs: README, test plan, datasets, impact | | not written yet |
| 15 | Demo and Docker | | not written yet |
| 16+ | Web app, one stage per task | | not written yet |
| check | Check the repository on this machine | [check.md](check.md) | whenever something looks wrong |
