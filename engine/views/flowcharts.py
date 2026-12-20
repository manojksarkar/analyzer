import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

from .registry import register
from core.config import normalize_clang_args
from core.macro_input import args_for_scope, normalize_scoped_args
from utils import (
    KEY_SEP, log, safe_filename, os_type, render_dot_cached, render_dot_many,
    FLOWCHART_SVG_MAX_BOXES, count_dot_boxes, render_dot_svgs, svg_content_key, svg_file_key,
)
from core.flowchart_svg import svg_file_name
from core.subprocess_util import log_stderr_tail, run_streaming


def _project_root() -> str:
    """The CODE root, for resolving tools and assets.

    Deliberately NOT derived from model_dir. These views need `node_modules/.bin/mmdc` and
    `engine/config/render_dot.mjs`, which live at the code root (the picture caches are data,
    `utils.picture_cache_dir`) — while model_dir is DATA whose location moves (per-version
    dirs, an isolated test root). The old `dirname(model_dir)` coupled the two, which is why flowcharts.py
    needed a "walk up one extra level" special case, and why relocating model/ would have
    silently pointed the renderer at a directory with no render script in it: the render
    simply returns False and the flowchart never appears.
    """
    from core.paths import paths
    return paths().project_root


def _output_root() -> str:
    """The root of THIS run's rendered output tree (versions/<ver>/output since B1).

    Separate from `_project_root()` on purpose: one answers "where is the code/tooling", the
    other "where does this run write". They were the same directory before output moved,
    which is why a single `project_root` served both — and why conflating them now would
    break carry-forward without any error.
    """
    from core.paths import paths
    return paths().output_dir



# PNG slicing thresholds: split a flowchart PNG across Word pages when it is too tall to
# embed at _SLICE_EMBED_WIDTH_IN without shrinking it illegibly.
_SLICE_EMBED_WIDTH_IN = 4.0
_SLICE_USABLE_HEIGHT_IN = 7.5
_SLICE_MAX_ASPECT        = _SLICE_USABLE_HEIGHT_IN / _SLICE_EMBED_WIDTH_IN # ~1.875
_SLICE_THRESHOLD_FACTOR  = 1.15
_SLICE_WIDE_LIMIT        = 1.50
_SLICE_WHITE_CUTOFF      = 250
_SLICE_WINDOW_PRIMARY    = 0.15
_SLICE_WINDOW_FALLBACK   = 0.20
_SLICE_MIN_TAIL_FRACTION = 0.20


def _baseline_flowchart_dir(plan, model_dir_abs, out_dir):
    """Locate the baseline version's flowchart dir mirroring this out_dir, or None."""
    base_ver_dir = plan.get("baselineVersionDir")
    if not base_ver_dir:
        return None

    # Anchored on the run's OUTPUT root, not the code root: since B1 a run renders into
    # versions/<ver>/output, so "<code root>/output" is no longer an ancestor of out_dir and
    # relpath would yield a ../.. path resolving to nothing — silently disabling flowchart
    # carry-forward while the report still counts the entries it MEANT to carry.
    rel = os.path.relpath(out_dir, _output_root())
    cand = os.path.join(base_ver_dir, "output", rel)
    return cand if os.path.isdir(cand) else None


def _carry_forward_flowcharts(base_fc, out_dir):
    """Copy every baseline flowchart JSON + PNG + SVG into out_dir (engine then overwrites
    the changed files' JSONs; the merge restores unchanged functions). Returns count.
    An SVG whose chart then changes is redrawn by write_flowchart_svgs (its key no longer
    matches), so carrying them only saves drawing the unchanged ones again."""
    carried = 0

    for fn in os.listdir(base_fc):
        if fn == "_summary.json":
            continue

        if fn.endswith(".json") or fn.endswith(".png") or fn.endswith(".svg"):
            shutil.copyfile(
                os.path.join(base_fc, fn),
                os.path.join(out_dir, fn)
            )

            if fn.endswith(".json"):
                carried += 1

    log(
        f"incremental: carried forward {carried} baseline flowchart file(s) (+images)",
        "flowcharts"
    )
    return carried


def _splice_function_pngs(src_fc_dir, out_dir, stem, qn) -> int:
    """Replace one function's carried images with the source version's. Returns the count.

    A flowchart too tall for a single image is written as `<stem>_<qn>_part_1_of_N.png`
    ... `_part_N_of_N.png`, and then `<stem>_<qn>.png` does not exist at all. Copying only
    that one name spliced nothing for those functions -- silently, since the carried
    baseline images were already in place and a missing source file is not an error. The
    result was a big flowchart keeping the previous version's picture while a small one
    beside it updated, in the same unit, on the same run.

    Carried images are removed first: a part count that SHRANK (3 pages down to 2) would
    otherwise leave `_part_3_of_3.png` behind for the document to find.
    """
    if not (src_fc_dir and os.path.isdir(src_fc_dir) and os.path.isdir(out_dir)):
        return 0
    prefix = f"{stem}_{safe_filename(qn)}"

    def mine(f):
        # Exact name or a part of it -- never a longer function name that starts the same.
        return f.endswith(".png") and (f == prefix + ".png"
                                       or f.startswith(prefix + "_part_"))

    # Read the source list BEFORE deleting anything. If src and out resolve to the same
    # directory -- a reuse index pointing a function at its own version -- deleting first
    # would remove the images and then find nothing to copy back, losing them outright.
    # Same directory means the images are already the ones wanted, so there is nothing to do.
    src_names = [f for f in os.listdir(src_fc_dir) if mine(f)]
    if os.path.normcase(os.path.abspath(src_fc_dir)) == os.path.normcase(os.path.abspath(out_dir)):
        return len(src_names)

    for f in os.listdir(out_dir):
        if mine(f):
            try:
                os.remove(os.path.join(out_dir, f))
            except OSError:
                pass
    copied = 0
    for f in os.listdir(src_fc_dir):
        if mine(f):
            shutil.copyfile(os.path.join(src_fc_dir, f), os.path.join(out_dir, f))
            copied += 1
    return copied


def _prune_orphan_flowcharts(out_dir, valid_stems):
    """Move/rename cleanup (M3.x): drop carried flowchart artifacts for source-file stems
    no longer present in the current model (a deleted or RENAMED file), so the version's
    output carries no stale units. JSON files are <stem>.json; images <stem>_<func>.png/.svg.
    Skips pruning when `valid_stems` is empty (avoids nuking everything on a load glitch)."""

    valid = set(valid_stems)
    if not valid:
        return 0

    try:
        names = os.listdir(out_dir)
    except OSError:
        return 0

    orphan = [
        fn[:-5]
        for fn in names
        if fn.endswith(".json")
        and fn != "_summary.json"
        and fn[:-5] not in valid
    ]

    if not orphan:
        return 0

    removed = 0

    for fn in names:
        if fn == "_summary.json":
            continue

        is_orphan = (
            (fn.endswith(".json") and fn[:-5] in orphan)
            or (
                (fn.endswith(".png") or fn.endswith(".svg"))
                and any(fn.startswith(s + "_") for s in orphan)
            )
        )

        if is_orphan:
            try:
                os.unlink(os.path.join(out_dir, fn))
                removed += 1
            except OSError:
                pass

    log(
        f"incremental: pruned {removed} orphan flowchart artifact(s) for {len(orphan)} "
        f"removed/renamed unit(s): {sorted(orphan)}",
        "flowcharts"
    )

    return removed


def _source_unit_flowchart(version_dir, unit):
    """M3.7b: return (flowcharts_dir, {name: entry}) for unit's flowchart JSON anywhere
    under a version's output (handles scoped output/<scope>/flowcharts/), or (None, {})."""

    out_root = os.path.join(version_dir, "output")

    if not os.path.isdir(out_root):
        return None, {}

    for r, d, _f in os.walk(out_root):
        if os.path.basename(r) == "flowcharts":
            p = os.path.join(r, unit + ".json")

            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8") as fh:
                        arr = json.load(fh)

                    return r, {
                        e.get("name"): e
                        for e in arr
                        if isinstance(e, dict) and e.get("name")
                    }

                except (OSError, json.JSONDecodeError):
                    return r, {}

    return None, {}


def _overloads_with_nothing_to_carry(funcs, chart, base_fc, stem_of, skip=()) -> list:
    """The overloads whose chart the baseline does not hold under their own name.

    An overload's chart has a name of its own since 2026-10-13 (core.function_names). A
    baseline generated before that holds a function's overloads under ONE name, so an
    overload that did not change has nothing to carry -- and the merge drops the shared entry,
    a name no current function has. It is drawn, like a function new to the baseline. A unit
    the baseline has no file for is new, or not this run's: its functions are not added."""
    in_baseline, out = {}, []
    for fid, name in chart.items():
        if fid in skip or name == (funcs.get(fid) or {}).get("qualifiedName"):
            continue
        stem = stem_of(fid)
        if not stem:
            continue
        if stem not in in_baseline:
            try:
                with open(os.path.join(base_fc, stem + ".json"), "r", encoding="utf-8") as f:
                    arr = json.load(f)
                in_baseline[stem] = {e.get("name") for e in arr if isinstance(e, dict)}
            except (OSError, json.JSONDecodeError, TypeError):
                in_baseline[stem] = None
        if in_baseline[stem] is not None and name not in in_baseline[stem]:
            out.append(fid)
    return sorted(out)


def _apply_incremental_plan(functions_arg_path, model_dir_abs, out_dir):
    """Incremental flowchart reuse. If model/incremental_plan.json exists:

    * FUNCTION-LEVEL (M3.6, plan has `flowchartFids`): restrict the engine to the
      DIRECTLY changed/new functions only, carry forward ALL baseline flowchart
      JSONs+PNGs, and (after the engine runs) splice each fresh per-function flowchart
      into the baseline file JSON - keeping unchanged functions, replacing changed
      ones, dropping deleted ones. Only the changed functions' PNGs are re-rendered.

    * FILE-LEVEL (older plan, only `flowchartFiles`): restrict to whole changed files.

    Absent/unreadable plan -> full behaviour. Returns (functions_file, inc); `inc` is
    None (no plan) or a dict consumed by run() to merge + decide which PNGs to render.
    """

    # Through the gateway (doc 10, step 6): a per-version row in database mode, the file
    # otherwise. Absent means "regenerate everything".
    from core.model_io import read_model_file, INCREMENTAL_PLAN, FUNCTIONS
    try:
        plan = read_model_file(INCREMENTAL_PLAN, required=False, default=None)
    except Exception:
        plan = None
    if not plan:
        return functions_arg_path, None

    # The functions model, through the gateway. This used to open `functions_arg_path`
    # directly — a path that in database mode points at a `model/functions.json` nobody
    # writes any more. The open failed, this returned `inc = None`, and EVERY run
    # regenerated every flowchart from scratch: the single largest cost in Phase 3, with no
    # error and no log line to show reuse had been skipped.
    try:
        funcs = read_model_file(FUNCTIONS, required=False, default=None)
    except Exception:
        funcs = None
    if not funcs:
        try:
            with open(functions_arg_path, "r", encoding="utf-8") as f:
                funcs = json.load(f)
        except (OSError, json.JSONDecodeError):
            log("incremental: no functions model available - full flowchart regen",
                "flowcharts")
            return functions_arg_path, None

    base_fc = _baseline_flowchart_dir(plan, model_dir_abs, out_dir)

    def _stem(fid):
        fpath = ((funcs.get(fid) or {}).get("location") or {}).get("file")
        return os.path.splitext(os.path.basename(fpath))[0] if fpath else None

    # A chart is joined on its NAME inside its unit's file: the qualified name, and for an
    # overload the name the engine gave it (core.function_names) -- two overloads share a
    # qualified name, and joined on that, one of them replaced the other.
    from core.function_names import chart_names as _chart_names
    _chart = _chart_names(funcs)

    out_path = os.path.join(model_dir_abs, "functions_incremental.json")

    fids = plan.get("flowchartFids")

    if fids is not None:
        # FUNCTION-LEVEL. Reuse needs the baseline JSONs to splice into; if they're
        # unexpectedly missing, fall back to a full (correct, if slower) regeneration.
        if not base_fc:
            log(
                "incremental: baseline flowcharts missing - full flowchart regen",
                "flowcharts"
            )
            return functions_arg_path, None

        _carry_forward_flowcharts(base_fc, out_dir)

        # In-scope source-file stems -> their CURRENT functions (qualifiedName). Used by
        # the merge to drop deleted entries and keep file order.
        scope_units = {}

        for fid, info in funcs.items():
            stem, qn = _stem(fid), _chart.get(fid)
            if stem and qn:
                scope_units.setdefault(stem, set()).add(qn)

        # Move/rename cleanup: drop carried artifacts for files no longer in the model.
        _prune_orphan_flowcharts(out_dir, set(scope_units))

        # Engine regenerates the directly changed/new functions in this scope.
        sel = [fid for fid in fids if fid in funcs]

        # M3.7b - cross-version flowchart reuse...
        xver_plan = plan.get("crossVersionFlowcharts") or {}
        xver_by_unit = {}

        for fid, src_dir in xver_plan.items():
            info = funcs.get(fid)
            stem = _stem(fid)
            qn = _chart.get(fid) if info else None

            if not info or not stem or not qn:
                continue

            src_fc_dir, src_entries = _source_unit_flowchart(src_dir, stem)
            entry = src_entries.get(qn)

            if entry is None:
                sel.append(fid)      # source has no flowchart -> regenerate
                continue

            xver_by_unit.setdefault(stem, {})[qn] = entry

            _splice_function_pngs(src_fc_dir, out_dir, stem, qn)

        # A baseline from before overloads had chart names of their own.
        sel += _overloads_with_nothing_to_carry(funcs, _chart, base_fc, _stem,
                                                skip=set(sel) | set(xver_plan))

        restricted = {fid: funcs[fid] for fid in sel}
        # The engine restricts ITSELF from the stored plan, so the `sel.append(fid)`
        # fallback above is only real if the plan learns about it. It did not, and the
        # consequence is silent and wrong:
        #
        #   plan.flowchartFids = direct_fns - crossVersionFlowcharts, so a changed function
        #   whose fingerprint was seen in an earlier version is excluded here. If that
        #   version turns out to have NO flowchart for it, this view adds it back to `sel`
        #   -- but the engine still reads flowchartFids, sees an empty list, renders
        #   nothing, and the splice below falls through fresh -> x-ver -> BASELINE. The
        #   document then carries the previous version's diagram for code that changed.
        #
        # Reproduced: a for-loop added to Math|Utils::add, incremental. The first such run
        # renders correctly; a later run off the same baseline finds the fingerprint in the
        # index, finds no flowchart at the source, and silently keeps the old picture.
        #
        # So publish the corrected set. One source of truth, and the engine restricts to
        # exactly what this view decided.
        if set(sel) != set(fids):
            try:
                from core.model_io import write_model_file
                write_model_file(INCREMENTAL_PLAN, {**plan, "flowchartFids": sorted(set(sel))})
                log("incremental: %d function(s) had no flowchart to carry or reuse; "
                    "added them to the plan so the engine draws them"
                    % (len(set(sel) - set(fids))), "flowcharts")
            except Exception as exc:                       # never fail the run over this
                log("incremental: could not republish the plan (%s); flowcharts for "
                    "changed functions may be stale" % exc, "flowcharts", err=True)
        fresh_pairs = {
            (_stem(fid), _chart.get(fid))
            for fid in sel
        }

        # Units whose JSON must be rebuilt...
        plan_files = plan.get("flowchartFiles") or []

        changed_units = {
            os.path.splitext(os.path.basename(f))[0]
            for f in plan_files
        } & set(scope_units)

        changed_units |= {p[0] for p in fresh_pairs if p[0]}
        changed_units |= set(xver_by_unit)

        current_by_unit = {
            u: scope_units.get(u, set())
            for u in changed_units
        }

        # Nothing consumes this any more. Given --version-id the engine reads its functions
        # from the database and restricts itself from the stored plan; the file was only ever
        # for the file path, and writing it produced version dirs full of unexplained
        # leftovers that nothing opened.
        from core.run_context import version_id as _vid
        if not _vid():
            os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(restricted, f, indent=2)

        log(
            f"incremental: flowcharts (function-level) restricted to {len(restricted)} changed "
            f"function(s); {len(xver_by_unit)} unit(s) get cross-version splices; "
            f"{len(changed_units)} file JSON(s) to rebuild",
            "flowcharts"
        )

        return out_path, {
            "mode": "function",
            "base_fc": base_fc,
            "changed_units": changed_units,
            "current_by_unit": current_by_unit,
            "fresh_pairs": fresh_pairs,
            "xver_by_unit": xver_by_unit,
        }

    # FILE-LEVEL fallback (plan predates flowchartFids).
    if base_fc:
        _carry_forward_flowcharts(base_fc, out_dir)

        _prune_orphan_flowcharts(
            out_dir,
            [_stem(fid) for fid in funcs if _stem(fid)]
        )

    impacted = set(
        plan.get("flowchartFiles")
        or plan.get("impactedFiles")
        or []
    )

    impacted_units = [
        os.path.splitext(os.path.basename(f))[0]
        for f in impacted
    ]

    restricted = {
        fid: info
        for fid, info in funcs.items()
        if (info.get("location") or {}).get("file") in impacted
    }

    # Same as the function-level branch above: with a version id the engine reads its
    # functions from the database and this file is opened by nothing.
    from core.run_context import version_id as _vid2
    if not _vid2():
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(restricted, f, indent=2)

    log(
        f"incremental: flowcharts (file-level) restricted to {len(restricted)} function(s) "
        f"in {len(impacted)} impacted file(s)",
        "flowcharts"
    )

    return out_path, {
        "mode": "file",
        "impacted_units": impacted_units
    }

def _apply_text_overrides(out_dir, config) -> int:
    """Put reviewers' corrected node labels into this run's flowchart JSON (REQ-AP-05).

    The corrections arrive in `config[phase3_overrides.CONFIG_KEY]["nodeLabel"]`, a
    `{flowchart_id: {node_id: text}}` map the caller loaded from `text_overrides`. The shape is
    defined once, in `phase3_overrides.from_config`, so this view and the behaviour view cannot
    disagree about it — and reading it from config is what keeps the view a pure function of the
    model plus config, with no database of its own.

    Absent or empty means an ordinary run with nothing corrected, which is every project today.
    Never fatal: a generation that has already paid for the parse and the LLM must not be lost
    because a correction could not be applied.
    """
    try:
        from review.phase3_overrides import (NODE_LABEL_KIND, from_config,
                                             shapes_from_config)
        by_flowchart = from_config(config, NODE_LABEL_KIND)
        shapes = shapes_from_config(config)
    except Exception:                              # noqa: BLE001 - see docstring
        return 0
    if not by_flowchart:
        return 0
    try:
        from review.redraw import apply_to_output_dir
        done = apply_to_output_dir(out_dir, by_flowchart, shapes)
    except Exception as exc:                       # noqa: BLE001 - see docstring
        log("could not apply text overrides: %s" % exc, component="flowcharts", err=True)
        return 0
    if done:
        log("applied %d corrected flowchart(s) before rendering" % len(done),
            component="flowcharts")
    return len(done)


def _rewrite_request(config) -> dict:
    """The charts whose labels this run writes again (`run_views --rewrite-labels`,
    FAST_WORD_FILE_UPDATES P5): {"keys": [...], "report": path, "only": bool}; {} for an ordinary
    run."""
    req = (config or {}).get("_analyzerRewriteLabels")
    return req if isinstance(req, dict) and req.get("keys") else {}


def _read_lines(path) -> list:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip()]
    except OSError:
        return []


def _stored_unit_files(out_dir) -> dict:
    """{file name: text} of the flowchart JSON in `out_dir`: the stored charts an update's rewrite
    is spliced into, and put back when the engine fails."""
    out = {}
    for fname in os.listdir(out_dir):
        if fname.endswith(".json"):
            try:
                with open(os.path.join(out_dir, fname), "r", encoding="utf-8") as f:
                    out[fname] = f.read()
            except OSError:
                pass
    return out


def _put_back_unit_files(out_dir, stored) -> None:
    """The flowchart JSON in `out_dir` exactly as `stored`: a file the engine added is removed."""
    for fname in os.listdir(out_dir):
        if fname.endswith(".json") and fname not in stored:
            try:
                os.remove(os.path.join(out_dir, fname))
            except OSError:
                pass
    for fname, text in stored.items():
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(text)


def _splice_rewritten(out_dir, stored, rewritten) -> list:
    """Put the charts the engine rewrote into the stored ones, and everything else back as it was.
    Returns the function keys spliced.

    Charting a few functions, the engine wrote unit files holding those alone, and a summary of
    them. Each stored unit file gets its rewritten entries in place -- by `functionKey`, or by name
    for an entry stored before charts carried their key -- and every other file, the summary too,
    is put back. A chart the engine did not report (a fallback label, an error) keeps its stored
    entry; a unit file this directory did not have is not printed here, and goes.
    """
    done = set(rewritten or ())
    fresh = {}
    for fname in os.listdir(out_dir):
        if not fname.endswith(".json") or fname == "_summary.json" or fname not in stored:
            continue
        try:
            with open(os.path.join(out_dir, fname), "r", encoding="utf-8") as f:
                arr = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        for e in arr if isinstance(arr, list) else []:
            if (isinstance(e, dict) and e.get("functionKey") in done and e.get("flowchart")
                    and not e.get("error")):
                fresh.setdefault(fname, {})[e["functionKey"]] = e
    _put_back_unit_files(out_dir, stored)
    spliced = []
    for fname, entries in fresh.items():
        try:
            arr = json.loads(stored[fname])
        except ValueError:
            continue
        if not isinstance(arr, list):
            continue
        names = [e.get("name") for e in arr if isinstance(e, dict)]
        changed = False
        for i, e in enumerate(arr):
            if not isinstance(e, dict):
                continue
            key = e.get("functionKey")
            if not key and names.count(e.get("name")) == 1:
                key = next((k for k, new in entries.items() if new.get("name") == e.get("name")),
                           None)
            if key in entries:
                arr[i] = entries[key]
                spliced.append(key)
                changed = True
        if changed:
            with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
                json.dump(arr, f, indent=2, ensure_ascii=False)
    return sorted(set(spliced))


def _report_rewritten(report, keys) -> None:
    """Append the charts this run rewrote to the update's report (`review.rewrite.labels_done`
    retires their queue entries once the run's output is stored)."""
    if not (report and keys):
        return
    try:
        with open(report, "a", encoding="utf-8") as f:
            f.writelines(k + "\n" for k in keys)
    except OSError as exc:
        log("could not report the rewritten charts (%s); their queue entries stay" % exc,
            component="flowcharts", err=True)


def _end_rewrite(rewrite_dir, out_dir, stored) -> None:
    """Done with an update's rewrite: the stored charts put back when given (the engine failed),
    and the request removed."""
    if stored is not None:
        _put_back_unit_files(out_dir, stored)
    if rewrite_dir:
        shutil.rmtree(rewrite_dir, ignore_errors=True)


def _merge_incremental_flowcharts(inc, out_dir):
    """FUNCTION-LEVEL splice (M3.6 + M3.7b): rebuild each changed file's JSON from THREE
    sources, per current function (join key = entry 'name' == functions.json qualifiedName):
      * FRESH    - the engine's per-function output (directly changed/new functions);
      * X-VER    - a flowchart spliced from a prior version (M3.7b, a reused revert);
      * BASELINE - everything else (unchanged functions), in baseline file order.
    Deleted functions (not in the current set) are dropped; new ones appended."""
    base_fc = inc.get("base_fc")


    def _by_name(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                arr = json.load(f)

            return {
                e.get("name"): e
                for e in arr
                if isinstance(e, dict) and e.get("name")
            }

        except (OSError, json.JSONDecodeError):
            return {}


    spliced = 0

    # Which (unit, function) pairs the engine was actually asked to regenerate. Anything
    # else found in out_dir is a CARRIED BASELINE entry, not engine output -- see below.
    _fresh_pairs = inc.get("fresh_pairs")

    for unit in sorted(inc.get("changed_units") or []):
        out_json = os.path.join(out_dir, unit + ".json")

        # `fresh` must mean "the engine regenerated this", and reading the file alone does
        # not establish that. _carry_forward_flowcharts copies EVERY baseline JSON into
        # out_dir first, and the engine overwrites only the units it regenerated something
        # in. For a unit whose changed functions were all diverted to cross-version reuse
        # the engine writes nothing, so out_json is still the baseline copy -- and every
        # name in it then won the `fresh > x-ver > baseline` precedence below as though it
        # were newly generated. The cross-version DOT could never take effect: its PNG was
        # spliced in while its graph was overridden by the baseline's, so the stored
        # flowchart and the picture in the document came from different versions.
        #
        # fresh_pairs is exactly the set the engine was handed, so intersect with it.
        fresh = _by_name(out_json)  # engine output: changed only
        if _fresh_pairs is not None:
            _names = {qn for (u, qn) in _fresh_pairs if u == unit}
            fresh = {n: e for n, e in fresh.items() if n in _names}

        baseline = (
            _by_name(os.path.join(base_fc, unit + ".json"))
            if base_fc
            else {}
        )

        xver = inc.get("xver_by_unit", {}).get(unit) or {}  # cross-version entries (M3.7b)

        current = inc.get("current_by_unit", {}).get(unit) or set()

        merged, emitted = [], set()

        # baseline order: replace changed, drop deleted
        for name, entry in baseline.items():
            if current and name not in current:
                continue

            merged.append(
                fresh.get(name)
                or xver.get(name)
                or entry
            )  # fresh > x-ver > baseline

            emitted.add(name)

        # functions new to the baseline
        for src in (fresh, xver):
            for name, entry in src.items():
                if name in emitted:
                    continue

                # a deleted fn still present in carried 'fresh'
                if current and name not in current:
                    continue

                merged.append(entry)
                emitted.add(name)

        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2, ensure_ascii=False)

        spliced += 1

    if spliced:
        log(
            f"incremental: spliced fresh flowcharts into {spliced} baseline file JSON(s)",
            "flowcharts",
        )


def _cleanup_stale_slice_parts(png_path: str) -> None:
    """
    Remove any {stem}_part_*_of_*.png siblings so state is
    consistent before (re-)slicing.
    """

    out_dir = os.path.dirname(png_path)
    stem = os.path.splitext(os.path.basename(png_path))[0]

    pattern = re.compile(
        r"^" + re.escape(stem) + r"_part_\d+_of_\d+\.png$",
        re.IGNORECASE,
    )

    try:
        for name in os.listdir(out_dir):
            if pattern.match(name):
                try:
                    os.unlink(os.path.join(out_dir, name))
                except OSError:
                    pass
    except OSError:
        pass


def _pick_cut_ys(white_ys, H: int, N: int):
    """
    Given an array of white-row Y indices, pick N-1 cut points
    targeting evenly spaced boundaries.

    Falls back to the exact target Y if no white row is within
    +/-20% of H.

    Returns a sorted list of ints.
    """

    import numpy as np

    primary = int(H * _SLICE_WINDOW_PRIMARY)
    fallback = int(H * _SLICE_WINDOW_FALLBACK)

    slice_h = H / N
    cuts = []

    for k in range(1, N):
        target = int(k * slice_h)
        chosen = target

        if len(white_ys):
            mask = (
                (white_ys >= target - primary)
                & (white_ys <= target + primary)
            )

            cands = white_ys[mask]

            if not len(cands):
                mask = (
                    (white_ys >= target - fallback)
                    & (white_ys <= target + fallback)
                )

                cands = white_ys[mask]

            if len(cands):
                idx = int(
                    np.argmin(
                        np.abs(
                            cands.astype(np.int64) - target
                        )
                    )
                )

                chosen = int(cands[idx])

        cuts.append(chosen)

    return sorted(set(cuts))


def _maybe_slice_tall_png(png_path: str) -> int:
    """
    If png_path's aspect would overflow one Word page at 4"
    wide, split it horizontally at whitespace bands and write
    {stem}_part_K_of_N.png siblings.

    The original PNG is removed when slicing happens so the
    state is either "single original" OR "N parts" - never both.

    Slicing is best-effort: any error keeps the original intact
    and returns 1.

    Returns the number of parts produced
    (1 means no slice happened).
    """

    try:
        import numpy as np
        from PIL import Image

    except ImportError as exc:
        log(
            "slice: PIL/numpy unavailable, skipping slice (%s)" % exc,
            component="flowcharts",
        )
        return 1

    try:
        img = Image.open(png_path)
        img.load()

    except Exception as exc:
        log(
            "slice: cannot open %s: %s" % (png_path, exc),
            component="flowcharts",
        )
        return 1

    try:
        rgb = img.convert("RGB")

    except Exception as exc:
        log(
            "slice: convert RGB failed for %s: %s"
            % (png_path, exc),
            component="flowcharts",
        )

        try:
            img.close()
        except Exception:
            pass

        return 1

    W, H = rgb.size

    try:
        img.close()
    except Exception:
        pass

    if W <= 0 or H <= 0:
        return 1

    # Always scrub stale parts first
    _cleanup_stale_slice_parts(png_path)

    name = os.path.basename(png_path)

    threshold = (
        _SLICE_MAX_ASPECT
        * _SLICE_THRESHOLD_FACTOR
    )

    # Width-bottleneck
    if W / H > _SLICE_WIDE_LIMIT:
        log(
            (
                "slice: %s W=%d H=%d aspect=%.2f "
                "W/H=%.2f -> skipped "
                "(wide layout, threshold W/H>%.2f)"
            )
            % (
                name,
                W,
                H,
                H / W,
                W / H,
                _SLICE_WIDE_LIMIT,
            ),
            component="flowcharts",
        )

        return 1

    aspect = H / W

    if aspect <= threshold:
        log(
            (
                "slice: %s W=%d H=%d aspect=%.2f "
                "-> not sliced (fits, threshold=%.2f)"
            )
            % (
                name,
                W,
                H,
                aspect,
                threshold,
            ),
            component="flowcharts",
        )

        return 1

    N = max(
        2,
        int(math.ceil(aspect / _SLICE_MAX_ASPECT)),
    )

    # Find rows that are entirely near-white
    arr = np.asarray(rgb, dtype=np.uint8)
    row_min = arr.min(axis=(1, 2))
    white_ys = np.nonzero(
        row_min > _SLICE_WHITE_CUTOFF
    )[0]

    cut_ys = _pick_cut_ys(white_ys, H, N)

    boundaries = [0] + cut_ys + [H]

    # Merge a too-small tail slice
    target_slice_h = H / N

    if len(boundaries) >= 3:
        tail_h = boundaries[-1] - boundaries[-2]

        if (
            tail_h
            < _SLICE_MIN_TAIL_FRACTION
            * target_slice_h
        ):
            boundaries = (
                boundaries[:-2]
                + [boundaries[-1]]
            )

    n_parts = len(boundaries) - 1

    if n_parts < 2:
        return 1

    stem, ext = os.path.splitext(png_path)

    written = []

    try:
        for i in range(n_parts):
            y0, y1 = boundaries[i], boundaries[i + 1]

            crop = rgb.crop((0, y0, W, y1))

            out_path = (
                f"{stem}_part_{i + 1}_of_{n_parts}{ext}"
            )

            crop.save(out_path)
            written.append(out_path)

    except Exception as exc:
        log(
            (
                "slice: write failed for %s: %s "
                "- keeping original"
            )
            % (png_path, exc),
            component="flowcharts",
        )

        for p in written:
            try:
                os.unlink(p)
            except OSError:
                pass

        return 1

    try:
        rgb.close()
    except Exception:
        pass

    try:
        os.unlink(png_path)
    except OSError:
        pass

    log(
        (
            "slice: %s W=%d H=%d aspect=%.2f "
            "-> sliced into %d parts "
            "(threshold=%.2f)"
        )
        % (
            name,
            W,
            H,
            aspect,
            n_parts,
            threshold,
        ),
        component="flowcharts",
    )

    return n_parts

def _target_args_for_layers(stored: dict, layers: list) -> list:
    """The target args of model/clang_target_args.json for `layers`, in order, each once: a
    layer's own, else the "*" set. No layer known: the first layer's by name, as Phase 1 gives a
    file with no layer."""
    if not isinstance(stored, dict) or not stored:
        return []
    if not layers:
        named = sorted(k for k in stored if k != "*")
        layers = named[:1] or ["*"]
    out: list = []
    for layer in layers:
        for arg in stored.get(layer, stored.get("*")) or []:
            if arg and arg not in out:
                out.append(str(arg))
    return out


def _resolve_layer_names(config, group_name, allowed_components=None) -> list:
    """Every layer this Phase-3 run covers, in order. Empty means "could not tell".

    Three shapes reach here and all of them must resolve, because the answer
    decides which `-I` dirs and which `-D` set the flowchart subprocess is given:

    * a GROUP id - layer-qualified since 2026-09-06 (`Layer1.Support`).
      `get_group_layer_name` reads the prefix, and still resolves a bare legacy
      name while only one layer has it.
    * a COMPONENT BUNDLE (`--selected-component`) - `group_name` is then a virtual
      join of the component ids (`Layer1.Math_Layer2.Gpio`), which names no group
      at all. The layers come from the components themselves, and since 2026-09-07
      a bundle may legitimately span more than one.
    * neither - an unscoped run; the caller falls back to everything.

    This used to compare `group_name` against the config's BARE group names, so
    the day group ids gained their layer prefix it stopped matching anything:
    every run fell through to "all layers' dirs, global-only macros" - more
    headers than the layer should see, and none of its own -D flags. Silent, and
    exactly the blending the per-layer inputs exist to prevent.
    """
    from core.config import get_group_layer_name, get_component_layer_name, qualified_layer

    # `_analyzerAllowedComponents` reaches this module CASEFOLDED (they are compared
    # against model keys that way), so the layer half of `layer2.gpio` will not match
    # the configured `Layer2` by identity. Map it back before looking anything up -
    # without this the component loop found nothing, fell through to the group lookup,
    # and a two-layer bundle silently resolved to one layer.
    by_fold = {str(l).casefold(): l for l in ((config or {}).get("layers") or {})}

    out: list = []
    # Components first: a bundle's own ids are the precise answer, and its
    # `group_name` is a virtual name that no group lookup can resolve.
    for comp in (allowed_components or []):
        layer = by_fold.get(str(qualified_layer(comp) or "").casefold())
        if not layer:
            layer = get_component_layer_name(config, comp)
        if layer and layer not in out:
            out.append(layer)
    if out:
        return out

    layer = get_group_layer_name(config, group_name) if group_name else None
    return [layer] if layer else []


def _resolve_layer_name(config, group_name):
    """The single layer owning `group_name`, or None. Kept for callers that want
    one answer; `_resolve_layer_names` is the general form."""
    names = _resolve_layer_names(config, group_name)
    return names[0] if len(names) == 1 else None


def _resolve_layer_dirs(config, group_name, layer_paths, allowed_components=None):
    """
    Include dirs for every layer this run covers.

    Only those layers' dirs are returned, so the flowchart engine does not see
    headers from unrelated layers. Falls back to all dirs across all layers when
    the run's layers cannot be determined at all.
    """
    layer_names = _resolve_layer_names(config, group_name, allowed_components)

    dirs_out: list = []
    seen: set = set()
    for layer_name in (layer_names or list(layer_paths)):
        for d in layer_paths.get(layer_name) or []:
            if d not in seen:
                seen.add(d)
                dirs_out.append(d)

    return dirs_out


def _macro_args_for_layers(scoped, layer_names) -> list:
    """Global `-D` flags first, then each covered layer's, in order.

    Clang honours the LAST -D for a repeated name, so a layer's value overrides
    the global one by position - that is `args_for_scope`'s contract and this
    keeps it. With more than one layer the same rule decides between them, which
    cannot be right for both: one flowchart subprocess gets one command line. A
    cross-layer selection that disagrees on a macro is warned about rather than
    silently resolved, since the alternative is a diagram built with the wrong
    branch taken.
    """
    from core.macro_input import GLOBAL_SCOPE

    args = list(scoped.get(GLOBAL_SCOPE) or [])
    layers = [l for l in (layer_names or []) if l and l != GLOBAL_SCOPE]

    if len(layers) > 1:
        seen_name_layer: dict = {}
        clashes: list = []
        for layer in layers:
            for arg in scoped.get(layer) or []:
                name = str(arg).lstrip("-D").split("=", 1)[0]
                prev = seen_name_layer.get(name)
                if prev and prev[1] != arg:
                    clashes.append(f"{name} ({prev[0]}={prev[1]!r} vs {layer}={arg!r})")
                seen_name_layer[name] = (layer, arg)
        if clashes:
            log("flowchart macros: %d macro(s) defined differently by the selected "
                "layers; the LAST wins for every function in this run: %s"
                % (len(clashes), "; ".join(sorted(clashes)[:5])),
                component="flowcharts", err=True)

    for layer in layers:
        args.extend(scoped.get(layer) or [])
    return args


def clang_args_file(output_dir_abs: str) -> str:
    """Where this run's clang response file goes: next to ITS OWN output.

    The flags are handed to `flowchart_engine.py` as `@file` because a real project's
    -I/-D list blows the Windows 8192-char command-line limit. The file doubles as the
    record of what a component was actually compiled with.

    It used to live in the shared model dir — one path per VERSION. With one document
    per component (`--component-per-docx`) every invocation then overwrote the last, so
    the file left on disk showed only the final component's flags. That is misleading
    exactly when someone opens it to check which layer's -I and -D a component got.
    """
    return os.path.join(output_dir_abs, ".flowcharts_clang_args.txt")

def _node_available(project_root) -> bool:
    """Whether Node is installed -- asked of PATH first, so a busy machine cannot say "no".

    It used to be `node --version` with a 10 s timeout, and a timeout counted as "not found":
    under load (a test suite and two pipelines at once, 2026-09-30) one component's check timed
    out and the component shipped with no flowchart at all, SVG or PNG. Now PATH answers; the
    probe runs only when PATH does not, and a probe that STARTED but was slow means Node is there.
    """
    if shutil.which("node"):
        return True
    try:
        probe = subprocess.run(["node", "--version"], capture_output=True, timeout=60,
                               cwd=project_root, shell=(os_type == "Windows"))
        return probe.returncode == 0
    except subprocess.TimeoutExpired:
        return True                     # it started: slow, not missing
    except (OSError, FileNotFoundError):
        return False


def _flowchart_items(out_dir):
    """Every (unit, function, DOT) in out_dir's per-unit JSON (<unit>.json)."""
    items = []
    for fname in sorted(os.listdir(out_dir)):
        if not fname.endswith(".json") or fname == "_summary.json":
            continue
        try:
            with open(os.path.join(out_dir, fname), "r", encoding="utf-8") as f:
                arr = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(arr, list):
            continue
        for item in arr:
            if not isinstance(item, dict):
                continue
            func_name = (item.get("name") or "").strip()
            flowchart = (item.get("flowchart") or "").strip()
            if func_name and flowchart:
                items.append((fname[:-5], func_name, flowchart))
    return items


def write_flowchart_svgs(project_root, out_dir) -> dict:
    """Draw every flowchart in out_dir to <unit>_<function>.svg (the PNG's name, .svg).

    These are the web reader's pictures, so they are drawn on every run: views.flowcharts
    gates only the PNGs, which are Word's and cost a headless browser each.

    Cheap enough to stay simple: a chart is redrawn when its SVG is missing or was drawn from
    another DOT (the key inside the file), so incremental runs, carried units and the backfill
    tool (tools/render_flowchart_pngs.py) all come out right without tracking what moved.
    Charts over FLOWCHART_SVG_MAX_BOXES are not drawn, and every SVG no current chart owns is
    removed -- a stale picture must never stand in for a chart that changed or went away.

    Returns {"drawn", "current", "too_large", "failed", "removed"} counts.
    """
    counts = {"drawn": 0, "current": 0, "too_large": 0, "failed": 0, "removed": 0}
    if not os.path.isdir(out_dir):
        return counts

    # By file name, last wins: overloads share a qualified name, hence a file, and the web
    # render keeps the last of them too (doc_render._load_flowcharts).
    wanted = {}
    for unit_name, func_name, dot in _flowchart_items(out_dir):
        wanted[svg_file_name(unit_name, func_name)] = (unit_name, func_name, dot)

    keep, jobs, too_large = set(), [], []
    for name, (unit_name, func_name, dot) in wanted.items():
        path = os.path.join(out_dir, name)
        if count_dot_boxes(dot) > FLOWCHART_SVG_MAX_BOXES:
            too_large.append(f"{unit_name}/{func_name}")
            continue
        keep.add(name)
        if svg_file_key(path) == svg_content_key(dot):
            counts["current"] += 1
        else:
            jobs.append((dot, path, f"{unit_name}/{func_name}"))

    failed = render_dot_svgs(project_root, [(dot, path) for dot, path, _ in jobs]) if jobs else {}
    for dot, path, label in jobs:
        reason = failed.get(os.path.abspath(path))
        if reason is None:
            counts["drawn"] += 1
            continue
        counts["failed"] += 1
        keep.discard(os.path.basename(path))
        if counts["failed"] <= 5:
            log(f"SVG not drawn for {label}: {reason}", component="flowcharts", err=True)

    for fn in os.listdir(out_dir):
        if fn.endswith(".svg") and fn not in keep:
            try:
                os.unlink(os.path.join(out_dir, fn))
                counts["removed"] += 1
            except OSError:
                pass

    counts["too_large"] = len(too_large)
    if too_large:
        log(f"{len(too_large)} flowchart(s) over {FLOWCHART_SVG_MAX_BOXES} boxes not drawn: "
            + ", ".join(too_large[:5]) + (" ..." if len(too_large) > 5 else ""),
            component="flowcharts")
    log("SVG: %(drawn)d drawn, %(current)d up to date, %(too_large)d too large, "
        "%(failed)d failed, %(removed)d removed" % counts, component="flowcharts")
    return counts


def refresh_web_svgs(project_root, output_dir, components=None) -> dict:
    """`write_flowchart_svgs` over every `<component>/flowcharts` directory of `output_dir`, or
    only `components`' (compared as the export guard compares them, `export_guard.component_id`).
    Returns the summed counts.

    For a run that renders without this view: an export-only run (`run.py --from-phase 4`). It
    writes the stored view output back to disk first (`run._restore_output_from_db`), and the SVG
    stored there is the one the last capture took. A label correction rebuilds the stored DOT at
    once and draws its new SVG on disk only (`review.rerender.draw_web_svgs`), so the restore put
    the old picture back over the new one, the capture stored it again, and the web page read
    "Flowchart not drawn for this run" after every label update -- the Word file had the new
    picture, which the update draws first (FAST_WORD_FILE_UPDATES P2). Only charts whose SVG
    does not match their DOT are drawn, one Node process per folder that has any: none when
    nothing changed.
    """
    from review.export_guard import component_id
    want = None if components is None else {component_id(c) for c in components}
    total = {"drawn": 0, "current": 0, "too_large": 0, "failed": 0, "removed": 0}
    try:
        names = sorted(os.listdir(output_dir))
    except OSError:
        return total
    for name in names:
        fc_dir = os.path.join(output_dir, name, "flowcharts")
        if not os.path.isdir(fc_dir) or (want is not None and component_id(name) not in want):
            continue
        for k, n in write_flowchart_svgs(project_root, fc_dir).items():
            total[k] = total.get(k, 0) + n
    return total


def _printed_charts(output_dir_abs, model):
    """The function keys whose Word picture this directory's SWE.3 document can print
    (`docx_common.printed_flowcharts`), or None -- draw every picture -- when its interface
    tables are not there to say: the interfaceTables view runs first in the same Phase 3, or the
    run restored them."""
    try:
        with open(os.path.join(output_dir_abs, "interface_tables.json"), "r",
                  encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    from docx_common import printed_flowcharts
    return printed_flowcharts(data, (model or {}).get("functions") or {})


def _picture_on_disk(out_dir, unit_name, func_name) -> bool:
    """Whether a chart's Word picture is in `out_dir`: `<unit>_<function>.png`, or its slices."""
    stem = f"{unit_name}_{safe_filename(func_name)}"
    try:
        names = os.listdir(out_dir)
    except OSError:
        return False
    return any(n == stem + ".png" or (n.startswith(stem + "_part_") and n.endswith(".png"))
               for n in names)


def _pictures_to_draw(items, printed, out_dir) -> list:
    """The charts whose Word picture this run draws, of `items` -- `(unit, function, DOT, key,
    carried)`.

    Only those this directory's Word file prints (`printed`, `docx_common.printed_flowcharts`, the
    exporter's own rule): each public function's flowchart and its private callees'. A chart no
    document prints keeps its graph, labels and web picture -- SWE.4's Test Steps and the web
    reader use those -- and gets no Word picture: one costs seconds, and on Sample Core 24 of the
    28 were never printed. `printed` None (no interface tables to read) draws as before.

    A chart an incremental run carried from its baseline is drawn when it is printed and has no
    picture on disk: a baseline drew only the charts IT printed, and a chart that became printed
    since -- a new caller in another file -- would otherwise be printed without one."""
    out, unprinted, filled = [], 0, 0
    for it in items:
        _unit, _func, _dot, key, carried = it
        if printed is not None and key and key not in printed:
            unprinted += 1
            continue
        if carried:
            if _picture_on_disk(out_dir, _unit, _func):
                continue
            filled += 1
        out.append(it)
    if unprinted:
        log("%d flowchart picture(s) not drawn: no Word file prints them" % unprinted,
            component="flowcharts")
    if filled:
        log("%d printed flowchart(s) had no picture to carry; drawn" % filled,
            component="flowcharts")
    return out


def _needs_flowchart_images(config) -> bool:
    """`views.flowcharts` -- draw the flowchart images, or not.

    The control-flow graph itself is NOT gated here, because whether it is needed
    is not a preference: SWE.3 draws it and SWE.4 transcribes it into Test Steps,
    so the requirement is DERIVED from what the run emits (see
    `_spec_scope_function_ids`). A user who asked for function test specs and set
    `flowcharts: false` would otherwise have requested a document that cannot be
    built -- every Test Steps cell would read "no control-flow graph".

    What IS a preference is the drawing, and that is where the time goes --
    measured on the 45-function sample, the CFG took 15s and the PNGs 89 minutes.
    This absorbed the old `views.flowchartImages`, which had no other reader.

    Defaults to True so a config without the key keeps rendering.
    """
    return (config or {}).get("views", {}).get("flowcharts", True) is not False


def _resolve_script(project_root: str, script_path: str) -> str:
    if not script_path:
        raise ValueError("flowchart scriptPath is empty — no generator configured to run")

    # Recover from unescaped backslashes in config.json: JSON parses "engine\flowchart"
    # as engine + FF (0x0C) + lowchart, because \f/\b/\n/\r/\t are JSON escape sequences.
    # Reverse that so Windows paths written with single backslashes still work.
    if any(c in script_path for c in "\b\f\n\r\t"):
        for ctrl, letter in (
            ("\b", "b"),
            ("\f", "f"),
            ("\n", "n"),
            ("\r", "r"),
            ("\t", "t"),
        ):
            script_path = script_path.replace(ctrl, "/" + letter)

        log(
            "scriptPath had unescaped backslashes in config.json; recovered to: %s"
            % script_path,
            component="flowcharts",
        )

    return (
        script_path
        if os.path.isabs(script_path)
        else os.path.join(project_root, script_path)
    )


def _spec_scope_function_ids(config, model_dir_abs):
    """Function ids to build CFGs for, from the SWE.4 spec kinds enabled, else None.

    Test Steps have exactly one source -- the control-flow graph -- so which specs a
    run emits decides which flowcharts it needs. Asking the user to keep
    `views.flowcharts` in step with that by hand only creates a way to get an
    unbuildable document, so the requirement is DERIVED:

      functionTestSpecs on   -> every function in scope needs one (None: no narrowing)
      only dynamicBehaviour  -> just the interactions' targets + spliced callees
      neither                -> nothing to build (an empty set, not None)

    None and an empty set mean different things: None leaves the existing component
    /unit scope rules alone, an empty set actively builds nothing.

    Reads the model files directly rather than the in-memory model because the
    flowchart view is handed `model_dir` and works from the on-disk JSON. A missing
    or unreadable file falls back to None -- narrowing is an optimisation, and
    getting it wrong must never silently drop a spec's Test Steps.
    """
    views = (config or {}).get("views", {}) or {}
    function_specs = views.get("functionTestSpecs", True)
    dynamic_specs = views.get("dynamicBehaviourSpecs", True)
    if function_specs:
        return None              # the widest need; no narrowing to do
    if not dynamic_specs:
        return set()             # no specs at all -> no flowchart earns its cost
    try:
        import json as _json
        loaded = {}
        for name in ("units", "functions", "components"):
            with open(os.path.join(model_dir_abs, f"{name}.json"), "r",
                      encoding="utf-8") as f:
                loaded[name] = _json.load(f) or {}
    except (OSError, ValueError):
        return None
    from .dynamic_specs import needed_function_ids
    allowed = {c.lower() for c in ((config or {}).get("_analyzerAllowedComponents") or [])}
    fids = needed_function_ids(
        loaded["units"], loaded["functions"], loaded["components"], allowed,
        ((config or {}).get("views", {}) or {}).get("sequenceDiagrams", {})
        .get("filterMode", "skip_within_unit"))
    log("spec scope: %d function(s) need a flowchart (of %d in the model)"
        % (len(fids), len(loaded["functions"])), component="flowcharts")
    return fids


def engine_finished(out_dir, launched):
    """True when the flowchart engine wrote its `_summary.json` in `out_dir` since `launched` (a
    `time.time()`): the summary is the engine's LAST write (flowchart_engine.run), after every
    chart file, so its output is complete -- whatever the exit code says. Every exit the engine
    makes on purpose (a bad argument, a missing file, an invalid LLM config) comes before it writes
    anything; a non-zero code with a fresh summary is a crash on the way out (libclang's at
    shutdown, 0xC0000005 on Windows), which threw away a whole component's charts before."""
    try:
        return os.path.getmtime(os.path.join(out_dir, "_summary.json")) >= launched - 2
    except OSError:
        return False


@register("flowcharts")
def run(model, output_dir, model_dir, config):
    # No `views.flowcharts` gate here: `run_views` owns that decision and is the
    # only caller. It already honours the config for SWE.3 *and* forces the views a
    # doc type declares in DOC_TYPE_VIEWS -- SWE.4 needs the CFG for Test Steps and
    # the per-return Expected entries. Re-checking the config here silently undid
    # that forcing, so `--doc-type swe4` with `views.flowcharts: false` exported a
    # document whose Test Steps column read "Not available" for every function,
    # warned only by a log line (the view returned in 0.00s).

    # Be robust to callers passing relative output_dir/model_dir.
    output_dir_abs = os.path.abspath(output_dir)
    model_dir_abs = os.path.abspath(model_dir)

    project_root = _project_root()

    # Out dir fixed in code: output/flowcharts under the view output dir
    out_dir = os.path.join(output_dir_abs, "flowcharts")
    os.makedirs(out_dir, exist_ok=True)

    functions_path = os.path.join(model_dir_abs, "functions.json")
    metadata_path = os.path.join(model_dir_abs, "metadata.json")

    allowed_components = [
        m.lower()
        for m in ((config or {}).get("_analyzerAllowedComponents") or [])
    ]

    # Development aid (--selected-unit): build flowcharts for these units only.
    # This is the expensive per-function work, so narrowing it is what makes an
    # iteration cheap. Nothing else is filtered — the model stays whole — and
    # flowcharts already on disk for other units are left in place, so labelled
    # units accumulate across runs.
    allowed_units = [
        u.lower()
        for u in ((config or {}).get("_analyzerSelectedUnits") or [])
    ]

    group_name = (config or {}).get("_analyzerSelectedGroup") or ""

    std = "c++14"  # fixed in code

    clang_cfg = config.get("clang") or {}
    clang_args = list(clang_cfg.get("clangArgs") or [])

    if not isinstance(clang_args, list):
        clang_args = [clang_args] if clang_args else []

    # The target args Phase 1 parsed each layer with (2026-11-25): the build's flags, checked,
    # and the compiler's header folders and macros. Before clang.clangArgs, as in Phase 1, so
    # a project's own flags still win.
    target_args_file = os.path.join(model_dir_abs, "clang_target_args.json")
    if os.path.isfile(target_args_file):
        try:
            with open(target_args_file, "r", encoding="utf-8") as f:
                stored_target = json.load(f) or {}
            layer_target = _target_args_for_layers(
                stored_target, _resolve_layer_names(config, group_name, allowed_components))
            clang_args = layer_target + [a for a in clang_args if a not in layer_target]
        except (json.JSONDecodeError, OSError, AttributeError):
            pass

    # -D_WIN32 for an Arm bare-metal target, from the build or from clang.clangArgs, as Phase 1
    # adds it (review SWE3-012, core.config.normalize_clang_args): the two parses must agree.
    clang_args = normalize_clang_args(clang_args)

    # Read base_path from metadata.json and layer-scoped include paths from
    # clang_include_paths.json (both written by run.py / Phase 1).
    if os.path.isfile(metadata_path):
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                meta = json.load(f)

            base_path = meta.get("basePath", "").strip()

            if base_path:
                base_i = f"-I{base_path}"
                if base_i not in clang_args:
                    clang_args.insert(0, base_i)

        except (json.JSONDecodeError, OSError):
            pass

    clang_paths_file = os.path.join(
        model_dir_abs,
        "clang_include_paths.json"
    )

    if os.path.isfile(clang_paths_file):
        try:
            with open(clang_paths_file, "r", encoding="utf-8") as f:
                layer_paths = json.load(f) or {}

            for p in _resolve_layer_dirs(
                config,
                group_name,
                layer_paths,
                allowed_components,
            ):
                arg = f"-I{p}"

                if arg not in clang_args:
                    clang_args.append(arg)

        except (json.JSONDecodeError, OSError):
            pass

    clang_macros_file = os.path.join(
        model_dir_abs,
        "clang_macros.json"
    )

    if os.path.isfile(clang_macros_file):
        try:
            with open(clang_macros_file, "r", encoding="utf-8") as f:
                stored_macros = json.load(f)

            # Scope-keyed since macros became per-layer; a flat list is the
            # pre-scope shape and loads as global. Global defines first, then
            # this group's layer — the order Phase 1 parsed with, and the one
            # Clang needs (it honours the last -D for a name).
            for arg in _macro_args_for_layers(
                normalize_scoped_args(stored_macros),
                _resolve_layer_names(config, group_name, allowed_components),
            ):
                if arg and arg not in clang_args:
                    clang_args.append(arg)

        except (json.JSONDecodeError, OSError):
            pass

    clang_extra_inc_file = os.path.join(
        model_dir_abs,
        "clang_extra_include_paths.json"
    )

    if os.path.isfile(clang_extra_inc_file):
        try:
            with open(clang_extra_inc_file, "r", encoding="utf-8") as f:
                extra_inc_args = json.load(f) or []

            for arg in extra_inc_args:
                if arg and arg not in clang_args:
                    clang_args.append(arg)

        except (json.JSONDecodeError, OSError):
            pass

    script = _resolve_script(
        project_root,
        r"engine\flowchart\flowchart_engine.py"
    )

    if not os.path.isfile(script):
        log(
            "generator not found: %s" % script,
            component="flowcharts",
            err=True,
        )
        return

    # If we are exporting a selected group/components,
    # pass only those functions to the generator.
    functions_arg_path = functions_path

    # Build CFGs for exactly what the enabled SWE.4 spec kinds transcribe. Selection
    # reads the call graph and no CFG, so it can be answered here even though the
    # flowchart pass runs before testSpecs.
    spec_scope_fids = _spec_scope_function_ids(config, model_dir_abs)

    if (allowed_components or allowed_units or spec_scope_fids is not None) \
            and os.path.isfile(functions_path):
        try:
            with open(functions_path, "r", encoding="utf-8") as f:
                all_funcs = json.load(f)

            if isinstance(all_funcs, dict):
                def _in_scope(fid):
                    if not isinstance(fid, str) or KEY_SEP not in fid:
                        return False
                    parts = fid.split(KEY_SEP)
                    if allowed_components and parts[0].lower() not in allowed_components:
                        return False
                    if allowed_units:
                        unit = parts[1].lower() if len(parts) > 1 else ""
                        if unit not in allowed_units:
                            return False
                    if spec_scope_fids is not None and fid not in spec_scope_fids:
                        return False
                    return True

                filtered = {fid: info for fid, info in all_funcs.items()
                            if _in_scope(fid)}

                orig_comps = sorted(
                    (config or {}).get("_analyzerAllowedComponents") or []
                )

                filename_key = (
                    group_name or "_".join(orig_comps)
                )
                if allowed_units:
                    # distinct file, so a narrowed run never overwrites the
                    # group's full function list
                    filename_key = f"{filename_key}_units_{'_'.join(sorted(allowed_units))}"
                if spec_scope_fids is not None:
                    filename_key = f"{filename_key}_specscope"

                group_functions_path = os.path.join(
                    model_dir_abs,
                    f"functions_{safe_filename(filename_key)}.json",
                )

                with open(
                    group_functions_path,
                    "w",
                    encoding="utf-8",
                ) as tf:
                    json.dump(filtered, tf, indent=2)

                functions_arg_path = group_functions_path

        except (OSError, json.JSONDecodeError):
            pass

    # An update writing some charts' labels again (FAST_WORD_FILE_UPDATES P5): `only` -- the
    # update's own Phase 3 -- charts those functions alone and splices them into the stored charts
    # run.py restored here; otherwise the run charts everything, those past the label cache.
    rewrite = _rewrite_request(config)
    only_rewrite = bool(rewrite.get("only"))
    rewrite_keys = [k for k in rewrite.get("keys") or ()
                    if not allowed_components or k.split(KEY_SEP)[0].lower() in allowed_components]

    # Incremental (M2.4b/M3.1/M3.4/M3.6): restrict the engine to changed
    # functions + carry forward baseline JSONs/PNGs
    # (function-level splice happens after the engine).
    #
    # Not for an update's rewrite: it is not a generation, and the charts it starts from are the
    # stored ones.
    inc = None
    if not only_rewrite:
        functions_arg_path, inc = _apply_incremental_plan(
            functions_arg_path,
            model_dir_abs,
            out_dir,
        )

    # knowledge_base.json (generated by model_deriver.py) - pass if it exists
    kb_path = os.path.join(
        model_dir_abs,
        "knowledge_base.json",
    )

    # LLM config for flowchart engine: what is written (`llm`) and which server writes it
    # (`llmServer`, this server's own). The engine resolves the server again for itself; these
    # three are what its standalone command line falls back to.
    from core.config import has_llm_server, llm_server
    llm_cfg = config.get("llm") or {}
    llm_server_cfg = llm_server(config)

    llm_base_url = (
        llm_server_cfg.get("baseUrl")
        or "http://localhost:11434"
    ).rstrip("/")

    llm_url = f"{llm_base_url}/api/generate"
    llm_model = llm_server_cfg.get("defaultModel") or "qwen2.5-coder:14b"
    llm_num_ctx = str(int(llm_server_cfg.get("numCtx", 8192)))

    cmd = [
        sys.executable,
        script,
        "--interface-json",
        functions_arg_path,
        "--metaData-json",
        metadata_path,
        "--std",
        std,
        "--out-dir",
        out_dir,
        "--llm-url",
        llm_url,
        "--llm-model",
        llm_model,
        "--llm-num-ctx",
        llm_num_ctx,
        "--llm-cache-version",
        str(int(llm_cfg.get("cacheVersion", 1) or 1)),
    ]

    # doc 10 step 7 — in database mode the engine reads its own inputs: the model from
    # entity_versions, base_path/project_name from the versions row, the knowledge base and the
    # header->TU map from their tables, and the restricted function list from the stored
    # incremental plan. So none of the four file arguments is passed, and no filtered
    # functions_<group>.json / functions_incremental.json is written at all.
    #
    # The plan is read by the ENGINE rather than passed as ids: at 20k functions the list cannot
    # fit on a command line, which is the whole reason for D10-5.
    from core.run_context import version_id as _run_version
    if _run_version():
        cmd.extend(["--version-id", _run_version()])
        # The SCOPE has to travel with it. The engine loads the model from the database
        # and ignores --interface-json entirely, so the pre-filtered
        # functions_<group>_units_X.json written above never reaches it — and that file
        # is only written when model/functions.json exists, which in database mode it
        # does not. Without these flags every component's run rendered the WHOLE
        # version: 70 flowcharts across two components where 35 were wanted, and on a
        # real project 2817 functions where 15 were.
        for _c in sorted(allowed_components or []):
            cmd.extend(["--component", _c])
        for _u in sorted(allowed_units or []):
            cmd.extend(["--unit", _u])
        if inc is not None:
            cmd.append("--restrict-from-plan")
    else:
        if os.path.isfile(kb_path):
            cmd.extend(["--knowledge-json", kb_path])

        # tu_includes.json (Phase 1): lets the engine resolve a function defined in a
        # header that does not parse standalone by retrying inside a .cpp that
        # includes it. Written to the run's model dir, so it follows layer scoping.
        tu_includes_path = os.path.join(model_dir_abs, "tu_includes.json")

        if os.path.isfile(tu_includes_path):
            cmd.extend(["--tu-includes", tu_includes_path])

    # M-D: when the analyzer disables LLM (--no-llm sets llm.descriptions=False),
    # tell the flowchart engine to skip the LLM too (fallback node labels)
    # for an LLM-free pipeline.
    if not llm_cfg.get("descriptions", True):
        cmd.append("--no-llm")
    elif not has_llm_server(config):
        # Asked for, and this server names no LLM (`llmServer` in config.local.json): the
        # mechanical labels, as when the server cannot be reached. A run stops over it at its
        # start (run.py); this is a view run on its own.
        print("  WARNING: no LLM server is set (llmServer in engine/config/config.local.json): "
              "flowchart labels are written without the LLM", flush=True)
        cmd.append("--no-llm")

    # The charts to write again, with this run's own report of the ones the engine rewrote.
    rewrite_dir = stored_charts = None
    if rewrite_keys and only_rewrite:
        stored_charts = _stored_unit_files(out_dir)
        if not any(name != "_summary.json" for name in stored_charts):
            # Nothing stored here to write into: splicing would leave the directory empty, and the
            # capture would store it so. The charts stay queued.
            log("no stored charts here to write the labels into; they stay queued",
                component="flowcharts", err=True)
            rewrite_keys, stored_charts = [], None
    if rewrite_keys:
        import tempfile
        rewrite_dir = tempfile.mkdtemp(prefix="rewrite_labels_")
        request = os.path.join(rewrite_dir, "request.json")
        with open(request, "w", encoding="utf-8") as f:
            json.dump({"keys": sorted(rewrite_keys),
                       "report": os.path.join(rewrite_dir, "rewritten")}, f)
        cmd.extend(["--rewrite-labels", request])
        if only_rewrite:
            cmd.append("--only-rewrite")

    # Many projects have hundreds of -I/-D clang args. Passing them all on the
    # command line blows the Windows cmd.exe 8192-char limit (WinError 206).
    # Write them to a response file and pass `@file` - flowchart_engine.py
    # enables argparse's fromfile_prefix_chars='@' to read args from it.
    non_empty_clang_args = [str(a) for a in clang_args if a]

    if non_empty_clang_args:
        args_file = clang_args_file(output_dir_abs)

        with open(args_file, "w", encoding="utf-8") as f:
            for a in non_empty_clang_args:
                f.write(f"--clang-arg={a}\n")

        cmd.append(f"@{args_file}")

    launched = time.time()
    if only_rewrite and not rewrite_keys:
        # An update with no chart of this run's to write again: the stored charts stand.
        returncode, stderr_tail = 0, ""
    else:
        log(
            "flowcharts cmd: " + " ".join(shlex.quote(a) for a in cmd),
            component="flowcharts",
        )

        try:
            # Stream the engine's stderr through (so its per-function progress still
            # reaches the console and the API's log tail) while keeping the tail, so a
            # crash reports its cause instead of a bare exit code. This is the exact
            # site where a LibclangError stayed invisible for a whole debugging
            # session (PROJECT_CONTEXT §16 Risk 5); doc 09, A0.
            returncode, stderr_tail, _ = run_streaming(
                cmd,
                cwd=project_root,
                shell=(os_type == "Windows"),
            )

        except subprocess.TimeoutExpired:
            log("generator timed out", component="flowcharts", err=True)
            _end_rewrite(rewrite_dir, out_dir, stored_charts)
            return

        except OSError as e:
            log("generator failed: %s" % e, component="flowcharts", err=True)
            _end_rewrite(rewrite_dir, out_dir, stored_charts)
            return

    if returncode != 0 and engine_finished(out_dir, launched):
        log_stderr_tail("flowchart engine", stderr_tail)
        log(
            "WARNING: the flowchart engine exited with code %s AFTER it wrote every chart and its "
            "_summary.json -- a crash on the way out (libclang's at shutdown, 0xC0000005 on "
            "Windows); its output is complete and is used" % returncode,
            component="flowcharts",
            err=True,
        )
        returncode = 0
    if returncode != 0:
        log_stderr_tail("flowchart engine", stderr_tail)
        log(
            "generator exited with code %s" % returncode,
            component="flowcharts",
            err=True,
        )
        _end_rewrite(rewrite_dir, out_dir, stored_charts)
        return

    if rewrite_dir:
        rewritten = _read_lines(os.path.join(rewrite_dir, "rewritten"))
        if stored_charts is not None:
            rewritten = _splice_rewritten(out_dir, stored_charts, rewritten)
        _report_rewritten(rewrite.get("report"), rewritten)
        log("labels written again for %d of %d chart(s)" % (len(rewritten), len(rewrite_keys)),
            component="flowcharts")
        _end_rewrite(rewrite_dir, out_dir, None)

    # Incremental function-level (M3.6): splice the freshly generated
    # per-function flowcharts into the carried baseline file JSONs before
    # rendering.
    if inc and inc.get("mode") == "function":
        _merge_incremental_flowcharts(inc, out_dir)

    # REQ-AP-05. A node label has no model field -- it is made here, in Phase 3 -- so the
    # override table is its source and the corrections are an INPUT to this run. Applied AFTER
    # the engine has written its JSON and BEFORE any PNG is drawn, so the picture is right the
    # first time and there is no second write and no re-render.
    #
    # Writing a correction into this output instead would be undone by the next run of Phase 3,
    # which rebuilds the JSON from the CFG and asks the LLM for labels again -- the correction
    # gone, with no error. That is the two-copies arrangement REQ-AP-01 exists to remove.
    _apply_text_overrides(out_dir, config)

    # Always render flowcharts to PNG

    # Flowcharts are rendered with Graphviz (viz-js -> SVG -> puppeteer PNG),
    # which runs under Node.  Bail out early with a clear message if Node is
    # unavailable rather than failing once per function below.
    if not _node_available(project_root):
        log(
            "node not found — cannot render Graphviz flowcharts. Install Node.js.",
            component="flowcharts",
            err=True,
        )
        return

    # The web reader's pictures, on every run: views.flowcharts gates only the PNGs below.
    write_flowchart_svgs(project_root, out_dir)

    # Incremental PNG reuse: file-level carries whole non-impacted units;
    # function-level carries every function except the directly changed ones
    # (re-rendered below).
    inc_mode = inc.get("mode") if inc else None
    file_units = inc.get("impacted_units") if inc_mode == "file" else None
    fresh_pairs = inc.get("fresh_pairs") if inc_mode == "function" else None

    # (unit, function, DOT, function key, carried): `carried` -- an incremental run took its
    # picture from the baseline, and redraws only what changed.
    items = []

    for fname in sorted(os.listdir(out_dir)):
        if not fname.endswith(".json") or fname == "_summary.json":
            continue

        unit_name = fname[:-5]

        # File-level: skip re-rendering PNGs for non-impacted units
        # (carried forward).
        unit_carried = file_units is not None and unit_name not in file_units

        path = os.path.join(out_dir, fname)

        try:
            with open(path, "r", encoding="utf-8") as f:
                arr = json.load(f)

            if not isinstance(arr, list):
                continue

            for item in arr:
                if not isinstance(item, dict):
                    continue
                func_name = (item.get("name") or "").strip()
                flowchart = (item.get("flowchart") or "").strip()

                if not (func_name and flowchart):
                    continue

                # Function-level: re-render only the directly changed
                # functions' PNGs.
                carried = unit_carried or (
                    fresh_pairs is not None
                    and (unit_name, func_name) not in fresh_pairs
                )

                items.append((unit_name, func_name, flowchart, item.get("functionKey"),
                              carried))

        except (json.JSONDecodeError, OSError):
            pass

    if not _needs_flowchart_images(config):
        # The per-unit JSON (DOT script + serialized CFG) is already written above;
        # Test Steps and the per-return Expected entries come from that. Only the
        # images are skipped, and no document in this run embeds them.
        # `items` is scanned off the output directory, so it counts flowcharts left
        # by EARLIER runs too -- saying "built" claimed this run made all of them.
        # A narrowed run (spec-kind scope, --selected-unit) can build 0 and still
        # find dozens on disk; the engine's own "N file(s) written" line above is
        # what this run produced.
        log("%d flowchart(s) on disk; PNG render skipped "
            "(views.flowcharts is false)" % len([it for it in items if not it[4]]),
            component="flowcharts")
        return

    items = _pictures_to_draw(items, _printed_charts(output_dir_abs, model), out_dir)

    from core.progress import ProgressReporter
    from core.logging_setup import get_logger

    total = len(items)
    failed = 0

    progress = ProgressReporter(
        "flowcharts:PNG",
        total=total,
        logger=get_logger("flowcharts"),
    )

    progress.start()

    # One browser per CHUNK of charts (utils.render_dot_many), not one per chart; a chunk keeps the
    # progress moving on a document of hundreds. What the batch misses is drawn alone below.
    CHUNK = 50
    drawn = {}
    from core.config import speedup_settings
    # `speedups.pictureBatches` not set: each chart drawn alone in the loop, as on develop
    batches = speedup_settings(config)["pictureBatches"]

    def _png(unit_name, func_name):
        return os.path.abspath(os.path.join(out_dir, f"{unit_name}_{safe_filename(func_name)}.png"))

    for i, (unit_name, func_name, flowchart, _key, _carried) in enumerate(items, 1):
        progress.step(label=f"{unit_name}/{func_name}")
        if batches and (i - 1) % CHUNK == 0:
            chunk = items[i - 1:i - 1 + CHUNK]
            try:
                drawn.update(render_dot_many(project_root, [(fl, _png(u, f)) for u, f, fl, _k, _c in chunk],
                                             scale=2, timeout=180))
            except Exception as exc:                      # noqa: BLE001 - each chart alone below
                log("flowchart batch failed (%s); drawing one by one" % exc, component="flowcharts", err=True)

        png_name = f"{unit_name}_{safe_filename(func_name)}.png"
        png_path = os.path.abspath(os.path.join(out_dir, png_name))

        try:
            # M-A: content-addressed cache -> an identical flowchart (e.g. carried across
            # a revert / shared between versions) skips the render entirely. scale=2
            # preserved; the Windows/non-Windows subprocess handling + the temp .dot are
            # inside utils._run_dot_render.
            if drawn.get(png_path) or render_dot_cached(
                project_root, flowchart, png_path, scale=2, timeout=180
            ):
                if os.path.isfile(png_path):
                    # Split oversize flowcharts into per-page slices so Word
                    # doesn't clip them.
                    _maybe_slice_tall_png(png_path)

            else:
                failed += 1

                log(
                    "graphviz render failed for %s/%s" % (unit_name, func_name),
                    component="flowcharts",
                    err=True,
                )

        except Exception as e:
            failed += 1

            log(
                "flowchart error for %s/%s: %s"
                % (unit_name, func_name, e),
                component="flowcharts",
                err=True,
            )

    progress.done(summary=("%d PNGs rendered%s" % (total, (" (%d failed)" % failed) if failed else "")) if total else None)
