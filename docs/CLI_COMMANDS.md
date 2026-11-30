# Running the analyzer

There is one command. Everything below goes through it:

```
python analyzer.py <command>
```

```
python analyzer.py --help
```

```
python analyzer.py <command> --help
```

Start at the repo root (`analyzer/`). Every command on this page was run against this branch
before being written down.

There used to be four entry points — `tools/new_project.py`, `python -m incremental.generate`,
`python -m incremental.engine`, `engine/run.py` — and knowing which one a job wanted was
folklore. They are gone. The old ones now print a pointer here rather than quietly working, so
there is no second way to do anything.

---

## Quick reference

By job, in the order you meet them. `myproj` is your project id, `v1` / `v2` version names, `<sha>`
a full commit id. Each group links to its commands' sections below, the first time they appear, and
`--help` on any command lists all its options.

**Once, on a new server** — [`setup`](#setup) · [`doctor`, `check-llm`](#doctor-check-llm-check-datadict)
```
python analyzer.py setup        # create the database; after every pull, run it again: it upgrades
python analyzer.py doctor       # libclang, Node, the diagram tools, Chrome installed?
python analyzer.py check-llm    # does the LLM answer?
```

**Add people** — [`user`](#user)
```
python analyzer.py user add --email developer@company.com --name "Developer"   # prints a temporary password once
python analyzer.py user password --email developer@company.com                # a new temporary password
python analyzer.py user list
```

**Add a project** — [`check-datadict`](#doctor-check-llm-check-datadict) · [`onboard`](#onboard) · [`grant`](#grant)
```
python analyzer.py check-datadict data_dictionary.csv --layer Layer1   # catch dictionary errors before a run
python analyzer.py onboard --project-id myproj --name "My Project" --source D:\code\my-cpp --config my-config.json --version-id v1 --commit <sha> --owner admin@company.com
python analyzer.py grant --project-id myproj --email developer@company.com --role developer   # more people in the web app
```

**Make documents** — [`generate`](#generate)
```
python analyzer.py generate --project-id myproj --commit <sha> --version-id v1                     # the first version: a full run
python analyzer.py generate --project-id myproj --commit <sha2> --version-id v2 --create-version   # later: reuses what did not change
```

| Add to `generate` | For |
|---|---|
| `--scope "component:Layer1.Math"` | only some of the project (also `layer:` and `group:`; see [Scoping](#scoping)) |
| `--doc-type swe3` | one document type: `swe3`, `swe4` or `all` (the default) |
| `--no-llm` | no LLM-written text: fast, for checking structure |
| `--full` | parse everything, ignoring the earlier version |

**A run that takes days** — [`export`](#export) · [`progress`, `components`](#progress-components) · [the whole story](#a-run-that-lasts-days). `--detach` runs it in the background
on a frozen copy of the code: it survives closing the terminal and an API restart. The web app always
starts its runs this way.
```
python analyzer.py generate --project-id myproj --commit <sha> --version-id v1 --model-only --detach         # parse + descriptions, in the background
python analyzer.py export --project-id myproj --version-id v1 --components Layer1.Math,Layer2.Gpio --detach   # these components' documents (another layer is added to the version)
python analyzer.py export --project-id myproj --version-id v1 --remaining --detach                             # all the others
python analyzer.py progress --project-id myproj --version-id v1     # running or stopped, the stage, time left
python analyzer.py components --project-id myproj --version-id v1   # each component and its documents
```

**When a run stops** — [`resume`](#resume) · [`report`](#status-check-report) · [what to check](#when-a-run-stops)
```
python analyzer.py progress --project-id myproj --version-id v1          # where it stopped
python analyzer.py resume --project-id myproj --version-id v1 --detach   # carry on from there
python analyzer.py report --version myproj.v1                            # what a run did: reuse, LLM calls, time
```

**Documents again** (after corrections, or a settings change) — [`reexport`](#reexport) · [`register`](#register)
```
python analyzer.py reexport --project-id myproj --version-id v1                                                # all the version's documents
python analyzer.py reexport --project-id myproj --version-id v1 --from-phase auto --components Layer1.Math   # only these
python analyzer.py register --project-id myproj --version-id v1   # put an older version's documents up for review
```

**Look after the server** — [`status`, `check`](#status-check-report) · [`llm-stats`](#llm-stats) · [`verify`](#verify)
```
python analyzer.py status                    # what the database holds
python analyzer.py check --quiet             # only what is wrong
python analyzer.py runs --version-id myproj.v2   # each run of a version: which LLM, lanes, parse workers
python analyzer.py clean-runs --dry-run      # finished background runs' code copies that can go
python analyzer.py clean-runs                # remove them (a week old by default: --keep-days)
python analyzer.py llm-stats logs\llm_stats_A.json logs\llm_stats_B.json   # the LLM cost of two runs
python analyzer.py verify --fast             # the correctness gates
```

---

## The whole thing, start to finish

Six commands take you from an empty database to documents, and then to an incremental second
version. Verified end to end on a local-path C++ repo.

**1. Schema.** Once per machine, and again after any `git pull` that brings a migration — a
missing migration shows up as a feature that silently does nothing.

```
python analyzer.py setup
```

**2. Write `my-config.json`.** Only `layers` is yours; `clang`, `views` and `llm` are merged in
from `engine/config/config.defaults.json`. Which LLM answers and where LLVM is are not a project's
settings: they are this machine's, in `engine/config/config.local.json` (`llmServer`, `llvm`), and a
change there applies to the next run of every project.

```json
{
  "layers": {
    "Layer1": { "path": "Layer1", "groups": { "Support": { "Math": "Math", "App": "App" } } }
  }
}
```

Paths are relative to the repo root, and a group's components map to directories under the
layer's `path` — above, `Layer1/Math` and `Layer1/App`. Comments and trailing commas are fine.

**3. Register the project** and reserve its first version. `--source` takes a git URL **or** a
local path; `<sha>` is the full 40-character sha from `git -C <your-cpp> rev-parse HEAD`.

```
python analyzer.py onboard --project-id myproj --source D:\code\my-cpp --config my-config.json --branch main --version-id v1 --commit <sha>
```

**Pass `--branch` even though it defaults to `main`.** It is recorded on the project and every
later `generate` uses it, so a repo on any other branch fails at the clone with `Remote branch
main not found` — from a command that never mentions `main`. Get it from
`git -C <your-cpp> branch --show-current`.

Read the line it prints back before going on — it is the fastest way to catch a wrong config:

```
config   : ...\workspaces\myproj\config.json WRITTEN (from my-config.json + defaults)
           Layer1 / Support: Math, App
version  : v1 RESERVED for 1d04bb15d8
```

**4. Generate.**

```
python analyzer.py generate --project-id myproj --version-id v1
```

That is the whole command. **`--branch` and `--commit` are not needed** — `onboard` recorded
both, so `generate` reads the branch off the project and the commit off the version you
reserved.

Every flag spelled out, which is what you want when the defaults are not what you mean:

```
python analyzer.py generate --project-id myproj --version-id v1 --branch main --commit <sha> --scope "group:Support" --unit Utils
```

| Flag | When you need it |
|---|---|
| `--branch` | the project's recorded branch is wrong for this run |
| `--commit` | this version has no commit recorded yet, or you want a different one |
| `--scope` | default is `project` — the whole thing. `layer:L`, `group:G`, `component:C1,C2` |
| `--unit` | only re-render this unit's IMAGES. Repeatable. Not a scope — see below |

`--unit` is a speed aid, not a filter on the document: the model stays whole and the documents
are still the ones `--scope` asks for. It skips re-rendering diagrams for other units when they
are already on disk, which is what makes checking one unit's images quick. On a first run there
is nothing to reuse, so everything renders anyway and the document comes out complete.

```
version v1 (complete): commit 1d04bb15d8, decision=full, regenerated=18, reused=0,
documents=['software_detailed_design_App.docx', 'software_detailed_design_Math.docx']
```

**5. Change some C++ and commit it.** The engine works off commits, so an uncommitted edit is
invisible to it.

```
git -C D:\code\my-cpp commit -am "change add()"
```

**6. Generate again — this is the incremental run.** The same command with a new version id.
`generate` finds v1 as the baseline and takes the incremental path itself; there is no separate
incremental command to remember.

```
python analyzer.py generate --project-id myproj --version-id v2 --commit <sha2> --create-version
```

`--commit` IS needed here, because v2 is a new version id with no commit recorded against it
yet. `--create-version` reserves the row so you do not have to run `onboard` again.

Two ways to do the same thing, if you prefer reserving first:

```
python analyzer.py onboard --project-id myproj --version-id v2 --commit <sha2>
```
```
python analyzer.py generate --project-id myproj --version-id v2
```

```
version v2 (complete): commit 8b767ac90e, decision=incremental, regenerated=4, reused=12
```

Then look at what happened:

```
python analyzer.py report
```

Documents land in `workspaces/<pid>/versions/<pid>.<version-id>/documents/`, with per-component copies
under `.../output/<Component>/`.

---

## The incremental command

It is `generate`. There is no second command:

```
python analyzer.py generate --project-id myproj --version-id v2 --commit <sha2> --create-version
```

Every flag spelled out:

```
python analyzer.py generate --project-id myproj --version-id v2 --branch main --commit <sha2> --scope "group:Support" --unit Utils --create-version
```

| Flag | When you need it |
|---|---|
| `--commit` | **required here** — v2 is a new id with no commit recorded against it yet |
| `--create-version` | **required here** — reserves the row, so you need not run `onboard` again |
| `--branch` | the project's recorded branch is wrong for this run |
| `--scope` | default `project`. Keep it the same as the baseline's, or the comparison is between different document sets |
| `--unit` | re-render only this unit's images. Repeatable, and orthogonal to the incremental reuse |
| `--base-version` | force a baseline instead of the nearest usable ancestor |
| `--full` | force a full run, ruling the baseline out |

Run that against a later commit of a project that already has a finished version, and you get an
incremental run — only the changed translation units re-parsed, everything else reused.

## Incremental runs: you get them, you do not ask for them

Incremental generation is very much alive — it is the normal path. What went away is the
*command* for it. There used to be two (`incremental.generate` for the first version,
`incremental.engine` for the rest) and picking wrong either wasted an hour re-parsing or failed
outright.

`generate` resolves the baseline and decides:

| Situation | What it does |
|---|---|
| no earlier version, or none usable | full run — parses everything |
| a usable ancestor version exists | incremental — re-parses only the changed translation units, reuses the rest |

`--full` forces the long way round when you want to rule the baseline out of a comparison.

**Name the baseline yourself when you are regenerating.** Auto-selection picks the nearest
ancestor, which is right for a normal "next commit" run, but it is easy to reason about wrongly:
distance is measured in **commits, not version numbers**, so a version whose number is higher can
sit at an *earlier* commit and lose. If you are re-running a commit that already has a version —
to pick up a fix, or after changing scope — pass `--base-version <id>` and there is nothing to
guess:

```
python analyzer.py generate --project-id myproj --version-id v7 --branch main --commit <sha> --scope "group:Support" --create-version --base-version v5
```

A version already **at** the target commit is never chosen automatically: git counts a commit as
its own ancestor, so it would sit at distance 0, beat every real ancestor, find no changed files
and copy itself forward. The run reports what it skipped. Passing such a version to
`--base-version` still works — it is a deliberate choice — and warns that the result will be a
copy.

**How to confirm you got an incremental run.** The last line of the run says so, and `report`
shows what it saved:

```
version v2 (complete): commit 8b767ac90e, decision=incremental, regenerated=4, reused=12
```

```
python analyzer.py report
```

```
CHANGE CLASSIFICATION (this commit vs the baseline)
  changed   : 1    (1 function)
  unchanged : 17   (15 function, 2 global)
REUSE ACCOUNTING (regenerated by the LLM  vs  reused/carried)
  Functions : regenerated 4    / 16   -> reused 12 (75%)
  Flowcharts: regenerated 1    / 16   function(s) -> carried 15 (93%)
```

`decision=full` on a later commit means no usable baseline was found — usually the previous
version did not reach a terminal state, or `--force`/`--full` was passed.

Narrowed parse (re-parsing only the changed translation units) is part of this and is **on by
default**. The run log says so: `narrowed parse: 1 affected TU(s)`.

---

## Commands

Each command in detail. The [Quick reference](#quick-reference) lists them all by job.

**`clean-runs`** removes the frozen code copies (~10 MB each) of background runs that finished
more than `--keep-days` (7) ago; `--dry-run` lists them. A run that stopped, died or had failed
components keeps its copy for `resume --detach`.

### `setup`

```
python analyzer.py setup
```
```
python analyzer.py setup --demo
```

`--demo` also seeds demo users and projects, for a fresh database you want to click around in.

Safe to run again after every pull, and needed whenever one brings a migration: it adds what the
schema lacks, repairs rows earlier code left wrong, and stores the LLM unit and struct descriptions of
versions generated before Phase 2 stored them, from their own earlier output, so a re-export keeps
that wording. `alembic upgrade head` cannot build a fresh database; do not mix the two.

Word file updates (2026-10-05) bring one: migration 0018 adds when each document's Word file was
written, who started a job and why, and which layer made a component stale. Run `setup` after pulling
them.

### `onboard`

Every flag it takes, in one line:

```
python analyzer.py onboard --project-id myproj --name "My Project" --source D:\code\my-cpp --branch main --config my-config.json --version-id v1 --commit <full-40-char-sha> --force-config
```

| Flag | Effect |
|---|---|
| `--project-id` | required |
| `--name` | display name (default: the id) |
| `--source` | git URL **or** local path. Omit when the commit is already checked out in the workspace. |
| `--branch` | default `main` |
| `--config` | this project's config.json |
| `--use-defaults` | use this repo's SAMPLE tree instead. An alternative to `--config`, never both. |
| `--force-config` | replace a config that already exists |
| `--owner EMAIL` | give this user access to the project in the web app. Default: every superuser, so the operator sees what was just created |
| `--owner-all` | give **every** user access (a single-team internal server) |
| `--owner-role` | the role they get: `admin` (default) or `developer` |
| `--version-id` / `--commit` | also reserve the first version. Both or neither. The version id is a **name inside this project**: another project can have its own `v1`. It is stored under the id `<project>.<name>` (`myproj.v1`). |

**A local path must be a git repository — for every run, not just incremental ones.** A plain
directory fails at the clone with `fatal: Could not read from remote repository`, because a
commit is not optional anywhere: the version's directory is named after it
(`workspaces/<pid>/<commit[:16]>/`), the checkout is made by `git clone` then
`git checkout <sha>`, and the baseline search compares commits. There is no code path that
parses a directory without one.

Making one is two commands and costs nothing:

```
git -C D:\code\my-cpp init
```
```
git -C D:\code\my-cpp add -A
```
```
git -C D:\code\my-cpp commit -m "initial"
```

Give `onboard` the real branch with `--branch`; it is recorded on the project and every later
`generate` uses it when you do not pass one.

**Re-onboarding an existing project honours `--source` and `--branch`, and says so.** They used
to be dropped: an existing project row meant "nothing to do", so the row kept whatever the FIRST
onboard recorded while the command exited 0. Since `generate` clones from the recorded
`repo_url`, the run then fetched a repo you never named, and the failure landed at the clone
blaming the wrong thing — `Remote branch <name> not found in upstream origin`, naming a branch
that is present in the source you just passed and absent from the stale one. It now updates the
row and prints the correction:

```
project  : myproj (already exists)
           repo_url: 'https://old/thing' -> 'D:\code\my-cpp'  (UPDATED from the command line)
```

Only when you actually pass them, so a plain re-onboard for a new version keeps what is stored.
To see what a project currently points at, `python analyzer.py status`.

**A local source never fails on the branch.** `git clone --branch` resolves a name against the
source's LOCAL branches only (`refs/heads`), so a branch your working copy holds as a
remote-tracking ref — visible in `git branch -a`, and the usual state for anything you have not
checked out — would fail the clone outright. A local path is not a shallow transport either:
git ignores `--depth` and copies the whole object store regardless. So for a local path neither
flag is passed; the commit is checked out explicitly straight afterwards, and it resolves
whatever ref it sits on. Remote URLs still clone shallow on the named branch, which is what
makes them quick.

For a REMOTE url, a wrong `--branch` still stops the run at the clone. The message says which
sense of "not found" and how to tell the two apart.

The source is **cloned**, not read in place, so uncommitted edits are invisible until you commit
them. A local clone copies the full history, which is what the baseline search wants anyway.
(`warning: --depth is ignored in local clones` used to appear here; `--depth` is no longer
passed for a local path, so it does not.)

### `generate`

Every flag it takes, in one line:

```
python analyzer.py generate --project-id myproj --commit <sha> --version-id v2 --branch main --scope "group:Support" --source D:\code\my-cpp --config my-config.json --data-dict dd2024 --create-version --no-llm --full --base-version v1 --no-narrowed-parse --verify-parse --unit Utils --force
```

| Flag | Effect |
|---|---|
| `--project-id`, `--version-id` | required. `--version-id` is this project's version name (`v2`); the full id (`myproj.v2`) works too. |
| `--commit` | the full 40-character sha. **Default: the one recorded for this version** when it was reserved. |
| `--branch` | **Default: the project's branch**, as recorded by `onboard`. |
| `--scope` | one of `project`, `layer:A,B`, `group:A,B`, `component:A,B`. **Default: what the baseline has** — its scope, and for a component scope every component it has documents for (also those `export` added); the whole project when there is no baseline. The run prints which. |
| `--source` | clone from here if the commit is not checked out yet |
| `--config` | use this config instead of the project's |
| `--data-dict <id>` | merge `workspaces/<pid>/datadict/<id>.csv` into the data dictionary |
| `--create-version` | reserve the `versions` row if absent. Opt-in, so a mistyped `--version-id` fails instead of silently starting a new version. |
| `--no-llm` | no LLM at all — structure only, mechanical prose and labels |
| `--full` | force a full run even when a baseline exists |
| `--base-version <id>` | the version to build on, instead of the auto-chosen nearest ancestor. **Pass it whenever you regenerate a commit that already has a version.** Takes a version id (`v5`), not a commit sha. |
| `--no-narrowed-parse` | re-parse everything instead of only the changed translation units |
| `--verify-parse` | run narrowed AND full, diff them, use the full one. Slow; for validation. |
| `--unit <name>` | narrow the per-function FLOWCHART work to this unit. Repeatable. See below — it is a speed aid, not a scope. |
| `--force` | accepted; the commit dir is reused either way |
| `--no-register` | do not record the documents for review at the end (see `register`) |
| `--model-only` | stop after Phase 2: the model of the scope's layers, no documents. `export` makes them later, per component, into this version. |
| `--detach` | run in the background on a frozen copy of the code — see [A run that lasts days](#a-run-that-lasts-days) |

`--full`, `--no-narrowed-parse` and `--verify-parse` are all "do it the slow way on purpose".
None belongs in a routine run.

**Check the summary before the parse starts.** Every `generate` prints a summary first, then
parses, and the parse can run for hours. The summary shows the scope, the documents, the views
on and off, each layer's data dictionary and macros (with the core they come from), the LLM,
the baseline and the config file. A layer showing `none` has no dictionary, so if that's not
what you meant, stop with Ctrl+C. The summary also warns about a misspelled core key
(`datadictionary`) or a core that no layer lists. The run ignores both, so they only show up
there. If a configured dictionary file does not exist, the run stops right there. Without this
check it stopped only at the end of the parse.

The summary also checks every component path against the checkout, with the parser's own rule:
a path that is not there, a folder spelled in another case (found on Windows, missed on Linux),
a folder with no `.cpp`/`.h` file, a `.c` file (not parsed). A path of a component that still has
other files is a warning. A component the run renders that gets **no** file stops the run before
the parse, naming the component. Without this check the parse ran to the end and Phase 3 then
stopped on that component with a message about re-export scopes. A `layer:` scope renders no
document, so there it is only a warning.

**The web app and the CLI make the same documents**: SWE.3 and SWE.4 (`--doc-type all`, the
`generate` default since 2026-10-02). `--doc-type swe3` makes SWE.3 only.

**Regenerating a commit that already has a version** — always name the baseline:

```
python analyzer.py generate --project-id myproj --version-id v7 --branch main --commit <sha> --scope "group:Support" --create-version --base-version v5
```

### Checking one unit's images with `--unit`

Rendering every unit's diagrams to look at one of them is a slow way to check your work.
`--unit` narrows the **image work** to the unit you name, on both `generate` and `reexport`:

```
python analyzer.py reexport --project-id myproj --version-id v2 --unit Utils
```
```
python analyzer.py generate --project-id myproj --version-id v3 --unit Utils
```

It narrows all three image views — flowcharts, unit diagrams and behaviour diagrams. Measured on
the sample project: `--unit Utils` renders **16 flowchart PNGs in Math and none in App**, against
35 across both without it, plus `Math_Utils.mmd` instead of both unit diagrams. The engine log
says what it loaded:

```
loaded 7 function(s) from the database for v1 component=math unit=utils
loaded 0 function(s) from the database for v1 component=app unit=__none__
```

Other units' images already on disk are left alone, so what you get is the named unit's images
freshly rendered beside whatever was there before — which is what you want when you are checking
one unit repeatedly.

**Four cases, four behaviours:**

| You ask for | What happens |
|---|---|
| a unit in the scope you are running | rendered; everything else skipped |
| a unit in another component of the same run | that component renders nothing and says so; the run continues |
| a unit outside the scope you asked for | hard error naming the component it IS in, and how to widen `--scope` |
| a unit that exists nowhere | hard error, with a spelling suggestion and the real units listed |

The second row is the one that used to be broken. Documents are produced per component, so
Phase 3 runs once per component — `--unit Utils` reached the App run as well as the Math one and
killed the whole thing with `unknown --selected-unit 'Utils'`, *after* Math's diagrams had been
rendered. A unit that is simply elsewhere is not an unknown unit.

The last two rows are separate for the same reason: they need different fixes. A typo is fixed in
the unit name; an out-of-scope unit is fixed in `--scope`. Reporting both as "unknown" sent you
hunting for a misspelling in a name you can read in your own source.

#### `--unit` together with `--scope`

They combine — **both** must match, which is what poc-4 did too. `--scope` picks the components,
`--unit` narrows within them:

```
python analyzer.py reexport --project-id myproj --version-id v1 --scope "component:Math" --unit Utils
```

Measured on the sample project (`Utils` lives in `Math`, `Main` in `App`):

| Command | Functions loaded |
|---|---|
| `--scope "component:App"` | 9 |
| `--scope "component:Math"` | 7 |
| `--unit Utils` alone | 7 |
| `--scope "component:Math" --unit Utils` | 7 |
| `--scope "component:App" --unit Utils` | 0 — rejected before anything runs |

The last row is an empty intersection: `Utils` is not in `App`, so nothing would be produced. That
is caught before Phase 1 rather than after a long run that renders nothing:

```
Error: --selected-unit 'Utils' is not in this run's scope. It is in Math, which this run's scope excludes.
  Widen the scope to reach it, e.g. --scope "component:Math"
Units in scope: Main
```

Omitting `--scope` entirely leaves the unit filter to search every component, which is usually
what you want when checking one unit's images:

```
python analyzer.py reexport --project-id myproj --version-id v1 --unit Utils
```

### What `--unit` does not do

**It is still not a document scope.** It narrows the IMAGES, and nothing else:

| | with `--unit Utils` |
|---|---|
| flowcharts | **only that unit's** |
| unit diagrams | **only that unit's** |
| behaviour diagrams | **only that unit's** |
| interface tables | unchanged — a table, not an image |
| the model (phases 1–2) | unchanged — every unit still parsed |
| the documents | unchanged — still whatever `--scope` asks for |

So `--unit Utils` on a project-scoped run still produces `App.docx` and `Math.docx`; it just does
not spend minutes drawing App's images while you are checking Math's. Other units' images already
on disk are left in place, so what you get is the named unit's, freshly rendered, beside whatever
was there before.

**There is no unit-level document today.** `--scope unit:Utils` does not exist: the DOCX exporter
has no unit filter, so a document covering one unit is not something the pipeline can currently
produce. The smallest document unit is a component (`--scope "component:Math"`).

An unknown unit name stops the run and lists the real ones. When a model already exists that
check happens **before Phase 1** rather than three phases in.

### `reexport`

Rebuild documents the version **already has**, from its **stored model** — no parsing. This is
what you run after changing a view or the DOCX template. Components it has not generated yet are
`export`'s.

```
python analyzer.py reexport --project-id myproj --version-id v2
```
```
python analyzer.py reexport --project-id myproj --version-id v2 --from-phase 4 --unit Uart --unit Spi
```

| Flag | Effect |
|---|---|
| `--from-phase` | 2 = re-derive, then views + export; 3 = views + export (default); 4 = export only; `auto` = 4, or 3 when a correction is newer than the views (what the web app's re-export passes) |
| `--components A,B` | only these components; each must have been generated (`export` makes the others). Default: every component the version has documents for, whichever run made them. |
| `--scope` | a scope instead of `--components`, unchecked. The model covers the layers the version parsed, so any component of them renders. |
| `--detach` | in the background, on a frozen copy of the code |
| `--unit <name>` | narrow the per-function flowchart work to this unit. Repeatable. |
| `--doc-type` | `swe3`, `swe4` or `all`. Default: what the version was generated with |
| `--force` | export even when a reviewer's correction is newer than the stored views — see below |

**An export-only run can refuse.** `--from-phase 4` skips Phase 3, so it exports the views as they
were last built. When a reviewer has corrected a text since, in a part the documents being exported
print, it stops with exit code 2 and names the correction and the view:

```
version myproj.v2 is not safe to export: a correction is newer than the derived output (nodeLabel in layer1.lib, its testSpecs) (1 correction(s) in this version).
  Re-derive the views first:
    python analyzer.py reexport --project-id <pid> --version-id myproj.v2 --from-phase 3

  Or re-run with --force to export anyway.
```

It asks about the documents this run writes (`--doc-type`): SWE.4 is judged on its test specs and
UT export, SWE.3 on what a SWE.3 run built — so a flowchart label does not hold up a SWE.3 document
that embeds no flowcharts (`views.flowcharts` off, the default). A correction saved through the web
app on a version with SWE.4 output re-derives that component's SWE.4 specs at once, so
`--from-phase 4 --doc-type swe4` right after it is allowed and prints the corrected text.
`--from-phase 2` and `3` are never refused: they apply every correction on their way through;
`--from-phase auto` makes the views again instead of refusing.

It needs the version's commit still checked out, because flowcharts and line numbers are read
from the source. If the checkout is gone it says so rather than producing an empty document.

**The LLM is on.** `--no-llm` exists on `generate` only, and only when you type it — it is not
a default anywhere, and `reexport` does not accept it at all. A re-export runs Phase 3 with the
LLM exactly as a generate would, using the same config the version ran with. Guarded by
`tests/unit/test_llm_is_never_off_by_default.py`, which fails if the flag ever gains a default,
appears on another command, or if `apply_no_llm` is ever called outside `if no_llm`.

One shipped default worth knowing, unrelated to that flag: `llm.summarize` is **false** in
`config.defaults.json`. That is Phase-2 hierarchy summarization, not the Phase-3 labels or the
function descriptions — both of those are on.

**Which config a re-export uses.** The same one the version ran with, resolved the same way
`generate` resolves it: `versions/<id>/config.json` when there is one, otherwise the project's
`workspaces/<pid>/config.json`. A per-version copy is only written when there is no project
config, or when `--no-llm` forced a rewrite — so after a normal run the version directory has
**no** `config.json`, and that is correct rather than a sign something went wrong.

**After a run you interrupted.** A generate that reached Phase 3 and was stopped with Ctrl+C has
already written everything `reexport` needs: phases 1 and 2 flush the model to the database at
their own boundaries, `versions.base_path` is written straight after Phase 1, and the version's
`config.json` is written before any phase starts. So re-exporting an interrupted version works,
and it is the cheap way to look at one unit's images without re-parsing a large project.

```
python analyzer.py reexport --project-id myproj --version-id v1 --unit Utils
```

`--from-phase 3` is the **default**, so adding it changes nothing — the two commands are
identical. `reexport` can never re-parse: `--from-phase` accepts only 2, 3, 4 and `auto`. There is no
way for it to "start from the beginning".

**Is it safe for the data?** Yes. Phases 3 and 4 only READ the model — verified by running a
unit re-export against a completed version and comparing the tables before and after:

```
before   entities=60  units=2  edges=18
after    entities=60  units=2  edges=18
```

What a re-export *does* change is `version_output_files` — the stored render — which is
**replaced** with whatever is in `output/` when it finishes. So it first writes the stored text
files back into `output/`, and then re-renders on top of them: the stored set keeps everything the
run did not rebuild, whatever this machine's `output/` held, and every reader — the exporter, the
flowchart engine, the SWE.4 views — reads what the database holds, corrections included. (Until
2026-09-29 that restore silently failed, so a wiped `output/` shrank the stored set to what the run
re-rendered.) Images are not stored, so they come from `output/` or are drawn again.

It also does **not** mark the version complete: `reexport` never writes the manifest, so an
interrupted version stays interrupted.

Two consequences of that last point:

* the version will **not** be offered as a baseline (`list_versions` accepts only `complete`,
  or a pre-lifecycle NULL), so your next `generate` against a new commit does a FULL run;
* the documents a re-export rebuilds are complete in their tables — `--unit` narrows images
  only, so interface tables are still produced for everything — but they carry fresh images
  for the named unit and whatever was already on disk for the others.

#### If a run seems to process far too many functions

The number the flowchart engine reports is the one to check:

```
loaded 7 function(s) from the database for v1 component=math unit=utils
```

If that count is the size of your whole project when you scoped to a component or a unit, the
scope is not reaching the engine. That was a real bug up to 2026-08-25: in database mode the
engine loads the model itself and ignores `--interface-json`, so the pre-filtered
`functions_<group>.json` the view used to write never reached it — and that file is only written
when `model/functions.json` exists, which under the database it does not. Every component's run
rendered the whole version into its own output directory.

#### Re-derive without re-parsing

Parsing is the expensive part and it is already rows, so there is never a reason to redo it for
a change further down the pipeline. `--from-phase` says how far back to go:

```
python analyzer.py reexport --project-id myproj --version-id v2 --from-phase 2
```

| `--from-phase` | Re-runs | Use it after changing |
|---|---|---|
| `2` | derive → views → export | the model deriver (units, components, summaries) |
| `3` | views → export (default) | a view — interface tables, diagrams, flowcharts |
| `4` | export | the DOCX exporter or a template |

Phase 1 is never re-run by `reexport`. To re-parse, use `generate`.

Verified: deleting a version's `model_units` rows and running `--from-phase 2` rebuilt them,
with `Phase 1: Parse C++ source — skipped (--from-phase 2)` in the log.

#### Running phases individually

All four phases can be run on their own, and each writes to the database at its own boundary.
Verified by clearing a version's rows and rebuilding it one phase at a time:

| after | `entity_versions` | `model_units` | `model_edges` |
|---|---|---|---|
| (cleared) | 0 | 0 | 0 |
| phase 1 — parse | **60** | 0 | **18** |
| phase 2 — derive | 60 | **2** | 18 |
| phase 3 — views | 60 | 2 | 18 |
| phase 4 — export | 60 | 2 | 18 |

Phase 1 lands the parsed skeleton and the call graph; phase 2 adds the derived units; phases 3
and 4 only READ the model, which is why the counts stop moving. All four exited 0.

**What a phase does NOT do.** A phase writes its own model rows and stops. Everything *around*
them belongs to the orchestrator and does not happen if you invoke phases directly:

| | written by |
|---|---|
| the model — entities, units, edges, parse snapshot | the **phases** |
| `versions.base_path` (the flowchart engine resolves source files with it) | the orchestrator |
| `version_output_files` (the stored render, what another node serves) | the orchestrator |
| the manifest, the run report | the orchestrator |
| fingerprints + the reuse index (what makes the NEXT run incremental) | the orchestrator |

So running phases by hand is right for **iterating**, and wrong as a way to **produce a
version** — the rows would be correct while `base_path` stayed stale, the stored render stayed
old, and the next run found nothing to reuse.

That is why phases 3 and 4 are exposed as `reexport` rather than as raw phase numbers: it does
the orchestrator's part too, capturing the re-rendered views back into the database. Phases 1
and 2 are not exposed at all — use `generate`.

#### Model once, documents many times

This is the flexibility the file-based pipeline had, and it survived the move to the database
intact — the model is rows now, so phases 3 and 4 read it from there instead of from
`model/*.json`. Nothing else changed.

Parse the **whole project** once:

```
python analyzer.py generate --project-id ph --commit <sha> --version-id v1
```
```
Access/software_detailed_design_Access.docx
App/software_detailed_design_App.docx
Math/software_detailed_design_Math.docx
```

Then re-render any slice of it, without re-parsing anything:

```
python analyzer.py reexport --project-id ph --version-id v1 --scope "component:Math"
```
```
Math/software_detailed_design_Math.docx
```

```
python analyzer.py reexport --project-id ph --version-id v1 --scope "group:Support"
```
```
App/software_detailed_design_App.docx
Math/software_detailed_design_Math.docx
```

Omit `--scope` and you get the scope the version was generated with — the same documents
`generate` produced.

**Phase 4 alone** rebuilds only the DOCX, from the `interface_tables.json` phase 3 left behind.
Under two seconds, and the right thing to run while iterating on the exporter or a template:

```
python analyzer.py reexport --project-id ph --version-id v1 --scope "component:Math" --from-phase 4
```

The one thing to know: phase 4 reads phase 3's output, so it needs that output to still be
there. Wipe `output/` and `--from-phase 4` has nothing to export.

Scoping down costs nothing extra — the model already covers the whole layer, so a narrower
re-export is purely less view work. A component of a layer the model does not hold is `export`'s:
it adds the layer to the version.

### `export`

Make the documents of components the version has **not** generated yet: Phases 3-4 from its stored
model, into the **same** version, recorded for review. The version's model covers every component of
the layers its run parsed (a run on 7 components of a layer parses and describes all of them), so the
rest cost only their flowcharts and documents — no parsing, no new descriptions.

```
python analyzer.py export --project-id myproj --version-id v1 --components Layer1.App,Layer1.Util
python analyzer.py export --project-id myproj --version-id v1 --remaining --detach
```

A component already generated is left alone (`reexport` makes it again). A version whose Phase 2 did
not finish has no model to export from — `resume` it first. Into a version whose own run was cut short
after its model: `export` makes yours, and closes the version once nothing of that run is left
unfinished.

**A component of a layer the version did not parse** adds that layer to the same version first:

```
python analyzer.py export --project-id myproj --version-id v1 --components Layer2.Gpio --detach
```

1. **Phase 1** parses every layer, the version's own and the new one: calls from the old layers into
   the new one are only found by parsing them again (no LLM; the parse a run of both would do).
2. **Phase 2** rebuilds the model across the layers — who calls whom, which globals another unit uses,
   what is published — and the LLM describes **only what the new layer adds**. The old layers keep
   the text they had (descriptions, behaviour names, unit and struct descriptions, and the reviewers'
   corrections). Its time is about that of the new layer's own descriptions.
3. **Phases 3-4** for the components asked for, as for any `export`.

The old layers' documents are not made again. Those the new layer changes — a function of theirs is
now called from it, a global of theirs is read by it — are marked **stale** (`components` and the web
app say so), their review status untouched; `reexport --components <them>` makes them again when you
choose. `components` lists the layers not parsed yet and their components.

**An add of a layer that was stopped** (Stop in the web app, Ctrl+C, a crash) is picked up by the next
`export`, `reexport` or `resume` of the version, from where it stopped:

| It stopped in | The next run |
|---|---|
| Phase 1 (the parse) | nothing of the add is left: the model is as it was, so a component of the old layers is made with no parse. The new layer's components stay cut short; `resume` or `export --components` adds the layer later (with its parse) |
| Phase 2 (the model) | finishes the add from the stored parse, with no parse: `export` first, then its own components; `reexport` asks for `resume` |
| Phases 3-4 | the add is done; as for any run |

### `resume`

Finish a version whose run was cut short — the process died, the machine restarted — from where it
stopped. `progress` says when a run stopped and prints this command.

```
python analyzer.py resume --project-id myproj --version-id v1 --detach
```

| It stopped in | `resume` does |
|---|---|
| Phase 1 (the parse) | the recorded `generate` again: the parse starts over, the LLM work already done comes back from the cache |
| Phase 2 (the model), killed or failed | Phase 2 from the stored parse — descriptions already written come back from the cache — then the documents (a `--model-only` run: Phase 2 only) |
| Phases 3-4 | only the components the run did not finish, or that failed |
| after the last document | stores the output, records the documents for review, closes the version |
| an `export` that adds a layer | that export again, from where it stopped -- see [`export`](#export) |

Refused while the run still holds the version. `--detach` resumes on the frozen code the run started
with; without it, on the code in this folder (it says so). The LLM cache is saved at least every
minute, so a crash costs minutes of LLM work, not hours.

### `progress`, `components`

```
python analyzer.py progress --project-id myproj --version-id v1
python analyzer.py components --project-id myproj --version-id v1
```

`progress`: the phase, the run (command, process, started when), **RUNNING** or **STOPPED** (its
process is gone — then the `resume` command), the log and the frozen code of a detached run, the
current stage with done/total and the time left at its pace so far, and the components. The stage
is published at most every 20 s.

`components`: every component of the layers the version parsed, per layer — generated (with its
documents' review status), generating, waiting, stopped (its run died), failed (with why), or not
requested — and the `export` command for the rest. Both only read.

### `register`

```
python analyzer.py register --project-id myproj --version-id v2
```

Records each Word file of the version (`output/<component>/…docx`, SWE.3 and SWE.4) as a document of
the web app, so it can be assigned, reviewed and approved, and opens its review: a document whose
content is the same as its approved twin in the baseline keeps that approval, the others start In
review with the baseline's reviewer. Nothing is regenerated, and a document already recorded is left
alone, so it is safe to run again.

`generate` does this at its end (`review: 50 document(s) recorded for review; 9 keep their
approval`), and so does `reexport`. Run it by hand for a version generated before review and approval
existed, or one whose run said `note: the documents could not be recorded for review`. The web app's
admin can do the same from the API (`POST /projects/{id}/versions/{vid}/documents/register`). The
rules: [REVIEW_APPROVE_API_SPEC](spec/REVIEW_APPROVE_API_SPEC.md) §4.

### `grant`

```
python analyzer.py grant --project-id myproj --email developer@company.com --role developer
python analyzer.py grant --project-id myproj --all
```

Gives an existing account access to a project, so the web app lists it and the API serves it to them.
Access is per project: a project onboarded from the command line is visible only to the people granted
it (`onboard --owner` grants one at once) and to superusers, who reach every project. `--role` is
`admin` (default) or `developer`; `--all` grants every account in the database. To create an account
first, see `user` below.

There are two roles. A reviewer is not one: whoever is assigned a document reviews it (an admin
assigns it, or a developer claims it). `--role reviewer` is still accepted, for older scripts, and acts
as `developer`.

### `user`

```
python analyzer.py user add --email developer@company.com --name "Developer" --project-id myproj
python analyzer.py user password --email developer@company.com
python analyzer.py user list
```

Nothing else creates an account: there is no sign-up. `add` makes one and, with `--project-id`, an
active member of that project (`--role developer` by default, or `admin`). Without
`--password` a temporary password is printed once; the person changes it after signing in. `password`
sets a new one (temporary unless given). A project admin can also add a person from the web app's Team
page, which creates the account the same way.

Several people at once, for development and demos — `tools/create_users.py`:

```
python tools/create_users.py                                 # the default team: admin@aspice.dev (admin; an existing
                                                             #   one keeps its password), dev1..dev5@aspice.dev, password demo1234
python tools/create_users.py --project-id myproj             # ... and added to a project
python tools/create_users.py --file team.csv --project-id myproj    # header: email,name[,password][,role]
```

`team.csv` is your own file; copy [tools/team.example.csv](../tools/team.example.csv). An empty
`password` gets a temporary one (printed once); an empty `role` takes `--role`. Safe to run again: an
existing account is left as it is (`--reset` sets its password again).

### `status`, `check`, `report`

```
python analyzer.py status
```
```
python analyzer.py status --version myproj.v2 --out dump.txt
```
```
python analyzer.py check
```
```
python analyzer.py check --version myproj.v2 --quiet --out report.txt
```
```
python analyzer.py report
```
```
python analyzer.py report --version myproj.v2
```

These take no `--project-id`, so `--version` is the full id: `<project>.<name>`.
`status` prints row counts (or one version in full). `check` reports **only what looks wrong** —
a healthy database gives a few lines saying so, and each finding says what it means and how to
fix it; this is the one to reach for first. `report` prints a version's generation report,
newest by default.

All three print to stdout; `--out` also writes a file.

```
python analyzer.py runs --version-id myproj.v2
```
```
version myproj.v2: 3 run(s)
  2026-10-28T09:14:02Z  build-01  code 277ea74  phases 1  all  all components
      anthropic / claude-sonnet-5-5 at https://api.anthropic.com; claude-a x2; pacing after; parseWorkers auto -> 4
  2026-10-28T09:20:45Z  build-01  code 277ea74  phases 2-4  all  Layer1.Math, Layer1.Util
      anthropic / claude-sonnet-5-5 at https://api.anthropic.com; claude-a x2; pacing after; parseWorkers auto -> 4
  2026-10-29T07:40:11Z  build-01  code 277ea74  phases 4  swe3  Layer1.Math
      anthropic / claude-sonnet-5-5 at https://api.anthropic.com; claude-a x2; pacing after; parseWorkers auto -> 4
```

`runs` says how each run of a version was made: this server's settings when it ran (config.local.json
changes, a version keeps them), from the version's `output/_run_settings.json`. No secret is in it --
an API key is `set` or `none`, a header is named, never its value. A generation is two runs: the
parse, then everything after it. `--json` prints every field (timeouts, the LLVM paths, each lane).
Versions made before 2026-10-28 have none.

### `doctor`, `check-llm`, `check-datadict`

```
python analyzer.py doctor
```
```
python analyzer.py doctor --quiet
```
```
python analyzer.py check-llm
```
```
python analyzer.py check-llm --raw --only description --max-tokens 256
```
```
python analyzer.py check-datadict dd_layer1.csv --layer Layer1 --quiet
```

`doctor` checks libclang, Node, the diagram tools (viz-js, puppeteer, mmdc), Chrome and the Arm
compiler (when set) before a long run stops on a missing one.
`check-llm` asks the model directly — the gateway or Ollama, whichever `llmServer.provider` names — so
"no descriptions in the document" can be attributed to the model rather than the pipeline.
`--only` takes `tiny`, `description` or `large` (or 1-3). With `speedups.llms` the tiny prompt
goes to every lane, with the headers a run sends on it, and the result names each lane that did
not answer — check the tickets before a long run with `check-llm --only tiny`. On Ollama it also
flags a prompt cut to fit `numCtx` (Ollama reports no error) and the model's load time, which
counts against `timeoutSeconds`. `check-datadict` validates a CSV **before** a run — a
malformed one used to be accepted in silence and the ranges simply never appeared.

### `llm-stats`

Every run writes `logs/llm_stats_<run-id>.json`. Pass two to see what a change did:

```
python analyzer.py llm-stats logs\llm_stats_A.json logs\llm_stats_B.json
```

It prints the config difference first, because a comparison you cannot attribute to a specific
change is two columns of numbers.

### `verify`

```
python analyzer.py verify
```
```
python analyzer.py verify --list
```
```
python analyzer.py verify incremental narrowed-parse
```
```
python analyzer.py verify --fast --keep-going
```

| Gate | What it proves |
|---|---|
| `tests` | the unit + API suites |
| `incremental` | a two-version run reuses and regenerates correctly |
| `narrowed-parse` | a narrowed parse equals a full one |
| `flowchart-reuse` | an incremental run carries flowcharts forward |
| `parity` | an incremental document equals a full one |
| `db-sync` | the model round-trips through real Postgres |
| `db-rebuild` | a fresh node could rebuild a version from the database |

They build their own fixtures and throwaway databases; none touch your data. It stops at the
first failure unless you pass `--keep-going`. Every one exists because something passed the unit
tests and was still broken.

---

## Scoping

**Quote the value.** A scope naming more than one thing contains a comma, and some shells treat
that as an argument separator — which surfaces as `expected one argument` and reads like a bug
in the tool.

```
--scope project
```
```
--scope "layer:Layer1"
```
```
--scope "group:Support"
```
```
--scope "group:Support,Access"
```
```
--scope "component:App,Math"
```

**Groups and components are not the same thing**, and mixing them up is the most likely reason a
scope is rejected. In the shipped sample config, `Support` is a *group* and `App` / `Math` are
*components* inside it. If you name a component where a group belongs, the error says so and
prints the corrected command. To see yours:

```
python -c "import json; cfg=json.load(open('workspaces/myproj/config.json')); [print(f'{g}: {list(c)}') for l in cfg['layers'].values() for g,c in (l.get('groups') or {}).items()]"
```

**One document or several?**

| Scope | Documents produced |
|---|---|
| `project` | one per **component**, across the whole project |
| `layer:L` | one per component in that layer |
| `group:G` | one per component in that group |
| `component:A,B` | **ONE combined document**, named `A_B` |

`component:` bundles deliberately — that is how you produce a single document covering a chosen
set. For App and Math as **separate** documents, scope to the group that holds them.

**What a scope does and does not limit:** it selects which **documents** are produced. Parsing
stays **layer-scoped**, because a function in one group can call into another group in the same
layer and a model missing those callees would give you wrong call graphs. So with `App,Math` in
`Layer1`, the stored model covers `Layer1` while the documents cover App and Math only.

---

## Per-layer inputs live in the config

A real project rarely has one set of macros or one data dictionary. These are **config keys, not
flags** — a layer owns its own inputs, so the layer name is never repeated in a separate map
where a typo would silently match nothing:

```json
{
  "layers": {
    "Layer1": {
      "path": "Layer1",
      "dataDictionary": "dd_layer1.csv",
      "macros": "macros.layer1.json",
      "groups": { "Support": { "Math": "Math", "App": "App" } }
    }
  },
  "clang": {
    "clangArgs": ["-target", "arm-none-eabi", "-UPUBLIC"],
    "macrosFile": "macros.json",
    "macrosByLayer": { "Layer1": "macros.layer1.json" }
  }
}
```

`engine/config/macros.core1.example.json` is a working macro file. For a UI job you write none:
the API materialises `workspaces/<pid>/macros.json` from the project's
`preprocessor_definitions`.

**Include directories and the build's flags come from each core's `compile_commands.json`**
(`cores.<Core>.compileCommands`, the build of the commit you document): its `-I` folders, its `-D`
macros (a macros file wins on a name) and its target flags — `--target`, `-mcpu`, `-mfpu`,
`-fshort-enums` and the like, checked with libclang first (`clang.clangArgs` wins). Walking every
folder under a layer's `path` instead is off unless `clang.includePathsFromProjectWalk` turns it on.

**The compiler's own headers and macros** (`stdio.h`, `<cstring>`, `__ARMCC_VERSION`) are in no
build file: when `armCompiler.path` in `config.local.json` names the compiler on this machine, each
run asks it for them ([SETUP](SETUP.md) §3). Phase 1's log says what was added.

---

## A run that lasts days

The four phases are separate processes that each load the code when they START, so Phase 3 of a run
started on Monday uses whatever code the folder holds on Wednesday; and a run in a terminal dies with
the terminal. For anything long, run in the background with `--detach` -- from the CLI, or from the
web app, which does the same for every run when it has a database (below):

```
python analyzer.py generate --project-id P --version-id v1 --commit <sha> --scope "component:L1.A,L2.B" --create-version --detach
python analyzer.py progress --project-id P --version-id v1            # any time; prints time left
python analyzer.py resume   --project-id P --version-id v1 --detach   # only if progress says STOPPED
python analyzer.py export   --project-id P --version-id v1 --remaining --detach   # later: the rest
```

`--detach` copies `analyzer.py`, `engine/`, `api/` and `tools/` into
`runs/<version>/<time>/code`, starts the same command from that copy in the background — its output
in `run.log` beside it — and returns. The copy works on this installation's database and workspaces
(`ANALYZER_DATA_ROOT`, `ANALYZER_WORKSPACES_DIR`), so the version shows in the web app as usual;
code changes, API restarts and a closed terminal do not reach it. Its full log and LLM statistics are
in the copy's own `logs/`, next to `run.log`; its exit code goes into `exit.json` there as it exits.

**From the web app.** A Generate (and Components → Generate) runs exactly that: `analyzer.py generate`
(or `export`) with `--detach`, and the job follows the run through its log, its process and its exit
code. Restarting the API does not stop it: the next start finds the run and follows it again. If the
run's process itself dies -- the machine restarts, someone kills it -- the job says **Stopped**, and the
version keeps everything made so far (once the parse is stored; before that it is removed as always).
Carry it on with `python analyzer.py resume --project-id P --version-id <version> --detach` (the job's
message prints it); that also finishes the web job, so the version leaves draft. Cancel stops the run and
removes the version. Not covered: an API run under systemd with the default `KillMode=control-group`, or
in a container that is restarted, takes its background runs down with it -- use `KillMode=process`.

**Pause** (web app, admins). The run stops at once, in whatever phase it is in. Nothing is marked
failed: the component it was making waits again, and the run record says `paused`. The job says
**Paused at Phase N**; Resume in the web app runs `resume`, as the same job, and that phase starts again
from its beginning -- the parse from its start, the model with the LLM's answers from the cache (all but
the last minute's), the component at work from its views. An API restart leaves a paused job paused.
Cancel removes the version as always. The pause is the file `pause.json` beside `run.log`; a phase that
finds it before it starts exits with code 4 (the run pauses even if it could not be stopped). A resume
runs in a run folder of its own.

**One writer per version.** `generate`, `export`, `reexport`, `resume` and the web app's jobs hold a
lock on the version while they run (Postgres only); a second one on the same version is refused,
naming who holds it. The lock goes with the process, so a killed run never leaves its version
locked. Its database session has TCP keepalives and a heartbeat every two minutes: a session a
firewall or an idle timeout cut is noticed, and the lock taken again (it says so in the log).

**A component that fails does not stop the others.** The run marks it failed, goes on with the rest,
stores what they made and exits 3; `resume` makes the failed one again once the cause is fixed. A
detached run uses the database its starter resolved (`DATABASE_URL`), and records path arguments
(`--config`, `--source`) as absolute paths, so `resume` can repeat them from anywhere. Other versions are not held up — but two runs that both use the LLM gateway share its
~1 call / 3 s limit, so run one at a time.

## Moving the workspaces

Every project's workspace -- its checkouts, each version's documents and diagrams, the copies kept
at approval -- is under one folder: `<installation>/workspaces` unless set. To put it elsewhere
(another disk, or another server with the database):

1. Stop the API and any background run.
2. Move the `workspaces` folder.
3. In `engine/config/config.local.json`, set `"paths": {"workspaces": "D:/artifex/workspaces"}`
   (absolute, or relative to the installation). `ANALYZER_WORKSPACES_DIR` still wins when set.
4. Start again, then `python analyzer.py doctor`: its **stored paths** line counts the approved
   copies and version checkouts it finds, and names any it cannot.

The database is not rewritten. A path it stored under the old folder (Windows or Linux) is looked
for under the new one when it is read. A checkout that is missing is cloned again when a run needs
it. The logs, caches and background-run code copies (the data root) are not needed after a move; they
move with `ANALYZER_DATA_ROOT` if you want them.

**One database, one API server.** Each server keeps its files on its own disk, so an API refuses to
start on a database another API already serves ("Another API server is already running on this
database"). Stop the old one first. A second one on purpose: `ANALYZER_ALLOW_SECOND_API=1`.

## When a run stops

| Message | What to do |
|---|---|
| `no database is configured` | Add the `db` section to `engine/config/config.local.json`, then `python analyzer.py setup`. The model and every version artifact live there and nowhere else. |
| `Invalid LLM config: no LLM server is set` | Add the `llmServer` block (`provider`, `baseUrl`, `defaultModel`) to `engine/config/config.local.json` — `config.local.json.example` shows it — or run with `--no-llm`. Nothing else has to be edited: every project's next run reads it from there. |
| `WARNING: ...config.local.json has settings under their old names` | Move each one to the place the message names: `llm.baseUrl` → `llmServer.baseUrl`, `clang.llvmLibPath` → `llvm.libPath`. Under the old names they are not read. |
| `[FAIL] libclang: not loadable` | Set `llvm.libPath` (the libclang library) and `llvm.includePath` (Clang's own headers) in `engine/config/config.local.json`. |
| `config.local.json could not be read` | The message has the line. A run stops on it rather than go on without this machine's LLM server. |
| `WorkspaceNotFound: no workspace for project 'x'` | `python analyzer.py onboard` — the directory, config and rows all come from there. |
| `this run needs the database but there is no versions row for '<pid>.vX'` | Reserve it (the message prints the exact command), or add `--create-version`. |
| `STOPPING BEFORE THE PARSE - ... dataDictionary file not found: <path>` | Fix the path in `cores.<core>.dataDictionary` (the message names the key). Relative paths resolve from the repo root. |
| `STOPPING BEFORE THE PARSE - <Layer> / <Group> / <Component> gets no source file` | The warnings above it name the path. Fix it in `layers.<layer>.groups` (component paths are relative to the layer's `path`), or take the component out. `None of the N components has a source file` means the checkout, branch or config is the wrong one. |
| `<pid> has no config yet, and no --config was given` | Pass `--config <your.json>`, or `--use-defaults` for the sample tree. |
| `ALREADY EXISTS and differs from --config` | The project already has a config. `--force-config` replaces it. |
| `--config not found: <path>` | The path does not resolve. Nothing was created; fix it and re-run. |
| `<path> is not valid JSON` | The message prints the offending line and its neighbours. Comments and trailing commas are accepted, so it is usually a missing comma between entries or an unclosed brace. |
| `version <id> is being written by analyzer <command> pid N on <host>` | Another run holds that version. `progress` shows how far it is; wait, or stop that process. |
| `progress` says `STOPPED -- the process is gone` | The run was cut short: `python analyzer.py resume ... --detach` (the line under it). |
| exit code 3, `N document plan(s) failed; the other components' documents were made` | Fix what the named component's log says, then `resume` — it makes only the failed ones. |
| exit code 4, `Paused. What the run made is kept.` | Someone paused the run in the web app. `resume` carries it on: the phase it stopped at starts again. |
| `has no model to re-export from` (from `reexport`) | Its Phase 2 did not finish: `resume` it first. |
| `has no model yet: its Phase 2 did not finish` (from `export`) | `resume` the version first. |
| `bad --scope '...'` | The message lists the four accepted forms. |
| `Unknown group(s) in the scope: X` | X is probably a **component**, not a group — the message says so and prints the corrected `--scope`. |
| `clone failed` | `--source` is wrong or unreachable, or the sha is not on that branch. |
| `clone failed: ... Remote branch <name> not found in upstream origin` | Two different things wear this message. **The source may not be the one you passed** — a project that already existed kept its recorded `repo_url` until this was fixed, so check `python analyzer.py status` and re-onboard with `--source`. Otherwise, for a REMOTE url, `--branch` names a branch that repo does not have; the message prints how to tell a local branch from a remote-tracking one. Local paths no longer fail this way at all. |
| `clone failed: ... Filename too long` | Windows path limit. `git config --global core.longpaths true`, or move the workspace somewhere shorter. |
| `narrowed parse unavailable: baseline has no parser-level snapshot` | The baseline predates the feature. It falls back to a full parse; the next run narrows. |
| `LLM CALLS : accounting unavailable` | Run `python analyzer.py setup` — a migration is missing. |
| `run metadata is empty` | Phase 1 stored nothing; the flowchart engine will not resolve source files. |

A rejected request stops with the explanation and **no traceback** — the last line you see is
the one worth reading. A traceback means something genuinely broke, not that you typed the wrong
scope.

Full log: `logs/run_<date>.log`, one file per **day**, so it accumulates across runs.

---

## Reading the LLM cost

Every run's report ends with:

```
LLM CALLS (a failed call means the caller fell back to a mechanical result)
  Total     : 185    answered 180 (97%)
  Failed    : 5      empty 5, error 0  -> 2% of calls produced NOTHING
  Time      : 795s total  (240s waiting on the model, 555s in the rate-limit pause)
  Tokens    : 102000  (90000 prompt, 12000 completion)
```

A non-zero **Failed** count means the document contains fallback text rather than real prose.

If **Time** is mostly the pause rather than the model, `llmServer.rateLimitSeconds` (in
`engine/config/config.local.json`) is the lever. It
is `3.0` by default, which is right for a throttled corporate gateway and pure waste for an
on-prem hosted model that has no limit — set it to `0` there. That one value is usually the
largest speed difference available, and the Time line is how you tell whether it applies to you.

---

## What `engine/run.py` is

Still there, still runs the four phases, **not a front door**. It is what the orchestrator
spawns per phase, the way a compiler spawns an assembler: it takes a version id, a project id
and its roots, and would not know what to do without them. `reexport` is the supported way to
drive phases 3 and 4 by hand.
