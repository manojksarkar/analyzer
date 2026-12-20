"""Derive model: units, components, enrichment. Phase 2."""
import os
import re
import sys
import json

from utils import (load_config, norm_path, make_unit_key, path_from_unit_rel, KEY_SEP,
                   resolve_group, short_name, display_name, scoped_name, described_record_keys)
from core.component_files import HEADER_EXTS, is_header_file, is_source_file
from core.config import get_component_layer_name, normalize_clang_args
from core.paths import paths as _paths
from core.run_context import apply_cli_run_context

# Apply (and strip) --model-root BEFORE paths() is snapshotted: MODEL_DIR below is a
# module constant, and line ~51 uses it to find incremental_plan.json. Applied later
# (e.g. in main()) it would be stale, the plan would not be found, and Phase 2 would
# silently re-enrich everything instead of only the impact set — reuse lost, no error.
sys.argv = apply_cli_run_context(sys.argv)
from core.logging_setup import start_phase_logging as _start_phase_logging  # noqa: E402
_start_phase_logging()     # this step in the live log (docs/design/LIVE_LOGS_DESIGN.md)

_p = _paths()
SCRIPT_DIR = _p.src_dir
PROJECT_ROOT = _p.project_root

MODEL_DIR = _p.model_dir
os.makedirs(MODEL_DIR, exist_ok=True)

# Interface In/Out direction — name-based Set/Get match (roadmap 3.17). We tokenize the function
# name into words across snake_case and camelCase, then treat it as a setter/getter only if a
# whole word equals "set"/"get". This catches every convention in use — prefix ('SetX'/'setX'),
# underscored ('Module_SetX', 'SET_X') AND infix camelCase ('coreSetResult', 'adcGetValue') —
# while excluding 'Setup', 'Settings', 'Setter', 'Reset', 'offset', 'target' (each a single word
# that merely contains the letters). Case-insensitive by lowercasing the tokens.
#   _WORD_RE splits identifier chunks: ACRONYM | Capitalized | lowercase-run | digits.
_WORD_RE = re.compile(r'[A-Z]+(?![a-z])|[A-Z][a-z]*|[a-z]+|\d+')


def _name_words(name: str) -> set:
    """Lowercased word tokens of an identifier (camelCase + snake_case aware)."""
    return {w.lower() for w in _WORD_RE.findall(name or "")}


def _load_model():
    from core.model_io import load_model, METADATA, FUNCTIONS, GLOBALS, ModelFileMissing
    try:
        m = load_model(METADATA, FUNCTIONS, GLOBALS)
    except ModelFileMissing as e:
        print(f"Error: {e}. Run Phase 1 (parser) first.")
        raise SystemExit(1)
    meta = m[METADATA]
    base_path = meta["basePath"]
    project_name = meta.get("projectName", os.path.basename(base_path))
    return base_path, project_name, m[FUNCTIONS], m[GLOBALS]


def _read_incremental_plan() -> dict | None:
    """Incremental mode (M3): the engine writes model/incremental_plan.json before
    Phase 2 with {impactFids, impactedGlobals, impactedFiles, baselineVersionDir}.
    When present, Phase 2 restricts LLM enrichment to the impact set and carries the
    rest forward. Absent -> full enrichment (unchanged behaviour)."""
    # Through the gateway (doc 10, step 6): the plan is a per-version row in database mode and
    # model/incremental_plan.json otherwise. Absent still means "regenerate everything".
    from core.model_io import read_model_file, INCREMENTAL_PLAN
    try:
        plan = read_model_file(INCREMENTAL_PLAN, required=False, default=None)
    except Exception:
        return None
    return plan or None


def _file_path(data: dict, base_path: str) -> str:
    return norm_path((data.get("location") or {}).get("file", ""), base_path)


def _unit_of(data: dict, base_path: str) -> str:
    """Unit key (component|unit) that the interface ID encodes.

    make_unit_key strips the extension, so Foo.h and Foo.cpp collapse to one unit.
    Interface numbering must be keyed by THIS, not by file: the ID string carries
    the unit name, so numbering per file restarts at 01 in both halves of a
    .h + .cpp unit and emits duplicate IDs.
    """
    fp = (data.get("location") or {}).get("file", "")
    if not fp:
        return ""
    try:
        rel = os.path.relpath(norm_path(fp, base_path), base_path).replace("\\", "/")
    except ValueError:
        rel = fp
    return make_unit_key(rel)


def _iface_sort_key(item):
    """Order within a unit: by file, then line. A unit can now span two files
    (.h + .cpp), so line alone is not a deterministic order. Sorting by file name
    keeps .cpp before .h ('c' < 'h'), so existing .cpp numbering is unchanged and
    header entries append after it."""
    loc = (item[1].get("location") or {})
    return ((loc.get("file") or ""), loc.get("line", 0))


def _defined_macros_from_config() -> set:
    """Extract macro names defined via -D flags in config clang.clangArgs."""
    cfg = load_config(SCRIPT_DIR)
    args = (cfg.get("clang") or {}).get("clangArgs") or []
    if isinstance(args, str):
        args = [args]
    # -D_WIN32 for an Arm bare-metal target, as the parse adds it (review SWE3-012).
    args = normalize_clang_args(args)
    macros = set()
    for arg in args:
        # Accept both "-DFOO" and "-DFOO=VALUE" forms
        if arg.startswith("-D"):
            name = arg[2:].split("=", 1)[0]
            if name:
                macros.add(name)
    return macros


def _read_local_includes(fp: str, base_path: str, defined_macros: set = None) -> list:
    """Return #include "..." paths from fp, resolved relative to base_path.

    Respects #ifdef/#ifndef/#if/#else/#elif/#endif blocks: only includes from
    the branch that is active given the supplied set of defined macro names are
    returned.  Also implicitly adds the same-named .h/.hpp companion when the
    developer omits the explicit #include.
    """
    if not os.path.isfile(fp):
        return []
    if defined_macros is None:
        defined_macros = set()

    result = []
    result_set = set()

    # Each stack frame: [branch_active, had_true_branch]
    # branch_active    – whether the current branch should emit includes
    # had_true_branch  – whether any branch in this block already evaluated true
    cond_stack = []

    def _active():
        return all(frame[0] for frame in cond_stack)

    def _eval_defined(expr):
        """True if 'defined(MACRO)' or bare 'MACRO' in expr is in defined_macros."""
        m = re.search(r'defined\s*\(\s*(\w+)\s*\)', expr)
        if m:
            return m.group(1) in defined_macros
        m = re.match(r'\s*(\w+)\s*$', expr)
        if m:
            return m.group(1) in defined_macros
        return True  # unknown expression — assume active to avoid hiding includes

    try:
        with open(fp, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                stripped = line.strip()
                if not stripped.startswith("#"):
                    continue

                directive = stripped[1:].lstrip()

                if directive.startswith("ifdef"):
                    macro = directive[5:].strip().split()[0] if directive[5:].strip() else ""
                    active = macro in defined_macros
                    cond_stack.append([active, active])
                    continue

                if directive.startswith("ifndef"):
                    macro = directive[6:].strip().split()[0] if directive[6:].strip() else ""
                    active = macro not in defined_macros
                    cond_stack.append([active, active])
                    continue

                if directive.startswith("if") and not directive.startswith("ifdef") and not directive.startswith("ifndef"):
                    expr = directive[2:].strip()
                    active = _eval_defined(expr)
                    cond_stack.append([active, active])
                    continue

                if directive.startswith("elif"):
                    if cond_stack:
                        frame = cond_stack[-1]
                        if frame[1]:  # a true branch already ran — skip rest
                            frame[0] = False
                        else:
                            expr = directive[4:].strip()
                            new_active = _eval_defined(expr)
                            frame[0] = new_active
                            if new_active:
                                frame[1] = True
                    continue

                if directive.startswith("else"):
                    if cond_stack:
                        frame = cond_stack[-1]
                        frame[0] = not frame[1]  # active only if no true branch yet
                    continue

                if directive.startswith("endif"):
                    if cond_stack:
                        cond_stack.pop()
                    continue

                # #include "..." — only emit when in an active branch
                if _active():
                    m = re.match(r'include\s+"([^"]+)"', directive)
                    if m:
                        abs_inc = os.path.normpath(os.path.join(os.path.dirname(fp), m.group(1)))
                        try:
                            rel = os.path.relpath(abs_inc, base_path).replace("\\", "/")
                        except ValueError:
                            rel = m.group(1)
                        if rel not in result_set:
                            result.append(rel)
                            result_set.add(rel)
    except OSError:
        pass

    # Implicit companion header: foo.cpp always depends on foo.h / foo.hpp / foo.hxx
    # even when the developer omits the explicit #include.
    stem, ext = os.path.splitext(fp)
    if is_source_file(fp):
        for h_ext in HEADER_EXTS:
            companion = stem + h_ext
            if os.path.isfile(companion):
                try:
                    rel = os.path.relpath(companion, base_path).replace("\\", "/")
                except ValueError:
                    rel = os.path.basename(companion)
                if rel not in result_set:
                    result.append(rel)
                    result_set.add(rel)

    return result


def _build_units_components(base_path: str, functions_data: dict, global_variables_data: dict):
    defined_macros = _defined_macros_from_config()
    all_files = set()
    for f in functions_data.values():
        fp = _file_path(f, base_path)
        if fp:
            all_files.add(fp)
    for g in global_variables_data.values():
        fp = _file_path(g, base_path)
        if fp:
            all_files.add(fp)

    unit_by_file = {}
    for fp in sorted(all_files):
        try:
            rel = os.path.relpath(fp, base_path).replace("\\", "/")
        except ValueError:
            rel = fp.replace("\\", "/")
        unit_by_file[fp] = make_unit_key(rel)

    # A unit key is `component|<basename without extension>` - it carries no directory.
    # Two files with the same stem in DIFFERENT directories of one component therefore
    # collapse to one key, and the merge below folds them into a SINGLE unit: it carries
    # both files' functions and globals, but `path`/`fileName` of whichever came first.
    # That is a wrong unit, silently. The .cpp/.h pair of one unit shares a stem on
    # purpose, so compare the path without its extension - more than one of those under
    # one key is the real collision.
    # Reported, not repaired - the key is the model's public identity (function and global
    # ids embed it, as do stored snapshots), so renaming it here would break every consumer.
    _paths_by_unit: dict = {}
    for fp, uk in unit_by_file.items():
        try:
            rel = os.path.relpath(fp, base_path).replace("\\", "/")
        except ValueError:
            rel = fp.replace("\\", "/")
        _paths_by_unit.setdefault(uk, set()).add(path_from_unit_rel(rel))
    _colliding = sorted(k for k, v in _paths_by_unit.items() if len(v) > 1)
    if _colliding:
        from core.logging_setup import get_logger as _gl
        _log_units = _gl("model_deriver")
        for uk in _colliding:
            _log_units.warning(
                "unit key %r is claimed by %d files in different directories (%s) - they "
                "are merged into one unit; rename one file or split the component",
                uk, len(_paths_by_unit[uk]), ", ".join(sorted(_paths_by_unit[uk])))

    units_data = {}
    for fp in sorted(all_files):
        base = os.path.basename(fp)
        if not (is_source_file(base) or is_header_file(base)):
            continue
        try:
            rel = os.path.relpath(fp, base_path).replace("\\", "/")
        except ValueError:
            rel = fp.replace("\\", "/")
        unit_key = unit_by_file[fp]
        path_no_ext = path_from_unit_rel(rel)
        func_ids = sorted([fid for fid, f in functions_data.items() if _file_path(f, base_path) == fp],
                         key=lambda x: functions_data[x].get("location", {}).get("line", 0))
        var_ids = sorted([vid for vid, g in global_variables_data.items() if _file_path(g, base_path) == fp],
                        key=lambda x: (global_variables_data[x].get("location") or {}).get("line", 0))

        caller_units = set()
        callee_units = set()
        for fid in func_ids:
            f = functions_data.get(fid, {})
            for cid in f.get("calledByIds", []) or []:
                cf = _file_path(functions_data.get(cid, {}), base_path)
                u = unit_by_file.get(cf)
                if u and u != unit_key:
                    caller_units.add(u)
            for cid in f.get("callsIds", []) or []:
                cf = _file_path(functions_data.get(cid, {}), base_path)
                u = unit_by_file.get(cf)
                if u and u != unit_key:
                    callee_units.add(u)

        unitname = os.path.splitext(base)[0]
        included_headers = _read_local_includes(fp, base_path, defined_macros)
        if unit_key in units_data:
            u = units_data[unit_key]
            u["functionIds"] = u["functionIds"] + func_ids
            u["globalVariableIds"] = u["globalVariableIds"] + var_ids
            u["callerUnits"] = sorted(set(u["callerUnits"]) | caller_units)
            u["calleesUnits"] = sorted(set(u["calleesUnits"]) | callee_units)
            u["includedHeaders"] = sorted(set(u.get("includedHeaders", [])) | set(included_headers))
        else:
            units_data[unit_key] = {
                "name": unitname,
                "path": path_no_ext,
                "fileName": base,
                "functionIds": func_ids,
                "globalVariableIds": var_ids,
                "callerUnits": sorted(caller_units),
                "calleesUnits": sorted(callee_units),
                "includedHeaders": included_headers,
            }

    component_names = sorted({u.split(KEY_SEP)[0] for u in units_data if KEY_SEP in u})

    # Collect directories that belong to each component (from source file locations).
    component_source_dirs: dict = {}
    for fp in sorted(all_files):
        base = os.path.basename(fp)
        if not is_source_file(base):
            continue
        try:
            rel = os.path.relpath(fp, base_path).replace("\\", "/")
        except ValueError:
            rel = fp.replace("\\", "/")
        m = make_unit_key(rel).split(KEY_SEP)[0]
        component_source_dirs.setdefault(m, set()).add(os.path.dirname(fp))

    # Scan those directories for header files to build an authoritative list.
    component_header_files: dict = {}
    for m, dirs in component_source_dirs.items():
        headers = set()
        for d in dirs:
            try:
                for fname in os.listdir(d):
                    if is_header_file(fname):
                        abs_h = os.path.join(d, fname)
                        try:
                            rel_h = os.path.relpath(abs_h, base_path).replace("\\", "/")
                        except ValueError:
                            rel_h = fname
                        headers.add(rel_h)
            except OSError:
                pass
        component_header_files[m] = sorted(headers)

    from core.model_io import write_model_file, UNITS, COMPONENTS

    components_data = {
        m: {
            # sorted, like headerFiles above. Unsorted, this list inherited the order the
            # parser happened to walk the directory — an accident of the filesystem, so it
            # could already differ between machines for the same commit. The component
            # container diagram draws one box per unit IN LIST ORDER, so a non-deterministic
            # list means the same commit renders a different picture. It also has to match
            # what the database returns (`load_components` orders by unit_key): a stored model
            # and a file model must be indistinguishable, or the mode-vs-mode parity check
            # reports differences that mean nothing.
            "units":       sorted(u for u in units_data if u.split(KEY_SEP)[0] == m),
            "headerFiles": component_header_files.get(m, []),
        }
        for m in component_names
    }

    write_model_file(UNITS, units_data)
    write_model_file(COMPONENTS, components_data)
    from core.model_io import artifact_location as _where
    print(f"  units ({len(units_data)}) -> {_where('units')}")
    print(f"  components ({len(components_data)}) -> {_where('components')}")
    return units_data, unit_by_file


def _has_external_caller(f: dict, functions_data: dict, base_path: str) -> bool:
    """True when something OUTSIDE this function's unit calls it.

    Keyed by unit, not by file, so it matches the granularity everything downstream
    already uses: `make_unit_key` strips the extension, so Foo.h and Foo.cpp are one
    unit, the interface ID encodes that unit (`_unit_of`), and the interface table's
    Source/Destination cell drops a caller in the function's own unit. Comparing FILES
    here disagreed with all three -- a public method defined in Foo.cpp and called only
    from inline code in its own Foo.h counted as externally called, so it earned a row
    whose Source/Destination then read "-": published because of a caller the row itself
    would not name. A companion header is the same unit; reaching it is not publication.
    """
    own_unit = _unit_of(f, base_path)
    for caller_id in f.get("calledByIds", []):
        caller = functions_data.get(caller_id)
        if caller and _unit_of(caller, base_path) != own_unit:
            return True
    return False


def _fn_is_private(f: dict, functions_data: dict, base_path: str) -> bool:
    """A function the unit does not publish: ONE rule -- nothing in another unit uses it.

    No marking is consulted (2026-10-13). PRIVATE / PROTECTED / PUBLIC and the C++ access of a
    method are still recorded by Phase 1, and decide nothing here: a function another unit
    calls is that unit's interface whatever it is marked, and one nobody outside calls is not.
    (Until then a marking could restrict: a private or protected function stayed out of the
    table even with a caller in another unit -- a friend, a derived class. `_enrich_interfaces`
    therefore writes the answer over the recorded marking, in both directions.)
    """
    # A function published by a file-scope initializer table (`static const fp_t table[] =
    # { fn1, … };`) is reachable through that table even though no CALL_EXPR names it, so
    # the outside-the-unit-caller rule below would wrongly bury it. This is EVIDENCE of use,
    # not a marking.
    if f.get("addressTakenByUnits"):
        return False
    # A PUBLIC marking used to short-circuit here, guaranteeing a row. It no longer does:
    # publication has to be earned by a caller in another UNIT. PUBLIC, PRIVATE and unmarked
    # are indistinguishable to this function.
    #
    # The cost is real and was measured before the change -- 42 of the sample's 91
    # PUBLIC-marked functions lose their row, `main` among them, and the App|Main unit's
    # interface table empties completely. The exposure this opens up is that the call graph
    # only knows what was PARSED: "no caller outside the unit" and "no such caller in this
    # run's scope" are the same thing here and mean opposite things. A layer-scoped run
    # (--selected-layer) cannot see the layer above calling in, so that layer's front door
    # reads as uncalled. An ISR or a callback registered by a driver has no named caller at
    # all. Reverting is two lines -- restore the `visibility == "public" -> return False`
    # short-circuit above the address-taken check.
    return not _has_external_caller(f, functions_data, base_path)


def _glb_used_outside(functions_data: dict, global_variables_data: dict, base_path: str) -> set:
    """Ids of the globals a function in ANOTHER unit reads or writes -- the only ones published.

    The global counterpart of `_has_external_caller`: a function's row is earned by a caller
    in another unit, and a global's by a reader or writer in another unit (S3-7). Direct
    `readsGlobalIds`/`writesGlobalIds` only -- a unit that calls the owner's function, which
    then touches the global, has used the function, not the global.

    A read through an `extern` DECLARATION is recorded against the declaration's own entry:
    a global is keyed component|unit|qualifiedName, and the declaring unit is not the
    defining one (Lib reading `g_sharedTick` through SharedDefs.h lands on the SharedDefs
    entry, not on Core's definition). So a use of a declaration is credited to every
    definition of the same qualified name. Across layers too, since layers link together.
    Two unrelated file-scope statics of one name would both be credited; the model records
    no storage class to tell them apart, and the error is on the side of publishing.
    """
    unit_of = {vid: _unit_of(g, base_path) for vid, g in global_variables_data.items()}
    definitions = {}
    for vid, g in global_variables_data.items():
        if g.get("isDefinition") is not False:
            definitions.setdefault(g.get("qualifiedName") or "", []).append(vid)
    used = set()
    for f in functions_data.values():
        fn_unit = _unit_of(f, base_path)
        if not fn_unit:
            continue
        for vid in set(f.get("readsGlobalIds") or []) | set(f.get("writesGlobalIds") or []):
            g = global_variables_data.get(vid)
            if g is None:
                continue
            targets = ([vid] if g.get("isDefinition") is not False
                       else definitions.get(g.get("qualifiedName") or "", []))
            for t in targets:
                if unit_of.get(t) and unit_of[t] != fn_unit:
                    used.add(t)
    return used


def _glb_is_private(vid: str, g: dict, used_outside: set) -> bool:
    """A global the unit must not publish as its interface.

    Two reasons, checked in order. No marking is among them (2026-10-13): PRIVATE / PUBLIC
    and the C++ access of a static member are recorded by Phase 1 and decide nothing here,
    as for functions (`_fn_is_private`).

    * a DECLARATION ONLY. `extern const OpsFn g_opsTable[];` in OpsClient.cpp is a promise
      that the storage exists elsewhere; OpsClient owns nothing and merely reads someone
      else's table, so publishing it as OpsClient's interface claims a relationship that
      runs the other way. The defining unit still publishes it. Nothing is lost from the
      document: the unit header table is not filtered, so the `extern` line is still
      listed there and explained (SWE3-UH-01).
    * no function in another unit reads or writes it (`_glb_used_outside`). A file-scope
      `static` falls here by construction: nothing outside its file can name it.

    The same trap as the function rule: "no user outside this unit" and "no user this run
    could see" are one fact to the tool (an ISR, a pointer, assembly, an unparsed layer).

    A pre-2026-09-22 model has no `isDefinition` field, and `.get` returning None there
    would bury every global at once. Absent is therefore read as "a definition", which is
    what every global was assumed to be before the field existed.
    """
    if g.get("isDefinition") is False:
        return True
    return vid not in used_outside


def _iface_scope_key(data: dict, base_path: str, project_name: str, config: dict):
    """The (layer, group, unit) CODE triple an interface id actually encodes.

    ONE definition, used by the numbering and by the id itself, because they must agree and
    twice they have not. Numbering was first keyed by FILE while the id encoded the unit, so
    a .h + .cpp pair restarted at 01; that was fixed by keying on the unit. But the id does
    not encode the unit — it encodes `_id_seg(unit)`, and `_id_seg` keeps only A-Z, dropping
    digits and underscores. So `UHP_HmacCom` and `UHP_Hmac_Com2` both encode as UHPHMACCOM
    while being numbered independently, and both emit _01, _02, _03.

    Seen on a real project: four ids each used by two functions. In an ASPICE traceability
    matrix a duplicate id makes two entries indistinguishable.

    Deriving the bucket from the same expression as the id removes the class of mistake
    rather than this instance of it.
    """
    fp = (data.get("location") or {}).get("file", "")
    try:
        rel = os.path.relpath(norm_path(fp, base_path), base_path).replace("\\", "/") if fp else fp
    except ValueError:
        rel = fp or ""
    unit_key = make_unit_key(rel) if rel else KEY_SEP
    parts = unit_key.split(KEY_SEP)
    unit_code = _id_seg(parts[1]) if len(parts) > 1 else _id_seg(parts[0])
    # display_name(): the group id is layer-qualified now (1df3016), and _id_seg over
    # "Layer1.My Sample" would fold the layer's letters into the GROUP code - while
    # layer_code already carries the layer as its own segment.
    group_code = _id_seg(display_name(resolve_group(parts[0])))
    layer_name = get_component_layer_name(config, parts[0]) if config else None
    layer_code = _id_seg_layer(layer_name) if layer_name else _id_seg(project_name)
    return layer_code, group_code, unit_code


def _build_interface_index(base_path: str, functions_data: dict, global_variables_data: dict,
                           project_name: str = "", config: dict = None):
    # Buckets are keyed by the CODE TRIPLE the interface id encodes, not by the unit key.
    # Keying by anything the id does not distinguish restarts numbering at 01 for entries
    # that will share an id prefix — first by file (fixed), then by unit (this).
    public_fns_by_unit = {}
    private_fns_by_unit = {}
    public_glbs_by_unit = {}
    private_glbs_by_unit = {}
    for fid, f in functions_data.items():
        if not _unit_of(f, base_path):
            continue
        unit = _iface_scope_key(f, base_path, project_name, config)
        bucket = private_fns_by_unit if _fn_is_private(f, functions_data, base_path) else public_fns_by_unit
        bucket.setdefault(unit, []).append((fid, f))
    used_outside = _glb_used_outside(functions_data, global_variables_data, base_path)
    for vid, g in global_variables_data.items():
        if not _unit_of(g, base_path):
            continue
        unit = _iface_scope_key(g, base_path, project_name, config)
        bucket = private_glbs_by_unit if _glb_is_private(vid, g, used_outside) else public_glbs_by_unit
        bucket.setdefault(unit, []).append((vid, g))

    idx_by_id = {}
    all_units = sorted(set(public_fns_by_unit) | set(public_glbs_by_unit) | set(private_fns_by_unit) | set(private_glbs_by_unit))
    for fns_by_unit, glbs_by_unit in ((public_fns_by_unit, public_glbs_by_unit), (private_fns_by_unit, private_glbs_by_unit)):
        for unit in all_units:
            idx = 1
            for iid, data in sorted(fns_by_unit.get(unit, []), key=_iface_sort_key):
                idx_by_id[iid] = idx
                idx += 1
            for iid, data in sorted(glbs_by_unit.get(unit, []), key=_iface_sort_key):
                idx_by_id[iid] = idx
                idx += 1
    return idx_by_id

def _id_seg(s: str) -> str:
    """Keep only uppercase letters from a segment (removes digits, underscores, spaces, etc.)."""
    return re.sub(r'[^A-Z]', '', (s or '').upper())


def _id_seg_layer(s: str) -> str:
    """Like _id_seg but also keeps digits — so 'Layer1' -> 'LAYER1', not 'LAYER'."""
    return re.sub(r'[^A-Z0-9]', '', (s or '').upper())


def _enrich_interfaces(base_path: str, project_name: str, functions_data: dict, global_variables_data: dict, idx_by_id: dict, config: dict = None):
    for fid, f in functions_data.items():
        loc = f.get("location") or {}
        fp = loc.get("file", "")
        try:
            rel = os.path.relpath(norm_path(fp, base_path), base_path).replace("\\", "/") if fp else fp
        except ValueError:
            rel = fp or ""
        layer_code, group_code, unit_name_code = _iface_scope_key(
            f, base_path, project_name, config)
        idx_code = f"{idx_by_id.get(fid, 0):02d}"
        if _fn_is_private(f, functions_data, base_path):
            f["visibility"] = "private"
            prefix = "PIF"
        else:
            # Published by its user in another unit, whatever it is marked. Every view and
            # exporter filter tests `visibility == "private"`, so the marking Phase 1
            # recorded must not stay on it.
            if (f.get("visibility") or "").lower() == "private":
                f["visibility"] = "public"
            prefix = "IF"
        interface_id = f"{prefix}_{layer_code}_{group_code}_{unit_name_code}_{idx_code}" if group_code else f"{prefix}_{layer_code}_{unit_name_code}_{idx_code}"
        raw_params = f.get("parameters", f.get("params", []))
        params = [{"name": p.get("name", ""), "type": p.get("type", "")} for p in raw_params]
        f["interfaceId"] = interface_id
        f["parameters"] = params
    used_outside = _glb_used_outside(functions_data, global_variables_data, base_path)
    for vid, g in global_variables_data.items():
        loc = g.get("location") or {}
        fp = loc.get("file", "")
        try:
            rel = os.path.relpath(norm_path(fp, base_path), base_path).replace("\\", "/") if fp else fp
        except ValueError:
            rel = fp or ""
        unit_key = make_unit_key(rel) if rel else KEY_SEP
        key_parts = unit_key.split(KEY_SEP)
        unit_name_code = _id_seg(key_parts[1]) if len(key_parts) > 1 else _id_seg(key_parts[0])
        # display_name(): the group id is layer-qualified now, and _id_seg over
        # "Layer1.My Sample" would fold the layer's letters into the GROUP code -
        # while layer_code already carries the layer as its own segment.
        group_code = _id_seg(display_name(resolve_group(key_parts[0])))
        layer_name = get_component_layer_name(config, key_parts[0]) if config else None
        layer_code = _id_seg_layer(layer_name) if layer_name else _id_seg(project_name)
        idx_code = f"{idx_by_id.get(vid, 0):02d}"
        if _glb_is_private(vid, g, used_outside):
            # Recorded, so the five view filters and the two exporter filters -- all of
            # which test `visibility == "private"` -- need no change.
            g["visibility"] = "private"
            prefix = "PIF"
        else:
            # Used from another unit, whatever it is marked: see the function case above.
            if (g.get("visibility") or "").lower() == "private":
                g["visibility"] = "public"
            prefix = "IF"
        g["interfaceId"] = f"{prefix}_{layer_code}_{group_code}_{unit_name_code}_{idx_code}" if group_code else f"{prefix}_{layer_code}_{unit_name_code}_{idx_code}"



def _review_conn_and_version():
    """`(engine, version_id)` when this run has both, else `(None, None)`.

    A standalone run has no version and a DB-less one has no engine. Neither is unusual and
    neither is a reason to fail a phase.
    """
    try:
        from core.db import get_engine, is_database_configured
        from core.run_context import version_id
        vid = version_id()
        if vid and is_database_configured():
            return get_engine(), vid
    except Exception:                              # noqa: BLE001
        pass
    return None, None


def _take_regeneration_queue(model: dict, kinds):
    """Blank the text of the queued slots of `kinds`, so the enrichment that follows rewrites them
    (`REQ-CS-01`).

    `model` holds the artifacts those kinds live in -- the functions and globals for a
    description, the units for a unit description. Taken once per enrichment step, each with its
    own kinds: an entry read against a model that lacks its artifact looks like a slot that no
    longer exists, and is retired without being rewritten.

    Never fatal: a phase that has already paid for the parse must not be lost because the queue
    could not be read. The entries simply stay queued for the next run.
    """
    eng, vid = _review_conn_and_version()
    if not eng:
        return []
    try:
        from review.cascade import blank_queued_text
        with eng.connect() as cx:
            queued = blank_queued_text(cx, vid, model, kinds=kinds)
        if queued:
            from core.logging_setup import get_logger
            get_logger("model_deriver").info(
                "review: regenerating %d description(s) invalidated by a correction", len(queued))
        return queued
    except Exception as exc:                       # noqa: BLE001 - see docstring
        from core.logging_setup import get_logger
        get_logger("model_deriver").warning("review: could not read the regeneration queue: %s", exc)
        return []


def _retire_regeneration_queue(queued, model: dict) -> None:
    """Clear the entries whose text actually came back, and restore the text of those that did not.

    The restore matters more than the bookkeeping. `blank_queued_text` emptied those descriptions
    only to ask for a rewrite; if the rewrite did not happen the model must go back to what it
    was, or this phase publishes an empty description where there was a readable one. `model` is
    the one `_take_regeneration_queue` was handed.
    """
    if not queued:
        return
    eng, vid = _review_conn_and_version()
    if not eng:
        return
    try:
        from review.cascade import clear_rewritten
        with eng.begin() as cx:
            out = clear_rewritten(cx, vid, queued, model)
        if out.restored:
            from core.logging_setup import get_logger
            get_logger("model_deriver").warning(
                "review: %d description(s) were not rewritten (no LLM answer) — the previous "
                "wording was restored and they stay queued for the next run", out.restored)
    except Exception as exc:                       # noqa: BLE001
        from core.logging_setup import get_logger
        get_logger("model_deriver").warning("review: could not retire queue entries: %s", exc)


def _reapply_corrections(functions_data: dict, global_variables_data: dict, units_data: dict,
                         data_dict: dict) -> dict:
    """Put the reviewers' corrections back into the model this phase rebuilt (`REQ-VR-01`).

    Called last, after every step that writes text. `units` is rebuilt from scratch and every
    unit description generated again; a new version's data dictionary comes from its own parse;
    behaviour names are recomputed for every function derived -- all of them on
    `reexport --from-phase 2`. Without this, those corrections were lost: v2 printed the LLM's
    unit and struct descriptions over the reviewer's, and a re-derive printed fresh behaviour
    names, while the stored corrections still claimed to be in force.

    Returns `{artifact: count}` for what changed, so the caller persists exactly those. Never
    fatal, as with the queue above: a phase that has paid for the parse and the LLM is not lost
    over this; the corrections stay stored and the next run applies them.
    """
    eng, vid = _review_conn_and_version()
    if not eng:
        return {}
    try:
        from review.carry_forward import apply_live_corrections
        model = {"functions": functions_data, "globalVariables": global_variables_data,
                 "units": units_data, "dataDictionary": data_dict}
        with eng.connect() as cx:
            changed = apply_live_corrections(cx, vid, model)
        if changed:
            from core.logging_setup import get_logger
            get_logger("model_deriver").info(
                "review: re-applied %d correction(s) to the rebuilt model (%s)",
                sum(changed.values()),
                ", ".join("%s %d" % (k, v) for k, v in sorted(changed.items())))
        return changed
    except Exception as exc:                       # noqa: BLE001 - see docstring
        from core.logging_setup import get_logger
        get_logger("model_deriver").warning("review: could not re-apply corrections: %s", exc)
        return {}


def _enrich_from_llm(base_path: str, functions_data: dict, global_variables_data: dict, config: dict, only_globals=None):
    """LLM enrichment for descriptions only. Direction comes from parser (global read/write analysis).

    Incremental (M3.2): function descriptions already skip when already present (the
    engine carries them forward). For globals, when only_globals is given, only those
    are sent to the LLM; the rest keep their carried-forward descriptions."""
    llm = config.get("llm") or {}
    if not llm.get("descriptions", True):
        return
    try:
        from llm_enrichment import (
            enrich_functions_with_descriptions, enrich_globals_with_descriptions,
            enrich_functions_rich, enrich_globals_rich,
        )
    except ImportError:
        return

    # Try to load existing knowledge_base.json for richer context.
    # On first run it won't exist — the rich path still works (just without
    # repo map and sibling context), and the knowledge base is generated after.
    # Read through the gateway. This opened model/knowledge_base.json directly, and step 6 moved
    # the knowledge base into its own TABLE — so in database mode the file was never there,
    # `knowledge` was always None, and every description was generated WITHOUT the repo map and
    # sibling context the rich path is built around. Silent: the miss is logged as "expected on
    # first run" and the whole block is wrapped in `except: pass`. Not slower, just worse prose,
    # which is the hardest kind of regression to notice.
    knowledge = None
    try:
        from core.model_io import read_model_file, KNOWLEDGE_BASE
        from flowchart.pkb.knowledge import load_knowledge_data
        knowledge = load_knowledge_data(read_model_file(KNOWLEDGE_BASE, required=False,
                                                        default=None))
    except Exception:
        pass
    if knowledge is None:
        from core.logging_setup import get_logger as _gl
        _gl("model_deriver").info("no knowledge base available — descriptions will be generated without repo-map "
                  "and sibling context (expected on the FIRST run of a project only)")

    # REQ-CS-01. A correction to one description leaves the text generated FROM it describing
    # wording the human has already rejected. Those dependents were recorded when the correction
    # was saved; this is where the debt is paid. Blanking their text is how the enrichment below is
    # told to write it -- it skips a function whose description is already present -- and
    # `regenerate` is how it is told not to answer from its cache: the cache key is the source and
    # the callees' SOURCE hashes, which a corrected description does not move, so a cache hit
    # would hand back the very wording the queue exists to replace. Unit descriptions are taken
    # later, with the units, where they are written (`_enrich_unit_and_struct_descriptions`).
    from review.slot import DESCRIPTION
    _desc_model = {"functions": functions_data, "globalVariables": global_variables_data}
    _queued = _take_regeneration_queue(_desc_model, (DESCRIPTION,))
    _regenerate = {q.row.slot_key for q in _queued if q.row.slot_key in functions_data}

    # Rich enrichment path — budget-aware with degradation ladder
    desc = enrich_functions_rich(functions_data, base_path, config, knowledge=knowledge,
                                 regenerate=_regenerate)
    for key, f in functions_data.items():
        if desc.get(key, {}).get("description"):
            f["description"] = desc[key]["description"]

    # Rich global enrichment — incremental: restrict to impacted globals (the rest
    # keep their carried-forward descriptions).
    globals_to_enrich = global_variables_data if only_globals is None else {
        k: v for k, v in global_variables_data.items() if k in only_globals}
    enrichment_cfg = llm.get("enrichment") or {}
    if enrichment_cfg.get("variableEnrichment", True):
        g_desc = enrich_globals_rich(
            globals_to_enrich, functions_data, base_path, config,
            knowledge=knowledge,
        )
    else:
        globals_list = list(globals_to_enrich.values())
        g_desc = enrich_globals_with_descriptions(globals_list, base_path, config)
    for g in global_variables_data.values():
        key = f"{g.get('location', {}).get('file', '')}:{g.get('location', {}).get('line', '')}"
        if g_desc.get(key, {}).get("description"):
            g["description"] = g_desc[key]["description"]

    # Retire only what actually came back with text. An entry whose slot is still empty means the
    # regeneration did not happen -- the LLM was unreachable, or descriptions are off -- and
    # dropping it would turn "still owed" into "done".
    _retire_regeneration_queue(_queued, _desc_model)


def _readable_label(name: str) -> str:
    """Convert identifier or type name into a short human label."""
    if not name:
        return ""
    # Strip common prefixes
    for prefix in ("g_", "s_", "t_"):
        if name.startswith(prefix):
            name = name[len(prefix) :]
            break
    name = name.replace("_", " ")
    name = name.strip()
    # Ignore very short/meaningless identifiers (e.g. "i", "v", "x")
    if len(name) <= 2:
        return ""
    # Simple capitalization
    return name[:1].upper() + name[1:] if name else ""


def _resolve_call_writes(functions_data: dict) -> None:
    """A call that writes is a write (S3-22, SWE3-UI-05): set `writesByCall` on each function,
    the parser's `callArgWrites` entries whose callee does write that argument.

    The callee's body decides when the project has one: it writes the parameter
    (`writesParams`), or passes it on to a call that does -- a fixpoint, so chains and
    recursion settle. The object a method is called on (index -1) is written when the
    method's body writes a member of its own object -- itself, through a method it calls on
    that object, or through a call -- and a virtual call when the body of any method it can
    reach does (the call graph's spread to the overrides: same name, in `callsIds`). A
    callee that is no function of the model (`memset`, a library, a function the project only
    declares: the parser keeps definitions only) is taken at its declaration: the parser kept
    only the arguments it takes as a non-const pointer or reference, and only the non-const
    methods. Recomputed on every run and kept apart from the parser's own writes, so a callee
    that stops writing takes its callers' write with it.
    """
    written = {fid: set(f.get("writesParams") or []) for fid, f in functions_data.items()}
    own = {fid: bool(f.get("writesMembers")) for fid, f in functions_data.items()}

    def _bodies(caller, b):
        named = b.get("callee") or ""
        out = [named] if named in functions_data else []
        if b.get("virtual"):
            name = b.get("name") or ""
            out += [c for c in (functions_data[caller].get("callsIds") or [])
                    if c != named and c in functions_data
                    and (functions_data[c].get("qualifiedName") or "").rsplit("::", 1)[-1] == name]
        return out

    def _writes(caller, b):
        i = b.get("index", -1)
        if i < 0:
            bodies = _bodies(caller, b)
            return not bodies or any(own[c] for c in bodies)
        callee = functions_data.get(b.get("callee") or "")
        if callee is None:
            return True
        params = callee.get("parameters") or callee.get("params") or []
        return 0 <= i < len(params) and params[i].get("name") in written[b["callee"]]

    changed = True
    while changed:
        changed = False
        for fid, f in functions_data.items():
            if not own[fid] and any(own.get(c) for c in f.get("selfCallIds") or []):
                own[fid] = True
                changed = True
            for b in f.get("callArgWrites") or []:
                if not _writes(fid, b):
                    continue
                p = b.get("param")
                if p and p not in written[fid]:
                    written[fid].add(p)
                    changed = True
                if b.get("member") and not own[fid]:
                    own[fid] = True
                    changed = True
    for fid, f in functions_data.items():
        by_call = [b for b in (f.get("callArgWrites") or []) if _writes(fid, b)]
        if by_call:
            f["writesByCall"] = by_call
        else:
            f.pop("writesByCall", None)


def _by_call(f: dict, kind: str) -> list:
    """The globals, members or parameters `f` writes through a call (`writesByCall`)."""
    return sorted({b[kind] for b in (f.get("writesByCall") or []) if b.get(kind)})


def _call_names(f: dict, kind: str, value: str) -> str:
    """The functions `f` calls that write `value` (a global, member or parameter)."""
    return ", ".join(sorted({b.get("name") or "a call" for b in (f.get("writesByCall") or [])
                             if b.get(kind) == value}))


def _propagate_global_access(functions_data: dict):
    """Propagate global reads/writes along call graph so outers see inner globals."""
    # Build adjacency and initial direct sets
    calls_map = {}
    reads_map = {}
    writes_map = {}
    for fid, f in functions_data.items():
        calls_map[fid] = list(f.get("callsIds") or [])
        reads_map[fid] = set(f.get("readsGlobalIds") or [])
        # A global written through a call (`memset(&g_s, ..)`, S3-22) is its caller's write,
        # and its callers' after it.
        writes_map[fid] = set(f.get("writesGlobalIds") or []) | set(_by_call(f, "global"))

    # Fixed-point propagation: repeatedly add callee globals to caller
    changed = True
    while changed:
        changed = False
        for fid, callees in calls_map.items():
            for cid in callees:
                if cid not in reads_map or cid not in writes_map:
                    continue
                before_r = len(reads_map[fid])
                before_w = len(writes_map[fid])
                reads_map[fid] |= reads_map[cid]
                writes_map[fid] |= writes_map[cid]
                if len(reads_map[fid]) != before_r or len(writes_map[fid]) != before_w:
                    changed = True

    # Store transitive sets back into functions_data
    for fid, f in functions_data.items():
        if reads_map.get(fid):
            f["readsGlobalIdsTransitive"] = sorted(reads_map[fid])
        if writes_map.get(fid):
            f["writesGlobalIdsTransitive"] = sorted(writes_map[fid])


def _returns_void(f: dict) -> bool:
    """No return value: written `void`, or a typedef of it the parser saw through.

    `typedef void VOID;` is spelled `VOID`, so the spelling alone read it as a value: Direction
    rule 2 said `Out: returns a value (VOID)` and the Output Name came from the word VOID
    (S3-23). `returnsVoid` is the parser's canonical-type fact; a model parsed before it
    existed has none and reads the spelling, as before.
    """
    return bool(f.get("returnsVoid")) or (f.get("returnType") or "").strip() == "void"


def _enrich_behaviour_names(functions_data: dict, global_variables_data: dict, only_fids=None):
    """Populate inputName / outputName statically from params, globals, returnType.

    Incremental (M3.2): when only_fids is given, skip functions not in it so the
    reuse set keeps its carried-forward (baseline) behaviour names."""
    primitive_types = {"void", "int", "bool", "float", "double", "char", "short", "long"}
    for fid, f in functions_data.items():
        if only_fids is not None and fid not in only_fids:
            continue
        params = f.get("parameters") or f.get("params") or []
        # Prefer transitive read/write sets if present (includes inner calls)
        reads_ids = f.get("readsGlobalIdsTransitive") or f.get("readsGlobalIds") or []
        writes_ids = f.get("writesGlobalIdsTransitive") or f.get("writesGlobalIds") or []
        return_type = (f.get("returnType") or "").strip()
        return_expr = (f.get("returnExpr") or "").strip()

        in_label = ""
        out_label = ""

        # Input Name: prefer main parameter; fall back to first written global; then first read global.
        main_param_name = ""
        if isinstance(params, list) and params:
            main_param_name = (params[0].get("name") or "").strip()
        if main_param_name:
            in_label = _readable_label(main_param_name)
        elif writes_ids:
            g = (global_variables_data or {}).get(writes_ids[0]) or {}
            g_name = (g.get("qualifiedName") or "").split("::")[-1]
            in_label = _readable_label(g_name)
        elif reads_ids:
            g = (global_variables_data or {}).get(reads_ids[0]) or {}
            g_name = (g.get("qualifiedName") or "").split("::")[-1]
            in_label = _readable_label(g_name)

        # Output Name: prefer simple return expression identifier; then non-primitive return type; else written/read global.
        # Try to use a simple identifier from the return expression, e.g. 'release_status'
        simple_ret_ident = ""
        if return_expr:
            # Heuristic: take first token before any operators or punctuation
            for ch in "();,+-*/%&|^<>!?:":
                return_expr = return_expr.replace(ch, " ")
            parts = [p for p in return_expr.split() if p]
            # `return this->s_mark;` names s_mark, not `this`.
            if parts and parts[0] == "this":
                parts = parts[1:]
            cand = parts[0] if parts else ""
            if cand and (cand[0].isalpha() or cand[0] == "_"):
                simple_ret_ident = cand
        if simple_ret_ident:
            out_label = _readable_label(simple_ret_ident)
        else:
            base_ret = return_type.split()[-1] if return_type else ""
            if base_ret and base_ret not in primitive_types and not _returns_void(f):
                out_label = _readable_label(base_ret)
        if not out_label and writes_ids:
            g = (global_variables_data or {}).get(writes_ids[0]) or {}
            g_name = (g.get("qualifiedName") or "").split("::")[-1]
            out_label = _readable_label(g_name)
        elif not out_label and reads_ids:
            g = (global_variables_data or {}).get(reads_ids[0]) or {}
            g_name = (g.get("qualifiedName") or "").split("::")[-1]
            out_label = _readable_label(g_name)

        # As a last resort, derive from function base name itself.
        if (not in_label) or (not out_label):
            qn = f.get("qualifiedName", "") or ""
            base_name = qn.split("::")[-1] if qn else ""
            base_fn = _readable_label(base_name)
            if not in_label:
                in_label = (base_fn + " input").strip() if base_fn else "Behaviour input"
            if not out_label:
                out_label = (base_fn + " result").strip() if base_fn else "Behaviour result"

        # A boolean-ish return (`return TRUE;` / `return FALSE;`) collapses the Output Name
        # to whichever literal one branch happened to return — surface the boolean fact.
        if out_label.strip().lower() in ("true", "false"):
            out_label = "TRUE/FALSE"

        f["inputName"] = in_label
        f["outputName"] = out_label


def _static_behaviour_name_is_poor(f: dict) -> bool:
    """True if we should ask LLM to improve Input/Output names (generic or function-name fallback)."""
    inp = (f.get("inputName") or "").strip()
    out = (f.get("outputName") or "").strip()
    if not inp or not out:
        return True
    if inp.endswith(" input") or inp.endswith(" result"):
        return True
    if out.endswith(" input") or out.endswith(" result"):
        return True
    return False


def _enrich_behaviour_names_llm(
    base_path: str,
    functions_data: dict,
    global_variables_data: dict,
    config: dict,
    only_fids=None,
):
    """Use LLM to improve inputName/outputName when static names are poor. Uses abbreviations.

    Incremental (M3.2): when only_fids is given, only impacted functions are sent to
    the LLM — the dominant Phase-2 cost — and the reuse set keeps its carried names.

    Returns the ids of the functions the LLM named. A function it did not -- no source, no answer
    -- keeps the static names, which an update rewriting names must not store over the LLM's
    earlier ones (`review.rewrite`)."""
    answered = set()
    llm = config.get("llm") or {}
    if not llm.get("behaviourNames", True):
        return answered
    try:
        from llm_enrichment import (
            llm_provider_reachable,
            extract_source,
            get_behaviour_names,
            load_abbreviations,
            analyzer_root,
        )
    except ImportError:
        return answered
    if not llm_provider_reachable(config):
        return answered
    from core.progress import ProgressReporter
    from core.logging_setup import get_logger
    abbreviations = load_abbreviations(analyzer_root(), config)
    order = list(functions_data.keys())
    n = len(order)
    progress = ProgressReporter("LLM-behaviour-names", total=n, logger=get_logger("model_deriver"))
    progress.start()
    import threading as _threading
    mu = _threading.Lock()

    def _one(fid):
        if only_fids is not None and fid not in only_fids:
            return
        f = functions_data.get(fid)
        if not f or not _static_behaviour_name_is_poor(f):
            return
        loc = f.get("location") or {}
        source = extract_source(base_path, loc)
        if not source:
            return
        params = f.get("parameters") or f.get("params") or []
        reads_ids = f.get("readsGlobalIdsTransitive") or f.get("readsGlobalIds") or []
        writes_ids = f.get("writesGlobalIdsTransitive") or f.get("writesGlobalIds") or []
        def _globals_list(gids):
            out = []
            for gid in gids:
                g = (global_variables_data or {}).get(gid) or {}
                out.append({
                    "name": (g.get("qualifiedName") or "").split("::")[-1],
                    "qualifiedName": g.get("qualifiedName", ""),
                    "type": g.get("type", ""),
                    "description": g.get("description", ""),
                })
            return out
        globals_read = _globals_list(reads_ids)
        globals_written = _globals_list(writes_ids)
        return_type = (f.get("returnType") or "").strip()
        return_expr = (f.get("returnExpr") or "").strip()
        draft_input = (f.get("inputName") or "").strip()
        draft_output = (f.get("outputName") or "").strip()
        res = get_behaviour_names(
            source, params, globals_read, globals_written, return_type, return_expr,
            draft_input, draft_output, config, abbreviations,
        )
        if res.get("inputName"):
            f["inputName"] = res["inputName"]
        if res.get("outputName"):
            f["outputName"] = res["outputName"]
        qn = (f.get("qualifiedName") or "").split("::")[-1]
        with mu:
            if res.get("inputName") or res.get("outputName"):
                answered.add(fid)
            progress.step(label=qn or fid)

    from llm_core.parallel import llm_workers
    workers = llm_workers(config)
    if workers <= 1:
        for fid in order:
            _one(fid)
    else:
        # Each function's names come from its own source and the static model: the functions
        # can be asked at once; only the LLM calls overlap (the lanes in llm_core/pool.py limit them).
        import contextvars
        from llm_core.parallel import executor
        with executor(workers, "llm-names") as pool:
            for fut in [pool.submit(contextvars.copy_context().run, _one, fid) for fid in order]:
                fut.result()
    progress.done()
    return answered


# ---------------------------------------------------------------------------
# LLM summarization (--llm-summarize) — delegates to Flowchart's HierarchySummarizer
# ---------------------------------------------------------------------------

def _build_signature(f: dict) -> str:
    """Build a C++ function signature string from a function data dict."""
    qn = f.get("qualifiedName", "")
    ret = f.get("returnType", "")
    params = f.get("parameters") or f.get("params") or []
    param_str = ", ".join(
        f"{p.get('type', '')} {p.get('name', '')}".strip()
        for p in params
    )
    return f"{ret} {qn}({param_str})".strip()


def _run_hierarchy_summarizer(
    base_path: str,
    project_name: str,
    functions_data: dict,
    config: dict,
    plan: dict = None,
) -> dict:
    """
    Run the Flowchart engine's HierarchySummarizer on the current model data.

    Reuses the existing implementation in src/flowchart/project_scanner.py rather
    than duplicating the prompts and logic here.

    Steps:
      1. Build a ProjectKnowledge object from functions_data (no extra LLM calls)
      2. Run HierarchySummarizer.summarize() — 4 levels: function, file, component, project
      3. Write phases back into functions_data in place
      4. Return {"project", "components", "files"} for knowledge_base.json

    Returns empty summaries dict if the flowchart Python module cannot be imported.
    """
    # Import the shared LLM client from src/llm_core BEFORE inserting
    # src/flowchart into sys.path — once flowchart is on the path, the bare
    # name `llm` would resolve to src/flowchart/llm/ (which is itself a shim).
    from llm_core.client import from_config as _build_llm_client_from_config
    _fc_dir = os.path.join(SCRIPT_DIR, "flowchart")
    if _fc_dir not in sys.path:
        sys.path.insert(0, _fc_dir)
    try:
        from project_scanner import HierarchySummarizer
        from pkb.knowledge import FunctionKnowledge, ProjectKnowledge
    except ImportError as exc:
        print(f"  Cannot import Flowchart HierarchySummarizer: {exc}", file=sys.stderr)
        return {"project": "", "components": {}, "files": {}}

    # Build ProjectKnowledge from already-parsed model data (no extra LLM/libclang calls)
    knowledge = ProjectKnowledge(project_name=project_name, base_path=base_path)
    for fid, f in functions_data.items():
        qn = f.get("qualifiedName", "")
        if not qn:
            continue
        _loc = f.get("location") or {}
        fk = FunctionKnowledge(
            qualified_name=qn,
            signature=_build_signature(f),
            file=_loc.get("file", ""),
            line=_loc.get("line", 0),
            end_line=_loc.get("endLine", 0),
            description=f.get("description", ""),
            calls=[
                functions_data[c].get("qualifiedName", c)
                for c in (f.get("callsIds") or [])
                if c in functions_data
            ],
            phases=f.get("phases", []),
        )
        knowledge.functions[qn] = fk

    # Create LlmClient via the unified config loader so the provider switch
    # (ollama / openai) and custom headers / retries / timeouts all work.
    from utils import load_llm_config
    client = _build_llm_client_from_config(load_llm_config(config))

    # Run the 4-level summarization (function summaries, phases, file, component, project)
    # Incremental (M3.3): pre-populate file/component summaries for UNCHANGED files
    # (and components with no impacted file) from the baseline, so the summarizer
    # skips them (it skips files/components already in the knowledge maps).
    if plan:
        impacted_files = set(plan.get("impactedFiles") or [])
        base_dir = plan.get("baselineVersionDir") or ""
        base_summ_path = os.path.join(base_dir, "model", "summaries.json")
        if os.path.isfile(base_summ_path):
            try:
                with open(base_summ_path, "r", encoding="utf-8") as f:
                    base_summ = json.load(f)
            except (OSError, json.JSONDecodeError):
                base_summ = {}
            def _comp_of(fp):
                parts = fp.replace("\\", "/").split("/")
                return "/".join(parts[:-1]) if len(parts) > 1 else "."
            impacted_comps = {_comp_of(f) for f in impacted_files}
            for fpath, summ in (base_summ.get("files") or {}).items():
                if fpath not in impacted_files and summ:
                    knowledge.file_summaries[fpath] = summ
            for cpath, summ in (base_summ.get("components") or {}).items():
                if cpath not in impacted_comps and summ:
                    knowledge.component_summaries[cpath] = summ

    summarizer = HierarchySummarizer(knowledge, client, base_path)
    summarizer.summarize()

    # Write phases back into functions_data in place
    qn_to_fid = {f.get("qualifiedName", ""): fid for fid, f in functions_data.items()}
    for qn, fk in knowledge.functions.items():
        if fk.phases:
            fid = qn_to_fid.get(qn)
            if fid and fid in functions_data:
                functions_data[fid]["phases"] = fk.phases
        # Also back-fill description if HierarchySummarizer added one for an undocumented function
        if fk.description:
            fid = qn_to_fid.get(qn)
            if fid and fid in functions_data and not functions_data[fid].get("description"):
                functions_data[fid]["description"] = fk.description

    return {
        "project": knowledge.project_summary,
        "components": knowledge.component_summaries,
        "files": knowledge.file_summaries,
    }


def _iface_items_for_unit(unit_key: str, units_data: dict, functions_data: dict,
                          global_variables_data: dict):
    """(fn_items, gv_items) for one unit: [(display name, one-line description)].

    Mirrors what `interface_tables` publishes, because the unit description used to be
    generated in the DOCX exporter FROM those published entries. Two rules come from there
    and are not incidental:

      * PRIVATE entities are skipped -- the interface tables exclude them
        (interface_tables.py:92 and :162), so they never reached the prompt.
      * the name is the class-qualified `scoped_name`, which is what `interfaceName`
        carries, so two same-named methods in one unit stay distinguishable.

    Entries with no description contribute nothing; duplicates are dropped, order kept.
    """
    unit = units_data.get(unit_key) or {}
    fn_items, gv_items = [], []
    from core.function_names import display_names
    names = display_names(functions_data)          # what the interface table prints

    def _add(bucket, entry, name=None):
        d = str(entry.get("description") or "").strip()
        if not d or d in ("-", "N/A"):
            return
        name = name or scoped_name(entry.get("qualifiedName", ""), entry.get("className", ""))
        bucket.append((str(name).strip(), " ".join(d.split())))

    for fid in unit.get("functionIds") or []:
        f = functions_data.get(fid)
        if f and (f.get("visibility") or "").lower() != "private":
            _add(fn_items, f, names.get(fid))
    for vid in unit.get("globalVariableIds") or []:
        g = global_variables_data.get(vid)
        if g and (g.get("visibility") or "").lower() != "private":
            _add(gv_items, g)

    def _dedup(items):
        seen, out = set(), []
        for n, d in items:
            key = (n or "").strip().lower() + "|" + (d or "").strip().lower()
            if key not in seen:
                seen.add(key)
                out.append((n, d))
        return out

    return _dedup(fn_items), _dedup(gv_items)


def _enrich_unit_and_struct_descriptions(units_data: dict, functions_data: dict,
                                         global_variables_data: dict, data_dict: dict,
                                         config: dict) -> tuple:
    """Generate and STORE the unit and struct descriptions. Returns (n_units, n_structs).

    Both used to be produced at render time and stored in no model field -- `get_unit_description`
    inside the DOCX exporter, and `get_struct_description` inside it too ("on the go, no store")
    until develop's 101e3f0 moved it into the unit header view, which wrote it afresh on every run.
    So neither could hold a reviewer's correction; and the unit description, made only by the
    exporter, never reached the HTML view, which does not run the exporter.

    They belong here, after function and global descriptions are enriched, because the unit
    description is generated FROM them.

    Best-effort by design: a description that cannot be generated is simply absent, and the
    exporter keeps its deterministic fallback. A missing sentence must not fail a phase that
    has already paid for the parse and the enrichment.
    """
    try:
        from llm_enrichment import (llm_provider_reachable, get_unit_description,
                                    get_struct_description)
        from docx_common import load_abbreviations
    except ImportError:
        return 0, 0
    if not (config.get("llm", {}).get("descriptions", True) and llm_provider_reachable(config)):
        return 0, 0

    abbreviations = load_abbreviations(PROJECT_ROOT, config) or {}
    n_units = n_structs = 0

    from llm_core.parallel import llm_workers, map_in_order
    workers = llm_workers(config)

    def _ask(fn, *args):
        try:
            return (fn(*args) or "").strip()
        except Exception:
            return ""

    # One LLM call per unit and per record: a counter each, as every other LLM stage has. Without
    # them a review run's Phase 2 went silent for hours after the global descriptions -- no
    # `[n/N]` line, nothing for `analyzer.py progress`, no estimate on the run card.
    from core.progress import ProgressReporter
    from core.logging_setup import get_logger

    def _counted(todo, label, ask):
        if not todo:
            return []
        progress = ProgressReporter(label, total=len(todo), logger=get_logger("model_deriver"))
        progress.start()

        def one(item):
            try:
                return ask(item)
            finally:
                progress.step(label=item[1])
        texts = map_in_order(one, todo, workers, label.lower())
        progress.done(f"{sum(1 for x in texts if x and x not in ('-', 'N/A'))} described")
        return texts

    # llm.workers > 1: several units at once -- each prompt holds only its own unit's functions and
    # globals, whose descriptions are all done by now; the texts land in the units' order.
    unit_todo = []
    for unit_key, unit in units_data.items():
        if unit.get("description"):
            continue                      # carried forward from a baseline -- do not re-pay
        fn_items, gv_items = _iface_items_for_unit(
            unit_key, units_data, functions_data, global_variables_data)
        if not (fn_items or gv_items):
            continue
        display = unit.get("name") or unit_key.split(KEY_SEP)[-1]
        unit_todo.append((unit, display, fn_items, gv_items))
    texts = _counted(unit_todo, "LLM-unit-description",
                     lambda u: _ask(get_unit_description, u[1], u[2], u[3], config, abbreviations))
    for (unit, *_rest), text in zip(unit_todo, texts):
        if text and text not in ("-", "N/A"):
            unit["description"] = text
            n_units += 1

    # The records a document can show a description for: a struct, class or union with a row of
    # its own in the unit header table, or one a typedef row names (develop, 794b95f). Not one
    # declared inside a class, nor an anonymous one -- no row prints their text, so asking the LLM
    # for it would be paid for and never read. The same rule decides what a reviewer is offered.
    struct_todo = []
    for key in sorted(described_record_keys(data_dict)):
        entry = data_dict[key]
        if entry.get("description"):
            continue
        name = entry.get("name") or entry.get("qualifiedName") or ""
        fields = entry.get("fields") or []
        if not name:
            continue
        struct_todo.append((entry, name, fields))
    texts = _counted(struct_todo, "LLM-struct-description",
                     lambda s: _ask(get_struct_description, s[1], s[2], config, abbreviations))
    for (entry, *_rest), text in zip(struct_todo, texts):
        if text and text not in ("-", "N/A"):
            entry["description"] = text
            n_structs += 1

    return n_units, n_structs


def _generate_knowledge_base(
    base_path: str,
    project_name: str,
    functions_data: dict,
    global_variables_data: dict,
    data_dict: dict,
    summaries: dict,
) -> None:
    """Write model/knowledge_base.json in the format expected by Flowchart's pkb/builder.py."""
    # Build fid → qualifiedName mapping for reverse lookups
    fid_to_qn = {fid: f.get("qualifiedName", "") for fid, f in functions_data.items()}

    functions_kb: dict = {}
    for fid, fentry in functions_data.items():
        qn = fentry.get("qualifiedName", "")
        if not qn:
            continue
        calls_qnames = [
            functions_data[c].get("qualifiedName", c)
            for c in (fentry.get("callsIds") or [])
            if c in functions_data
        ]
        # Reverse call graph: resolve calledByIds to qualified names
        called_by_qnames = [
            fid_to_qn[c]
            for c in (fentry.get("calledByIds") or [])
            if c in fid_to_qn and fid_to_qn[c]
        ]
        # Global variable names this function reads/writes (transitive)
        reads_globals = [
            (global_variables_data.get(gid) or {}).get("qualifiedName", gid)
            for gid in (fentry.get("readsGlobalIdsTransitive") or fentry.get("readsGlobalIds") or [])
        ]
        writes_globals = [
            (global_variables_data.get(gid) or {}).get("qualifiedName", gid)
            for gid in (fentry.get("writesGlobalIdsTransitive") or fentry.get("writesGlobalIds") or [])
        ]
        functions_kb[qn] = {
            "qualifiedName": qn,
            "signature": _build_signature(fentry),
            "returnType": fentry.get("returnType", ""),
            "parameters": fentry.get("parameters") or fentry.get("params") or [],
            "file": (fentry.get("location") or {}).get("file", ""),
            "line": (fentry.get("location") or {}).get("line", 0),
            "description": fentry.get("description", ""),
            "calls": calls_qnames,
            "calledBy": called_by_qnames,
            "readsGlobals": reads_globals,
            "writesGlobals": writes_globals,
            "phases": fentry.get("phases", []),
        }

    enums_kb: dict = {}
    macros_kb: dict = {}
    typedefs_kb: dict = {}
    structs_kb: dict = {}
    for key, entry in data_dict.items():
        kind = entry.get("kind", "")
        file_val = (entry.get("location") or {}).get("file", "")
        if kind == "enum":
            qn = entry.get("qualifiedName", key)
            values: dict = {}
            for e in entry.get("enumerators", []):
                ename = e.get("name", "")
                if ename:
                    values[ename] = {"value": str(e.get("value", "")), "comment": e.get("comment", "")}
            enums_kb[qn] = {
                "qualifiedName": qn,
                "file": file_val,
                "comment": entry.get("comment", ""),
                "values": values,
            }
        elif kind == "define":
            name = entry.get("name", "")
            if name:
                macros_kb[name] = {
                    "name": name,
                    "value": entry.get("value", ""),
                    "file": file_val,
                    "comment": entry.get("comment", ""),
                }
        elif kind == "typedef":
            qn = entry.get("qualifiedName", key)
            if qn:
                typedefs_kb[qn] = {
                    "name": entry.get("name", qn),
                    "underlying": entry.get("underlyingType", ""),
                    "file": file_val,
                    "comment": entry.get("comment", ""),
                }
        elif kind in ("struct", "class"):
            qn = entry.get("qualifiedName", key)
            if qn:
                members: dict = {}
                for field_item in entry.get("fields", []):
                    fname = field_item.get("name", "")
                    if fname:
                        members[fname] = {
                            "type": field_item.get("type", ""),
                            "comment": field_item.get("comment", ""),
                        }
                structs_kb[qn] = {
                    "qualifiedName": qn,
                    "file": file_val,
                    "comment": entry.get("comment", ""),
                    "members": members,
                }

    # Build globals section: each global with its type, value, and access context.
    # Resolve read_by / written_by by scanning functions for global references.
    globals_kb: dict = {}
    for gid, gentry in global_variables_data.items():
        gqn = gentry.get("qualifiedName", "")
        if not gqn:
            continue
        # Find which functions read/write this global (transitive)
        read_by = []
        written_by = []
        for fid2, f2 in functions_data.items():
            f2_qn = f2.get("qualifiedName", "")
            if not f2_qn:
                continue
            reads = set(f2.get("readsGlobalIdsTransitive") or f2.get("readsGlobalIds") or [])
            writes = set(f2.get("writesGlobalIdsTransitive") or f2.get("writesGlobalIds") or [])
            if gid in reads:
                read_by.append(f2_qn)
            if gid in writes:
                written_by.append(f2_qn)
        raw_value = (gentry.get("value") or "").split(";")[0].strip()
        globals_kb[gqn] = {
            "qualifiedName": gqn,
            "type": gentry.get("type", ""),
            "file": (gentry.get("location") or {}).get("file", ""),
            "description": gentry.get("description", ""),
            "value": raw_value,
            "readBy": read_by,
            "writtenBy": written_by,
        }

    kb = {
        "project_name": project_name,
        "base_path": base_path,
        "project_summary": summaries.get("project", ""),
        "component_summaries": summaries.get("components", {}),
        "file_summaries": summaries.get("files", {}),
        "functions": functions_kb,
        "enums": enums_kb,
        "macros": macros_kb,
        "typedefs": typedefs_kb,
        "structs": structs_kb,
        "globals": globals_kb,
    }
    from core.model_io import write_model_file, KNOWLEDGE_BASE
    write_model_file(KNOWLEDGE_BASE, kb, ensure_ascii=False)
    from core.model_io import artifact_location as _where
    print(
        f"  knowledge_base (functions={len(functions_kb)}, "
        f"enums={len(enums_kb)}, macros={len(macros_kb)}, "
        f"typedefs={len(typedefs_kb)}, structs={len(structs_kb)}, "
        f"globals={len(globals_kb)}) -> {_where('knowledge_base')}"
    )


def derive_directions(functions_data: dict, global_variables_data: dict) -> None:
    """Set `direction` and `directionReason` on every function and global (SWE3-UI-05)."""
    # Functions: In/Out direction by precedence (roadmap 3.17):
    #   1. Name match — Set (write) tested FIRST, then Get (read). "Set dominates" mirrors the
    #      both-read-and-write -> In rule of the global-access fallback. See _name_words/_WORD_RE.
    #   2. else a non-void return value -> Out. A typedef of void (`VOID`) is void (S3-23).
    #   3. else the global-access rule (3.4): writes a global (directly OR transitively) -> In,
    #      else writes a member variable of its own object (review SWE3-025) -> In,
    #      else writes what a pointer or reference parameter points at (`pNode->n = 0`) -> In,
    #      else reads one -> Out, else Out. This is also the default when nothing above matches.
    #      A write made by a call counts as one (`memset(&g_s, ..)`, `fill(pOut)`; S3-22,
    #      `writesByCall` from _resolve_call_writes).
    # Runs after _propagate_global_access, so writesGlobalIdsTransitive is populated — a function
    # that writes a global only via a callee (e.g. indirectWrite, directionAdd) is correctly In,
    # not Out (the parser's direct-write-only value at parser.py:1308 is preliminary; refined here).
    # directionReason records WHY each direction was chosen so it can be verified in the interface
    # tables (which already surface f["directionReason"]); keep it human-readable and auditable.
    def _gname(gid):
        return short_name(global_variables_data.get(gid, {}).get("qualifiedName", "")) or gid

    def _fname(fid):
        return short_name(functions_data.get(fid, {}).get("qualifiedName", "")) or fid

    _callee_writes: dict = {}

    def _writers_by_global(fentry):
        # {gid: sorted names of fentry's direct callees that write it (directly or transitively)}
        # -- the ones responsible for fentry inheriting that global as a transitive write. One pass
        # over the callees, each callee's set built once: per (global, callee) as before, it took
        # 19 s at 2,947 functions x 268 globals (2026-10-29, identical result).
        by_g: dict = {}
        for cid in (fentry.get("callsIds") or []):
            cw = _callee_writes.get(cid)
            if cw is None:
                c = functions_data.get(cid) or {}
                cw = _callee_writes[cid] = set(c.get("writesGlobalIdsTransitive")
                                               or c.get("writesGlobalIds") or [])
            for gid in cw:
                by_g.setdefault(gid, set()).add(_fname(cid))
        return {gid: sorted(names) for gid, names in by_g.items()}

    # Member variables of its own object a method writes, itself or through the methods it
    # calls on that object (`selfCallIds`; SWE3-UI-05 rows 3-4). A fixpoint, so recursion
    # and long chains settle; only the methods with member facts take part.
    _members_of = {fid: set(f.get("writesMembers") or []) | set(_by_call(f, "member"))
                   for fid, f in functions_data.items()
                   if f.get("writesMembers") or f.get("selfCallIds") or _by_call(f, "member")}
    _changed = True
    while _changed:
        _changed = False
        for fid in _members_of:
            for cid in functions_data[fid].get("selfCallIds") or []:
                extra = _members_of.get(cid, set()) - _members_of[fid]
                if extra:
                    _members_of[fid] |= extra
                    _changed = True

    def _member(name):
        return name.rsplit("::", 1)[-1]

    for _fid, fentry in functions_data.items():
        name = short_name(fentry.get("qualifiedName", "")) or ""
        words = _name_words(name)
        ret = (fentry.get("returnType") or "").strip()
        # "void *" is a value; "" falls through to rule 3; `VOID` (a typedef of void) is not (S3-23).
        returns_value = bool(ret) and not _returns_void(fentry)

        # Rule 1: name-based Set/Get. Set tested first so a write intent wins.
        if "set" in words:
            fentry["direction"] = "In"
            fentry["directionReason"] = f"In: function name '{name}' contains 'Set' (writes/updates state)."
        elif "get" in words:
            fentry["direction"] = "Out"
            fentry["directionReason"] = f"Out: function name '{name}' contains 'Get' (reads/returns state)."
        # Rule 2: a non-void return value is data flowing out.
        elif returns_value:
            fentry["direction"] = "Out"
            fentry["directionReason"] = f"Out: returns a value ({ret})."
        # Rule 3 (3.4 fallback): global access. Also the default when nothing above matched.
        else:
            direct_w = list(fentry.get("writesGlobalIds") or [])
            trans_w = list(fentry.get("writesGlobalIdsTransitive") or [])
            reads = list(fentry.get("readsGlobalIdsTransitive") or fentry.get("readsGlobalIds") or [])
            call_w = _by_call(fentry, "global")
            if direct_w or trans_w:
                fentry["direction"] = "In"
                if direct_w:
                    names = ", ".join(_gname(g) for g in sorted(direct_w))
                    fentry["directionReason"] = f"In: writes global(s) {names} directly."
                elif call_w:
                    # Written by a call it makes (`memset(&g_s, ..)`, S3-22): name the callee.
                    parts = "; ".join("%s (via %s)" % (_gname(g), _call_names(fentry, "global", g))
                                      for g in call_w)
                    fentry["directionReason"] = f"In: writes global(s) through a call: {parts}."
                else:
                    # transitive-only: written by a callee, not by this function's own body.
                    # Name the responsible callee(s) per global so the chain is verifiable.
                    parts = []
                    writers_of = _writers_by_global(fentry)
                    for g in sorted(trans_w):
                        writers = writers_of.get(g, [])
                        via = ", ".join(writers) if writers else "a callee"
                        parts.append(f"{_gname(g)} (via {via})")
                    fentry["directionReason"] = f"In: writes global(s) transitively: {'; '.join(parts)}."
            elif _members_of.get(_fid):
                fentry["direction"] = "In"
                own = sorted(fentry.get("writesMembers") or [])
                call_m = _by_call(fentry, "member")
                if own:
                    names = ", ".join(_member(m) for m in own)
                    fentry["directionReason"] = f"In: writes member variable(s) {names} directly."
                elif call_m:
                    parts = "; ".join("%s (via %s)" % (_member(m), _call_names(fentry, "member", m))
                                      for m in call_m)
                    fentry["directionReason"] = f"In: writes member variable(s) through a call: {parts}."
                else:
                    parts = []
                    for m in sorted(_members_of[_fid]):
                        via = sorted(_fname(c) for c in (fentry.get("selfCallIds") or [])
                                     if m in _members_of.get(c, ()))
                        parts.append(f"{_member(m)} (via {', '.join(via) or 'a method'})")
                    fentry["directionReason"] = (
                        f"In: writes member variable(s) through its own methods: {'; '.join(parts)}.")
            elif fentry.get("writesParams"):
                fentry["direction"] = "In"
                fentry["directionReason"] = (
                    f"In: writes through parameter(s) {', '.join(sorted(fentry['writesParams']))}.")
            elif _by_call(fentry, "param"):
                fentry["direction"] = "In"
                parts = "; ".join("%s (via %s)" % (p, _call_names(fentry, "param", p))
                                  for p in _by_call(fentry, "param"))
                fentry["directionReason"] = f"In: writes through parameter(s) by a call: {parts}."
            else:
                fentry["direction"] = "Out"
                if reads:
                    names = ", ".join(_gname(g) for g in sorted(reads))
                    fentry["directionReason"] = f"Out: reads global(s) {names} but writes none."
                else:
                    fentry["directionReason"] = "Out: accesses no globals (reads none, writes none)."
    # Globals: In/Out
    for g in global_variables_data.values():
        g["direction"] = "In/Out"
        g["directionReason"] = "In/Out: global variables are bidirectional interfaces."


def main():
    llm_summarize = "--llm-summarize" in sys.argv

    from core.config import app_config
    from core.model_io import read_model_file, DATA_DICTIONARY
    base_path, project_name, functions_data, global_variables_data = _load_model()
    config = app_config()

    # Backward-compat: migrate old "comment" field to "description" in functions_data
    for f in functions_data.values():
        if "comment" in f and "description" not in f:
            f["description"] = f.pop("comment")
        elif "comment" in f:
            f.pop("comment")

    # Load dataDictionary for knowledge_base.json generation
    data_dict = read_model_file(DATA_DICTIONARY, required=False, default={})

    units_data, unit_by_file = _build_units_components(base_path, functions_data, global_variables_data)
    idx_by_id = _build_interface_index(base_path, functions_data, global_variables_data,
                                       project_name, config)
    _enrich_interfaces(base_path, project_name, functions_data, global_variables_data, idx_by_id, config)
    # A call that writes (S3-22) -- before the propagation, which carries those writes up.
    _resolve_call_writes(functions_data)
    # Propagate global access along call graph so outers inherit inner globals
    _propagate_global_access(functions_data)
    # Incremental mode (M3.2): restrict LLM enrichment to the impact set; the engine
    # has already carried forward baseline outputs for the reuse set.
    _plan = _read_incremental_plan()
    only_fids = set(_plan.get("impactFids") or []) if _plan else None
    only_globals = set(_plan.get("impactedGlobals") or []) if _plan else None
    # A layer added to a version (incremental/extend.py): the units the version already had keep
    # their description. Units are rebuilt above without one, and the enrichment further down
    # skips a unit that has one -- so this is what keeps the LLM away from them.
    for _uk, _text in ((_plan or {}).get("unitDescriptions") or {}).items():
        if _text and _uk in units_data and not units_data[_uk].get("description"):
            units_data[_uk]["description"] = _text
    if _plan is not None:
        print(f"  incremental: enriching {len(only_fids or [])} function(s) + "
              f"{len(only_globals or [])} global(s); reusing the rest")

    # Static behaviour names (Input Name / Output Name) from params/globals/returnType
    _enrich_behaviour_names(functions_data, global_variables_data, only_fids=only_fids)
    # LLM polish for poor static names (uses abbreviations)
    _enrich_behaviour_names_llm(base_path, functions_data, global_variables_data, config, only_fids=only_fids)
    # Re-assert the boolean Output Name after the LLM step so a `TRUE`/`FALSE` literal
    # cannot be reintroduced. outputName is the single source for the behaviour
    # table, the flowchart table's Output Name row, and the function output name.
    for _fid, _f in functions_data.items():
        if only_fids is not None and _fid not in only_fids:
            continue
        if (_f.get("outputName") or "").strip().lower() in ("true", "false"):
            _f["outputName"] = "TRUE/FALSE"

    # LLM summarization (--llm-summarize only): phases + file/component/project hierarchy.
    # Runs before _enrich_from_llm so that phases are in functions_data when knowledge_base
    # is written, and before description enrichment so already-commented functions are skipped.
    summaries: dict = {}
    if llm_summarize:
        from core.model_io import write_model_file as _write, SUMMARIES
        print("Running LLM summarization (phases + hierarchy)...")
        summaries = _run_hierarchy_summarizer(base_path, project_name, functions_data, config, plan=_plan)
        _write(SUMMARIES, summaries, ensure_ascii=False)
        from core.model_io import artifact_location as _where
        print(f"  summaries -> {_where('summaries')}")

    _enrich_from_llm(base_path, functions_data, global_variables_data, config, only_globals=only_globals)

    derive_directions(functions_data, global_variables_data)

    # Unit and struct descriptions (REQ-PRE-01). Generated HERE, not in the DOCX exporter,
    # and stored -- the unit description is built FROM the function and global descriptions,
    # so it has to come after they are enriched. Storing them is what lets the HTML view show
    # them at all and stops every export re-paying for the same LLM calls.
    #
    # REQ-CS-01 for a unit: a queued unit description is rewritten by this step, from the function
    # descriptions a correction changed, so its entry is taken and retired around it -- kept
    # queued when no text came back (descriptions off, the LLM unreachable).
    from review.slot import UNIT_DESCRIPTION
    _unit_model = {"functions": functions_data, "globalVariables": global_variables_data,
                   "units": units_data, "dataDictionary": data_dict}
    _queued_units = (_take_regeneration_queue(_unit_model, (UNIT_DESCRIPTION,))
                     if (config.get("llm") or {}).get("descriptions", True) else [])
    _n_units, _n_structs = _enrich_unit_and_struct_descriptions(
        units_data, functions_data, global_variables_data, data_dict, config)
    _retire_regeneration_queue(_queued_units, _unit_model)

    # Last text step: the reviewers' corrections go back over whatever the steps above rebuilt.
    _corrected = _reapply_corrections(functions_data, global_variables_data, units_data, data_dict)

    # Clean and persist
    for fentry in functions_data.values():
        fentry.pop("params", None)
    from core.model_io import write_model_file as _write, FUNCTIONS, GLOBALS, UNITS, DATA_DICTIONARY as _DD
    _write(FUNCTIONS, functions_data)
    _write(GLOBALS, global_variables_data)
    if _n_units or _corrected.get("units"):
        _write(UNITS, units_data)          # units were written before the descriptions existed
    if _n_structs or _corrected.get("dataDictionary"):
        _write(_DD, data_dict)
    from core.model_io import artifact_location as _where
    print(f"  functions ({len(functions_data)}) -> {_where('functions')}")
    print(f"  globalVariables ({len(global_variables_data)}) -> {_where('globalVariables')}")
    if _n_units or _n_structs:
        print(f"  descriptions: {_n_units} unit(s), {_n_structs} struct(s) -> {_where('units')}")

    # Always generate knowledge_base.json (Flowchart engine reads this)
    _generate_knowledge_base(base_path, project_name, functions_data, global_variables_data, data_dict, summaries)


if __name__ == "__main__":
    main()
    # DB mode: land this phase's buffered model writes (doc 10, step 3). Database writes are
    # buffered so the pieces persist together in one transaction, so without this the phase
    # exits and the buffer is lost — the next phase then finds no model at all. Deliberately
    # AFTER main() returns, never in a finally: a phase that failed must not publish a
    # half-built model. No-op in file mode and when nothing is pending.
    from core.run_context import flush_model
    flush_model()
