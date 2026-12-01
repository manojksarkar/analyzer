# Phases 3 and 4 — views, the flowchart engine, the DOCX export

> **Project context — one part of it.** Start at [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md),
> the index: current state, how to read the context, every file. The sections below moved here
> from the single-file context on 2026-09-28, unchanged except link paths, and keep their numbers —
> "PROJECT_CONTEXT §N" still finds them. Some of it has drifted since: read the index's [What changed
> after the numbered sections](../PROJECT_CONTEXT.md#what-changed-after-the-numbered-sections) first.

**Sections:** [12. Phase 3 — `engine/run_views.py` + `engine/views/`](#12-phase-3--enginerun_viewspy--engineviews) · [13. The flowchart engine — `engine/flowchart/`](#13-the-flowchart-engine--engineflowchart) · [14. Phase 4 — `engine/docx_exporter.py`](#14-phase-4--enginedocx_exporterpy)

## 12. Phase 3 — `engine/run_views.py` + `engine/views/`

### Orchestration — [engine/run_views.py](../engine/run_views.py)

CLI:
```
python engine/run_views.py [--output-dir <dir>] [--selected-group <name>]
```

Loads model via `core.model_io.load_model(FUNCTIONS, GLOBALS, UNITS, COMPONENTS, optional=[DATA_DICTIONARY])`.

When a group is selected, run_views resolves the name case-insensitively
against `get_flat_groups(config)` and stuffs two extra keys into the config
dict that's passed down into views:

- `_analyzerSelectedGroup` = the resolved group name
- `_analyzerAllowedComponents` = sorted list of component names from that group's entry

It also calls `get_layer_components(config, resolved)` and passes the result to
`_filter_model_to_components(model, layer_comps)` — this filters all four model
dicts (functions/globals/units/components) to only entities in the same layer,
so cross-component call edges within the layer stay visible in the views.

Then it calls `views.run_views(filtered_model, output_dir, model_dir, config)`, and records what
it built for the export guard: `_record_derivation` writes `_derivations.json` in the output
directory — the views that ran, their components, the documents each was built for, and when the
inputs were read (2026-09-29; review handover §4.9).

### View dispatch — [engine/views/__init__.py](../engine/views/__init__.py)

```python
def run_views(model, output_dir, model_dir, config):
    views_cfg = (config or {}).get("views", {})
    for view_name, run_fn in VIEW_REGISTRY.items():
        default = view_name == "interfaceTables"
        val = views_cfg.get(view_name)
        enabled = default if view_name not in views_cfg else (val is not False)
        if enabled:
            with timed(view_name):
                run_fn(model, output_dir, model_dir, config)
```

`interfaceTables` is the only view enabled by default; the others must be
explicitly configured. Setting any view's value to `false` disables it.

Since then (the block above is the original): a doc type's `DOC_TYPE_VIEWS` entry forces its views
(SWE.4: `flowcharts`, `testSpecs`, `utExport`), `unitHeaders` is on by default too, and the choice
is its own function — `views_to_run(doc_type, config)` — so the derivation record can say which
document each view was built for. `run_views` returns the names it ran (2026-09-29).

An update's Phase 3 (2026-10-07e): `run_views --views a,b,…` runs only those of the views the doc type
needs (`run_views(…, only=)`), and `--rewrite-labels <request>` puts the charts whose labels are written
again into the config (`_analyzerRewriteLabels`, read by the flowcharts view). `run.py` takes both flags
and hands them to Phase 3 alone. The derivation record merges per view, so the views not run keep
their stamps.

The four view modules are imported at the bottom of `__init__.py` so their
`@register("name")` decorators populate `VIEW_REGISTRY`.

### View 1: `interfaceTables` — [engine/views/interface_tables.py](../engine/views/interface_tables.py)

Output: `output/interface_tables.json` (or `output/<group>/interface_tables.json`).
Full logic and column definitions: `docs/spec/SWE3_WIKI.md` — SWE3-UI-01…06 (unit interface).

- Iterates `.cpp` units only; header-only units skipped.
- Filters by `_analyzerAllowedComponents` if set.
- Includes `PUBLIC` and `PROTECTED` functions and globals; excludes `PRIVATE`.
- Entries sorted by source line number within each unit.
- For each function: builds `callerUnits` / `calleesUnits` (all units including
  same-module). **3.15:** `sourceDest` (rendered as Source/Destination) lists
  **callers only** (external units; `"-"` if none) — each cross-unit relationship is
  documented once, from the provider (callee) unit's row. `calleesUnits` is still
  emitted as a JSON field but no longer feeds `sourceDest`.
- Enriches parameters with `range` from the data dictionary via `get_range()`.
- Function entries also carry `returnType` (verbatim from the model; `""` when
  absent → rendered as `VOID`). Globals have no `returnType`.
- Strips file extensions from `location.file`.
- Columns: Interface ID, Interface Name, Information, Data Type, Data Range,
  Direction (In/Out), Source/Destination, Interface Type.

**What a function is printed as, and what its flowchart is called (2026-10-14h)** — ONE rule,
[engine/core/function_names.py](../engine/core/function_names.py), free of engine imports so
`api/services/doc_render.py` uses it too:
- `display_names(functions)` → `{fid: name}`. `Class::name` (`utils.scoped_name`) when no other
  function of the UNIT prints alike; else what tells them apart: the full qualified name for one
  name in several scopes (`fast::init`), plus the parameter types for overloads (`scale(int)`).
  Judged among all functions of the unit, published or not. Callers: `interfaceName` in this view
  (so the Interface Name cell, the `N.1.u.k <Unit>-<Function>` heading and the flowchart table
  title follow), `currentFunctionDisplay` in the behaviour view, the private-callee signature in
  both renderers, the names a unit description is prompted with (`model_deriver`).
- `overload_signatures(functions)` → `{fid: "(int, float)"}` for overloads only. SWE.4 prints the
  full qualified name, so `test_specs` / `dynamic_specs` add `headingName` to an overload's spec
  and to no other (`swe4_exporter._spec_name`, and the web page's twin `api/services/
  swe4_render._spec_name`). `without_signature` keeps a signature line from
  repeating the list (`int scale(int a)`, not `scale(int)(int a)`).
- `chart_names(functions)` → `{fid: chart name}`: the qualified name, and for an overload
  `qualifiedName(<the key's param types>)` with `*`, `&`, `&&` spelled `ptr`, `ref`, `rref` —
  a picture's file name replaces both `*` and `&` by `_`, so `f(T *)` and `f(T &)` would be two
  charts with one picture. Names of a unit that are still one file (apart only by case) are
  numbered in key order (`run`, `run-2`). A chart is keyed by `name` inside `<unit>.json` and by
  it on disk (`<unit>_<name>.png` / `.svg`); two overloads shared one name, so one chart replaced
  the other everywhere a file is read by name. The engine's writer takes the names from EVERY
  function of the model (`flowchart_engine._remember_chart_names`, before the incremental plan
  narrows the list — an overload drawn alone must get the name it has beside its sibling); the
  flowcharts view joins its incremental sets on them; `docx_exporter` and `doc_render` look a
  chart up by them. A function whose qualified name is unique in its unit keeps the name it had:
  no file, SVG or stored chart of it is renamed. Reviewer corrections were never affected — a
  node label's flowchart id is the function key.
- **A version generated before the names** holds a function's overloads under ONE name. Three
  paths, each checked on a version made by develop's code: (1) `stored_chart` — both renderers
  find an overload under the qualified name when its own is not stored, so a Phase-4-only export
  or a web read shows what it showed; when its OWN chart is found, only its own name names a
  picture (a carried shared picture may be the sibling's). (2) `analyzer.py reexport` redraws:
  each overload gets its heading and its picture. (3) An incremental run:
  `views/flowcharts._overloads_with_nothing_to_carry` adds the unchanged overloads to the plan
  (the mechanism of the cross-version add-back), or the merge would drop the shared entry — a name
  no current function has — and leave them with no chart. The shared PNG stays on disk, unread,
  like a deleted function's.
- `tools/doccheck`: a heading may end in a parameter list (`cells._IDENTIFIER_RE`), and
  `model.normalise_key` keeps an attached, non-empty one, so two overloads are two entries
  (`utilAbs()` and a spaced `Unit (old)` normalise as before).
- Tests: `tests/unit/test_function_names.py`; fixture `SampleCppProject/Layer1/Poly/Overloads.*`.

### View 2: `unitDiagrams` — [engine/views/unit_diagrams.py](../engine/views/unit_diagrams.py)

One Mermaid `.mmd` (and optionally `.png`) per unit into
`output/unit_diagrams/`.
Full logic and layout rules: `docs/spec/SWE3_WIKI.md` — SWE3-SD-03, SWE3-SD-04 (unit diagram).

- `.cpp` units only; filtered by `allowed_modules` when set.
- Layout: partners on the left / right of the **yellow** module box in the centre,
  flowing left-to-right (In-oriented owned interfaces inbound on the left, Out-oriented
  outbound on the right; a mutual partner appears on both sides).
- **3.15:** only edges the unit **owns** (from `calledByIds`, i.e. its callers) are
  drawn; the callee/consumer loop (interfaces this unit *uses*, `callsIds`) is dropped —
  those edges render in the provider unit's own diagram, so every relationship appears
  once model-wide. 3.6 owner-orientation is unchanged; it now operates over the reduced
  (caller-only) edge set.
- The main unit is **blue with a thick border** (`mainUnit` class); sibling units in the module subgraph are blue thin (`internal` class).
- Edges labelled with `interfaceId` values, **blank-line separated** for multi-edge
  (`_edge_label` / `_LABEL_SEP` — see "Edge-label spacing" below).
- Self-calls (callee in the same unit) produce no edge.
- Functions published by a function-pointer table (`addressTakenByUnits`) also draw an
  edge to the registering/consuming unit — they have no caller function, so without it
  the relationship would never be drawn.
- Project root resolved from `dirname(model_dir)` (NOT `output_dir`) so
  grouped output paths work.
- PNG rendered by `mmdc` (mermaid-cli). 60s timeout per diagram.
- **Which mmdc (2026-10-01c).** Every mermaid render command is built by `utils.mmdc_command`
  (`_run_mmdc` and the behaviour view alike): the `minlag/mermaid-cli` docker image when it is
  loaded (never pulled) and a test drawing in it works (`utils.mermaid_in_docker`, once per
  process), else local mmdc as `mmdc_path` finds it. The image's `latest` is mermaid 11, local is
  10.9.5 — see the version caveats below.
- Header uses the **ELK renderer** (`%%{init: {'flowchart': {'defaultRenderer': 'elk'}}}%%`).
  See **"ELK renderer everywhere"** below for the rationale and the version caveats.

#### Edge-label spacing — the ELK options are a no-op here (2026-08-08)

Reported: *"function mapping is difficult to read in the Static Diagram, there is less
space between the lines/labels."* SWE3-SD-03 puts every interface id for a unit pair on ONE
arrow, so a busy edge stacks 10+ ids in a single label; joined with a bare `<br/>` they
render as contiguous rows with no leading.

**Measured, do not re-litigate.** Rendering `Sample-Core_Core` (edges of 1 / 10 / 7 ids)
through the pinned mermaid **10.9.5**:

| variant | PNG |
|---|---|
| baseline | 1374 × 700 |
| `elk.spacing.edgeEdge` + `edgeLabel` + `edgeNode` + `nodeNode` + `layered.spacing.*` | **1374 × 700 — byte-identical** |
| blank-line label separator (text only) | 1374 × 1270 |
| both | 1374 × 1270 |

Mermaid 10.9.5 **silently ignores** the `elk.*` spacing options, so no config block was
added — it would be dead weight that reads as if it does something. Spacing lives in the
**graph text**, in `_edge_label(ifaces)`.

**The whitespace goes between GROUPS, not between rows.** ELK lays every edge's label out in
one column, so a uniform blank line between rows still let two arrows' ids run together —
the reader could see each id but not where one arrow's group ended. Ids on the SAME arrow
stay tight (`_ROW_SEP = "<br/>"`) and each label is padded above and below
(`_GROUP_PAD_ROWS = 2`), so Mermaid's grey label background reads as one block per arrow.
Padding rows are a single space; an empty string renders as no row at all.

The blank-line node-padding hack (`n_extra_lines`) was deliberately **left keyed to edge
count**. Re-keying it to label height was tried and rejected: padding of 10 and 18 lines
both rendered byte-identically to none, because once labels are tall the label column —
not the node — sets the height. Only an absurd 36 lines moved it, and that draws the unit
as a grotesque tall bar.

Not changed, per the user: no label splitting (SWE3-SD-03 mandates the shared arrow), no id
capping (the diagram stays complete), no DOCX width change, and diagram height is
explicitly not a concern. A `to <partner>` header on each block was tried and **reverted**
(`76fa866` / `fb281cb`) — the ask was spacing, not relabelling.

**Private functions are now skipped when building edges.** `interface_tables.py` skips
`visibility == "private"`, but this view never did, so a function annotated `PRIVATE` in
source that still has cross-unit callers (explicit annotation wins in `_fn_is_private`) drew
an edge labelled with a `PIF_*` id that appears in no table — e.g. `PIF_LAYER1_FULL_
READWRITE_01/02`, `PIF_LAYER1_FULL_POINTRECT_01`, `PIF_LAYER1_FULL_TYPES_01`, all called
from `App|Main`. Table and diagram now agree.

`render_mermaid_cached` is content-addressed on the Mermaid text, so changed text
re-renders automatically; no cache wipe needed.

#### ELK renderer everywhere (2026-07-14)

**All** non-placeholder diagram generators now emit the ELK renderer directive
`%%{init: {'flowchart': {'defaultRenderer': 'elk'}}}%%`, replacing the older dagre
headers (`splines: 'ortho'` on unit diagrams; `ranksep`/`nodesep` on the three
component diagrams in [src/docx_exporter.py](../src/docx_exporter.py)). Flowcharts
([builder.py](../src/flowchart/mermaid/builder.py)) were already ELK.

- **Why:** dagre's `splines: 'ortho'` silently fails to route edges orthogonally
  (peripheral edges render diagonal on both mermaid v10 and v11); ELK routes at true 90°.
- **Keep the header minimal** — do NOT copy the flowchart builder's *full* header, whose
  `theme: base` + `themeVariables` override `classDef` fills (nodes go white on v10). The
  one-line `defaultRenderer: elk` directive preserves `classDef` node colours on both versions.
- **Known caveat — inline subgraph `style … fill`** (the unit-diagram yellow module box and
  the component-container yellow box) is **dropped by ELK on mermaid 10.x** (renders default
  purple) but **preserved on 11.x**. Node `classDef` colours survive on both. The component
  container diagram has no edges, so ELK there is purely for consistency.
- **mmdc version caveat for diamonds:** v11's ELK renderer draws diagonal stubs off decision
  diamonds (flowcharts / future behaviour diagrams); **v10 gives clean 90°**. Rectangle-only
  diagrams (unit + component) are unaffected. Net tension: flowcharts want **v10**,
  subgraph-fill styling wants **v11**. The pipeline's [mmdc_path](../src/utils.py#L59) prefers the
  local `node_modules` mmdc (pinned to mermaid **10.9.5** via `@mermaid-js/mermaid-cli ^10.6.1`);
  a global mmdc (currently **11.x**) is only used as a fallback when local deps are absent —
  which is what silently changed flowchart rendering. Run `npm ci` before generating.
- Placeholder generators (`behaviour_diagram_generator.py`, `fake_flowchart_generator.py`,
  disabled behaviour-diagram view) were left on plain `flowchart TD` — not real product output.

### View 3: `behaviourDiagram` — [engine/views/behaviour_diagram.py](../engine/views/behaviour_diagram.py)

Generates one `.mmd` per (current function, external caller) pair via
`SequenceDiagramGenerator` in the
[engine/behaviour_diagram/](../engine/behaviour_diagram/) package.

> **behaviour diagram package replaced — 2026-08-22** (branch `fix/behaviour-diagram`, off `poc-4`; commit
> `9a22f0c` = the transcribed drop-in, later fixes uncommitted). All 7 modules (`generator`, `selector`,
> `tracer`, `mermaid_builder`, `llm_call_description`, `cli`, `utils`) were replaced wholesale with an
> external version; `__init__.py` was left as-is and still matches. What changed that callers care about:
> **(1) `filterMode` is now consumed** — `_get_filter_mode` reads `views.sequenceDiagrams.filterMode`,
> `create_diagram_selector` maps it to one of 5 selector classes. **Default changed** from the old
> `default`→`AllExternalCallersDiagramSelector` to **`skip_within_unit`**, which emits a diagram only when
> the target's own component spans 2+ units. On `SampleCppProject` (3 units, 3 separate components) that
> means **0 diagrams by default** where the old code produced 11 — verified, not theoretical. The old mode
> vocabulary (`all_external_callers`, `single_external_module`, `single_function`, `multi_unit_function`,
> `default`) is **gone**; those strings now fall through to `skip_within_unit` silently.
> **(2) `generate_all_diagrams` return shape changed** `List[str]` → `List[List[str]]` (one description
> list per diagram). This **fixes a silent docx bug**: `_add_behavior_description_table` guards on
> `isinstance(..., list)`, so the old string made the Requirements cell render **empty** in every Dynamic
> Behaviour table. **(3) `skip_within_unit` bridges** — `tracer.trace_forward_within_component` threads an
> `origin` arg so a skipped intra-unit hop re-attributes the downstream cross-unit edge to the last real
> boundary instead of orphaning it. The reachability filter in `generate_diagram_for_caller` is now
> redundant (its own comment says so) and prunes nothing.
> **(4) LLM path rewired to `llm_core`** — the transcribed code imported `_ollama_available` / `_call_llm`
> from `llm_client`, a module deleted in the version2→version3 refactor (it was `src/llm_client.py`, renamed
> to `engine/llm_enrichment.py`; `_ollama_available`→`llm_provider_reachable`, `_call_ollama`→`_call_llm`).
> Both imports failed → `except ImportError` → every description silently fell back to `"X calls Y"`.
> `CallDescriptionGenerator` now builds a real `LlmClient` via `from_config(load_llm_config(config))` into
> the `self._llm_client` field the code already declared but never used, gates on
> `llm.descriptions and llm_provider_reachable(...)` (same pattern as `docx_exporter.py:404`), calls
> `.generate()` inside `tokens.stage("behaviour.call_description")` so calls appear in the LLM report, and
> passes `_get_domain_context(config)` as the system prompt for Task 3.14 anchoring. `except ImportError`
> widened to `except Exception` — `llm_provider_reachable` **raises** `LlmConfigError` on a config missing
> `llmServer.defaultModel`, which would otherwise kill the whole view. (No `llmServer` at all is not
> an error there: it answers False, as for a server that cannot be reached.)
> **(5) A behaviour description is *call*-specific and is NOT the callee's function description.** Both the
> old code and an interim fix here used `functions_data[calleeFn]["description"]` as a fallback; that is
> wrong — it answers "what is this function" where the table asks "why does this caller call it", and the
> docx already prints the function description at `docx_exporter.py:1072/1143/1726`. Fallback chain is now
> **LLM call-description → `"X calls Y"`**, both call-shaped.
> **Bugs fixed in the transcribed code** (it did not run as delivered): `generator.py:322` joined unit ids
> with `_` while `mermaid_builder.py:247` splits on `/` → `IndexError` in **all 5 modes**;
> `generator.get_selection_summary` never returned `summary`; `SkipWithinUnitDiagramSelector.get_selection_summary`
> called `_get_units_in_call_chain`, which only exists on `MultiUnitFunctionDiagramSelector`.
> **Tests:** [tests/unit/test_behaviour_diagram_package.py](../tests/unit/test_behaviour_diagram_package.py) —
> 19 tests, the package's first coverage. Mutation-checked: reintroducing the `_`/`/` bug fails 12 of 19.

**A call bullet the LLM did not write is not left silently (2026-11-18, review SWE3-030).** It fell
back to `X calls Y` for good on any of: `llm.descriptions` off; ONE failed server check (memoised for
the run); neither function described (no LLM call at all); a failed call (the exception swallowed).
`CallDescriptionGenerator` now: tries a call `TRIES` (3) times, `WAIT_SECONDS` apart; after a failed
call rests the server and checks it again `RECHECK_SECONDS` (30) later; with no description on either
end asks with the two functions' code (`_code_context`, `basePath` from the run's metadata, 40 lines
each); records each fallback with its reason (`fell_back`, `counts`). The view's `_second_round`, after
all rows and before the reviewers' corrections, asks once more for every bullet that fell back on the
server or a failed call (`retry_fallbacks`, stops after 3 misses in a row) and replaces it in the rows;
then logs one line -- written by the LLM / in a second round / without it, by reason (a WARNING when
some are left). The LLM off is not retried and is said once. `review/rewrite._row_bullets` no longer
keeps a stored `X calls Y` as the LLM's words: it would have been taught to the cache for good. The
entry call's bullet was already LLM-written on the view's path (`build_diagram_for_caller`); only the
older `generate_diagram` path (`add_backward_calls`) writes it fixed. Tests: the same module.
> Note `tests/unit/test_behaviour_diagram_generator.py`, described in the test-inventory table below, **does
> not exist** — that row is stale.
> **Known gap:** `generator.py` was transcribed from screenshots that ended at line 460; the closing
> `return summary` is reconstructed, and anything after it is unknown.

- Filtered to `allowed_modules` (only generates diagrams for functions inside
  the selected group, but uses the full model so external callers outside the
  group are still discovered).
- Excludes `private` functions.
- Filename: `current_key__caller_key.mmd` (sanitized via `safe_filename`).
- Each `.mmd` currently contains a fixed sample Mermaid string (placeholder).
- Renders to PNG via `mmdc` with the puppeteer config when present.
- Writes `output/behaviour_diagrams/_behaviour_pngs.json`:

```jsonc
{
  "_docxRows": {
    "<module>": {
      "<unit>": [
        { "currentFunctionName": "...", "externalUnitFunction": "...", "pngPath": "..." }
      ]
    }
  }
}
```

This file is what `docx_exporter.py` reads to build the Dynamic Behaviour
section.

### View 4: `flowcharts` — [engine/views/flowcharts.py](../engine/views/flowcharts.py)

Wraps the **real flowchart engine** under `engine/flowchart/`. Steps:

1. Resolves `out_dir = output_dir/flowcharts/`.
2. Builds clang args in four layers (in order):
   - The layer's target args, `model/clang_target_args.json`: Phase 1's (build flags, the
     compiler's folders and macros; 2026-11-25).
   - Manual `clang.clangArgs` from config (if set).
   - `-I<basePath>` from `metadata.json` (always added).
   - **Layer-scoped paths** from `model/clang_include_paths.json` via
     `_resolve_layer_dirs(config, group_name, layer_paths)`: when a group is
     selected, only the dirs belonging to that group's layer are added (e.g.
     group "Sample" → Layer1 dirs only). When no group is selected, dirs from
     all layers are added. This prevents headers from unrelated layers
     polluting the include path for a single-group run.
3. If a group is selected, **filters `functions.json` by module-prefix** and
   writes `model/functions_<group>.json`. The filtered file is passed to the
   engine instead of the full one. (Module-prefix filtering, not units.json
   traversal — see Risk 2 in §16.)
4. Builds the engine command:
   ```
   python engine/flowchart/flowchart_engine.py
       --interface-json <functions[_group].json>
       --metaData-json  model/metadata.json
       --std            c++14
       --out-dir        output/flowcharts
       --llm-url        <baseUrl>/api/generate
       --llm-model      <defaultModel>
       --llm-num-ctx    <numCtx>
       [--knowledge-json model/knowledge_base.json]
       [--clang-arg=... ]+
   ```
5. Runs the subprocess with `cwd=project_root`. Logs full argv on launch.
6. When `renderPng: true`, walks every per-unit JSON in `out_dir`, writes a
   temp `.mmd` per `(unit, function)`, calls `mmdc` (with puppeteer config if
   present), captures the PNG to `<unit>_<func>.png`, deletes the temp file.
   Progress is reported via `core.progress.ProgressReporter`.

   Since then (the step above is the original): the PNG comes from the DOT through
   `render_dot_cached` (the picture cache), and **only for the charts the directory's SWE.3
   document prints** (2026-10-07f, `_pictures_to_draw`): each public function's flowchart and its
   private callees', by the exporter's own rule — `docx_common.printed_flowcharts`, read from the
   `interface_tables.json` beside it and the model; the exporter prints by `flowchart_section` and
   `private_callee_flowcharts` from the same module. Hidden functions count (hiding is Phase 4's
   alone). The other charts keep their JSON, labels and web SVG. Without interface tables to read,
   every chart is drawn as before; a chart an incremental run carried is drawn when it is printed
   and has no picture on disk.

---

### View 5: `utExport` — [engine/views/ut_export.py](../engine/views/ut_export.py) (SWE.4)

The UT test-case files from `test_specs.json`: [UT_EXPORT.md](UT_EXPORT.md).

## 13. The flowchart engine — `engine/flowchart/`

A self-contained C++ → Graphviz **DOT** CFG generator (switched from Mermaid
2026-07-27; the `FlowchartResult.mermaid_script` field name is kept for schema
compat but carries DOT). Invoked as a subprocess by the `flowcharts` view but
can also run standalone.

### Label policy (2026-08-10)

**A label is descriptive prose that names every function the node calls, each
written `Name()` with arguments stripped.** Held constant: the content (every
call present, uniform `Name()` form). Not constant: the phrasing — the name
goes where the code puts it, because `via X()` misattributes the action
whenever the callee only supplies an object rather than performing the work.

| C++ shape | What the call does | Label |
|---|---|---|
| `sz = functionJ();` | supplies a value | Get somethingZ by calling `functionJ()` |
| `functionX()->timeSlot = False;` | supplies the object written | Set the time slot in `functionX()` to False |
| `sa = &functionA()->sa;` | supplies the object read | Update sa with the address of sa in `functionA()` |
| `ServerReplicate(part, id);` | **is** the action | Replicate partition state with `ServerReplicate()` |

Enforced in three places that must agree, all keyed off
[cpp_tokens.py](../engine/flowchart/cpp_tokens.py): the enricher declares
`call_names`, the prompt requires every one of them, and
`enforce_call_names` verifies/repairs afterwards. **Not named** (each has its
own prompt rule): logging macros, assertions, casts, constructors.

### Subpackage layout

```
engine/flowchart/
  flowchart_engine.py        Main entry, orchestrates per-function pipeline
  project_scanner.py         Standalone scanner that builds project_knowledge.json
  config.py                  EngineConfig dataclass (CLI defaults)
  cpp_tokens.py              Single definition of "a call": CPP_KEYWORDS,
                             extract_call_names / render_call / short_name
  models.py                  CfgNode / CfgEdge / ControlFlowGraph / FunctionEntry / …
  ast_engine/
    parser.py                SourceExtractor + TranslationUnitParser
    cfg_builder.py           libclang AST → ControlFlowGraph (handles ASSERT, goto/label, switch/break)
    resolver.py              find_function_cursor — resolve qn+location to a cursor
  pkb/
    builder.py               ProjectKnowledgeBase (in-memory index, BFS callee context)
    knowledge.py             ProjectKnowledge dataclass + load/save
    cache.py                 PkbCache (disk cache keyed by functions.json hash)
  enrichment/
    enricher.py              NodeEnricher — attach PKB context to CFG nodes
  llm/
    prompts.py               SYSTEM_PROMPT + build_user_prompt
    generator.py             LabelGenerator — batched LLM labeling with auto-halving
  mermaid/
    builder.py               build_mermaid(cfg) → Mermaid string
    normalizer.py            label sanitisation
    validator.py             validate_cfg + validate_mermaid
  output/
    writer.py                Per-file JSON output + _summary.json
  tests/
    test_cfg_topo.py         CFG topology asserts
    diagnose_assert.py       Repro for the ASSERT-pollutes-CFG bug
```

### Per-function pipeline (`_process_function`)

1. **Source extraction** — `SourceExtractor.extract_by_lines(file, line, end_line)`
   reads the function body text by line range. A box's code (`get_extent_text`) is cut in the
   line's BYTES, as libclang counts columns (`SourceLines.raw`), and has no comments
   (`cpp_tokens.strip_comments`) -- 2026-11-28, a Korean comment moved the cut -- and no
   preprocessor line: no directive, nor a line of a branch the build skips (`skipped_lines`,
   libclang's skipped ranges) -- 2026-11-28b.
2. **TU parse** — `TranslationUnitParser.get_tu_full(abs_path)` parses the
   file with bodies (cached per-file).
3. **Cursor resolution** — `find_function_cursor(tu, func_entry, abs_path)`.
   Strategy 1 is direct position lookup using `loc.file.name == abs_path`;
   fallback strategies use qualified name + line range.
4. **CFG build** — `CFGBuilder.build(func_cursor, func_entry)`. Walks AST
   traversal that distinguishes statement nodes (`IF_STMT`, `FOR_STMT`,
   `WHILE_STMT`, `DO_STMT`, `CXX_FOR_RANGE_STMT`, `SWITCH_STMT`, `RETURN_STMT`,
   `BREAK_STMT`, `CONTINUE_STMT`, `CXX_TRY_STMT`, `GOTO_STMT`, `LABEL_STMT`)
   from sequential statement segments. Rules are absolute:
   - structural truth comes only from the AST (no heuristics)
   - loop back-edges are explicit
   - `break` → after-loop / after-switch
   - `continue` → loop head
   - `return` → END node
   - all open exits connect to the next sequential node
5. **ASSERT filtering** — `_collect_assert_locations(src_lines)` pre-builds a
   `frozenset` of `(line, col)` pairs by regex-scanning source for assert
   macro calls (`ASSERT(`, `static_assert(`, `(?:[A-Z][A-Z0-9_]*_)*ASSERT(`).
   The CFG traversal then does O(1) lookups against
   `cursor.extent.start.line/.column` (NOT `get_expansion_location()`, which
   was the original bug source) and skips ASSERTs so they don't pollute the
   diagram. **Do not modify this code without re-running
   `tests/diagnose_assert.py`** — the linter has previously reverted this fix.
6. **Enrichment** — `NodeEnricher.enrich(cfg, func_entry)` attaches PKB
   context (callee descriptions, type meanings, project-knowledge comments).
   Also emits **`call_names`** — every call in the node via
   `cpp_tokens.extract_call_names`, in source order, receiver kept
   (`doc.AddMember`), with known type names excluded so constructors don't
   register as calls. This is the list the label naming rule is written
   against; `function_calls` is a PKB-resolved subset capped at 3 and carries
   descriptions only.
7. **Optional CFG simplification** (version3) — if
   `llm.enrichment.cfgSimplification=true` and the CFG has >15 labelable
   nodes, `LabelGenerator._simplify_cfg()` asks the LLM for a merge/drop
   plan: `{"merge": [["N3","N4"], ["N7","N8","N9"]], "drop": ["N12"]}`.
   Safety constraints enforced AFTER the LLM replies (regardless of what it
   proposed):
   - Only merges **strict linear chains**: each inner node has exactly one
     predecessor (= its prev-in-group) and one successor (= its next-in-group).
     `_is_linear_chain()` verifies this on the live `cfg.edges`.
   - Only drops nodes with one incoming and one outgoing edge
     (`_has_single_in_single_out`). Merges are capped at 2–4 nodes per group.
   - Only touches `NodeType.ACTION` — decisions, loops, switches, returns,
     breaks, continues, and case nodes are never offered to the LLM and
     never mutated.
   - Uses `extract_and_validate()` to parse the JSON plan.
8. **LLM labeling** — `LabelGenerator.label_cfg(cfg, func_entry, source, base)`
   batches up to `BATCH_SIZE=4` nodes per LLM call. Two failure modes are
   handled differently:
   - Empty response (`raw=None`, prompt > num_ctx) → retry **without** any
     "retry note" (would inflate the prompt). After all retries fail, the
     batch is auto-halved and recursed up to depth 3. This adapts to any
     model's actual context window without manual tuning.
   - Bad JSON / missing nodes → append a targeted retry note with the failing
     `node_id`s so the LLM can correct precisely.
   Version3: JSON parsing routes through `llm_core.structured_output.parse_label_response()`
   which handles markdown fences, trailing commas, single quotes, and
   partial/missing braces — significantly fewer fallback labels than the
   version2 ad-hoc `_extract_json()` path. `MAX_PROMPT_CHARS=6000` stays as
   a legacy-standalone fallback only; the coherence pass now sizes via
   `ContextBudget(task="cfg_coherence")` when `max_context_tokens` is
   threaded in (it is, from `flowchart_engine.py`).
9. **Coherence pass** — `_coherence_pass()` normalises terminology and
   phrasing across all labels in one LLM call. Version3: prompt strengthened
   (inconsistent terminology, passive voice, too-literal vs. too-abstract
   labels, decision nodes without "?"). Sized via
   `_fits_coherence_budget()` using the authoritative
   `self._max_context_tokens` — no more `getattr(client, "_num_ctx", 8192)`
   fallback.
9b. **Call-name enforcement** — `generator.enforce_call_names(cfg)`,
    deterministic, no LLM. Runs **last**, after the coherence pass, so a
    coherence rewrite can't strip a name back out. Two steps per node:
    normalise existing mentions to `Name()` (arguments stripped, bare
    identifiers parenthesised), then append names with no mention at all as a
    trailing `<br/>Calls: X()` segment. The appended form is deliberately not
    a connector phrase — the pass can't know where the name belongs in the
    sentence, and inventing one produces the mechanical "… via X()" filler the
    prompt forbids. **Prose safety:** a bare word is only converted when
    `_is_identifier_shaped` says it can't be English (qualified/member,
    snake_case, or an internal capital), otherwise "Validate the request"
    becomes "Validate() the request"; ambiguous bare words count as absent and
    are appended instead. Also normalises the raw-C++ fallback labels
    (`result = add(result, a)` → `result = add()`). A per-function append count
    is logged — a high count means the prompt isn't landing, which is the thing
    to fix, not this pass.
10. **Validation** — `validate_cfg(cfg)` then `validate_mermaid(script)`.
    Failures are logged at WARNING but don't abort the run.
11. **Build DOT** — `build_dot(cfg)`. (`_escape` turns `<br/>` into the DOT
    line-break sequence, which is how the enforcement pass's appended segment
    renders.)

Steps 8–9b are `_label_chart` (2026-10-07e): the cached labels (keyed by the source and the model)
when every node is covered, else the LLM's, cached unless a node fell back. Before the first chart the
LLM labels, `_with_current_descriptions` lays the model's descriptions over the knowledge base Phase 2
wrote — the context packet reads a chart's purpose and its callers', callees' and globals' descriptions
there, and a reviewer's save changes the model alone. **Writing charts again** (an update, FAST_WORD_FILE_UPDATES
P5): `--rewrite-labels <request>` names charts that skip the cache; their new labels replace the cached
ones (`_replace_labels`) and each is appended to the request's report — unless a node fell back, when
the chart keeps its earlier labels. `--only-rewrite` charts those functions alone; the flowcharts view
then splices them into the stored unit files (`_splice_rewritten`) and puts every other file back.
`_flush_labels` lands the label cache's buffered writes once every chart is labelled: without it a run's
last minute of labels was lost at exit.

### A header libclang cannot find (2026-10-14i)

Firmware is compiled with armclang and parsed with libclang: a toolchain header (`stdio.h`) or a
project header outside the include paths may be missing. `PARSE_KEEP_GOING`
(`core/clang_options.py`, both parsers) keeps the parse going, and a statement that uses a name of
the missing header stays in the tree as an `UNEXPOSED_EXPR` with its text — so `if (p == NULL)
{ printf(...); }` keeps its decision and both branches (measured on LLVM 21).

What clang does NOT keep: `case X:` when `X` is an enum value or a macro of the missing header.
It makes no `CASE_STMT` and leaves the case's statements loose in the switch body, and
`CFGBuilder._flatten_switch_cases` took only statements under a kept case (loose ones before the
first case were dropped, later ones appended to the previous case after its `break`). Now
`_dropped_case_labels` reads `case ...:` / `default:` from the body's own tokens at its own
brace depth (a nested switch's labels are its own), keeps those with no CASE/DEFAULT cursor at
that position, and `_flatten_with_dropped_labels` assigns every statement to the label before it
by source position. A switch clang understood takes the unchanged walk (no dropped label → the
old code path), so no existing graph moves. SWE.4's Test Steps come from the same graph.

Still lost, by nature: a `#if` / `#ifdef` branch on a macro of the missing header. Defining a
host macro (`_WIN32`) in `clang.clangArgs` does not make a header reachable; it switches the
code's own `#ifdef _WIN32` branches on and its target branches off. The fix for a missing header
is its include directory: `armCompiler.path` (the compiler's own, 2026-11-25), `-isystem <dir>`
in `clang.clangArgs`, or the core's `compileCommands`. Phase 1's summary names every header not found, with how many TUs asked for
it (`parser._diag_missing_headers`, 2026-10-14k): `N header(s) not found -- add their folders ...:
stdio.h (12 files), ...`. Tests: `tests/unit/test_cfg_missing_header.py`; fixture
`SampleCppProject/Layer1/Diag/MissingHeaderSwitch*.cpp`.

### A block in braces, an empty branch, and the case labels (2026-11-12d, -e; review SWE3-010, -011, -012)

A `{ ... }` written inside a statement list (`_process_compound`, `_process_case_stmts`) was not
in `_CONTROL_FLOW_KINDS`, so it was folded into an ACTION box with its text: a `return` or
`break` in it was lost and the box flowed on. Seen at review as a Return pointing at the next
step -- the `else` of an `#if` whose macro is off leaves `if (c) { { return X; } }` -- and a
braced `case X: { ...; break; }` fell into the next case. `CFGBuilder._holds_control_flow` now
opens a block that holds a return, break, continue, goto, branch or loop (directly or in a nested
block; ASSERTs do not count); a block of plain statements stays one box, as before. Node ids are
positions, so a function with such a block renumbers (its label corrections orphan, HANDOVER
§4.13); the sample had none -- all 401 graphs unchanged, measured.

`dot_builder`: a switch head's edges no longer carry a `taillabel` -- every case edge leaves the
same diamond and Graphviz makes no room for taillabels, so they piled up on top of each other.
`_case_edge_def` gives one edge per target box with a plain `label` (mid-edge, room of its own),
the cases' constants a line each; `_case_value` drops `case ` and a qualified name's scope
(`case Type::eREAD` -> `eREAD`) and keeps any other value whole (`1` stays `1`; through
`normalize_edge_label` it would read `Yes`). DOT only: the CFG keeps one edge per case with its
`case ...` label, which SWE.4's Test Steps read. Yes/No stay taillabels. Measured on the sample:
only the 5 switch functions' DOT moved. An incremental run keeps an unchanged function's old
chart (BACKLOG IN-7): the review site needs a fresh run to see either fix. Rules: SWE3-FD-02.6,
.7. Tests: `test_cfg_missing_header.py` (end); fixture `Layer1/Flow/Flowcharts.cpp`
`fnReturnInBraces`, `fnSwitchBracedCase`.

An empty branch (2026-11-12e): `_process_if` drew no arrow for a `then` or `else` with no statement --
`{ }`, or one an `#if` whose macro is off or an ASSERT emptied -- so that side of the decision was
missing (one cause of SWE3-012's symptom). It now goes on to the next statement (an open exit with
its Yes / No). An empty loop body (`while (!ready) { }`) loops on its head (a Yes self-edge, a back
edge to `dot_builder`); an empty `do { } while (c);` used to return no entry, so the loop was cut out
of the chart -- its head is now the entry. Only edges are added, never nodes: no node id moves, so no
label correction orphans. SWE.4: the Yes leg of an empty loop reads `Yes: continue.`, and the walk
goes on after the loop (with only a No leg, `walk` returned there and dropped the steps after it).
Measured: no sample function had one (405 graphs unchanged); fixtures `fnEmptyThen`, `fnEmptyElse`,
`fnWaitReady` (while), `fnWaitIdle` (do-while), `fnTextLength` (for); rule SWE3-FD-02.8.

A `continue` in a switch case (2026-11-12f): `_process_switch` passed a case's `break` on (it ends
the switch) but dropped its `continue`, so the CONTINUE box had no arrow -- a dead end in a loop
around a switch, the firmware state-machine shape. `_process_switch_body` now returns the cases'
continues and the switch hands them to the enclosing loop. Measured: 405 sample graphs unchanged;
fixture `fnSwitchContinue`; rule SWE3-FD-02.6. Seen at the same time, NOT changed: a switch with no
`default` has no arrow for "no case matches" -- whether to draw one (and how SWE.4 reads it) is open.

### Labels true to their code (2026-11-18, review SWE3-013, -014)

A label is LLM text on a box of code; `llm/generator.guard_labels` keeps it true to that code. (1) A
DECISION's or LOOP_HEAD's label may name no number its code lacks, and must name every number but 0
and 1 (put in words: "empty", "non-zero") and every constant name -- ALL_CAPS of two characters or
more, or an `e`/`k` enumerator; NULL / TRUE / FALSE / VOID and names before `(` aside
(`label_keeps_values`). (2) Two boxes whose code differs never share a label (punctuation and case
aside; fixed-text kinds -- break, continue, default -- excluded). A label that breaks either goes back
to its first-pass label when that one keeps them, else to `_fallback_label` ("Check: retry > 3?").
Runs in `label_cfg` after the coherence pass and before the call names, AND on cached labels
(`flowchart_engine._label_chart`): the label cache is keyed by the source, so labels cached before
the guard would be served for good. Guard-replaced labels are not "fallbacks" for the cache (they
are deterministic), so the chart is cached as usual. The coherence pass now sees each box's code
(160 characters), and is told to keep numbers, constants and different steps apart: shown labels
alone, it evened "Set speed to 10" / "to 2" into one label. Without the LLM every label is its code,
so the guard changes nothing there (measured: whole sample). Strict on constants by decision
(2026-11-18): `if (retry > MAX_RETRY)` written "above maximum?" falls back to the code. Fixture
`fnRetrySpeed`; tests in `tests/unit/test_call_name_labels.py`.

### A branch drawn without its arrow is listed (2026-11-24b, review SWE3-012, -008)

`mermaid/validator.missing_sides(cfg)` lists each DECISION and LOOP_HEAD without both its Yes
and No edge, and each SWITCH_HEAD with no edge. `flowchart_engine._finish_chart` notes them
(`_note_missing_sides`, thread-safe) and the run ends with a WARNING count, then each one at INFO
(200 at most, the rest at DEBUG): `branch missing: file:line function  code -- what`. Nothing is
repaired: the list is what to read at a review site, where the code is. The sample's 424
functions list none. SWE3-008 (a branch lost behind a header libclang cannot find): an `if` on
any name from that header keeps both arrows -- an enum value, a macro, a function, a type, a
`while`, an `else if` chain, measured; only an `#if` on its macro drops a branch, which is
SWE3-017. Tests: `tests/unit/test_cfg_missing_header.py` (`test_every_decision_has_both_arrows`,
`test_a_dropped_arrow_is_listed`, `test_an_if_on_a_missing_header_keeps_both_arrows`).

### `LIBCLANG_PATH` env var (feat/test-framework)

At import time, `flowchart_engine.py` checks `os.environ["LIBCLANG_PATH"]`.
If set (and the path is a file), it calls
`clang.cindex.Config.set_library_file(path)` before any libclang call.
Without it, the engine reads `llvm.libPath` from its own config load (config.local.json's,
whatever config is injected), as `parser.py` does.

### LLM client construction + banner + enrichment config (version3)

At the top of `run()`, [engine/flowchart/flowchart_engine.py](../engine/flowchart/flowchart_engine.py)
calls `_load_analyzer_llm_config()` which walks `cwd` and one parent for
`engine/config/config.defaults.json`, loads it with `utils.load_config`, then resolves it
strictly with `utils.load_llm_config` (raising `LlmConfigError` with the
specific failing field on any invalid input). The resolved llm_cfg is
displayed via `format_llm_config_banner()` before any real work begins, so
the subprocess is self-documenting.

`_build_llm_client(config, llm_cfg_resolved)` then builds the `LlmClient`:
- When the analyzer config is reachable: `llm_core.client.from_config(llm_cfg)` —
  provider, custom headers, retries, and API key all flow through. CLI
  `--llm-num-ctx` still wins if it is explicitly larger than the config
  value (useful for one-off standalone invocations).
- When running outside the analyzer tree: falls back to the legacy
  positional constructor (Ollama only, backwards compatible).

The `LabelGenerator` is constructed with two version3 parameters threaded
from the resolved config:
- `enrichment_config=llm_cfg["enrichment"]` — feature flags.
- `max_context_tokens=resolve_max_tokens(llm_cfg)` — authoritative
  budget used by the coherence pass and CFG simplification pass. This
  replaces the old `getattr(client, "_num_ctx", 8192)` fallback.

A log line `Coherence/simplify budget = N tokens (provider=…)` is printed
right after the banner.

### PKB caching

`pkb.cache.PkbCache` keys on the SHA of `functions.json` text. If unchanged,
the in-memory PKB is restored from disk under `.flowchart_cache/`. Pass
`--no-cache` to force rebuild.

### project_scanner.py (separate tool)

A standalone scanner that walks every C++ source file under `--project-dir`
with libclang and writes a richer `project_knowledge.json`: function
signatures + Doxygen comments + call graph + enum definitions with per-value
comments + `#define`s with values + typedefs + struct member fields. With
`--llm-summarize`, also runs the 4-level hierarchy summarization.

This tool is **not** in the standard run.py pipeline — it's used to bootstrap
a richer knowledge base for projects where the analyzer's `model_deriver`
output isn't enough. The flowchart engine accepts either kind of knowledge
file via `--knowledge-json`.

### Outputs

Per source file: `out_dir/<source_file_name>.json` containing
`[{name, flowchart}, …]`. Plus `_summary.json` with per-file counts -- the engine's LAST write, so the
flowcharts view takes a non-zero exit with a `_summary.json` written since launch as a crash on the way
out (libclang's at shutdown, 0xC0000005) and uses the output, with a warning
(`views.flowcharts.engine_finished`, 2026-10-29b); before, it dropped the component's charts and SVGs.

---

## 14. Phase 4 — `engine/docx_exporter.py`

### Entry: `export_docx(json_path, docx_path, selected_group)`

- `json_path` defaults to `output/interface_tables.json`.
- `artifacts_dir = os.path.dirname(json_path)` — every PNG path, every
  flowchart JSON, every behaviour-pngs file is resolved relative to this.
  This is the critical fix for grouped output (`output/<group>/`).
- Loads `model/functions.json`, `globalVariables.json`, `units.json`,
  `dataDictionary.json`.
- Loads abbreviations from `config.llm.abbreviationsPath`.
- Iterates modules in sorted order.

### Function hiding (Phase 4 only, no Phase 3 needed)

Functions can be hidden from DOCX output without re-running Phase 3.
The `hidden` flag lives in `model/functions.json` per function entry:
`{"hidden": true, ...}`. It is set via the UI (§14b) and never written
by any pipeline phase.

At the top of `export_docx`, after loading `functions_data`:
- `_hidden_fids` — set of all fids where `hidden == True`.
- `_hidden_by_mod_unit` — `(module, unit) → set of base function names`,
  built from `_hidden_fids` for the Dynamic Behaviour lookup.

What is filtered in Phase 4:

| Output | Filtered? |
|---|---|
| Interface table entries | ✅ fid not in `_hidden_fids` |
| Per-function DOCX section + its flowchart | ✅ iface excluded before loop |
| Private callee flowcharts | ✅ callee_fid not in `_hidden_fids` |
| Dynamic Behaviour entries | ✅ currentFunctionName in `_hidden_by_mod_unit` |
| Component/Unit description table | ✅ uses already-filtered interfaces |
| Unit diagram PNG | ❌ pre-rendered in Phase 3 |
| Behaviour diagram PNG | ❌ pre-rendered in Phase 3 |
| Module container/header PNG | ❌ pre-rendered in Phase 3 |

Pre-rendered PNGs from Phase 3 are embedded as-is — they still show
hidden functions as nodes. Only text sections are filterable in Phase 4.

### CLI

```
python engine/docx_exporter.py [json_path] [docx_path] [--selected-group <name>]
```

`--selected-group` is stripped before positional parsing.

### Cover page (`_build_cover_page`)

Rendered as the first page before the TOC. Layout (top → bottom):

- **Project name** — 54 pt, bold, navy (`#1E3C78`), thick double underline, right-aligned. Read from `model/metadata.json → projectName`.
- **Subtitle** — `"Software Detailed Design Specification  —  <group>"` (16 pt bold navy, right-aligned). Group label: `selected_group` with `-`→space, or joined `selected_components`, or `"All Components"`.
- **Version** — `"Version 1.0.0"` (12 pt, right-aligned). Hardcoded default; override via `_build_cover_page(..., version=...)`.
- **Date** — `YYYY-MM-DD` of export run (12 pt, right-aligned).
- **Copyright image** — `assets/copyright.png`, 2.6 in wide, left-aligned. Falls back to plain text if file missing.
- **Copyright text** — one line below the image, 8 pt, gray (`#808080`), left-aligned. Defaults to `"© <year> All Rights Reserved."`. Override via `config.docx.copyrightText`.
- **Bottom arc** — `assets/bottom_arc.png`, full body width, centered. Omitted if file missing.
- Page break added after cover before TOC.

**OOXML note:** `w:spacing` must appear before `w:jc` in `w:pPr` — Word silently ignores alignment if order is wrong. Both XML manipulation and `para.alignment` API are set together as belt-and-suspenders.

### DOCX section structure

```
[Cover page — see above]
[Table of Contents — _add_toc(); field ' TOC \o "1-4" \h \z \u '; covers Headings 1-4;
 w:updateFields=true auto-updates on open; placeholder text shown until field is refreshed]
1 Introduction                                                 (Heading 1)
  1.1 Purpose   — text from config.docx.introduction.purpose
  1.2 Scope     — scopeIntro text, then component names (• bullet each),
                  then scopeBody text, then scopeItems (- dash each)
                  (config.docx.introduction.scopeIntro/scopeBody/scopeItems)
  1.3 Terms, Abbreviations and Definitions
2 <ModuleName>                                                 (Heading 1)
  2.1 Static Design                                            (Heading 2)
    [Module container diagram — light-yellow subgraph box, blue unit nodes inside (TB)]
    [Horizontal rule]
    [Header dependency diagram — BT flowchart, header nodes at top, source nodes below]
    [Component / Unit table — Component | Unit | Description | Note]
    2.1.1 <UnitName>                                           (Heading 3)
      [Unit diagram PNG if available]
      2.1.1.1 unit header                                      (Heading 4)
        Path: <path/without/extension>
        [Unit header table — globals/typedef/enum/define | information]
      2.1.1.2 unit interface                                   (Heading 4)
        [Interface table — 8 cols, see below]
      2.1.1.3 <UnitName>-<FuncName>                            (Heading 4)
        [Flowchart table — 5 rows, see below]
      ... one Heading-4 sub-section per **function** (globals excluded) ...
  2.2 Dynamic Behaviour                                        (Heading 2)
    2.2.1 <UnitName> - <FuncName> (<ExternalUnitFunc>)         (Heading 3)
      [Behaviour description table]
      [Behaviour PNG if rendered]
N Code Metrics, Coding Rule, Test Coverage                     (Heading 1)
Appendix A. Design Guideline                                   (Heading 1)
```

### Module container diagram (`_build_module_container_mermaid`)

Mermaid TB `subgraph` — light-yellow container (`fill:#fef9c3, stroke:#fbbf24`)
holding all unit nodes as blue boxes (`fill:#2563eb`). Rendered into
`artifacts_dir/module_container_diagrams/<module>.png` at 6 inches wide.
Appears first under `{N}.1 Static Design`, followed by a horizontal rule.

### Header dependency diagram (`_build_module_header_dependency_mermaid`)

Mermaid BT flowchart (no outer box): header nodes at top (dark, `fill:#1e293b`),
source file nodes at bottom (blue, `fill:#2563eb`), edges `source → header`.
Node labels strip extensions — headers show `<name>\nHeader`, sources show `<name>`.
Only same-module headers are shown; folder prefix is derived from unit paths
(not module name, since config module name ≠ filesystem folder). Rendered into
`artifacts_dir/module_header_dependency_diagrams/<module>.png` at 6 inches wide.
Appears after the horizontal rule, before the Component/Unit table.
`includedHeaders` field populated in `units.json` by `model_deriver._read_local_includes`
during Phase 2 — re-run from Phase 2 after any source tree changes.

### Component/Unit table (`_add_component_unit_table`)

4 columns: Component | Unit | Description | Note

Description derivation:
1. If LLM available → `llm_enrichment.get_unit_description(unit_name, fn_items, gv_items, config, abbreviations)` produces a summary (≤25 words).
2. Fallback → join all function/global descriptions, truncate to 120 chars.
3. Final result truncated to **140 chars max** (hardcoded).
4. Note column is always `N/A`.

The Component column is merged vertically across all unit rows of a module.

### Unit header table (`_build_unit_header_table`)

2 columns: `global variables / typedef / enum / define` | `information`

Rows from:
- **Globals** (`globalVariables.json`) — private excluded, declaration read
  from source line, value from `initializer`.
- **Typedefs** (`dataDictionary`) — declaration snippet from source; info
  column shows enum values for typedef-to-enum, struct description for
  typedef-to-struct, else `NA`. Multiple aliases from the same declaration
  (`typedef struct {…} one_s, *one_s_2;`) are suppressed: libclang stores
  each alias as a separate `TYPEDEF_DECL` at the line where the alias name
  appears (e.g. `} one_s, *one_s_2;`), so `_read_decl_snippet` returns
  `"-"` for those entries (line doesn't start with `typedef`). Any typedef
  whose snippet is `"-"` is skipped entirely — the full declaration is
  always emitted by the entry at the actual `typedef struct` line.
- **Enums** — declaration snippet; info column is `NAME=value, …`.
- **Defines** — full macro text; info column is the value. Include guards
  (`#define __FILE_NAME_H__` — empty value, name matches
  `^_*[A-Z][A-Z0-9_]*(?:_H|_HPP)_*$`) are skipped.

Struct, class and union entries are listed in their own right (since 2026-09-23b), and through a
`typedef struct {…} Name;` too. Deduplicates by declaration text, preferring richer `name=value` info.

Details of this output that SWE3_WIKI leaves out: [SWE3_RULE_DETAILS.md](SWE3_RULE_DETAILS.md).

### Interface table (`_add_interface_table`)

8 columns: Interface ID | Interface Name | Information | Data Type |
Data Range | Direction(In/Out) | Source/Destination | Interface Type

- Functions: `Data Type` = `; `.join of param types (or `VOID` if none), then a
  second line `return: <returnType>`. `void` (any casing) is displayed as `VOID`;
  other types render verbatim. `Data Range` = `; `.join of param ranges from
  `get_range()`, then a second line `return: <returnRange>` where `returnRange` is
  `get_range(returnType)` (the view enriches each function entry with `returnRange`;
  a void return shows range `NA`, not a range value). When a function has **no** captured return type the
  `return:` line is omitted from both columns (not shown as `VOID`/`NA`). The `\n`
  renders as a Word line break in DOCX and needs `whitespace-pre-line` on the web
  cell (`DocumentInspectorPage.tsx`); the compare/diff view flattens it to a space
  via `_table_to_markdown`. Return type is captured verbatim from Clang's canonical
  spelling (`parser.py` unchanged — a `VOID` **macro** resolves to `void` via
  `--macros`, then the renderer uppercases it back to `VOID`).
- Globals: `Data Type` = variable type; `Data Range` from data dictionary.
- Private functions/globals are already filtered out by Phase 3.
- `Interface Name` is generated by `_readable_label(qn)` (strip prefixes,
  underscores → spaces).

### Flowchart table per interface (`_add_flowchart_table`)

The per-interface loop (`2.1.1.3`, `2.1.1.4`, …) iterates **functions only**
— global variable entries are excluded from this loop even though they appear
in the interface table above. Globals have no flowchart section.

5-row table: Requirements | Risk | Capacity(Density) | Input Name | Output Name

Requirements cell contains:
1. Function description (or function name as fallback).
2. The function's own flowchart (PNG if available, else Mermaid text)
   labelled with the signature `returnType functionName(params)`.
3. Each **private callee's** flowchart labelled with its signature, deduped
   per unit via a `rendered_private_fids` set so the same private helper isn't
   embedded twice.

Input/Output Name = `inputName` / `outputName` from
`functions.json`. Risk = `"Medium"` (hardcoded). Capacity(Density) =
`"Common"` (hardcoded).

### Dynamic Behaviour section

Reads `artifacts_dir/behaviour_diagrams/_behaviour_pngs.json`. For every
`(module, unit, [{currentFunctionName, externalUnitFunction, pngPath}])`:
- Heading: `<sec>.2.<idx> <unitName> - <functionName> (<externalUnitFunction>)`
- Behaviour description table (`_add_behavior_description_table`) with input/output names from the model.
- Embedded PNG if `pngPath` is non-empty and exists.

---

