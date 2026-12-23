# C++ Codebase Analyzer

C++ source → a model of every function, global and type, stored in a database (PostgreSQL, or
SQLite locally) → ASPICE documents per component: **SWE.3 Software Detailed Design** and **SWE.4 Unit
Test Specification** (DOCX).

## Quick start

Installation, dependencies (what to install: [SETUP §1](docs/SETUP.md#1-what-you-need)), configuration
and every command: **[docs/SETUP.md](docs/SETUP.md)**. In short:

```
python -m pip install -r requirements.txt
npm install
cd web-app
npm install
cd ..
python analyzer.py setup
python analyzer.py doctor
```

Then either the web app — `start-app` (Windows) or `python tools/start_app.py`, which checks for old
servers and stale code, then starts the API and [web-app/](web-app/) — or the command line,
[docs/CLI_COMMANDS.md](docs/CLI_COMMANDS.md).

Config, one file per kind of setting: [engine/config/config.defaults.json](engine/config/config.defaults.json)
is how documents are made; `engine/config/config.local.json` is this server — its database, LLM
server and LLVM install (template [config.local.json.example](engine/config/config.local.json.example)).

## Web UI

The web client is [web-app/](web-app/) (React + Vite) talking to the FastAPI backend in
[api/](api/), which runs the real pipeline. (The legacy Streamlit `ui/` was removed when the web app
landed.)

## Documentation

Deep engineering context (agent-facing, start here): **[PROJECT_CONTEXT.md](PROJECT_CONTEXT.md)** — the index into
[project-context/](project-context/) (topic files and the dated history).

- **Install and run** — [SETUP.md](docs/SETUP.md) (dependencies, config, database, web app, tests) · [CLI_COMMANDS.md](docs/CLI_COMMANDS.md) (every `analyzer.py` command)
- **Architecture** — [DESIGN.md](docs/design/DESIGN.md) (model format, config, logic flow, DOCX export) · [review & update](docs/design/REVIEW_UPDATE_DESIGN.md) · [review & update — merge handover](docs/design/REVIEW_UPDATE_HANDOVER.md) · [review & approval](docs/design/REVIEW_APPROVE_DESIGN.md) · [Word file updates after corrections](docs/design/WORD_FILE_UPDATES.md) (approved) · [fast Word-file updates](docs/design/FAST_WORD_FILE_UPDATES.md) (built) · [Bitbucket repositories](docs/design/BITBUCKET_SUPPORT.md) (built) · [live logs](docs/design/LIVE_LOGS_DESIGN.md) · [pipeline speed](docs/design/PIPELINE_SPEED_PLAN.md) (measured; prototypes on `perf/pipeline-speed`)
- **Database** — [DB_SCHEMA.md](docs/design/DB_SCHEMA.md) (ER diagrams + debugging query cookbook) · [zoomable viewer](docs/design/schema-atlas.html) (offline HTML, pan/zoom diagrams)
- **Planning** (leadership) — [ROADMAP](docs/planning/ROADMAP.md) · [doc-gen method](docs/planning/DOC_GENERATION_PLAYBOOK.md) · plans: [SWE.2](docs/planning/SWE2_PLAN.md) / [SYS.2](docs/planning/SYS2_PLAN.md) · [backlog](docs/BACKLOG.md) (every open item)
- **Specs** (engineering, per doc-type) — [UT export](docs/spec/UT_EXPORT_SPEC.md) · [test inventory](docs/spec/TEST_INVENTORY.md) · [review triage](docs/spec/REVIEW_TRIAGE_SPEC.md) · [review & update](docs/spec/REVIEW_UPDATE_SPEC.md) · [review & update API](docs/spec/REVIEW_UPDATE_API_SPEC.md) · [review & approval API](docs/spec/REVIEW_APPROVE_API_SPEC.md) · [live logs](docs/spec/LIVE_LOGS_SPEC.md) · [review & update requirements](docs/REVIEW_UPDATE_REQUIREMENTS.md) (plain English, for sign-off)
- **Wikis** (the rules each document section follows, numbered for review) — [SWE3_WIKI](docs/spec/SWE3_WIKI.md) · [SWE4_WIKI](docs/spec/SWE4_WIKI.md)
- **Reviews** — [issue list](docs/review/issue_list.csv) (every review issue, the review tool's input) · [fix plan](docs/review/FIX_PLAN.md) (how each issue is fixed, by Issue ID) · [flowchart fixes](docs/review/flowchart-fix-examples.html) (before and after, issues 10–12) · [rule decisions](docs/review/RULE_DECISIONS.md) (the items for the final meetings with the review team) · [V6 status](docs/review/SWE3_V4_V5_issue_status_V6.xlsx) (the status sent with V6)
- **Production redesign** (POC→production studies) — [01 tech](docs/production-redesign/01-technology-selection-study.md) · [02 database](docs/production-redesign/02-database-design-study.md) · [03 incremental](docs/production-redesign/03-incremental-changes-design.md) · [04 impl](docs/production-redesign/04-incremental-changes-implementation.md) · [05 API spec](docs/production-redesign/05-incremental-api-spec.md) · [06 runbook](docs/production-redesign/06-end-to-end-runbook.md) · [07 PG migration](docs/production-redesign/07-postgresql-migration-plan.md) · [08 storage seam](docs/production-redesign/08-storage-seam-version-identity.md) · [09 post-migration plan](docs/production-redesign/09-post-migration-consolidation-plan.md) · [10 DB-native pipeline](docs/production-redesign/10-db-native-pipeline.md)
- **Subsystems** — [api/](api/README.md) · [web-app/](web-app/README.md) · [flowchart engine](engine/flowchart/README.md)
- **Tools** — [doccheck](tools/doccheck/README.md) (compare two generated documents by content) · [import-output-project](tools/import-output-project/README.md)
- **Agent roles** (`.claude/skills/`) — `docs-maintainer` · `ui-dev`
