# Tasks

One file per task, done in order. Each says what to build, how to test it and when it is done.
Read `AGENTS.md` before any of them.

| # | Task | Builds |
|---|---|---|
| 01 | [Project skeleton](01-skeleton.md) | `python -m analyzer`, lint, types, tests, CI |
| 02 | [Settings](02-config.md) | Server settings from the environment, document settings from JSONC |
| 03 | [Sample project and the `config` command](03-sample-and-cli.md) | The test project; the first command |
| 04 | [Parse: declarations](04-parse-declarations.md) | Components, units, functions and globals from libclang |
| 05 | Parse: what a body does | Calls, global reads and writes, writes through parameters and members |
| 06 | Derive | Publication, direction, interface ids, printed names; the golden model |
| 07 | Flowcharts | One flowchart per function, from its control flow |
| 08 | SWE.3 Word files | Interface tables, flowchart pictures, the document |
| 09 | Data range | Ranges from the target's type sizes and the layer's data dictionary |
| 10 | LLM client | Providers, stand-in, cache, token and time stats |
| 11 | LLM texts | Descriptions and flowchart labels, with guardrails |
| 12 | SWE.4 Word files | Test specifications from the flowcharts |
| 13 | Run record and benchmark | `run.json`, benchmark, test report |
| 14 | Docs | README, test plan, datasets, impact |
| 15 | Demo and Docker | Demo script, image, CI job for the image |
| 16+ | Web app | One task per stage |
