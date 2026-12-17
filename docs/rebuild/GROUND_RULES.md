# Ground rules

Every task follows these. A task that seems to contradict one is wrong: stop and ask. Task T.3 adds the
worked examples of the identity rules; until it is merged, the rules below are complete but terse.

## Identity and names

| Rule | Detail |
|---|---|
| Layer-qualified ids | Group, component and unit ids carry their layer: group `Layer1.My Sample`, component `Layer1.Sample-Core`. Two layers may reuse every bare name; a bare name that matches more than one id is refused with the candidates. |
| Unit = file stem | `Foo.h` and `Foo.cpp` in one folder are one unit, `Foo`. |
| Function key | `<component id>|<unit>|<qualified name>(<parameter types>)`. Parameter types are always in the key; the printed name shows them only when the unit has two functions of that name. A name in two namespaces prints with its scope. |
| Each overload | has its own flowchart, its own SWE.4 spec and its own UT cases. |
| Interface ids | Numbered per unit: `.cpp` entries before `.h` entries, then by line. Unit and group segments keep digits (`Uart1` and `Uart2` never share a stem). Table rows sort by the id's trailing number. |
| Version ids | Scoped to their project. CLI: `<project>.<name>`; API: `ver` + 8 hex characters. |

## What the document says

| Rule | Detail |
|---|---|
| Publication | A function or global is published when something in **another unit** uses it. No `PUBLIC`/`PRIVATE`/`PROTECTED` macro and no C++ access specifier is read. |
| Direction | `In` when the function writes a global, writes through a pointer or reference parameter, or writes its own object's members; otherwise `Out`. A static member reached through an object (`this->s_x`, `obj.s_x`) is a global use. |
| What the LLM writes | Only wording: descriptions, input and output names, flowchart labels, call descriptions. Ids, rows, arrows, every flowchart's shape and every table come from the code. |
| Data ranges | From the layer's data dictionary, else measured by libclang. `NA` means unknown, never a guess. |
| The rule books | `docs/rules/SWE3_RULES.md` and `docs/rules/SWE4_RULES.md` (tasks T.1, T.2) are the contract for document content. |

## Text slots and code anchors

| Rule | Detail |
|---|---|
| Slot | Every LLM-written text is a slot: `slot_key`, `kind`, `llm_text`, `human_text`, `text` (what prints: `human_text` if set, else `llm_text`), `is_overridden`, `is_orphaned`, history. |
| Code anchor | Every slot stores the code it describes: `anchor_file` (repo-relative, `/` separators), `anchor_start_line`, `anchor_end_line` (1-based, inclusive), `anchor_code` (exact text of those lines at that version), `anchor_hash` (sha256 of `anchor_code`). |
| What each kind anchors to | function description: the function body; input/output names: the parameter list and global-access lines; struct or global description: its declaration; unit description: its files (first file's full range); flowchart label: its node's code; call description: the call expression. |
| Matching | A text is matched to its code by its item id, never by position in a list. A batched LLM answer returns each text with the id it was given. |
| Showing | Every screen, export and review sheet that shows a text can show its anchor's code beside it. |

## Storage, caching, configuration

| Rule | Detail |
|---|---|
| Storage | Model, view output, slots and run records live in the database, keyed by version id. Files hold only pictures and Word files, referenced from the database by content hash. |
| Cache key | Every derived result is stored under `input_key(...)`: sha256 of the canonical JSON of its inputs (code hash, callee text hashes, prompt version, model name, settings that change the output). A task whose key is stored is skipped. |
| Config | Two files. Server (`config.local.json`, gitignored): `db`, `auth`, `llm_server`, `llvm`, `arm_compiler`, `repositories`, `paths`, `workers`. Document (`config.defaults.json`, tracked): `clang`, `views`, `llm`, `docx`, `layers`. A project's own settings override the document file, never the server file. JSONC accepted. Validation is strict and names the failing key. No server setting is ever written into a project or version record. |
| One front door | One CLI, `analyzer`. The API starts jobs through the same runner. |

## Runtime targets

| Measure | Target |
|---|---|
| LLM calls per function, full run | at most 2 (Phase-2 texts about 1, flowchart labels about 0.5-1) |
| Full run, about 1,500 functions, 8 LLM calls in flight, about 5 s per answer | under 1 hour |
| Rerun with no code change | zero LLM calls |
| Correction to Word file | under 30 s |
