"""Parse C++ source -> model/."""
import csv
import ctypes
import os
import re
import sys
import json
from datetime import datetime, timezone
from collections import defaultdict

from clang import cindex

from core.paths import paths as _paths
from core.clang_options import PARSE_KEEP_GOING
from core.tu_prefetch import prefetch as _prefetch
from core.config import (
    DEFAULT_VISIBILITY_MACROS,
    app_config as _app_config,
    clang_config as _clang_config,
    default_clang_macro_defs,
    layer_sources as _layer_sources,
    normalize_clang_args,
)
from core.macro_input import (
    MacroInputError,
    args_for_scope as _args_for_scope,
    find_conflicts as _find_macro_conflicts,
    load_macro_defs as _load_macro_defs,
    merge_macro_defs as _merge_macro_defs,
    scoped_args as _scoped_macro_args,
)
from incremental.hashing import hash_cursor, hash_macro_text
from incremental.edges import build_edges
from incremental.parse_includes import build_closure, to_repo_relative
from incremental.virtual_dispatch import overrides_below, spread_virtual_calls
from incremental.pointer_calls import (FN as _PTR_FN, SLOT as _PTR_SLOT, link_pointer_calls,
                                       slot_contents)
from core.logging_setup import get_logger

# Module level, not inside main(): the macro-loading report below runs at import
# time, and get_logger() is what installs the handlers. Obtained later, those
# early INFO lines would be emitted with no handler attached and silently dropped.
_log = get_logger("parser")

# Apply (and strip) --model-root before paths() is snapshotted or argv[1] is read as the
# project path — an unconsumed flag would be mistaken for a positional (doc 09, C11b).
from core.run_context import apply_cli_run_context as _apply_run_context
sys.argv = _apply_run_context(sys.argv)
from core.logging_setup import start_phase_logging as _start_phase_logging  # noqa: E402
_start_phase_logging()     # this step in the live log (docs/design/LIVE_LOGS_DESIGN.md)

_p = _paths()
# Captured now: a module-level `for _p in _mod_paths:` below rebinds _p to a string,
# so anything reading _p.<attr> after that point would fail at import.
MODEL_DIR = _p.model_dir
SCRIPT_DIR = _p.src_dir
PROJECT_ROOT = _p.project_root
if len(sys.argv) < 2:
    print("Usage: python parser.py <project_path> [--data-dictionary <path>]")
    raise SystemExit(1)
proj_arg = sys.argv[1]
MODULE_BASE_PATH = os.path.abspath(proj_arg) if os.path.isabs(proj_arg) else os.path.join(PROJECT_ROOT, proj_arg)

# Scan for optional flags passed by group_planner.
_data_dict_path: str | None = None
_data_dict_layer_args: list = []  # (layer, path) from --data-dictionary-layer, repeatable
_macros_path: str | None = None
_macros_layer_args: list = []   # (layer, path) pairs from --macros-layer, repeatable
_selected_group: str | None = None      # first one, kept for existing reads
_selected_groups: list = []             # ALL of them: --selected-group is repeatable
_selected_layers: list = []
_selected_layer: str | None = None
_project_name_override: str | None = None
_only_files_path: str | None = None  # narrowed parse (M4.3): parse only the listed TUs
_baseline_version_id: str | None = None  # narrowed parse: version holding the func-key map
_include_emulator: bool = False  # opt out of the default *emul* file exclusion (3.1)
_i = 2
while _i < len(sys.argv):
    if sys.argv[_i] == "--data-dictionary" and _i + 1 < len(sys.argv):
        _data_dict_path = sys.argv[_i + 1]
        _i += 2
    elif sys.argv[_i] == "--data-dictionary-layer" and _i + 2 < len(sys.argv):
        _data_dict_layer_args.append((sys.argv[_i + 1], sys.argv[_i + 2]))
        _i += 3
    elif sys.argv[_i] == "--only-files" and _i + 1 < len(sys.argv):
        _only_files_path = sys.argv[_i + 1]
        _i += 2
    elif sys.argv[_i] == "--baseline-version-id" and _i + 1 < len(sys.argv):
        _baseline_version_id = sys.argv[_i + 1]
        _i += 2
    elif sys.argv[_i] == "--macros" and _i + 1 < len(sys.argv):
        _macros_path = sys.argv[_i + 1]
        _i += 2
    elif sys.argv[_i] == "--macros-layer" and _i + 2 < len(sys.argv):
        _macros_layer_args.append((sys.argv[_i + 1], sys.argv[_i + 2]))
        _i += 3
    elif sys.argv[_i] == "--selected-group" and _i + 1 < len(sys.argv):
        # Repeatable: a scope may name several groups (--scope group:App,Math), and taking
        # only the last would silently parse the wrong subset.
        _selected_groups.append(sys.argv[_i + 1])
        _selected_group = _selected_groups[0]
        _i += 2
    elif sys.argv[_i] == "--selected-layer" and _i + 1 < len(sys.argv):
        # Repeatable, like --selected-group: a run may span layers. Taking only the
        # last parsed one layer and left the others' source unseen.
        _selected_layers.append(sys.argv[_i + 1])
        _selected_layer = _selected_layers[0]
        _i += 2
    elif sys.argv[_i] == "--project-name" and _i + 1 < len(sys.argv):
        _project_name_override = sys.argv[_i + 1]
        _i += 2
    elif sys.argv[_i] == "--include-emulator":
        _include_emulator = True
        _i += 1
    else:
        _i += 1

PROJECT_NAME = _project_name_override or os.path.basename(MODULE_BASE_PATH)

from utils import (
    get_component_name as _get_component,
    get_range,
    get_range_for_type,
    load_config,
    make_function_key,
    make_global_key,
    make_unit_key,
    KEY_SEP,
    PRIMITIVES,
)

_config = _app_config()
# Phase 1's speed settings (`speedups` in config.local.json, core.config.speedup_settings):
# parse-ahead threads, `parseWorkers` (the environment's ANALYZER_PARSE_WORKERS wins), and
# `fastNullCheck` below. Not set: develop's way.
from core.config import load_parse_config as _load_parse_config
_PARSE = _load_parse_config(_config)
_clang = _config.get("clang") or {}
# Where LLVM is on THIS machine: `llvm` in config.local.json (libPath, includePath). Not set:
# the libclang that came with pip, and no builtin-header folder.
from core.config import llvm_paths as _llvm_paths
_llvm, _clang_inc = _llvm_paths(_config)
if _llvm and os.path.isfile(_llvm):
    # Windows can fail to load libclang when dependent DLLs (e.g. from LLVM)
    # are not on the DLL search path. Ensure the LLVM bin folder is discoverable.
    _llvm_bin_dir = os.path.dirname(_llvm)
    if _llvm_bin_dir and os.path.isdir(_llvm_bin_dir):
        try:
            # Python 3.8+: scoped DLL directory for the current process.
            os.add_dll_directory(_llvm_bin_dir)  # type: ignore[attr-defined]
        except Exception:
            # Fallback: extend PATH so dependent DLLs are found.
            os.environ["PATH"] = _llvm_bin_dir + os.pathsep + os.environ.get("PATH", "")
    cindex.Config.set_library_file(_llvm)

from core.config import get_flat_groups as _get_flat_groups, get_group_layer_name as _get_group_layer_name, get_layer_flat_groups as _get_layer_flat_groups, get_component_layer_name as _get_component_layer_name
# The rule itself lives in core.component_files: the check a run makes before the parse
# (report.emit_run_summary) reads the config with it too, so the two cannot drift apart.
from core.component_files import (
    SOURCE_EXTS as _SOURCE_EXTS,
    build_file_component_map as _build_file_component_map,
    is_header_file as _is_header_file, is_source_file as _is_source_file,
    exclude_name_patterns as _exclude_name_patterns,
    merge_group_components as _merge_group_components,
)
if _selected_layers:
    # UNION of every named layer, not just the first.
    _components_groups = {}
    for _l in _selected_layers:
        _components_groups.update(_get_layer_flat_groups(_config, _l) or {})
elif _selected_groups:
    # The UNION of the selected groups' layers. Parsing is layer-scoped (a group's callees can
    # live anywhere in its layer), and two groups may sit in DIFFERENT layers — resolving only
    # the first would parse one layer and silently leave the other group's source unseen, so
    # its functions would be missing from the model and from the document.
    _components_groups = {}
    _seen_layers = set()
    for _g in _selected_groups:
        _layer_name = _get_group_layer_name(_config, _g)
        if _layer_name and _layer_name in _seen_layers:
            continue
        if _layer_name:
            _seen_layers.add(_layer_name)
            _components_groups.update(_get_layer_flat_groups(_config, _layer_name) or {})
        else:
            _components_groups.update(_get_flat_groups(_config) or {})
else:
    _components_groups = _get_flat_groups(_config)
_components_cfg = _config.get("components") or _config.get("modules") or {}
# If layer exists but no explicit component mapping is provided, merge all groups.
# This makes the model parse only the union of all configured component folders.
if not _components_cfg and isinstance(_components_groups, dict) and _components_groups:
    _components_cfg = _merge_group_components(_components_groups)
_COMPONENT_FOLDERS = []
for _mod_paths in _components_cfg.values():
    if not _mod_paths:
        continue
    if isinstance(_mod_paths, str):
        _mod_paths = [_mod_paths]
    for _p in _mod_paths:
        _norm = (_p or "").replace("\\", "/").lstrip("./")
        if _norm:
            _COMPONENT_FOLDERS.append(_norm)

# ---------------------------------------------------------------------------
# Flat file-to-component map (replaces prefix-matching for lookup + filtering)
# ---------------------------------------------------------------------------



_FILE_COMPONENT_MAP: dict = _build_file_component_map(_components_cfg, MODULE_BASE_PATH)

# Emulator/stub files are excluded from the parse scope by default (3.1): any file whose
# basename contains one of these (case-insensitive) substrings is skipped. Overridable per
# project via config `excludeNamePatterns` (a list); `--include-emulator` disables it.
_EXCLUDE_NAME_PATTERNS: list = _exclude_name_patterns(_config, _include_emulator)

# Read layer include paths written by run.py before Phase 1 started.
_layer_include_paths: dict = {}
_clang_paths_file = os.path.join(MODEL_DIR, "clang_include_paths.json")
if os.path.isfile(_clang_paths_file):
    try:
        with open(_clang_paths_file, "r", encoding="utf-8") as _f:
            _layer_include_paths = json.load(_f) or {}
    except (json.JSONDecodeError, OSError):
        pass

CLANG_ARGS = [
    "-x", "c++",  # treat every parsed TU as C++ — required so .h headers parse as C++ (3.2),
                  # otherwise libclang infers C/ambiguous for .h and the TU fails to load.
    "-std=c++14",
    f"-I{MODULE_BASE_PATH}",
]
if _clang_inc:
    CLANG_ARGS.append(f"-I{_clang_inc}")        # Clang's own headers (stddef.h, stdint.h, ...)
# Layer include dirs are NOT folded in here. Flattening every layer's dirs into one
# global arg list is the same cross-layer leak the data dictionary had: in a run
# spanning layers (no --selected-layer, or --component-per-docx across layers) every
# TU saw every layer's headers, so a name defined in two layers resolved to whichever
# -I sorted first. They are appended per TU by clang_args_for() instead, beside the
# per-layer macro defines, so one function is the single place a file's layer is
# resolved. Only the genuinely global dirs stay in CLANG_ARGS.
_LAYER_INCLUDE_ARGS: dict = {
    _lname: [f"-I{_d}" for _d in _dirs]
    for _lname, _dirs in _layer_include_paths.items()
}
# Visibility-style macros (PRIVATE/PROTECTED/PUBLIC/__OVLYINIT) come from
# `core.config.default_clang_macro_defs()` so the flowchart engine's
# per-function re-parser reuses the same set.
# Override locally by adding `-UPUBLIC` etc. to `clang.clangArgs` in config.
_VISIBILITY_KEYWORDS = set(DEFAULT_VISIBILITY_MACROS) - {"__OVLYINIT"}
for _arg in default_clang_macro_defs():
    if _arg not in CLANG_ARGS:
        CLANG_ARGS.append(_arg)
# The fixed args, without clang.clangArgs: a layer's target args (below) go between the two,
# so a project's own flags still win (clang honours the last --target, -mcpu, -D).
_CLANG_BASE = list(CLANG_ARGS)
_extra = _clang.get("clangArgs")
# -D_WIN32 for an Arm bare-metal target (review SWE3-012, core.config.normalize_clang_args).
_CLANG_EXTRA = normalize_clang_args(
    (_extra if isinstance(_extra, list) else [_extra]) if _extra else [])
CLANG_ARGS.extend(_CLANG_EXTRA)

# The build's target flags, per layer (2026-11-25): written by run.py from each core's
# compile_commands.json (`core.compile_commands.load_flags`) -- the CPU, enum size, ... Checked
# with libclang and joined by what the compiler that builds the code adds (`core.toolchain`) in
# `_settle_target_args`, at the start of main(), into _TARGET_ARGS_BY_LAYER: what clang_args_for
# gives every TU of that layer, and what model/clang_target_args.json hands the flowchart engine.
_BUILD_FLAG_ARGS_BY_LAYER: dict = {}
_build_flags_file = os.path.join(MODEL_DIR, "clang_build_flags.json")
if os.path.isfile(_build_flags_file):
    try:
        with open(_build_flags_file, "r", encoding="utf-8") as _f:
            _BUILD_FLAG_ARGS_BY_LAYER = {str(_l): [str(_a) for _a in (_v or [])]
                                         for _l, _v in (json.load(_f) or {}).items()}
    except (json.JSONDecodeError, OSError, AttributeError):
        _BUILD_FLAG_ARGS_BY_LAYER = {}
#: {layer: [arg, ...]} and "*" for a layer with none of its own; filled by _settle_target_args.
_TARGET_ARGS_BY_LAYER: dict = {}


# Macro -D flags, scope-keyed ("*" = every layer). The file may be a CSV or any
# of the JSON shapes core.macro_input accepts; --macros is global and
# --macros-layer pins a file to one layer. The resolved set is written to
# model/clang_macros.json so the Phase 3 flowchart engine defines exactly what
# Phase 1 did.
# Sources are config first, CLI second, so a flag overrides the config and the
# later file wins on a name collision. Config carries them because every entry
# point (run.py, incremental generate/engine) passes --config, while only run.py
# takes the flags: the API writes clang.macrosFile / clang.macrosByLayer into the
# per-project config instead of threading a path through each script.
_macro_sources: list = []
# The build's own -D flags, per layer (review SWE3-017), written by run.py from each core's
# compile_commands.json. FIRST, so every macros file below wins on a name.
_build_defines_file = os.path.join(MODEL_DIR, "clang_build_macros.json")
if os.path.isfile(_build_defines_file):
    _macro_sources.append((None, _build_defines_file))
_cfg_macros_file = _clang.get("macrosFile")
if isinstance(_cfg_macros_file, str) and _cfg_macros_file.strip():
    _macro_sources.append((None, _cfg_macros_file.strip()))
for _cfg_layer, _cfg_path in (_clang.get("macrosByLayer") or {}).items():
    if isinstance(_cfg_path, str) and _cfg_path.strip():
        _macro_sources.append((_cfg_layer, _cfg_path.strip()))
# `layers.<L>.macros` — the preferred spelling: the layer owns its own inputs, so
# no layer name is repeated in a map where a typo would match nothing. Loaded after
# macrosByLayer (deprecated), so it wins for the same layer.
for _cfg_layer, _cfg_path in _layer_sources(_config, "macros").items():
    _macro_sources.append((_cfg_layer, _cfg_path))
if _macros_path:
    _macro_sources.append((None, _macros_path))
_macro_sources += _macros_layer_args

_MACRO_ARGS_BY_SCOPE: dict = {}
if _macro_sources:
    _macro_log = _log
    _macro_defs: dict = {}
    for _scope, _path in _macro_sources:
        try:
            _defs, _report = _load_macro_defs(
                _path,
                scope_map=(_clang.get("macroScopes") or {}),
                default_scope=_scope,
            )
        except MacroInputError as _exc:
            # Fatal: Phase 1 produces no model at all, so this is CRITICAL rather
            # than ERROR (which is reserved for a single TU failing while the run
            # continues with partial output).
            _log.critical("macro input rejected: %s - Phase 1 aborted", _exc)
            print(f"ERROR: {_exc}")
            sys.exit(2)
        for _line in _report.lines():
            _macro_log.info("%s", _line)
        # A name defined by two lists is reported, never silently reconciled —
        # the precedence strategy across macro lists is still an open question.
        for _c_scope, _c_name, _c_old, _c_new in _find_macro_conflicts(_macro_defs, _defs):
            _macro_log.warning(
                "macro %s redefined in scope %s: %s -> %s (last one wins)",
                _c_name, _c_scope, _c_old, _c_new,
            )
        _macro_defs = _merge_macro_defs(_macro_defs, _defs)
    _MACRO_ARGS_BY_SCOPE = _scoped_macro_args(_macro_defs)

# MODEL_DIR, not <repo>/model. Two things were wrong with the hardcode, and the
# quieter one was the worse:
#
#   * Phase 3 READS this file from the run's model dir (views/flowcharts.py, via
#     model_dir_abs), so writing it to the repo root meant the flowchart engine never
#     found it and built every CFG WITHOUT the -D defines Phase 1 parsed with. Silent:
#     a version's model dir held only clang_include_paths.json and nothing complained.
#   * <repo>/model is not tracked by git, and this write does not create it, so a fresh
#     clone died here at import with FileNotFoundError. Existing working copies still
#     had an empty model/ left over from file mode, which is why nobody hit it.
#
# run.py:582 removed the identical hardcode for clang_include_paths.json, for the
# third reason: it is shared state, and two concurrent jobs with different layer
# configs overwrite each other's defines. This one was left behind.
#
# MODEL_DIR is safe to use here: --model-root is applied at the top of this module
# (apply_cli_run_context) BEFORE paths() is snapshotted, which is why the sibling read
# of clang_include_paths.json a hundred lines up already works.
_macros_json = os.path.join(MODEL_DIR, "clang_macros.json")
if _MACRO_ARGS_BY_SCOPE or os.path.isfile(_macros_json):
    # Written even when empty: otherwise a previous run's file survives and
    # Phase 3 keeps defining macros this parse did not use.
    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(_macros_json, "w", encoding="utf-8") as _mf:
        json.dump(_MACRO_ARGS_BY_SCOPE, _mf, indent=2)


# Data-dictionary CSV sources as (layer|None, path), merged at the END of Phase 1.
# Config first, CLI second, so a flag overrides the config and the later file wins on
# a name collision. A layer's rows never touch another layer's entries (see
# _dd_target_key), so "last wins" only ever applies within one scope.
#
# There is deliberately NO config key for the PROJECT-WIDE dictionary — it is
# CLI-only (`--data-dictionary`). Config carries per-layer dictionaries only. Every
# entry point already supplies the project-wide one as a flag: run.py from
# `--data-dictionary`, and the API/incremental path from `currentDataDictId` ->
# `ws.datadict_path(...)` -> `--data-dictionary` (incremental/generate.py). A config
# key would be a second, silent source for the same thing.
_dd_sources: list = []
for _cfg_layer, _cfg_path in _layer_sources(_config, "dataDictionary").items():
    _dd_sources.append((_cfg_layer, _cfg_path))
if _data_dict_path:
    _dd_sources.append((None, _data_dict_path))
_dd_sources += _data_dict_layer_args


# What a source marking is RECORDED as. PROTECTED collapses to "private" here, at the
# point of recording, because nothing downstream distinguishes them: a protected item is
# left out of the interface table exactly as a private one is. Keeping the word alive
# through derive, views and export would mean four values and a filter test at every
# consumer, to express two outcomes. The cost is that the distinction is gone for good --
# flipping the policy later means re-parsing, not reinterpreting a stored model.
#
# Since 2026-10-13 the recorded value decides nothing: Phase 2 publishes by one rule (used
# from another unit, or not) and writes its answer over the field. It stays a fact about
# the source.
_MACRO_TO_VISIBILITY = {"PRIVATE": "private", "PROTECTED": "private", "PUBLIC": "public"}

# "default" is the LOOKUP's way of saying "nothing was written here, keep looking" -- the
# macro scan returns it so the C++ access specifier gets its turn. It is not a value worth
# STORING: no consumer has ever told it apart from "public" (every filter tests
# `== "private"`), so as a record it described the source rather than the behaviour, and
# phase 2 overwrote it anyway on everything it buried. Recorded as "public" instead, which
# leaves exactly two values in the model and one bit in the rule: private, or not.
_UNMARKED = "default"


def _as_recorded(vis: str) -> str:
    """The lookup's answer as it is stored. Unmarked records as public."""
    return "public" if vis == _UNMARKED else vis


def _detect_visibility(file_path: str, line_no: int, scan_lines: int = 5) -> str:
    """Scan raw source lines at/before line_no to detect a PRIVATE/PUBLIC/PROTECTED prefix.

    Returns 'private' (for PRIVATE or PROTECTED), 'public', or 'default' if none found.
    Scans backwards from the declaration line to handle multi-line declarations like:
        PRIVATE UNIT __OVLYINIT
        _SomeFunction(GG *gg) {}
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except (OSError, IOError):
        return "default"

    start = max(0, line_no - scan_lines)
    for i in range(line_no - 1, start - 1, -1):
        line = lines[i].strip()
        if not line or line.startswith("//") or line.startswith("/*") or line.startswith("*"):
            continue
        first_token = re.split(r"\s+", line)[0]
        if first_token in _VISIBILITY_KEYWORDS:
            return _MACRO_TO_VISIBILITY.get(first_token, "default")
        # Stop at the end of whatever came BEFORE this declaration. Without this the scan
        # walks on and adopts a neighbour's marking: `PUBLIC int mtxPublicUncalled() {…}`
        # four lines above made the next declaration public, whatever it actually was --
        # in the fixture, a C++-private method. The multi-line form this scan exists for
        # (`PRIVATE UNIT __OVLYINIT` on one line, the function name on the next) has no
        # terminator between the two and is unaffected. The declaration's OWN line is
        # exempt, since it usually ends in `;` or `{` itself.
        if i < line_no - 1 and line.endswith((";", "}", "{")):
            break
    return "default"


def get_component_name(file_path: str) -> str:
    if not file_path or not _FILE_COMPONENT_MAP:
        return _get_component(file_path, MODULE_BASE_PATH)
    try:
        rel = os.path.relpath(
            os.path.abspath(file_path), MODULE_BASE_PATH
        ).replace("\\", "/").lower()
    except ValueError:
        return "unknown"
    return _FILE_COMPONENT_MAP.get(rel, "unknown")


_FILE_LAYER_CACHE: dict = {}


def layer_for_rel_file(rel_file: str) -> "str | None":
    """Layer owning a repo-relative file, or None outside every configured layer.

    Same file -> component -> layer resolution `clang_args_for` uses, so a type's
    layer and its TU's `-D` set can never disagree. Cached per file because the
    type visitor asks once per declaration, not once per file.
    """
    if not rel_file:
        return None
    norm = rel_file.replace("\\", "/")
    if norm in _FILE_LAYER_CACHE:
        return _FILE_LAYER_CACHE[norm]
    component = get_component_name(os.path.join(MODULE_BASE_PATH, norm))
    layer = (_get_component_layer_name(_config, component)
             if component and component != "unknown" else None)
    _FILE_LAYER_CACHE[norm] = layer
    return layer


# Cross-layer key collisions, reported once per name at the end of Phase 1.
_dd_collisions: dict = {}


def _dd_store(qn: str, entry: dict, layer: "str | None", loc: dict) -> str:
    """Write a data-dictionary entry, keeping a colliding OTHER layer's entry alive.

    The registry is keyed by bare qualified name, so two layers defining `Status`
    or `UINT8` used to mean the last file parsed silently won — for every layer.
    Layers partition: those are two different types and both must survive.

    Bare `qn` stays the key for the first writer and for any same-layer
    redefinition (today's last-wins, unchanged). A *different* layer is stored
    under `qn@<layer>`, following the existing `typedef@qn:file:line` idiom. A
    file outside every configured layer has no layer to qualify with, so it falls
    back to `qn@file:line`, which is still unique.

    Returns the key actually written.
    """
    entry["layer"] = layer
    existing = data_dictionary.get(qn)
    if existing is None or existing.get("layer") == layer:
        data_dictionary[qn] = entry
        return qn
    if layer:
        key = f"{qn}@{layer}"
    else:
        key = f"{qn}@{loc.get('file', '')}:{loc.get('line', '')}"
    _dd_collisions.setdefault(qn, set()).update(
        {existing.get("layer"), layer}
    )
    data_dictionary[key] = entry
    # The narrowed-parse merge resolves an entry's file via entity_files, falling
    # back to the text after "@" in the key. For `qn@Layer2` that fallback yields a
    # LAYER name, which matches no dropped file, so the entry would be kept from the
    # baseline forever and never refresh. Registering the real file keeps
    # parse_merge._file_of on the entity_files path.
    _file = loc.get("file")
    if _file:
        entity_files[key] = _file
    return key


def _log_dd_collisions() -> None:
    """One line per name defined in more than one layer.

    Nothing else surfaces these: before the layer key they were invisible by
    construction, because the loser was overwritten.
    """
    for qn in sorted(_dd_collisions):
        layers = sorted(str(x) for x in _dd_collisions[qn])
        _log.info("  data dictionary: '%s' defined in %d layers (%s) — kept per layer",
                  qn, len(layers), ", ".join(layers))


_LAYER_ARGS_CACHE: dict = {}


def clang_args_for(file_path: str) -> list:
    """CLANG_ARGS plus the include dirs and macro defines in scope for this file's layer.

    Args are resolved per TU because one run can span layers: the global ("*")
    defines come first, then the layer's own, and Clang honours the *last* -D for
    a name — so a layer value overrides the global one by position. Include dirs
    follow the same rule (global + this layer only), so a TU can never be compiled
    against another layer's headers. A file outside every configured component (an
    orphan header, say) resolves to no layer and is parsed with the global set only.
    """
    if not _MACRO_ARGS_BY_SCOPE and not _LAYER_INCLUDE_ARGS and not _TARGET_ARGS_BY_LAYER:
        return CLANG_ARGS
    component = get_component_name(file_path)
    layer = (_get_component_layer_name(_config, component)
             if component and component != "unknown" else None)
    cached = _LAYER_ARGS_CACHE.get(layer)
    if cached is None:
        # A file with no layer still needs headers to resolve, and there is no
        # "global" include set to fall back on — so it gets every layer's dirs,
        # which is the pre-change behaviour and the only way an orphan header parses.
        if layer:
            _inc = _LAYER_INCLUDE_ARGS.get(layer) or []
        else:
            _inc = [_a for _dirs in _LAYER_INCLUDE_ARGS.values() for _a in _dirs]
        _target = target_args_for_layer(layer)
        _seen: set = set(CLANG_ARGS) | set(_target)
        _inc = [_a for _a in _inc if not (_a in _seen or _seen.add(_a))]
        cached = (_CLANG_BASE + _target + _CLANG_EXTRA + _win32_after(_target) + _inc
                  + _args_for_scope(_MACRO_ARGS_BY_SCOPE, layer))
        _LAYER_ARGS_CACHE[layer] = cached
    return cached


def target_args_for_layer(layer) -> list:
    """The target args of `layer`'s TUs: its own, else the "*" set (a layer the build gave no
    flags). A file with no layer takes the first layer's, by name: flags cannot be merged."""
    if not _TARGET_ARGS_BY_LAYER:
        return []
    if layer is None:
        named = sorted(k for k in _TARGET_ARGS_BY_LAYER if k != "*")
        layer = named[0] if named else "*"
    return list(_TARGET_ARGS_BY_LAYER.get(layer, _TARGET_ARGS_BY_LAYER.get("*", [])))


def _win32_after(target: list) -> list:
    """`-D_WIN32` when a layer's target args name an Arm bare-metal target that clang.clangArgs
    neither overrides nor follows with a `_WIN32` of its own, else nothing: what a TU of that
    layer gets after clang.clangArgs. A target in clang.clangArgs itself is in _CLANG_EXTRA
    already (review SWE3-012, core.config.normalize_clang_args)."""
    joined = list(target) + _CLANG_EXTRA
    return normalize_clang_args(joined)[len(joined):]


_PROBE_FILE = "analyzer_target_probe.cpp"


def _probe(flags: list):
    """libclang's parse of an empty file with `flags`: (the TU, or None when it does not load)."""
    try:
        return index.parse(_PROBE_FILE, args=["-x", "c++", "-std=c++14", *flags],
                           unsaved_files=[(_PROBE_FILE, "")],
                           options=cindex.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
    except cindex.TranslationUnitLoadError:
        return None


def _probe_ok(flags: list) -> bool:
    tu = _probe(flags)
    return tu is not None and not any(d.severity >= 3 for d in tu.diagnostics)


def _flags_libclang_takes(flags: list):
    """(kept, left out): an empty file must parse without an error, or one wrong flag -- a CPU
    libclang does not know -- makes EVERY TU of the layer fail to load (measured: `-mcpu=` of an
    unknown CPU, a wrong `--target`). Checked whole first; only when that fails, one by one in
    order, each with the ones kept before it (`-marm` fails only after a Cortex-M `-mcpu`).
    A `-include` file is kept as it is: it is no flag, and the probe has none of the include
    dirs its header may need."""
    files = [f for f in flags if f.startswith("-include")]
    checked = [f for f in flags if not f.startswith("-include")]
    if not checked or _probe_ok(checked):
        return checked + files, []
    kept, left_out = [], []
    for flag in checked:
        (kept if _probe_ok(kept + [flag]) else left_out).append(flag)
    return kept + files, left_out


def _libclang_macro_names(flags: list) -> set:
    """The macros libclang defines by itself with `flags`: an empty parse's macro definitions
    that come from no file."""
    tu = _probe(flags)
    if tu is None:
        return set()
    return {c.spelling for c in tu.cursor.get_children()
            if c.kind == cindex.CursorKind.MACRO_DEFINITION and c.location.file is None}


def _settle_target_args() -> None:
    """Before the first parse: each layer's build flags, checked (`_flags_libclang_takes`), then
    what the compiler that builds the code adds -- its header folders and the macros libclang
    lacks (`core.toolchain`), asked once per set of target flags when `armCompiler.path` is set.
    Logged per layer, and written to model/clang_target_args.json for the flowchart engine."""
    from core import toolchain as _tc
    from core.compile_commands import target_args as _target_filter
    _TARGET_ARGS_BY_LAYER.clear()
    _LAYER_ARGS_CACHE.clear()
    for _dir in _tc.arg_folders(_CLANG_EXTRA):
        if not os.path.isdir(_dir):
            _log.warning("clang.clangArgs names a folder that is not on this machine: %s -- "
                         "its headers are not found", _dir)
    for _layer in sorted(_BUILD_FLAG_ARGS_BY_LAYER):
        _kept, _left_out = _flags_libclang_takes(_BUILD_FLAG_ARGS_BY_LAYER[_layer])
        if _left_out:
            _log.warning("%s: libclang does not take %s from compile_commands -- left out",
                         _layer, " ".join(_left_out))
        if _kept:
            _TARGET_ARGS_BY_LAYER[_layer] = _kept
    _path = _tc.configured_path(_config)
    _defines = _tc.configured_defines(_config)
    if _path:
        _run_layers = _selected_layers or list((_config.get("layers") or {}).keys())
        _keys = sorted(_TARGET_ARGS_BY_LAYER)
        if not _run_layers or any(_l not in _TARGET_ARGS_BY_LAYER for _l in _run_layers):
            _keys.append("*")                       # a layer the build gave no flags
        _answers: dict = {}
        for _key in _keys:
            _flags = _tc.query_flags(_TARGET_ARGS_BY_LAYER.get(_key), _CLANG_EXTRA, _target_filter)
            _added = _answers.get(tuple(_flags))
            if _added is None:
                _answer = _tc.ask_or_read_install(_path, _flags, _defines)
                _added = _answers[tuple(_flags)] = _tc.parse_args(_answer, _libclang_macro_names(_flags))
                _who = f"[{_key}]" if _key != "*" else "[layers without build flags]"
                (_log.warning if _answer.error or _answer.not_run else _log.info)(
                    "armCompiler %s: %s", _who, _tc.summary(_path, _answer, _added))
            if _added or _key in _TARGET_ARGS_BY_LAYER:
                _TARGET_ARGS_BY_LAYER[_key] = _TARGET_ARGS_BY_LAYER.get(_key, []) + _added
    for _layer in sorted(_TARGET_ARGS_BY_LAYER):
        _log.info("  target args [%s]: %s", _layer, " ".join(_TARGET_ARGS_BY_LAYER[_layer]))
    _target_json = os.path.join(MODEL_DIR, "clang_target_args.json")
    if _TARGET_ARGS_BY_LAYER or os.path.isfile(_target_json):
        # Written even when empty, as clang_macros.json is: an earlier run's must not survive.
        os.makedirs(MODEL_DIR, exist_ok=True)
        with open(_target_json, "w", encoding="utf-8") as _tf:
            json.dump(_TARGET_ARGS_BY_LAYER, _tf, indent=2)


index = cindex.Index.create()

def _fast_is_null(cur):
    return (cur._kind_id == 70 and not cur.xdata
            and not cur.data[0] and not cur.data[1] and not cur.data[2])


_NULL_CHECK_ON, _NULL_CHECK_NO_GUARD = "on", "no guard"


def _install_fast_null_check() -> str:
    """The clang >= 19 bindings guard nearly every Cursor method with `is_null()`, which is
    `self == conf.null_cursor` -- a second ctypes call (clang_equalCursors) per property read:
    2.5M of them on the sample, a quarter of Phase 1. libclang's equalCursors compares kind, xdata
    and data[0..2], and the null cursor is kind CXCursor_InvalidFile (70) with every field zero
    -- so the field check gives the same answer without leaving Python.

    Used when `speedups.fastNullCheck` is true, and checked first against the bindings' own
    answer -- on the null cursor and on real cursors of a one-line file. Anything else than full agreement (a libclang that builds
    its null cursor another way, bindings that renamed a field) and the bindings' own check stays.

    Returns "on" when the fast one is in; "no guard" for bindings older than clang 19, which ask
    no is_null() before a read -- no second call to save, so nothing is slower; otherwise why the
    bindings' own check stays, for the log (until 2026-10-14 every case but "on" was logged as
    "did not agree", the no-guard one too, where nothing is lost)."""
    own = getattr(cindex.Cursor, "is_null", None)
    if own is None:
        return _NULL_CHECK_NO_GUARD
    try:
        null = cindex.conf.null_cursor
        tu = index.parse("analyzer_null_check.c",
                         unsaved_files=[("analyzer_null_check.c", "int analyzer_null_check(void);")])
        real = [tu.cursor] + list(tu.cursor.get_children())
        agree = (len(real) > 1 and bool(own(null)) and bool(_fast_is_null(null))
                 and not any(bool(own(c)) or bool(_fast_is_null(c)) for c in real))
    except Exception as exc:                        # noqa: BLE001 - the bindings' own check stays
        return f"it could not be checked here ({type(exc).__name__}: {exc})"
    if not agree:
        return "it gave another answer than these libclang bindings"
    cindex.Cursor.is_null = _fast_is_null
    return _NULL_CHECK_ON


# `speedups.fastNullCheck` not set: the bindings' own check, as on develop -- and no probe parse.
from core.config import speedup_settings as _speedup_settings
_FAST_NULL_ASKED = _speedup_settings(_config)["fastNullCheck"]
_NULL_CHECK = _install_fast_null_check() if _FAST_NULL_ASKED else "not asked"
_FAST_NULL_CHECK = _NULL_CHECK == _NULL_CHECK_ON

# The options of BOTH parses of every TU (parse_file, parse_calls_and_globals): one value, so
# the two passes see the same AST and the parse fingerprint hashes what was actually used.
# KeepGoing (core.clang_options): without it a missing #include stops template instantiation
# for the rest of the file, and every call on a class-template member after it is lost.
_TU_PARSE_OPTIONS = cindex.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD | PARSE_KEEP_GOING


def _fingerprint_args() -> list:
    """What `parseFingerprint` hashes besides the toolchain: every arg any TU could be parsed
    with, then the parse options.

    Every arg, not just the global set: the per-layer include dirs and defines moved out of
    CLANG_ARGS into clang_args_for, and a fingerprint that ignored them would let an include-path
    or macro change slip past the narrowed-parse gate. Sorted so it does not depend on layer order.

    The options shape the AST as much as the args do: KeepGoing turned template calls after a
    missing #include from lost into edges, so a baseline parsed without it must fail the gate, or
    a narrowed parse re-parses only the changed files and keeps the lost calls everywhere else.
    Not a clang argument; spelled so it cannot be mistaken for one.
    """
    args = list(CLANG_ARGS)
    for lname in sorted(_LAYER_INCLUDE_ARGS):
        args += _LAYER_INCLUDE_ARGS[lname]
    for scope in sorted(_MACRO_ARGS_BY_SCOPE):
        args += _MACRO_ARGS_BY_SCOPE[scope]
    # The layers' target args (2026-11-25): the build's flags and the compiler's header folders
    # and macros. None -- a project with no build flags and no armCompiler -- adds nothing, so
    # such a project's fingerprint is what it was.
    for lname in sorted(_TARGET_ARGS_BY_LAYER):
        args += ([f"--layer-target={lname}"] + _TARGET_ARGS_BY_LAYER[lname]
                 + _win32_after(_TARGET_ARGS_BY_LAYER[lname]))
    args.append(f"--parse-options=0x{_TU_PARSE_OPTIONS:x}")
    return args


def _make_overridden_lookup():
    """This libclang Python binding lacks Cursor.get_overridden_cursors, but the C API
    (clang_getOverriddenCursors) is present — bind it via ctypes. Returns a function
    cursor -> [base method cursors] (queried on the canonical/in-class declaration, since
    out-of-line definitions report no overrides), or None if the C API is unavailable.
    Used for the D7 virtual-dispatch over-approximation."""
    try:
        lib = cindex.conf.lib
        f_ov = lib.clang_getOverriddenCursors
        f_ov.argtypes = [cindex.Cursor, ctypes.POINTER(ctypes.POINTER(cindex.Cursor)),
                         ctypes.POINTER(ctypes.c_uint)]
        f_ov.restype = None
        f_disp = lib.clang_disposeOverriddenCursors
        f_disp.argtypes = [ctypes.POINTER(cindex.Cursor)]
        f_disp.restype = None
    except Exception:
        return None

    def _overridden(cur):
        c = cur.canonical
        arr = ctypes.POINTER(cindex.Cursor)()
        num = ctypes.c_uint()
        f_ov(c, ctypes.byref(arr), ctypes.byref(num))
        out = []
        for i in range(int(num.value)):
            oc = arr[i]
            # Keep the TU alive for the borrowed cursor. REQUIRED: the array comes from the
            # C API and its cursors do not own their TU, so without this they dangle once
            # the owning TU is collected.
            #
            # Audited for retention (doc 09, M2): this does NOT pin TUs for the run. The
            # cursors are transient — the caller immediately converts each to a string key
            # (`get_function_key`) and `_override_pairs` stores only those strings, so the
            # TU is released with the cursor. Phase 1 likewise holds one TU at a time
            # (`tu` is rebound per file) and stores only hashes, never cursors.
            oc._tu = c._tu
            out.append(oc)
        f_disp(arr)
        return out

    return _overridden


_clang_overridden = _make_overridden_lookup()
functions = {}
globals_data = {}
data_dictionary = {}
# Top-level names each external CSV wrote, keyed by that CSV's layer (None = the
# project-wide tier, visible to everyone). Filled by _merge_dd_rows, read by
# _reresolve_struct_field_ranges to know which baked field ranges the author
# deliberately overrode. Keyed by layer, not one flat set, for the same reason the
# dictionary itself is: a Layer2 CSV naming a type must not license a rewrite of a
# Layer1 struct's field of that name.
_csv_top_level_names: dict = {}
# Incremental (M1.2): entityKey -> token-sha256, for all four entity kinds.
# Function/global keys are filled in build_metadata (need the model key); type and
# macro keys are filled directly in their passes. Written to model/hashes.json.
entity_hashes = {}
# Incremental (M4.0): per-TU include closure {tuRelPath -> [in-repo included rel paths]},
# captured during the first parse pass; written to model/tu_includes.json.
tu_includes = {}
# Incremental (M1.2b): slim type/macro usage index, written to model/edges.json.
# Collected by func_key (internal) during visit_usage; remapped to model fids in main().
type_users = defaultdict(set)      # type qn        -> set(func_key) that reference it
function_tokens = {}               # func_key       -> set(identifier token spellings) for macro matching
_type_keys = set()                 # project type qns that have a hash (filter target)
_macro_keys = set()                # macro keys "name@relFile" (filled in _scan_defines)
_active_macro_lines = {}           # (name, relFile) -> set of #define lines libclang's
                                   # preprocessor actually took (active #if/#else branch);
                                   # filled in parse_file, consumed by _scan_defines
_func_key_to_fid = {}              # internal func_key -> model fid (filled in build_metadata)
_visited_usage_keys = set()        # dedup for visit_usage across header includes
call_graph = defaultdict(list)  # caller -> [callees]
reverse_call_graph = defaultdict(list)  # callee -> [callers]
# (override_funcKey, base_funcKey) pairs from get_overridden_cursors — drive the
# virtual calls' link to the overrides below the method named (spread_virtual_calls).
_override_pairs = []
# (override_fid, base_fid|base_funcKey) pairs (fid-level), built in build_metadata and
# written to model/override_pairs.json so a narrowed parse (M4.6) can re-spread virtual
# families across affected + UN-parsed files using the baseline's pairs.
_override_pairs_fid = []
# Incremental (M4.3): entityKey -> repo-relative defining file, for every hashed entity
# (function/global/type/macro). Written to model/entity_files.json; the narrowed-parse
# merge uses it to resolve each entity's file. Populated alongside entity_hashes.
entity_files = {}
# Incremental (M4.4): the BASELINE version's {mangled-func-key -> fid} map, loaded only in
# a narrowed (--only-files) parse so calls to functions defined in UN-parsed files still
# resolve to a call edge. Empty for a full parse (so behaviour is unchanged).
_baseline_func_keys = {}
# Address-of-function detections. A function whose address is taken is reachable even
# though no CALL_EXPR names it, so `_fn_is_private` (which equates "public" with "has a
# cross-file caller") would otherwise bury it. Split by SHAPE, not by file:
#   _address_taken_at_file_scope: func_key -> {rel_file of the initializer}
#       `static const fp_t table[] = { fn1, fn2 };` — a registration table IS the published
#       interface, so this counts even when the table sits in the same .c as the function
#       (the canonical firmware pattern).
#   _address_taken_in_body: (taker_func_key, target_func_key)
#       `pFunc = &helper;` — becomes a normal call edge. Only confers publicness when the
#       taking site is in a different file, which keeps a locally-used comparator private.
_address_taken_at_file_scope = defaultdict(set)
_address_taken_in_body = set()
# [[target_fid, registering_unit_key], …] — built in build_metadata and written to
# model/address_taken.json so a narrowed parse (which may not re-parse the file holding the
# table) can replay the registrations instead of silently demoting the function to private.
_address_taken_fid = []
# Calls through a function pointer (review SWE3-027; incremental/pointer_calls.py). A SLOT is
# where a function's address can be kept -- `f:<field usr>`, `v:<variable usr>` or
# `p:<function key>#<index>` for a parameter -- and a call through it reaches every function
# any store puts there:
#   _ptr_stores: (site rel_file, slot, "fn:<func_key>" | "slot:<slot>")
#   _ptr_calls:  (caller func_key, slot)
# build_metadata links them and writes the fid-level facts to model/pointer_calls.json, so a
# narrowed parse can link again with the stores of the files it does not re-parse.
_ptr_stores = set()
_ptr_calls = set()
# Virtual calls (review SWE3-028): (caller func_key, method named), only the calls that
# dispatch -- not `Base::f()`. build_metadata links each to the overrides below the method
# named; model/pointer_calls.json keeps them at fid level as `virtual`, for a narrowed parse.
_virtual_calls = set()
_pointer_calls_fid = {"stores": [], "calls": [], "edges": [], "virtual": []}
component_functions = defaultdict(list)
function_to_component = {}
global_access_reads = defaultdict(set)   # func_key -> set of var_id
global_access_writes = defaultdict(set)  # func_key -> set of var_id
# func_key -> set of (base variable, its struct type, field) that the body READS.
# SWE.4 needs it to tell which of a mocked callee's write-backs actually matter: a
# stub can fill in any field of the struct it is handed, but only the fields this
# function goes on to read can change its behaviour, and only those belong in Input.
# Reads only -- a field the function assigns to is an output, not test setup.
field_access_reads = defaultdict(set)
# func_key -> set of pointer/reference PARAMETER names the body writes through,
# either by dereference (`*out = x`) or by field (`w->id = x`). Both mean the same
# thing to SWE.4: this out-parameter is an output. The wiki asserts the whole
# parameter ("one entry per out-parameter written"), not individual fields, so no
# per-field breakdown is kept. Without this the only evidence would be the
# parameter's TYPE, which wrongly asserted "Successfully updated" for pointers a
# function merely reads or calls through.
param_writes = defaultdict(set)
# Direction (review SWE3-025, SWE3-UI-05): func_key -> the member variables of its OWN object
# the body writes (`m_x = 1`, `this->m_x++`, `m_tab[i] = 0`, `m_obj.f = 2`), as
# "Class::field"; another object's member (`other.m_x`, `p->m_x`) is not one.
member_writes = defaultdict(set)
# func_key -> {(callee key, dispatches)}: the methods it calls on its own object (`f()`,
# `this->f()`, `Base::f()`), the calls a member write travels up (Phase 2).
self_calls = defaultdict(set)
# A call that writes (S3-22, SWE3-UI-05): func_key -> {(callee key, callee name, argument
# index, target)} for every argument passed where the callee's declaration takes a non-const
# pointer or reference (`memset(&g_s, ..)`, `fill(m_tab)`, `setRef(g_a)`, `fill(pOut)`), and
# at index -1 the object a non-const method is called on (`m_list.clear()`).
# target: ("global", var_id) | ("member", "Class::field") | ("param", name). Whether the
# callee does write it is Phase 2's to decide: its body when the project has one, else this
# declaration -- the callee may be defined in a file this parse never sees.
call_arg_writes = defaultdict(set)
# The callee keys of those methods that are virtual: Phase 2 also asks the overrides a call
# reaches (the call graph spreads it to them).
virtual_callees = set()
# (func_key, local variable) -> what a local pointer or reference points at: a global or an
# own member (`T* p = &g_tab[i];`), so a write through it writes that (SWE3-UI-05 row 4).
_local_aliases = defaultdict(set)
# First non-trivial return expression per function (for its output name)
function_return_expr = {}

# Track already-processed function keys to avoid redundant visits from header includes
_visited_function_keys = set()
_visited_call_keys = set()  # for visit_calls
_visited_global_access_keys = set()  # for visit_global_access

# ---------------------------------------------------------------------------
# Comment extraction helpers
# ---------------------------------------------------------------------------

_source_cache: dict = {}


def _get_source_lines(file_path: str):
    """Return cached source lines (list of str) for file_path."""
    if file_path not in _source_cache:
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as _f:
                _source_cache[file_path] = _f.readlines()
        except (OSError, IOError):
            _source_cache[file_path] = []
    return _source_cache[file_path]


# ---------------------------------------------------------------------------
# Parse diagnostics — why a function did or did not reach model/functions.json
#
# Purely observational: counters are incremented during the walk and formatted
# into log lines once, at the end of main(). Nothing is logged per cursor — the
# file handler captures DEBUG on every run (see core.logging_setup), so a
# per-cursor log call would mean millions of formatted strings and disk writes.
# Samples are capped so a pathological project cannot flood the log either.
# ---------------------------------------------------------------------------

_DIAG_SAMPLE_CAP = 10

_diag_counts: dict = defaultdict(int)          # stage totals + drop-reason tallies
_diag_drop_samples: dict = defaultdict(list)   # reason -> ["rel/path.cpp:12 name", ...]
_diag_tu_failures: list = []                   # (rel_path, clang message)
_diag_tu_errors: list = []                     # (rel_path, n_errors, first message)
# Every header clang could not find, and how many TUs asked for it: the include folders a run is
# missing. A firmware built with another compiler (armclang) often has toolchain headers
# (stdio.h, ...) libclang cannot see; their names are what to add to clang.clangArgs.
_diag_missing_headers: dict = defaultdict(int)
_MISSING_HEADER_RE = re.compile(r"^'([^']+)' file not found")
_diag_tu_defs: dict = {}                       # rel_path -> definitions contributed
_diag_unrecorded: list = []                    # (rel_path, line, name) text-scan misses
_diag_decl_only: dict = {}                     # func_key -> "rel:line name", resolved at summary
# Calls Phase 1 could not link to any function (review SWE3-026): such a call draws no arrow
# and adds no caller, so a dynamic behaviour or an interface row can be missing with nothing
# said. (rel_path, line, call text, reason), each logged at the end; a call through a pointer
# is listed only when nothing is stored in it (`_ptr_call_sites`, checked in build_metadata).
_diag_unresolved_calls: list = []
_ptr_call_sites: dict = {}                     # (caller func_key, slot) -> (rel_path, line, text)
_UNRESOLVED_LIST_CAP = 200


def _rel_path(path: str) -> str:
    """Repo-relative, forward-slashed path for log output."""
    try:
        return os.path.relpath(path, MODULE_BASE_PATH).replace("\\", "/")
    except (ValueError, TypeError):
        return str(path).replace("\\", "/")


# Function-shaped cursor kinds that visit_definitions deliberately does NOT record.
# Resolved via getattr so a libclang build missing one of them cannot break import.
_DIAG_FUNCTIONISH_KINDS = {
    _k for _k in (
        getattr(cindex.CursorKind, "FUNCTION_TEMPLATE", None),
        getattr(cindex.CursorKind, "CONSTRUCTOR", None),
        getattr(cindex.CursorKind, "DESTRUCTOR", None),
        getattr(cindex.CursorKind, "CONVERSION_FUNCTION", None),
    ) if _k is not None
}

_diag_recorded_names: set = set()

# A function-definition-shaped line: qualifiers/return type, a name, a parameter
# list, then an optional `{`. Deliberately loose — this is a HINT generator, not a
# parser, so false positives are expected. The character class excludes "(" so the
# non-greedy prefix cannot run into the parameter list and backtrack.
_FUNC_DEF_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_ \t\*&:<>,]*?"
    r"\b([A-Za-z_][A-Za-z0-9_]*)\s*"
    r"\([^;()]*\)\s*(?:const\s*)?\{?\s*$"
)

# Control-flow keywords and the like, which match the shape but are not definitions.
_FUNC_DEF_SKIP = {
    "if", "for", "while", "switch", "catch", "return", "sizeof", "else", "do",
    "case", "new", "delete", "throw", "typedef", "using", "namespace", "defined",
}


def _scan_unrecorded_functions(rel_file: str, lines: list) -> None:
    """Text-level check for definitions libclang never reported.

    This is the only way to see a function sitting in an inactive #if branch: the
    preprocessor discards it, so no cursor is ever created and there is no rejection
    event to record. A plain text scan still sees it.

    Heuristic by design — regex over C++ yields false positives (macros, function
    pointer declarations, calls). The output is a bounded hint list for a human,
    labelled as such in the log, and is never an input to anything.
    """
    if len(_diag_unrecorded) >= _DIAG_SAMPLE_CAP:
        return
    for idx, raw in enumerate(lines, start=1):
        line = raw.strip()
        # Skip comments, preprocessor lines, and pathological lengths (a minified or
        # generated line is not worth the backtracking risk).
        if not line or len(line) > 300 or line.startswith(("//", "/*", "*", "#")):
            continue
        match = _FUNC_DEF_RE.match(line)
        if not match:
            continue
        name = match.group(1)
        if name in _FUNC_DEF_SKIP or name in _diag_recorded_names:
            continue
        _diag_unrecorded.append((rel_file, idx, name))
        if len(_diag_unrecorded) >= _DIAG_SAMPLE_CAP:
            return


_under_base_cache: dict = {}


def _under_project_base(file_path: str) -> bool:
    """True when the path sits under MODULE_BASE_PATH, whatever the component map says.

    Used only to scope drop diagnostics to the project. A function defined in a
    system header is out of scope rather than "missing", and counting those would
    bury the real signal. Cached for the same reason is_project_file is.
    """
    if not file_path:
        return False
    cached = _under_base_cache.get(file_path)
    if cached is None:
        try:
            abs_path = os.path.normcase(os.path.abspath(file_path))
            abs_base = os.path.normcase(os.path.abspath(MODULE_BASE_PATH))
            cached = abs_path.startswith(abs_base)
        except (OSError, ValueError, TypeError):
            cached = False
        _under_base_cache[file_path] = cached
    return cached


def _diag_drop(reason: str, cursor=None) -> None:
    """Record one rejected cursor: always a counter, a sample only up to the cap."""
    _diag_counts[reason] += 1
    samples = _diag_drop_samples[reason]
    if cursor is None or len(samples) >= _DIAG_SAMPLE_CAP:
        return
    try:
        loc = cursor.location
        samples.append(
            f"{_rel_path(loc.file.name)}:{loc.line} {cursor.spelling or '(anonymous)'}"
        )
    except Exception:
        pass


def _call_text(call) -> str:
    """The called expression as written, `g_inc->go` for `g_inc->go(1)`: the call's tokens
    up to its argument list."""
    try:
        toks = [t.spelling for t in call.get_tokens()]
    except Exception:
        return call.spelling or "?"
    out, depth = [], 0
    for t in toks:
        if t == "(" and depth == 0 and out:
            break                                  # the argument list starts here
        if t in ("(", "["):
            depth += 1
        elif t in (")", "]"):
            depth -= 1
        out.append(t)
    return "".join(out)[:80] or call.spelling or "?"


def _record_unresolved_call(call, reason: str) -> None:
    try:
        loc = call.location
        _diag_unresolved_calls.append((_rel_path(loc.file.name), loc.line, _call_text(call), reason))
    except Exception:
        pass


def _note_empty_pointer_calls() -> None:
    """A call through a pointer no parsed code stores a function in reaches nothing: list it
    with the unresolved calls. Full parse only -- a narrowed one cannot see the stores of the
    files it skips, so every such call would read as empty."""
    if _baseline_func_keys:
        return
    holds = slot_contents(_ptr_stores)
    defined = set(functions)
    for (_caller, slot), site in sorted(_ptr_call_sites.items()):
        if not (holds.get(slot, set()) & defined):
            _diag_unresolved_calls.append(site + ("a function pointer no parsed code stores a function in",))


def _log_unresolved_calls() -> None:
    """Every call that reaches no function, with file and line (review SWE3-026). The count
    and reasons as a WARNING, each call as INFO up to a cap, every one at DEBUG."""
    rows = sorted(set(_diag_unresolved_calls))
    if not rows:
        return
    by_reason = defaultdict(int)
    for *_x, reason in rows:
        by_reason[reason] += 1
    _log.warning("%d call(s) reach no function -- no arrow, no caller for them in the documents: %s",
                 len(rows), "; ".join(f"{n} {r}" for r, n in sorted(by_reason.items(), key=lambda kv: -kv[1])))
    for i, (rel, line, text, reason) in enumerate(rows):
        (_log.info if i < _UNRESOLVED_LIST_CAP else _log.debug)(
            "  call not linked: %s:%d %s -- %s", rel, line, text, reason)
    if len(rows) > _UNRESOLVED_LIST_CAP:
        _log.info("  ... and %d more (every one at DEBUG)", len(rows) - _UNRESOLVED_LIST_CAP)


def _log_parse_summary(n_funcs: int) -> None:
    """The end-of-Phase-1 block: what was seen, what was dropped, and why.

    Formatted from the in-memory counters above. Nothing here re-reads the log, and
    nothing here is an input to a later phase — Phases 2-4 read model/*.json only.
    """
    counts = _diag_counts
    _log.info(
        "parse summary: %d file(s) walked, %d project, %d TU(s) ok, %d failed, "
        "%d function(s) recorded",
        counts["files_walked"], counts["files_project"],
        counts["tus_ok"], counts["tus_failed"], n_funcs,
    )

    if _diag_tu_failures:
        _log.error("%d TU(s) failed to load:", len(_diag_tu_failures))
        for rel, msg in _diag_tu_failures[:_DIAG_SAMPLE_CAP]:
            _log.error("  %s: %s", rel, msg)

    if _diag_tu_errors:
        _log.warning(
            "%d TU(s) parsed WITH clang errors - definitions in them may be missing:",
            len(_diag_tu_errors),
        )
        # Noisiest first: the TU with the most errors is the likeliest culprit.
        for rel, n_err, first in sorted(_diag_tu_errors, key=lambda r: -r[1])[:_DIAG_SAMPLE_CAP]:
            _log.warning("  %s: %d error(s), first: %s", rel, n_err, first)
        if any("file not found" in (f or "").lower() for _, _, f in _diag_tu_errors):
            _log.warning("  Hint: missing include - check --include-path-layer / clang_include_paths.json")
    if _diag_missing_headers:
        # Every one, not a sample: the list is what to add an include folder for. A `case` on a
        # constant of such a header is kept (CFGBuilder); an `#ifdef` on its macro is not.
        named = sorted(_diag_missing_headers.items(), key=lambda kv: (-kv[1], kv[0]))
        _log.warning("%d header(s) not found -- add their folders (clang.clangArgs \"-isystem <dir>\", or "
                     "the core's compile_commands.json): %s", len(named),
                     ", ".join(f"{h} ({n} file{'s' if n != 1 else ''})" for h, n in named))
        if any("unknown type name" in (f or "").lower() for _, _, f in _diag_tu_errors):
            _log.warning("  Hint: undefined macro/typedef - check --macros / clang.clangArgs")

    _log_unresolved_calls()

    # A declaration whose definition never appeared anywhere in the parse is a real
    # reason for a function to be absent from functions.json. Declarations that DID get
    # a definition are silently dropped here -- they are the overwhelming majority and
    # counting them would bury this signal.
    never_defined = {k: v for k, v in _diag_decl_only.items() if k not in functions}
    if never_defined:
        _log.warning(
            "%d function(s) declared but never defined in the parse scope:",
            len(never_defined),
        )
        for desc in sorted(never_defined.values())[:_DIAG_SAMPLE_CAP]:
            _log.warning("  %s", desc)
    _log.debug(
        "declarations seen: %d, of which never defined: %d",
        len(_diag_decl_only), len(never_defined),
    )

    reasons = {k: v for k, v in counts.items() if k in _diag_drop_samples}
    if reasons:
        _log.info(
            "cursors not recorded: %s",
            ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())),
        )
        for reason in sorted(_diag_drop_samples):
            for sample in _diag_drop_samples[reason]:
                _log.debug("  not recorded (%s): %s", reason, sample)

    if _diag_unrecorded:
        _log.warning(
            "%d function-like definition(s) found in source text but NOT in the model "
            "(heuristic - may include false positives):",
            len(_diag_unrecorded),
        )
        for rel, line_no, name in _diag_unrecorded:
            _log.warning("  %s:%d %s - in source, never seen by clang", rel, line_no, name)
        _log.warning(
            "  Likely an inactive #if branch, an unparsed file, or a macro-shaped line."
        )


def _preceding_comment(cursor) -> str:
    """Return comment text on lines immediately above cursor (// or /* */ style)."""
    if not cursor.location.file:
        return ""
    lines = _get_source_lines(cursor.location.file.name)
    line_no = cursor.location.line  # 1-based
    collected: list = []
    i = line_no - 2  # 0-indexed line directly above
    while i >= 0:
        stripped = lines[i].strip()
        if stripped.startswith("//"):
            collected.insert(0, stripped.lstrip("/").strip())
            i -= 1
        elif stripped.endswith("*/"):
            # Block comment — walk back to find /*
            block: list = []
            while i >= 0:
                s = lines[i].strip()
                block.insert(0, s)
                if "/*" in s:
                    break
                i -= 1
            for bl in block:
                t = bl.lstrip("/*").rstrip("*/").strip("* \t")
                if t:
                    collected.insert(0, t)
            i -= 1
        elif stripped == "" or stripped.startswith("#"):
            break
        else:
            break
    return " ".join(collected)


def _inline_comment(cursor) -> str:
    """Return trailing // comment on the same line as cursor."""
    if not cursor.location.file:
        return ""
    lines = _get_source_lines(cursor.location.file.name)
    line_no = cursor.location.line  # 1-based
    if line_no < 1 or line_no > len(lines):
        return ""
    line = lines[line_no - 1]
    idx = line.find("//")
    if idx < 0:
        return ""
    return line[idx + 2:].strip()


# Keyed on the raw path. Anything that reassigns MODULE_BASE_PATH must clear this and
# _under_base_cache, or the cached verdicts go stale — the pipeline never does (set once
# at import), but tests that re-point the module at a temp tree do.
_project_file_cache: dict = {}


def is_project_file(file_path: str) -> bool:
    """Return True if this path should be treated as project source for parsing.

    Memoized. This is called once per cursor across every TU, but the set of
    distinct paths is small (project files plus system headers), so the
    abspath/normcase/relpath string work is paid once per path instead of once
    per cursor. Safe to cache because every input it reads —
    _EXCLUDE_NAME_PATTERNS, _FILE_COMPONENT_MAP, MODULE_BASE_PATH — is assigned
    once at import and never mutated.
    """
    cached = _project_file_cache.get(file_path)
    if cached is None:
        cached = _project_file_cache[file_path] = _compute_is_project_file(file_path)
    return cached


def _compute_is_project_file(file_path: str) -> bool:
    """Uncached body of is_project_file.

    Uses the flat _FILE_COMPONENT_MAP built from config + filesystem scan.
    A file is included iff it is under MODULE_BASE_PATH AND appears in the map.
    When the map is empty (no component config) every file under the base passes.
    """
    if not file_path:
        return False
    if _EXCLUDE_NAME_PATTERNS:
        _bn = os.path.basename(file_path).lower()
        if any(pat in _bn for pat in _EXCLUDE_NAME_PATTERNS):
            return False
    abs_path = os.path.normcase(os.path.abspath(file_path))
    abs_base = os.path.normcase(os.path.abspath(MODULE_BASE_PATH))
    if not abs_path.startswith(abs_base):
        return False
    if _FILE_COMPONENT_MAP:
        try:
            rel = os.path.relpath(abs_path, MODULE_BASE_PATH).replace("\\", "/").lower()
        except ValueError:
            return False
        return rel in _FILE_COMPONENT_MAP
    return True


def get_qualified_name(cursor):
    parts = []
    parent = cursor.semantic_parent
    while parent:
        if parent.kind in (cindex.CursorKind.NAMESPACE, cindex.CursorKind.CLASS_DECL, cindex.CursorKind.STRUCT_DECL):
            parts.insert(0, parent.spelling or "(anonymous)")
        parent = parent.semantic_parent
    parts.append(cursor.spelling)
    return "::".join(parts) if parts else cursor.spelling


_CLASS_PARENT_KINDS = (
    cindex.CursorKind.CLASS_DECL,
    cindex.CursorKind.STRUCT_DECL,
    cindex.CursorKind.CLASS_TEMPLATE,
    cindex.CursorKind.CLASS_TEMPLATE_PARTIAL_SPECIALIZATION,
)


def get_class_scope(cursor):
    """Enclosing class/struct chain, namespaces dropped (e.g. 'Outer::Inner', '' for free functions).

    Deliberately separate from get_qualified_name rather than derived from it: a
    qualifiedName string can't be split back into namespace vs class parts, and
    get_qualified_name must not change — make_function_key builds every fid from it,
    so touching it re-keys the whole model.

    CLASS_TEMPLATE is included here even though get_qualified_name omits it, so methods
    of template classes get a class too. Template arguments aren't in the spelling, so
    Foo<int>::run and Foo<char>::run both read 'Foo::run'; mangled names still keep them
    apart in the model.
    """
    parts = []
    parent = cursor.semantic_parent
    while parent:
        if parent.kind in _CLASS_PARENT_KINDS and parent.spelling:
            parts.insert(0, parent.spelling)
        parent = parent.semantic_parent
    return "::".join(parts)


def get_function_key(cursor):
    # Mangled disambiguates overloads; fallback to qualified@file:line for templates/extern C
    mangled = cursor.mangled_name
    if mangled:
        return mangled
    qualified = get_qualified_name(cursor)
    if cursor.location.file:
        return f"{qualified}@{cursor.location.file.name}:{cursor.location.line}"
    return qualified


def _get_type_key(cursor):
    if cursor.location.file and cursor.location.file.name:
        try:
            rel = os.path.relpath(cursor.location.file.name, MODULE_BASE_PATH).replace("\\", "/")
        except ValueError:
            rel = os.path.normpath(cursor.location.file.name).replace("\\", "/")
        return f"{rel}:{cursor.location.line}"
    return get_qualified_name(cursor)


_ELABORATED_RE = re.compile(r"^(?:struct|enum|union|class)\s+")

_SIGNED_INT_KINDS = {
    cindex.TypeKind.SCHAR, cindex.TypeKind.CHAR_S, cindex.TypeKind.SHORT,
    cindex.TypeKind.INT, cindex.TypeKind.LONG, cindex.TypeKind.LONGLONG,
    cindex.TypeKind.INT128,
}
_UNSIGNED_INT_KINDS = {
    cindex.TypeKind.UCHAR, cindex.TypeKind.CHAR_U, cindex.TypeKind.USHORT,
    cindex.TypeKind.UINT, cindex.TypeKind.ULONG, cindex.TypeKind.ULONGLONG,
    cindex.TypeKind.UINT128, cindex.TypeKind.CHAR16, cindex.TypeKind.CHAR32,
}


def _range_from_clang_type(ctype) -> str:
    """Data range computed from the type itself, rather than guessed from its name.

    `get_canonical()` walks the typedef chain down to the real builtin and
    `get_size()` reports its width **for the target being parsed** — so `long` is
    4 bytes on Windows and 8 on Linux, which the hardcoded PRIMITIVES table cannot
    express. Returns "NA" for anything that is not a builtin (structs, enums,
    pointers, floats); those are answered from their own dictionary entries.
    """
    if ctype is None:
        return "NA"
    try:
        canon = ctype.get_canonical()
        kind = canon.kind
        if kind == cindex.TypeKind.VOID:
            return "VOID"
        if kind == cindex.TypeKind.BOOL:
            return "0-1"
        if kind in _SIGNED_INT_KINDS or kind in _UNSIGNED_INT_KINDS:
            size = canon.get_size()
            if size and size > 0:
                bits = size * 8
                if kind in _UNSIGNED_INT_KINDS:
                    return f"0-0x{(1 << bits) - 1:X}"
                return f"-0x{1 << (bits - 1):X}-0x{(1 << (bits - 1)) - 1:X}"
    except Exception:
        pass
    return "NA"


def _register_builtin_range(ctype) -> None:
    """Record a builtin's target-correct range under its canonical name.

    Called for every parameter / return type / global / field encountered, so the
    dictionary answers for the builtins this project actually uses with a measured
    width instead of the portable guess in PRIMITIVES (which is seeded afterwards
    with setdefault, and so no longer overwrites this).

    Only the CANONICAL spelling is registered ("unsigned char", "long"). Registering
    the written spelling would let a parameter typed `UINT8` overwrite the UINT8
    *typedef* entry with a primitive one, losing the location the unit header table
    needs.
    """
    if ctype is None:
        return
    try:
        canon = ctype.get_canonical()
        name = (canon.spelling or "").strip()
    except Exception:
        return
    if not name:
        return
    rng = _range_from_clang_type(canon)
    if rng == "NA":
        return
    existing = data_dictionary.get(name)
    if existing is not None and existing.get("kind") != "primitive":
        return  # never shadow a project type that happens to share the name
    # layer None: a builtin's width is a property of the target, not of a layer, so
    # every layer may answer from it. This is the "global" tier of the lookup.
    data_dictionary[name] = {"kind": "primitive", "range": rng, "layer": None}


def _typedef_underlying(cursor) -> str:
    """What a `typedef` actually aliases.

    `cursor.type` on a TYPEDEF_DECL is the typedef type ITSELF, so its spelling is
    the alias's own name ("UINT8"), never what it points at — which left every
    typedef self-referential and its range "NA". `underlying_typedef_type` is the
    accessor that answers the question (`typedef unsigned char UINT8;` -> "unsigned
    char", `typedef int UNIT;` -> "int").

    Elaborated spellings ("enum Mode_t", "struct Widget_t") are reduced to the bare
    name so the result is usable as a dataDictionary key — that also keeps the
    typedef-of-anonymous-enum/struct forms self-referential, which is what the unit
    header table relies on to print the enumerator list.
    """
    underlying = ""
    try:
        u = cursor.underlying_typedef_type
        underlying = (u.spelling or "").strip() if u is not None else ""
    except Exception:
        underlying = ""
    if not underlying:
        underlying = (cursor.type.spelling or "").strip() if cursor.type else ""
    return _ELABORATED_RE.sub("", underlying).strip()


def _maybe_add_typedef_for_struct(name: str, qn: str, loc: dict, rel_file: str):
    """If this struct comes from a 'typedef struct { ... } Name;' pattern, add a typedef entry."""
    if not name or not rel_file or not loc:
        return
    # Heuristic: look a few lines around the struct location for 'typedef struct' ending with the name.
    try:
        abs_path = os.path.join(MODULE_BASE_PATH, rel_file)
        with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except (OSError, IOError):
        return
    line_no = int(loc.get("line", 0)) or 0
    if line_no < 1 or line_no > len(lines):
        return
    start = max(0, line_no - 10)
    end = min(len(lines), line_no + 10)
    typedef_line = None
    for idx in range(start, end):
        t = lines[idx].strip()
        if not t or t.startswith("//") or t.startswith("/*") or t.startswith("*"):
            continue
        if "typedef struct" in t or "typedef union" in t:
            typedef_line = idx + 1  # 1-based
            break
    if typedef_line is None:
        return
    key = f"typedef@{qn}:{rel_file}:{typedef_line}"
    if key in data_dictionary:
        return
    underlying = qn or name
    data_dictionary[key] = {
        "kind": "typedef",
        "name": name,
        "qualifiedName": qn,
        # Key already carries file+line, so it is unique across layers; the stamp is
        # what lets the lookup refuse it when resolving for a different layer.
        "layer": layer_for_rel_file(rel_file),
        "underlyingType": underlying or "(opaque)",
        # underlyingType is the type's OWN name here (the alias names the struct it
        # follows), so deriving a range from it would be reading a range out of a
        # type name: get_range_for_type("Size_t") matches its "size_t" substring rule
        # and stamps a 64-bit integer range on a {int width; int height;} struct.
        # The struct entry under `qn` carries the real answer; leave this one unknown.
        "range": "NA",
        "location": {"file": rel_file, "line": typedef_line},
    }


_RECORD_KIND = {
    cindex.CursorKind.STRUCT_DECL: "struct",
    cindex.CursorKind.CLASS_DECL: "class",
    cindex.CursorKind.UNION_DECL: "union",
}


def _nested_in_class(cursor):
    """Qualified name of the class or struct this type is declared INSIDE, else "".

    `qualifiedName` cannot answer it: it walks namespaces and classes alike, so `ns::Foo`
    and `Outer::Inner` come back the same shape. The unit header table needs the
    difference -- a type declared inside a class is already shown by the class's own
    declaration, so it must not also be listed on its own (client decision, 2026-09-23).
    """
    try:
        parent = cursor.semantic_parent
        if parent and parent.kind in _CLASS_PARENT_KINDS:
            return get_qualified_name(parent) or (parent.spelling or "(anonymous)")
    except Exception:
        pass
    return ""


def visit_type_definitions(cursor):
    if not cursor.location.file or not is_project_file(cursor.location.file.name):
        for child in cursor.get_children():
            visit_type_definitions(child)
        return

    rel_file = None
    try:
        rel_file = os.path.relpath(cursor.location.file.name, MODULE_BASE_PATH).replace("\\", "/")
    except ValueError:
        rel_file = cursor.location.file.name.replace("\\", "/")

    loc = {"file": rel_file, "line": cursor.location.line}
    # Which layer owns this declaration. Stamped on every entry so the lookup can
    # refuse another layer's answer (layers partition; they do not inherit).
    _layer = layer_for_rel_file(rel_file)

    # UNION_DECL joins struct/class here. It used to be handled nowhere, so a
    # `union U {...};` reached the data dictionary NEVER -- no entry, no range, no row in
    # any table at any access level -- while a `typedef union {...} U;` appeared through
    # its typedef. A union's members are FIELD_DECLs like a struct's, so the same branch
    # records it; only the `kind` differs. Client asked for it, 2026-09-23.
    if cursor.kind in (cindex.CursorKind.STRUCT_DECL, cindex.CursorKind.CLASS_DECL,
                       cindex.CursorKind.UNION_DECL):
        if cursor.spelling or cursor.is_definition():
            key = _get_type_key(cursor)
            fields = []
            for c in cursor.get_children():
                if c.kind == cindex.CursorKind.FIELD_DECL and c.spelling:
                    _register_builtin_range(c.type)
                    _field_range = _range_from_clang_type(c.type)
                    if _field_range == "NA":
                        _field_range = get_range_for_type(c.type.spelling if c.type else "")
                    field_entry = {
                        "name": c.spelling,
                        "type": c.type.spelling if c.type else "",
                        "range": _field_range,
                    }
                    cmt = _inline_comment(c)
                    if cmt:
                        field_entry["comment"] = cmt
                    fields.append(field_entry)
            name = cursor.spelling or "(anonymous)"
            qn = get_qualified_name(cursor) if cursor.spelling else f"(anonymous)@{key}"
            struct_entry: dict = {
                "kind": _RECORD_KIND.get(cursor.kind, "struct"),
                "name": name,
                "qualifiedName": qn,
                "fields": fields,
                "range": "NA",
                "location": loc,
            }
            cmt = _preceding_comment(cursor)
            if cmt:
                struct_entry["comment"] = cmt
            _nested = _nested_in_class(cursor)
            if _nested:
                struct_entry["nestedIn"] = _nested
            _dd_store(qn, struct_entry, _layer, loc)
            # NOTE: entity_hashes / _type_keys stay keyed by BARE qn even when the
            # dictionary entry above was layer-qualified. They must match edges.json
            # `typeUsers`, which visit_usage keys by the bare type name — impact_set
            # looks a changed hash key up there directly, so a `qn@Layer` hash key
            # would find no users and silently skip regenerating them. Making these
            # layer-aware means keying type_users by layer too; until then two layers
            # defining one type share a hash (last definition wins), so a narrowed
            # parse can miss a change in the loser. Tracked as backlog SH-5.
            # Incremental (M1.2): type hash keyed by qn; a definition wins over a forward decl.
            if cursor.is_definition() or qn not in entity_hashes:
                entity_hashes[qn] = hash_cursor(cursor, comment=struct_entry.get("comment", ""))
            _type_keys.add(qn)  # M1.2b: known project type (edges.json filter target)
            entity_files[qn] = rel_file  # M4.3: defining file for the narrowed-parse merge
            # Also add typedef entry when this struct participates in a 'typedef struct { ... } Name;' pattern.
            if cursor.kind == cindex.CursorKind.STRUCT_DECL and cursor.spelling:
                _maybe_add_typedef_for_struct(name, qn, loc, rel_file)

    elif cursor.kind == cindex.CursorKind.ENUM_DECL:
        key = _get_type_key(cursor)
        enumerators = []
        for child in cursor.get_children():
            if child.kind == cindex.CursorKind.ENUM_CONSTANT_DECL:
                val = child.enum_value if hasattr(child, "enum_value") else None
                enum_entry: dict = {"name": child.spelling, "value": val}
                cmt = _inline_comment(child)
                if cmt:
                    enum_entry["comment"] = cmt
                enumerators.append(enum_entry)
        name = cursor.spelling or "(anonymous)"
        qn = get_qualified_name(cursor) if cursor.spelling else f"(anonymous)@{key}"
        underlying = cursor.type.spelling if cursor.type else ""
        vals = [e["value"] for e in enumerators if e["value"] is not None]
        enum_range = f"{min(vals)}-{max(vals)}" if vals else "NA"
        enum_dict: dict = {
            "kind": "enum",
            "name": name,
            "qualifiedName": qn,
            "underlyingType": underlying,
            "enumerators": enumerators,
            "range": enum_range,
            "location": loc,
        }
        cmt = _preceding_comment(cursor)
        if cmt:
            enum_dict["comment"] = cmt
        _nested = _nested_in_class(cursor)
        if _nested:
            enum_dict["nestedIn"] = _nested
        _dd_store(qn, enum_dict, _layer, loc)
        # Incremental (M1.2): enum hash keyed by qn; a definition wins over a forward decl.
        if cursor.is_definition() or qn not in entity_hashes:
            entity_hashes[qn] = hash_cursor(cursor, comment=enum_dict.get("comment", ""))
        _type_keys.add(qn)  # M1.2b
        entity_files[qn] = rel_file  # M4.3

    # TYPE_ALIAS_DECL is C++11 `using T = int;`. Clang gives it its own kind, so it was
    # handled nowhere and the alias reached no table. It answers
    # underlying_typedef_type exactly as a TYPEDEF_DECL does, so it records as a typedef:
    # the two declare the same thing and a reader should not have to know which spelling
    # the source used.
    elif cursor.kind in (cindex.CursorKind.TYPEDEF_DECL, cindex.CursorKind.TYPE_ALIAS_DECL):
        if cursor.spelling:
            qn = get_qualified_name(cursor)
            underlying = _typedef_underlying(cursor)
            # If an enum already exists with the same name, keep it (enum has range),
            # but ALSO store the typedef as a separate entry (unique key) so it can appear in views.
            key = qn
            if qn in data_dictionary and data_dictionary[qn].get("kind") == "enum":
                key = f"typedef@{qn}:{rel_file}:{loc.get('line', '')}"
            # Range from the canonical type (exact, target-aware); the name table is
            # only consulted when libclang has no answer — e.g. a typedef of a struct.
            _td_range = _range_from_clang_type(cursor.underlying_typedef_type)
            if _td_range == "NA":
                _td_range = get_range_for_type(underlying or "")
            _register_builtin_range(cursor.underlying_typedef_type)
            typedef_dict: dict = {
                "kind": "typedef",
                "name": cursor.spelling,
                "qualifiedName": qn,
                "underlyingType": underlying or "(opaque)",
                "range": _td_range,
                "location": loc,
            }
            cmt = _preceding_comment(cursor)
            if cmt:
                typedef_dict["comment"] = cmt
            _nested = _nested_in_class(cursor)
            if _nested:
                typedef_dict["nestedIn"] = _nested
            if key == qn:
                _dd_store(qn, typedef_dict, _layer, loc)
            else:
                # Already disambiguated against a same-named enum — that key carries
                # file+line, so it cannot collide across layers.
                typedef_dict["layer"] = _layer
                data_dictionary[key] = typedef_dict
            # Incremental (M1.2): typedef hash keyed by qn; don't clobber a struct/enum
            # definition's hash that already owns this qn (e.g. typedef of a named enum).
            entity_hashes.setdefault(qn, hash_cursor(cursor, comment=typedef_dict.get("comment", "")))
            _type_keys.add(qn)  # M1.2b
            entity_files[qn] = rel_file  # M4.3

    for child in cursor.get_children():
        visit_type_definitions(child)


def _get_var_init_value(cursor):
    """Extract initializer value from VAR_DECL cursor. Returns string or None."""
    try:
        if cursor.kind != cindex.CursorKind.VAR_DECL:
            return None
        if not cursor.location.file:
            return None
        with open(cursor.location.file.name, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        line_num = cursor.location.line
        if line_num < 1 or line_num > len(lines):
            return None
        line = lines[line_num - 1]
        idx = line.find("=")
        if idx < 0:
            return None
        value = line[idx + 1:].strip().rstrip(";").strip()
        return value if value else None
    except (OSError, IOError):
        return None


def _extent_source_text(cursor):
    """Return source text covered by cursor.extent (multi-line safe)."""
    try:
        start = cursor.extent.start
        end = cursor.extent.end
        if not start.file or not end.file:
            return None
        path = start.file.name
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        sline, eline = start.line, end.line
        if sline < 1 or eline > len(lines) or sline > eline:
            return None
        if sline == eline:
            row = lines[sline - 1]
            a = max(0, start.column - 1)
            b = end.column - 1 if end.column else len(row)
            b = min(len(row), max(a, b))
            return row[a:b]
        parts = []
        parts.append(lines[sline - 1][max(0, start.column - 1) :])
        for ln in range(sline + 1, eline):
            parts.append(lines[ln - 1])
        last = lines[eline - 1]
        ec = end.column - 1 if end.column else len(last)
        parts.append(last[: max(0, ec)])
        return "".join(parts)
    except (OSError, IOError, TypeError, ValueError):
        return None


def _strip_implicit_cast(cursor):
    c = cursor
    while "IMPLICIT_CAST" in _cursor_kind_name(c):
        ch = list(c.get_children())
        if len(ch) != 1:
            break
        c = ch[0]
    return c


def _cursor_kind_name(cursor):
    try:
        return str(cursor.kind).split(".")[-1] if cursor.kind else ""
    except Exception:
        return ""


def _var_decl_init_args_cursors(cursor):
    """Sub-expressions that Clang attaches as the '(a,b)' part of a mis-parsed 'T name(a,b)'."""
    for ch in cursor.get_children():
        kn = _cursor_kind_name(ch)
        subs = list(ch.get_children())
        if kn == "PAREN_EXPR":
            return subs
        if kn == "CALL_EXPR":
            return subs
        if kn == "CXX_FUNCTIONAL_CAST_EXPR":
            return subs
        if kn == "CXX_PAREN_LIST_INIT_EXPR":
            return subs
        if kn == "CXX_CONSTRUCT_EXPR" or ("CONSTRUCT" in kn and "DESTRUCT" not in kn):
            return subs
    # e.g. UNIT _SOME_FUNCTION(VOID) -> TYPE_REF + UNEXPOSED_EXPR(DECL_REF_EXPR VOID)
    args = []
    for ch in cursor.get_children():
        kn = _cursor_kind_name(ch)
        if kn == "TYPE_REF":
            continue
        if kn == "UNEXPOSED_EXPR":
            for sub in ch.get_children():
                args.append(sub)
    return args


def _var_decl_init_args_are_only_decl_refs(cursor):
    """True when (a,b) style init uses only identifier references — typical mis-parse of param list."""
    args = _var_decl_init_args_cursors(cursor)
    if not args:
        return False
    for a in args:
        leaf = _strip_implicit_cast(a)
        if leaf.kind != cindex.CursorKind.DECL_REF_EXPR:
            return False
    return True


def _var_decl_should_record_as_function_not_global(cursor):
    """Clang may emit VAR_DECL for 'T name(id1)' when (id1) is read as ctor init, not parameters."""
    if cursor.kind != cindex.CursorKind.VAR_DECL:
        return False
    text = _extent_source_text(cursor)
    if not text or "=" in text:
        return False
    name = cursor.spelling
    if not name:
        return False
    if not re.search(r"\b" + re.escape(name) + r"\s*\(", text):
        return False
    return _var_decl_init_args_are_only_decl_refs(cursor)


# A call's callee is its FIRST child, but clang wraps it: CALL_EXPR -> UNEXPOSED_EXPR ->
# DECL_REF_EXPR. The "this is a callee, not an address-take" flag must therefore propagate
# THROUGH these wrapper kinds — stopping one level down would read every direct call as an
# address-take and turn the whole codebase public.
_CALLEE_WRAPPER_KINDS = (
    cindex.CursorKind.UNEXPOSED_EXPR,
    cindex.CursorKind.PAREN_EXPR,
)


def _walk_address_taken(cursor, on_hit, in_callee=False):
    """Call on_hit(func_key) for each project function whose ADDRESS is taken in this subtree.

    A bare function name used as a value (`{ fn1, fn2 }`, `&fn`, `p = fn`) is an
    address-take; the same name in callee position (`fn()`) is not.
    """
    kind = cursor.kind

    if kind == cindex.CursorKind.DECL_REF_EXPR:
        if not in_callee:
            try:
                ref = cursor.referenced
                if (ref is not None
                        and ref.kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD)
                        and ref.location.file
                        and is_project_file(ref.location.file.name)):
                    # Resolved cursors only — never the spelling-match fallback used for
                    # calls, or any identifier sharing a function's name would count.
                    on_hit(get_function_key(ref))
            except Exception:
                pass
        return

    children = list(cursor.get_children())
    if kind == cindex.CursorKind.CALL_EXPR and children:
        _walk_address_taken(children[0], on_hit, in_callee=True)
        for child in children[1:]:
            _walk_address_taken(child, on_hit, in_callee=False)
        return

    still_callee = in_callee and kind in _CALLEE_WRAPPER_KINDS
    for child in children:
        _walk_address_taken(child, on_hit, still_callee)


# --- calls through a function pointer (review SWE3-027) ---------------------------------
# What a slot is and how its calls are linked: incremental/pointer_calls.py. These helpers
# only READ the AST: which slot an expression names, which values it stores, where.

_ARRAY_TYPE_KINDS = tuple(getattr(cindex.TypeKind, n) for n in (
    "CONSTANTARRAY", "INCOMPLETEARRAY", "VARIABLEARRAY", "DEPENDENTSIZEDARRAY")
    if hasattr(cindex.TypeKind, n))
_FUNCTION_TYPE_KINDS = (cindex.TypeKind.FUNCTIONPROTO, cindex.TypeKind.FUNCTIONNOPROTO)
# Wrappers a function-pointer expression sits in: implicit conversions, parentheses, casts.
_PTR_WRAPPER_KINDS = tuple(getattr(cindex.CursorKind, n) for n in (
    "UNEXPOSED_EXPR", "PAREN_EXPR", "CSTYLE_CAST_EXPR", "CXX_STATIC_CAST_EXPR",
    "CXX_REINTERPRET_CAST_EXPR", "CXX_CONST_CAST_EXPR", "CXX_FUNCTIONAL_CAST_EXPR")
    if hasattr(cindex.CursorKind, n))
_FUNCTION_CURSOR_KINDS = (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD)


def _is_fn_ptr_type(t) -> bool:
    """A pointer to a function, or an array of them (`Fn tbl[]`, `const OpsFn g_ops[]`)."""
    try:
        t = t.get_canonical()
        while t.kind in _ARRAY_TYPE_KINDS:
            t = t.element_type.get_canonical()
        if t.kind == cindex.TypeKind.POINTER:
            t = t.get_pointee().get_canonical()
        return t.kind in _FUNCTION_TYPE_KINDS
    except Exception:
        return False


def _is_virtual(method):
    """A virtual method, declared so or overriding one (review SWE3-028)."""
    try:
        return method.is_virtual_method()
    except Exception:
        return False


def _names_its_class(call):
    """`Base::f()`, `this->Base::f()`, `o.Base::f()`: the call names the method's class, so it
    does not dispatch. Read from the callee's tokens: `::` just before the method's name. A
    call written through a macro reads as dispatching -- it then reaches more, never fewer."""
    try:
        callee = next(iter(call.get_children()), None)
        if callee is None:
            return False
        toks = [t.spelling for t in callee.get_tokens()]
        return len(toks) >= 2 and toks[-1] == call.spelling and toks[-2] == "::"
    except Exception:
        return False


def _strip_ptr_expr(cursor):
    """The expression under casts, parentheses, `*fp` and `&fn`."""
    for _ in range(32):
        kids = [k for k in cursor.get_children() if k.kind != cindex.CursorKind.TYPE_REF]
        if cursor.kind in _PTR_WRAPPER_KINDS and kids:
            cursor = kids[-1]
        elif cursor.kind == cindex.CursorKind.UNARY_OPERATOR and len(kids) == 1:
            cursor = kids[0]
        else:
            break
    return cursor


def _param_slot(parm):
    """`p:<function key>#<index>` for a function-pointer parameter, or None. By position, not
    by the parameter's own USR: that names the declaration it sits in, and a call site sees
    the header's declaration while the body uses the definition's."""
    fn = parm.semantic_parent
    if fn is None or fn.kind not in _FUNCTION_CURSOR_KINDS + (cindex.CursorKind.CONSTRUCTOR,):
        return None
    for i, arg in enumerate(fn.get_arguments()):
        if arg.spelling and arg.spelling == parm.spelling:
            return f"p:{get_function_key(fn)}#{i}"
    return None


def _ptr_slot(cursor):
    """The slot an expression names -- a field, variable or parameter holding a function
    pointer (`o->read`, `fp`, `table[i]`, `cb`) -- or None."""
    cursor = _strip_ptr_expr(cursor)
    if cursor.kind == cindex.CursorKind.ARRAY_SUBSCRIPT_EXPR:
        kids = list(cursor.get_children())
        return _ptr_slot(kids[0]) if kids else None
    if cursor.kind not in (cindex.CursorKind.MEMBER_REF_EXPR, cindex.CursorKind.DECL_REF_EXPR,
                           cindex.CursorKind.MEMBER_REF):
        return None
    ref = cursor.referenced
    if ref is None or not _is_fn_ptr_type(ref.type):
        return None
    if ref.kind == cindex.CursorKind.PARM_DECL:
        return _param_slot(ref)
    if ref.kind == cindex.CursorKind.VAR_DECL:
        return _var_slot(ref)
    if ref.kind == cindex.CursorKind.FIELD_DECL:
        usr = ref.get_usr()
        return ("f:" + usr) if usr else None
    return None


def _var_slot(var):
    """`v:<name>` for a variable. Outside a function by QUALIFIED NAME, not by USR, as the
    address-taken tables are matched: `extern const OpsFn g_opsTable[];` in the reading file
    and the `const` definition (internal in C++) carry two different USRs for one table. Two
    file-scope statics of one name then share a slot -- an error on the side of linking, like
    the global use rule's. A local variable keeps its USR, which names its function."""
    parent = var.semantic_parent
    if parent is not None and (parent.kind in (cindex.CursorKind.TRANSLATION_UNIT,
                                               cindex.CursorKind.NAMESPACE)
                               or parent.kind in _CLASS_PARENT_KINDS):
        name = get_qualified_name(var)
        return ("v:" + name) if name else None
    usr = var.get_usr()
    return ("v:" + usr) if usr else None


def _ptr_values(cursor):
    """What an expression puts into a slot: `fn:<key>` for a function, `slot:<slot>` for
    another slot's contents, both arms of a `?:`; [] for anything else (0, NULL, a call)."""
    cursor = _strip_ptr_expr(cursor)
    if cursor.kind == cindex.CursorKind.CONDITIONAL_OPERATOR:
        kids = list(cursor.get_children())
        return (_ptr_values(kids[1]) + _ptr_values(kids[2])) if len(kids) == 3 else []
    if cursor.kind == cindex.CursorKind.DECL_REF_EXPR:
        ref = cursor.referenced
        if ref is not None and ref.kind in _FUNCTION_CURSOR_KINDS:
            return [_PTR_FN + get_function_key(ref)]
    slot = _ptr_slot(cursor)
    return [_PTR_SLOT + slot] if slot else []


def _init_expr(cursor):
    """A VAR_DECL's initializer, or None: its last child that is an expression."""
    kids = [k for k in cursor.get_children() if k.kind.is_expression()]
    return kids[-1] if kids else None


def _store_init_list(t, init, slot, site, on_store):
    """Record what an initializer list stores. `t` is the type it initialises; `slot` is the
    slot its elements land in when they are function pointers (the array variable or field).
    A struct's elements go to its fields in order, or to the field a designator names
    (`{ .read = fn }`, which libclang shows as an UNEXPOSED_EXPR: MEMBER_REF, value)."""
    try:
        ct = t.get_canonical()
    except Exception:
        return
    kids = list(init.get_children())
    if ct.kind in _ARRAY_TYPE_KINDS:
        elem = ct.element_type
        for ch in kids:
            sub = list(ch.get_children())
            if ch.kind == cindex.CursorKind.UNEXPOSED_EXPR and len(sub) >= 2:
                ch = sub[-1]                               # `[2] = fn`
            if ch.kind == cindex.CursorKind.INIT_LIST_EXPR:
                _store_init_list(elem, ch, slot, site, on_store)
            elif slot and _is_fn_ptr_type(elem):
                for v in _ptr_values(ch):
                    on_store(site, slot, v)
        return
    if ct.kind != cindex.TypeKind.RECORD:
        return
    decl = ct.get_declaration()
    fields = [f for f in decl.get_children() if f.kind == cindex.CursorKind.FIELD_DECL]
    idx = 0
    for ch in kids:
        field, value = None, ch
        sub = list(ch.get_children())
        if (ch.kind == cindex.CursorKind.UNEXPOSED_EXPR and len(sub) >= 2
                and sub[0].kind == cindex.CursorKind.MEMBER_REF and sub[0].referenced is not None):
            named = sub[0].referenced.get_usr()
            idx = next((i for i, f in enumerate(fields) if f.get_usr() == named), len(fields))
            value = sub[-1]
        if idx >= len(fields):
            break
        field = fields[idx]
        idx += 1
        field_slot = ("f:" + field.get_usr()) if field.get_usr() else None
        if value.kind == cindex.CursorKind.INIT_LIST_EXPR:
            _store_init_list(field.type, value,
                             field_slot if _is_fn_ptr_type(field.type) else None, site, on_store)
        elif field_slot and _is_fn_ptr_type(field.type):
            for v in _ptr_values(value):
                on_store(site, field_slot, v)


def _walk_ptr_stores(cursor, site, on_store):
    """Call on_store(site, slot, value) for every function pointer this subtree stores:
    `slot = value`, a variable's initializer, and an argument passed for a function-pointer
    parameter (that parameter is the slot)."""
    kind = cursor.kind
    if kind == cindex.CursorKind.BINARY_OPERATOR:
        kids = list(cursor.get_children())
        if len(kids) >= 2:
            slot = _ptr_slot(kids[0])
            if slot and _is_assign_op(cursor) == (True, False):
                for v in _ptr_values(kids[1]):
                    on_store(site, slot, v)
    elif kind == cindex.CursorKind.VAR_DECL:
        init = _init_expr(cursor)
        if init is not None:
            var_slot = _var_slot(cursor) if _is_fn_ptr_type(cursor.type) else None
            if init.kind == cindex.CursorKind.INIT_LIST_EXPR:
                _store_init_list(cursor.type, init, var_slot, site, on_store)
            elif var_slot:
                for v in _ptr_values(init):
                    on_store(site, var_slot, v)
    elif kind == cindex.CursorKind.CALL_EXPR:
        callee = cursor.referenced
        if callee is not None and callee.kind in _FUNCTION_CURSOR_KINDS + (cindex.CursorKind.CONSTRUCTOR,):
            try:
                params = list(callee.get_arguments())
                args = list(cursor.get_arguments())
            except Exception:
                params, args = [], []
            for i, (arg, prm) in enumerate(zip(args, params)):
                if _is_fn_ptr_type(prm.type):
                    for v in _ptr_values(arg):
                        on_store(site, f"p:{get_function_key(callee)}#{i}", v)
    for child in cursor.get_children():
        _walk_ptr_stores(child, site, on_store)


def _ptr_call_slot(call):
    """The slot a CALL_EXPR calls through (`o->read(x)`, `fp(x)`, `table[i](x)`), or None."""
    kids = list(call.get_children())
    return _ptr_slot(kids[0]) if kids else None


def _rel_site(path):
    try:
        return os.path.relpath(path, MODULE_BASE_PATH).replace("\\", "/")
    except ValueError:
        return path.replace("\\", "/")


def _is_class_static_var(cursor) -> bool:
    """True for a `static` DATA MEMBER -- `static int s_count;` inside a class or struct.

    A non-static member is a FIELD_DECL, a different cursor kind, so the class-parent test
    alone identifies these: every VAR_DECL parented on a class IS a static data member.
    Deliberately NOT a storage_class check -- see _keep_class_static_cursor.
    """
    if cursor.kind != cindex.CursorKind.VAR_DECL:
        return False
    parent = cursor.semantic_parent
    return bool(parent and parent.kind in _CLASS_PARENT_KINDS)


def _keep_class_static_cursor(cursor) -> bool:
    """Which of a static member's cursors is the one to record.

    `static int Foo::s_count` reaches us TWICE: the in-class declaration and the
    out-of-line `int Foo::s_count = 0;`. Both must not be recorded -- globals_data is keyed
    by file:line, but the model key is `component|unit|qualifiedName` with no line, so a
    header/source pair sharing a stem collapses to ONE key and the second entry silently
    overwrites the first (and when the stems differ it becomes two interface rows in two
    units for one variable).

    Keep the definition: it owns the storage, sits in the defining unit and carries the
    initial value. When the TU has no definition -- an in-class initialised
    `static const int N = 5;`, or a header seen from a TU that is not the defining one --
    keep the declaration, or the variable would vanish entirely; the cross-TU pair that
    creates is collapsed later by _collapse_class_static_declarations.

    NOTE: never gate this on `storage_class == STATIC`. The DECLARATION reports STATIC and
    the DEFINITION reports NONE, so that test keeps exactly the wrong cursor.
    """
    if cursor.is_definition():
        return True
    try:
        return cursor.get_definition() is None
    except Exception:
        return True


_ACCESS_TO_VISIBILITY = {"PUBLIC": "public", "PROTECTED": "private", "PRIVATE": "private"}


def _function_visibility(cursor) -> str:
    """Visibility of a function: the source annotation, else -- for a METHOD -- the C++ access.

    Same precedence as _global_visibility: the annotation wins wherever it exists, so a
    marked declaration keeps saying what it says and no free function changes meaning. A
    free function has no access specifier, so it falls through to "default" and the
    call-graph rule decides, exactly as before.

    A method's access is a real reachability fact the text scan cannot see -- it matches the
    project's macros, not the `private:` label. Without this a `protected:` method with a
    caller in another file (a derived class, legally) was published as an interface row,
    which is what the review reported. C++ access is taken as clang reports it,
    including the implicit access of an unlabelled member, because private-by-default is
    just as binding on another unit as a written label.

    Read off the cursor being visited rather than its canonical declaration: clang reports
    the access on an out-of-line definition too (`int Foo::bar()` in the .cpp), so no
    resolution back to the in-class declaration is needed.
    """
    vis = _detect_visibility(cursor.location.file.name, cursor.location.line)
    if vis != _UNMARKED:
        return vis
    try:
        parent = cursor.semantic_parent
        if not parent or parent.kind not in _CLASS_PARENT_KINDS:
            return _as_recorded(_UNMARKED)
        return _as_recorded(_ACCESS_TO_VISIBILITY.get(cursor.access_specifier.name, _UNMARKED))
    except Exception:
        return _as_recorded(_UNMARKED)


def _global_visibility(cursor) -> str:
    """Visibility of a global: the source PRIVATE/PUBLIC/PROTECTED annotation, else -- for a
    static data member only -- the C++ access specifier.

    The annotation wins wherever it exists, so an explicitly marked declaration keeps saying
    what it says and no file-scope global changes meaning. C++ access is a real visibility
    fact the text scan cannot see (it matches the project's macros, not the `private:`
    label): a private static member is unreachable from any other unit, so it must not be
    published as an interface.
    """
    vis = _detect_visibility(cursor.location.file.name, cursor.location.line)
    if vis != _UNMARKED or not _is_class_static_var(cursor):
        return _as_recorded(vis)
    try:
        return _as_recorded(_ACCESS_TO_VISIBILITY.get(cursor.access_specifier.name, _UNMARKED))
    except Exception:
        return _as_recorded(_UNMARKED)


def visit_definitions(cursor):
    is_function = cursor.kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD)
    # A static data member is shared, program-lifetime storage under a class's name, and any
    # unit holding the header can reach `Foo::s_count` -- the same thing that makes a
    # file-scope global an interface. Clang parents it on the CLASS, so the
    # TRANSLATION_UNIT/NAMESPACE test dropped it three ways at once: out of the variable
    # list, out of the read/write sets behind the In/Out direction, and out of every SWE.4
    # precondition. C++ `private` members are still recorded here -- the direction and the
    # test specs need them; the interface TABLE is what filters them, on `visibility`.
    is_global_var = (
        cursor.kind == cindex.CursorKind.VAR_DECL
        and cursor.location.file
        and is_project_file(cursor.location.file.name)
        and cursor.semantic_parent
        and (
            cursor.semantic_parent.kind in (cindex.CursorKind.TRANSLATION_UNIT, cindex.CursorKind.NAMESPACE)
            or (_is_class_static_var(cursor) and _keep_class_static_cursor(cursor))
        )
    )

    if is_function and cursor.is_definition() and cursor.location.file and is_project_file(cursor.location.file.name):
        func_key = get_function_key(cursor)

        # Skip if already visited (from header included in another translation unit)
        if func_key in _visited_function_keys:
            # Normally benign — the same definition seen through a second TU, and the
            # first one is already recorded. Counted because it is NOT benign when two
            # genuinely different functions collide on one key: the second is lost, and
            # this tally is the only place that would show it.
            _diag_drop("dedup-hit", cursor)
            for child in cursor.get_children():
                visit_definitions(child)
            return

        # Mark as visited
        _visited_function_keys.add(func_key)
        # In-body address-takes (`pFunc = &helper;`). Walked here rather than in visit_calls
        # so the whole address-taken rule lives in one place and the call visitor's hot loop
        # is untouched; _visited_function_keys already makes this once-per-function.
        _walk_address_taken(
            cursor, lambda target, _t=func_key: _address_taken_in_body.add((_t, target))
        )
        # Function pointers this body stores (`o->read = fn`, `register(fn)`), for the calls
        # through them (SWE3-027). Once per function, like the address-takes above.
        _walk_ptr_stores(cursor, _rel_site(cursor.location.file.name),
                         lambda s, sl, v: _ptr_stores.add((s, sl, v)))
        # Record virtual override -> base relations for the D7 virtual-dispatch
        # over-approximation (build_metadata spreads caller edges across the family).
        # Queried via the C API on the canonical decl (out-of-line defs report none).
        if cursor.kind == cindex.CursorKind.CXX_METHOD and _clang_overridden is not None:
            try:
                for _base in _clang_overridden(cursor):
                    _bkey = get_function_key(_base)
                    if _bkey:
                        _override_pairs.append((func_key, _bkey))
            except Exception:
                pass
        func_id = f"{cursor.location.file.name}:{cursor.location.line}"
        component_name = get_component_name(cursor.location.file.name)
        params = []
        try:
            for arg in cursor.get_arguments():
                # Seed the dictionary with this builtin's measured range, so the view's
                # name lookup resolves it exactly (see _register_builtin_range).
                _register_builtin_range(arg.type)
                params.append({"name": arg.spelling or "", "type": arg.type.spelling if arg.type else ""})
        except Exception:
            pass
        try:
            _register_builtin_range(cursor.result_type)
        except Exception:
            pass

        end_line = cursor.location.line
        try:
            if cursor.extent.end.file and cursor.extent.end.file.name == cursor.location.file.name:
                end_line = cursor.extent.end.line
        except Exception:
            pass

        fk = get_function_key(cursor)
        entry = {
            "functionId": func_id,
            "functionName": cursor.spelling,
            "qualifiedName": get_qualified_name(cursor),
            "className": get_class_scope(cursor),
            "mangledName": cursor.mangled_name or "",
            "componentName": component_name,
            "parameters": params,
            "returnType": cursor.result_type.spelling if cursor.result_type else "",
            "endLine": end_line,
            "visibility": _function_visibility(cursor),
            "description": _preceding_comment(cursor),
        }
        # A return written as a typedef of void returns no value: `typedef void VOID;` is
        # spelled `VOID`, and only its canonical type says void (S3-23; SWE3-UI-05 rule 2,
        # SWE3-FD-03). Recorded only where the spelling hides it; a written `void` says so.
        # `#define VOID void` needs no flag: libclang spells that return `void`.
        try:
            _rt = cursor.result_type
            if (_rt is not None and _rt.get_canonical().kind == cindex.TypeKind.VOID
                    and (_rt.spelling or "").strip() != "void"):
                entry["returnsVoid"] = True
        except Exception:
            pass
        # Incremental (M1.2): token hash of the body + doc comment, for output reuse.
        entry["_sourceHash"] = hash_cursor(cursor, comment=entry["description"])
        if cursor.is_definition():
            functions[fk] = entry
            if fk not in function_to_component:
                component_functions[component_name].append(fk)
                function_to_component[fk] = component_name
        elif fk not in functions:
            # Forward declaration only (e.g. "VOID _f(VOID);" with no body in this TU)
            entry["declarationOnly"] = True
            functions[fk] = entry
            component_functions[component_name].append(fk)
            function_to_component[fk] = component_name

    elif is_global_var and cursor.spelling and cursor.location.file:
        # File-scope initializer tables: `static const fp_t table[] = { fn1, fn2 };`.
        # Nothing calls fn1 by name, but the table publishes it — so membership alone makes
        # it public, regardless of which file the table is in. Which entry `table[i]()`
        # reaches is statically unknowable, so the call is linked to every entry
        # (SWE3-027, `_walk_ptr_stores` below).
        # _get_var_init_value only slices ONE declaration line, so a multi-line table is
        # invisible to it — the AST walk is what actually sees these.
        try:
            _rel_init = os.path.relpath(cursor.location.file.name, MODULE_BASE_PATH).replace("\\", "/")
        except ValueError:
            _rel_init = cursor.location.file.name.replace("\\", "/")
        # Keep the table's NAME too: the units that read the table are its real consumers,
        # and in the canonical case the table sits in the SAME unit as the function it
        # publishes — where the registering unit alone is filtered out as self. Matched by
        # qualified name, not var id, so an `extern` redeclaration in the consuming file
        # (its own cursor, its own var id) still resolves to the same table.
        _tbl_qn = get_qualified_name(cursor)
        _walk_address_taken(
            cursor,
            lambda target, _f=_rel_init, _n=_tbl_qn: _address_taken_at_file_scope[target].add((_f, _n)),
        )
        # The same initializer as stores: `g_opsTable[i](a, b)` then reaches every entry.
        _walk_ptr_stores(cursor, _rel_init, lambda s, sl, v: _ptr_stores.add((s, sl, v)))
        if _var_decl_should_record_as_function_not_global(cursor):
            func_id = f"{cursor.location.file.name}:{cursor.location.line}"
            component_name = get_component_name(cursor.location.file.name)
            params = []
            for a in _var_decl_init_args_cursors(cursor):
                leaf = _strip_implicit_cast(a)
                if leaf.kind == cindex.CursorKind.DECL_REF_EXPR and leaf.referenced:
                    ref = leaf.referenced
                    params.append({
                        "name": ref.spelling or "",
                        "type": ref.type.spelling if ref.type else "",
                    })
                else:
                    params.append({"name": "", "type": leaf.type.spelling if leaf.type else ""})
            end_line = cursor.location.line
            try:
                if cursor.extent.end.file and cursor.extent.end.file.name == cursor.location.file.name:
                    end_line = cursor.extent.end.line
            except Exception:
                pass
            fk = get_function_key(cursor)
            functions[fk] = {
                "functionId": func_id,
                "functionName": cursor.spelling,
                "qualifiedName": get_qualified_name(cursor),
                "mangledName": "",
                "componentName": component_name,
                "parameters": params,
                "returnType": cursor.type.spelling if cursor.type else "",
                "endLine": end_line,
                "syntheticFromVarDecl": True,
                "visibility": _as_recorded(_detect_visibility(cursor.location.file.name, cursor.location.line)),
                "_sourceHash": hash_cursor(cursor),
            }
            component_functions[component_name].append(fk)
            function_to_component[fk] = component_name
        else:
            var_id = f"{cursor.location.file.name}:{cursor.location.line}"
            value_str = _get_var_init_value(cursor)
            _register_builtin_range(cursor.type)
            globals_data[var_id] = {
                "variableId": var_id,
                "variableName": cursor.spelling,
                "qualifiedName": get_qualified_name(cursor),
                "className": get_class_scope(cursor),
                "componentName": get_component_name(cursor.location.file.name),
                "type": cursor.type.spelling if cursor.type else "",
                "visibility": _global_visibility(cursor),
                "_sourceHash": hash_cursor(cursor),
            }
            # Definition or mere declaration. `extern int g_x;` is a promise that the
            # storage exists somewhere else; the unit holding it owns nothing and must not
            # publish it as its interface. Recorded for EVERY global, not just class
            # statics: the same question decides which cursor survives the key collapse
            # below and which units may publish the variable.
            globals_data[var_id]["isDefinition"] = bool(cursor.is_definition())
            if _is_class_static_var(cursor):
                # Read by _collapse_class_static_declarations only; stripped from the model
                # entry below, which is built field by field.
                globals_data[var_id]["_classStatic"] = True
            if value_str:
                globals_data[var_id]["value"] = value_str

    elif cursor.location.file and _under_project_base(cursor.location.file.name):
        # Nothing above recorded this cursor. When it is function-shaped, record WHY:
        # this is the trail for "my function is missing from model/functions.json".
        # Deliberately last in the chain so it cannot intercept a cursor either
        # branch above would have taken. Counters only — no logging per cursor.
        if is_function:
            if not cursor.is_definition():
                # Collected, NOT counted as a drop yet. Almost every declaration here is
                # benign — the definition lives in a .cpp parsed later in the same run —
                # so only after the full walk can we tell which declarations never got
                # one. _log_parse_summary resolves that against `functions`.
                try:
                    _diag_decl_only.setdefault(
                        get_function_key(cursor),
                        f"{_rel_path(cursor.location.file.name)}:{cursor.location.line} "
                        f"{cursor.spelling or '(anonymous)'}",
                    )
                except Exception:
                    pass
            else:
                # A definition under the project base that is_project_file() still
                # rejected — excludeNamePatterns, or absent from the component map.
                _diag_drop("not-project-file", cursor)
        elif cursor.kind in _DIAG_FUNCTIONISH_KINDS:
            _diag_drop(f"kind={cursor.kind.name}", cursor)

    for child in cursor.get_children():
        visit_definitions(child)


# Assignment-like operators: LHS is written. Compound (+= etc) = both read and write.
_ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="}


# The operator of an expression, as libclang names it (clang_getCursorBinaryOperatorKind,
# clang_getCursorUnaryOperatorKind; libclang 17 on). The tokens cannot be trusted for it inside
# a macro: those of `SET_FLAG(g_x)` are the macro's own text and what follows it, so the `=` of
# `#define SET_FLAG(x) ((x) = 1)` and the `++` of `((x)++)` were never found (S3-21). An older
# libclang has no answer, and the tokens stay the fallback.
_UNARY_OPS = {1: "x++", 2: "x--", 3: "++x", 4: "--x", 5: "&", 6: "*"}
_unary_kind_fn = None
_op_kind_warned = False


def _warn_no_op_kind():
    global _op_kind_warned
    if not _op_kind_warned:
        _op_kind_warned = True
        _log.warning("this libclang does not name operators (older than 17): an operator "
                     "inside a macro is read from its tokens and may be missed")


def _binary_op(cursor):
    """"Assign", "AddAssign", "Add", ... for a BINARY_OPERATOR; None when libclang cannot tell."""
    try:
        name = cursor.binary_operator.name
    except Exception:
        _warn_no_op_kind()
        return None
    return None if not name or name == "Invalid" else name


def _unary_op(cursor):
    """"&", "*", "x++", "++x", "x--", "--x" for a UNARY_OPERATOR, "" for another one
    (`-x`, `!x`); None when libclang cannot tell."""
    global _unary_kind_fn
    if _unary_kind_fn is None:
        try:
            fn = cindex.conf.lib.clang_getCursorUnaryOperatorKind
            fn.argtypes = [cindex.Cursor]
            fn.restype = ctypes.c_int
            _unary_kind_fn = fn
        except Exception:
            _unary_kind_fn = False
    if not _unary_kind_fn:
        _warn_no_op_kind()
        return None
    try:
        kind = int(_unary_kind_fn(cursor))
    except Exception:
        return None
    return _UNARY_OPS.get(kind, "") if kind else None


def _unary_is(cursor, sign):
    """True for the UNARY_OPERATOR `&x` (sign "&") or `*x` (sign "*")."""
    op = _unary_op(cursor)
    if op is not None:
        return op == sign
    try:
        return next(iter(cursor.get_tokens())).spelling == sign
    except Exception:
        return False


def _is_assign_op(cursor):
    """(is_write, is_compound) for a BINARY_OPERATOR.

    The operator is located as the first token past the end of the LHS child, NOT
    as `tokens[1]`. A multi-token LHS is the common case in real code and the fixed
    index silently missed every one of them:

        g_count  = 5;   tokens [g_count, =, 5]     -> tokens[1] == "="   detected
        w->id    = id;  tokens [w, ->, id, =, id]  -> tokens[1] == "->"  MISSED
        g_a[i]   = 5;   tokens [g_a, [, i, ], =, 5]                      MISSED

    A missed assignment is not merely lost: the walker then descends with
    `is_write=False`, so the target is recorded as a READ. That corrupts
    `writesGlobalIds` and the In/Out `direction` derived from it.
    """
    if cursor.kind != cindex.CursorKind.BINARY_OPERATOR:
        return False, False
    op = _binary_op(cursor)
    if op is not None:
        if op == "Assign":
            return True, False
        return (True, True) if op.endswith("Assign") else (False, False)
    try:
        children = list(cursor.get_children())
        if len(children) < 2:
            return False, False
        lhs_end = children[0].extent.end.offset
        op_tokens = [t.spelling for t in cursor.get_tokens()
                     if t.extent.start.offset >= lhs_end]
        if not op_tokens:
            return False, False
        op = op_tokens[0]
        if op == "=":
            return True, False      # pure write
        if op in _ASSIGN_OPS:
            return True, True       # compound = both read and write
        # Tokenized apart, e.g. `+` `=` -> `+=`
        if len(op_tokens) >= 2 and (op + op_tokens[1]) in _ASSIGN_OPS:
            return True, True
    except Exception:
        pass
    return False, False


def _is_inc_dec_op(cursor):
    """True for `++x` / `x++` / `--x` / `x--`.

    Both ends are tested because the operator sits on the side the FORM puts it:

        ++g   tokens [++, g]   -> tokens[0]
        g++   tokens [g, ++]   -> tokens[-1]

    Testing only tokens[0] matched the prefix form alone, so every POSTFIX bump of a
    global was missed -- and a missed write is not merely lost: the walker descends with
    is_write=False and records the target as a READ, which flips the In/Out direction of
    any void function whose whole job is `g_counter++`. Same class of bug, and the same
    fix, as the token-index one _is_assign_op documents.
    """
    if cursor.kind != cindex.CursorKind.UNARY_OPERATOR:
        return False
    op = _unary_op(cursor)
    if op is not None:
        return op in ("x++", "x--", "++x", "--x")
    try:
        tokens = [t.spelling for t in cursor.get_tokens()]
        if tokens:
            return tokens[0] in ("++", "--") or tokens[-1] in ("++", "--")
    except Exception:
        pass
    return False


def _member_base(cursor):
    """(variable name, struct type) a MEMBER_REF_EXPR is reached through.

    Returns ("", "") when the base is not a plain variable — a call result
    (`getSlot()->f`) has no name the test can set up, so it is not an input.
    The type is stripped of `*`, `&` and `const` so `MapEntry *` matches the
    `MapEntry` the data dictionary is keyed by.
    """
    children = list(cursor.get_children())
    if not children:
        return ("", "")
    base = children[0]
    # Unwrap the UNEXPOSED_EXPR / paren / cast layers clang puts over the reference.
    while base.kind != cindex.CursorKind.DECL_REF_EXPR:
        kids = list(base.get_children())
        if not kids:
            return ("", "")
        base = kids[0]
    ref = base.referenced
    if not ref or ref.kind not in (cindex.CursorKind.VAR_DECL,
                                   cindex.CursorKind.PARM_DECL):
        return ("", "")
    t = (ref.type.spelling if ref.type else "") or ""
    for token in ("const", "volatile", "struct", "*", "&"):
        t = t.replace(token, " ")
    return (ref.spelling or "", " ".join(t.split()))


def visit_global_access(cursor, current_key=None, is_write=False, is_compound=False):
    """Track global variable reads/writes per function for In/Out direction."""
    kind = cursor.kind

    if kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD):
        if cursor.is_definition() and cursor.location.file and is_project_file(cursor.location.file.name):
            func_key = get_function_key(cursor)
            outer_key = current_key
            if func_key in _visited_global_access_keys:
                return
            _visited_global_access_keys.add(func_key)
            for child in cursor.get_children():
                visit_global_access(child, func_key, False, False)
            # Propagate inner writes to outer function so outer becomes "In"
            if outer_key:
                for v in global_access_writes.get(func_key, set()):
                    global_access_writes[outer_key].add(v)
            return
        is_write = False
        is_compound = False
    elif kind == cindex.CursorKind.BINARY_OPERATOR:
        pure_write, compound = _is_assign_op(cursor)
        if pure_write or compound:
            children = list(cursor.get_children())
            if len(children) >= 2:
                _note_object_write(children[0], current_key)
                if pure_write:
                    _note_pointer_set(children[0], children[1], current_key)
                visit_global_access(children[0], current_key, is_write=True, is_compound=compound)
                visit_global_access(children[1], current_key, is_write=False, is_compound=False)
            return
    elif kind == cindex.CursorKind.COMPOUND_ASSIGNMENT_OPERATOR:
        # +=, -=, etc: LHS is both read and write
        children = list(cursor.get_children())
        if len(children) >= 2:
            _note_object_write(children[0], current_key)
            visit_global_access(children[0], current_key, is_write=True, is_compound=True)
            visit_global_access(children[1], current_key, is_write=False, is_compound=False)
        return
    elif kind == cindex.CursorKind.UNARY_OPERATOR:
        if _is_inc_dec_op(cursor):
            for child in cursor.get_children():
                _note_object_write(child, current_key)
                visit_global_access(child, current_key, is_write=True, is_compound=False)
            return
    elif kind == cindex.CursorKind.VAR_DECL and current_key:
        # A local pointer or reference set from a global or an own member; its initializer
        # is still walked below.
        _note_local_alias(cursor, current_key)
    elif kind == cindex.CursorKind.CALL_EXPR and current_key:
        if _is_assignment_call(cursor):
            # `m_info = info;` on a class type is a call of its operator= (S3-21): the left
            # side is written as by a plain `=`, the right side is read.
            kids = list(cursor.get_children())
            _note_object_write(kids[0], current_key)
            visit_global_access(kids[0], current_key, is_write=True, is_compound=False)
            for child in kids[1:]:
                visit_global_access(child, current_key, False, False)
            return
        # A call that writes (S3-22); the object and the arguments are still walked below,
        # as the reads they are as well.
        _note_call_writes(cursor, current_key)
    elif kind == cindex.CursorKind.RETURN_STMT and current_key:
        # Capture first return expression as text (e.g. 'release_status')
        if current_key not in function_return_expr:
            try:
                tokens = [t.spelling for t in cursor.get_tokens()]
                expr = " ".join(t for t in tokens if t not in ("return", ";")).strip()
                if expr:
                    function_return_expr[current_key] = expr
            except Exception:
                pass
    elif kind == cindex.CursorKind.MEMBER_REF_EXPR and current_key:
        ref = cursor.referenced
        if ref and ref.kind == cindex.CursorKind.VAR_DECL:
            # A STATIC data member named through an object: `this->s_x`, `obj.s_x`,
            # `p->s_x`. The same storage as `Foo::s_x`, which arrives as a DECL_REF_EXPR;
            # this spelling arrives here instead, and was dropped -- a void function whose
            # only job is `this->s_x++` read out as "accesses no globals".
            _record_global_use(ref, current_key, is_write, is_compound)
            # The object only picks the class: the member does not live inside it, so it
            # is neither read nor written (`p->s_x = 1` is no write through p). Anything
            # the object expression itself uses (the `g_i` of `arr[g_i].s_x`) is walked.
            for child in cursor.get_children():
                if not _names_an_object(child):
                    visit_global_access(child, current_key, False, False)
            return
        # `e.lba` / `p->ppn`. `op.apply()` is also a MEMBER_REF_EXPR, so only a
        # FIELD_DECL referent counts -- a method is not data the test can set up.
        # A compound assign (`s->n += 1`) reads the field as well as writing it.
        if ref and ref.kind == cindex.CursorKind.FIELD_DECL \
                and (not is_write or is_compound):
            field = cursor.spelling or ""
            base_var, base_type = _member_base(cursor)
            if field and base_var and base_type:
                field_access_reads[current_key].add((base_var, base_type, field))
        # Keep walking: the base may itself contain reads (`a[i].f`, `g_t.f`), and a
        # write must reach the base so the global behind `g_t.f = x` is recorded.
        for child in cursor.get_children():
            visit_global_access(child, current_key, is_write, is_compound)
        return
    elif kind == cindex.CursorKind.DECL_REF_EXPR and current_key:
        ref = cursor.referenced
        # A parameter written through (`*out = x`, `w->id = x`) is recorded where the write
        # is, by _note_object_write: it sees the whole left side, so it can tell `p->a = 1`
        # from `p = p->next`, which moves the local copy only, and it reads the type itself,
        # not its spelling -- `P_Node p` is a pointer too (SWE3-UI-05).
        if ref and ref.kind == cindex.CursorKind.VAR_DECL:
            _record_global_use(ref, current_key, is_write, is_compound)
        return

    for child in cursor.get_children():
        visit_global_access(child, current_key, is_write, is_compound)


def _is_assignment_call(call):
    """True for `a = b` on a class-typed object, which libclang shows as a call of the class's
    `operator=` with the left side as its first child (S3-21). Not `a.operator=(b)`, written as
    a method call."""
    ref = call.referenced
    if ref is None or ref.kind != cindex.CursorKind.CXX_METHOD or ref.spelling != "operator=":
        return False
    kids = list(call.get_children())
    if len(kids) < 2:
        return False
    first = _unwrapped(kids[0])
    return not (first.kind == cindex.CursorKind.MEMBER_REF_EXPR and first.referenced == ref)


def _record_global_use(ref, current_key, is_write, is_compound):
    """Record one read or write of the variable `ref`, if it is one of the globals.

    The one gate for both spellings of a variable -- a DECL_REF_EXPR (`g_x`, `Foo::s_x`, a
    bare `s_x` inside the class) and a MEMBER_REF_EXPR (`obj.s_x`) -- so the two cannot
    disagree about which variables count or which entry a use lands on.
    """
    var_id = _global_var_id(ref)
    if var_id:
        if is_write:
            global_access_writes[current_key].add(var_id)
            if is_compound:
                global_access_reads[current_key].add(var_id)
        else:
            global_access_reads[current_key].add(var_id)


def _global_var_id(ref):
    """The id `ref` has among the globals, or None when it is not one of them."""
    par = ref.semantic_parent
    # Same widening as the is_global_var gate, and it has to be the same or the
    # variable is recorded while every read and write of it is dropped -- which
    # leaves `Foo::s_count++` reading as "accesses no globals".
    # `referenced` resolves to the DEFINITION when the TU has one and to the
    # declaration otherwise, which is exactly the cursor _keep_class_static_cursor
    # recorded, so var_id lines up without further canonicalisation here.
    if par and (par.kind in (cindex.CursorKind.TRANSLATION_UNIT, cindex.CursorKind.NAMESPACE)
                or par.kind in _CLASS_PARENT_KINDS):
        if ref.location.file and is_project_file(ref.location.file.name):
            var_id = f"{ref.location.file.name}:{ref.location.line}"
            if var_id in globals_data:
                return var_id
    return None


def _names_an_object(cursor):
    """True when `cursor` only NAMES an object -- `obj`, `p`, `this` -- under the implicit
    conversions and parentheses clang wraps it in."""
    while cursor.kind in (cindex.CursorKind.UNEXPOSED_EXPR, cindex.CursorKind.PAREN_EXPR):
        kids = list(cursor.get_children())
        if len(kids) != 1:
            return False
        cursor = kids[0]
    return cursor.kind in (cindex.CursorKind.DECL_REF_EXPR, cindex.CursorKind.CXX_THIS_EXPR)


# The wrappers an lvalue sits under: implicit conversions, parentheses, casts.
_LVALUE_WRAPPERS = (
    cindex.CursorKind.UNEXPOSED_EXPR, cindex.CursorKind.PAREN_EXPR,
    cindex.CursorKind.CSTYLE_CAST_EXPR, cindex.CursorKind.CXX_STATIC_CAST_EXPR,
    cindex.CursorKind.CXX_REINTERPRET_CAST_EXPR, cindex.CursorKind.CXX_CONST_CAST_EXPR,
)


def _expr_kids(cursor):
    """The expression children: a qualifier (`Base::` -> TYPE_REF) is not one."""
    return [k for k in cursor.get_children() if k.kind.is_expression()]


def _unwrapped(cursor):
    while cursor.kind in _LVALUE_WRAPPERS:
        kids = _expr_kids(cursor)
        if len(kids) != 1:
            break
        cursor = kids[0]
    return cursor


def _is_pointer_expr(cursor):
    """True when indexing or `->` on `cursor` goes through a pointer: an array that decays to
    one (`m_tab[i]`) is the object itself."""
    inner = _unwrapped(cursor)
    try:
        return inner.type.get_canonical().kind == cindex.TypeKind.POINTER
    except Exception:
        return False


def _is_array_expr(cursor):
    try:
        return _unwrapped(cursor).type.get_canonical().kind in (cindex.TypeKind.CONSTANTARRAY,
                                                                cindex.TypeKind.INCOMPLETEARRAY)
    except Exception:
        return False


def _is_own_object(cursor):
    """The object of a member expression is the method's own: `m_x` (no object written),
    `this->m_x`, `Base::m_x`."""
    kids = _expr_kids(cursor)
    return not kids or (len(kids) == 1 and _unwrapped(kids[0]).kind == cindex.CursorKind.CXX_THIS_EXPR)


def _lvalue_root(cursor):
    """The variable a write lands in, through `.`, `->`, `[]`, `*`, `*(p + i)` and `*p++`:
    ("member", field) for a member of the method's own object, ("global", var) for a global or
    a static member, ("local", var, through_pointer) for a local variable, ("param", var,
    through_pointer) for a parameter; None for anything else."""
    through = False
    for _ in range(64):
        cursor = _unwrapped(cursor)
        kind = cursor.kind
        ref = cursor.referenced
        if kind == cindex.CursorKind.MEMBER_REF_EXPR:
            if ref is not None and ref.kind == cindex.CursorKind.VAR_DECL:
                return ("global", ref)
            if ref is None or ref.kind != cindex.CursorKind.FIELD_DECL:
                return None
            if _is_own_object(cursor):
                return ("member", ref)
            base = _expr_kids(cursor)[0]
            through = through or _is_pointer_expr(base)
            cursor = base
        elif kind == cindex.CursorKind.ARRAY_SUBSCRIPT_EXPR:
            kids = _expr_kids(cursor)
            if not kids:
                return None
            through = through or _is_pointer_expr(kids[0])
            cursor = kids[0]
        elif kind == cindex.CursorKind.UNARY_OPERATOR:
            kids = _expr_kids(cursor)
            if len(kids) != 1:
                return None
            if _unary_is(cursor, "*"):
                through = True
            elif not (through and _is_inc_dec_op(cursor)):
                return None                 # `*p++ = x` steps p and writes where it points
            cursor = kids[0]
        elif kind == cindex.CursorKind.BINARY_OPERATOR and through:
            # `*(p + i) = x`: the write lands where the pointer (or the array) points.
            cursor = _pointer_operand(cursor)
            if cursor is None:
                return None
        elif kind == cindex.CursorKind.DECL_REF_EXPR:
            if ref is not None and ref.kind == cindex.CursorKind.PARM_DECL:
                return ("param", ref, through)
            if ref is None or ref.kind != cindex.CursorKind.VAR_DECL:
                return None
            par = ref.semantic_parent
            if par and (par.kind in (cindex.CursorKind.TRANSLATION_UNIT, cindex.CursorKind.NAMESPACE)
                        or par.kind in _CLASS_PARENT_KINDS):
                return ("global", ref)
            return ("local", ref, through)
        else:
            return None
    return None


def _pointer_operand(binop):
    """The one pointer or array operand of `p + i`, `i + p`, `p - i`: the pointer moved along
    its array still points into the same object. None when not exactly one operand is one
    (`q - p` is a distance, `i + j` no pointer at all)."""
    kids = [k for k in _expr_kids(binop) if _is_pointer_expr(k) or _is_array_expr(k)]
    return kids[0] if len(kids) == 1 else None


def _local_id(var):
    return (var.spelling, var.location.line, var.location.column)


def _is_reference(var):
    try:
        return var.type.get_canonical().kind in (cindex.TypeKind.LVALUEREFERENCE,
                                                 cindex.TypeKind.RVALUEREFERENCE)
    except Exception:
        return False


def _record_member_write(field, current_key):
    par = field.semantic_parent
    member_writes[current_key].add(f"{par.spelling if par else ''}::{field.spelling}")


def _reaches_caller(var, through):
    """A write to the parameter `var` lands in the caller's object: made through its pointer
    (`p->a`, `*p`, `p[i]`), or to a reference. `p = p->next` moves the local copy only, and
    so does any write to a parameter passed by value."""
    return through or _is_reference(var)


def _note_object_write(lhs, current_key):
    """A write to a member of the method's own object, to what a pointer or reference
    parameter points at, or one through a local pointer or reference to any of these or to a
    global (SWE3-UI-05). A global written by name is recorded by visit_global_access itself."""
    if not current_key:
        return
    _note_root_write(_lvalue_root(lhs), current_key)


def _note_root_write(root, current_key):
    """Record a write to the object `root` (an `_lvalue_root` answer). A global written by
    name is recorded by visit_global_access itself, which walks the left side."""
    if not root:
        return
    if root[0] == "member":
        _record_member_write(root[1], current_key)
    elif root[0] == "param":
        if _reaches_caller(root[1], root[2]):
            param_writes[current_key].add(root[1].spelling)
    elif root[0] == "local":
        var, through = root[1], root[2]
        # `p = q` moves the pointer; only `*p`, `p->a`, `p[i]` write what it points at. A
        # reference cannot be moved, so `r = x` writes its target.
        if not (through or _is_reference(var)):
            return
        for target in _local_aliases.get((current_key, _local_id(var)), ()):
            if target[0] == "member":
                _record_member_write(target[1], current_key)
            elif target[0] == "param":
                param_writes[current_key].add(target[1].spelling)
            else:
                _record_global_use(target[1], current_key, True, False)


def _object_root(obj):
    """The `_lvalue_root` of the object a method is called on: `p->reset()` reaches what `p`
    points at, as `p->a = 1` does; `obj.reset()` the object itself."""
    root = _lvalue_root(obj)
    if root and root[0] in ("param", "local") and _is_pointer_expr(obj):
        root = (root[0], root[1], True)
    return root


def _writable_param(ptype):
    """"pointer" or "reference" when a parameter of this type lets the callee write the
    caller's object -- a pointer or an lvalue reference to non-const data (`void *` too); None
    for a value, a pointer or reference to const, and a function pointer."""
    try:
        t = ptype.get_canonical()
        if t.kind == cindex.TypeKind.POINTER:
            mode = "pointer"
        elif t.kind == cindex.TypeKind.LVALUEREFERENCE:
            mode = "reference"
        else:
            return None
        pointee = t.get_pointee().get_canonical()
        if pointee.is_const_qualified() or pointee.kind in (cindex.TypeKind.FUNCTIONPROTO,
                                                            cindex.TypeKind.FUNCTIONNOPROTO):
            return None
        return mode
    except Exception:
        return None


def _note_call_writes(call, current_key):
    """A call that writes is a write (S3-22, SWE3-UI-05): what a call MAY write, recorded in
    call_arg_writes for Phase 2 to decide (`model_deriver._resolve_call_writes`).

    An argument passed where the declaration takes a non-const pointer or reference -- `&x`,
    an array, `x` to a `T&`, a pointer parameter or a local pointer passed on -- at its index:
    the callee's body decides, or this declaration when the project has no body for it
    (`memset`, a library). The object a non-const method is called on -- the member
    `m_list.clear()`, the global `g_obj.reset()`, what a parameter or local pointer points at
    (`pNode->reset()`) -- at index -1: the method's body decides, by whether it writes a member
    of its own object; a const method only reads, and is not recorded. A call on its own
    object (`f()`, `this->f()`) is neither: self_calls follows that one. An operator called
    on an object (`m_obj += x`, `m_tab[i]`) is not either: `operator[]` is not const on a read.
    """
    ref = call.referenced
    if ref is None or ref.kind not in (cindex.CursorKind.FUNCTION_DECL,
                                       cindex.CursorKind.CXX_METHOD):
        return
    name = ref.spelling or ""
    if name.startswith("operator"):
        return
    callee_key = get_function_key(ref)
    if ref.kind == cindex.CursorKind.CXX_METHOD and not ref.is_static_method() \
            and not ref.is_const_method():
        callee = next(iter(call.get_children()), None)
        callee = _unwrapped(callee) if callee is not None else None
        if callee is not None and callee.kind == cindex.CursorKind.MEMBER_REF_EXPR \
                and not _is_own_object(callee):
            if ref.is_virtual_method():
                virtual_callees.add(callee_key)
            for target in _object_targets(_expr_kids(callee)[0], current_key):
                _add_call_write(current_key, callee_key, name, -1, target)
    try:
        ptypes = list(ref.type.argument_types())
    except Exception:
        return                      # no prototype: nothing says what a parameter is
    for index, (arg, ptype) in enumerate(zip(call.get_arguments(), ptypes)):
        mode = _writable_param(ptype)
        if not mode:
            continue
        for target in _points_at(arg, mode == "reference", current_key):
            _add_call_write(current_key, callee_key, name, index, target)


def _object_targets(obj, current_key):
    """What a method called on `obj` would write, as `_points_at` answers it: the member,
    global or parameter object itself, or what a local pointer or reference points at. A local
    object, or a parameter passed by value, is the function's own copy: nothing."""
    root = _object_root(obj)
    if not root:
        return set()
    if root[0] in ("member", "global"):
        return {(root[0], root[1])}
    if root[0] == "param":
        return {("param", root[1])} if _reaches_caller(root[1], root[2]) else set()
    var, through = root[1], root[2]
    if not (through or _is_reference(var)):
        return set()
    return set(_local_aliases.get((current_key, _local_id(var)), ()))


def _add_call_write(current_key, callee_key, name, index, target):
    """Record that the call may write `target` (a `_points_at` answer) through the argument
    at `index` (-1: the object the method is called on)."""
    if target[0] == "member":
        par = target[1].semantic_parent
        target = ("member", f"{par.spelling if par else ''}::{target[1].spelling}")
    elif target[0] == "param":
        target = ("param", target[1].spelling)
    else:
        var_id = _global_var_id(target[1])
        if not var_id:
            return
        target = ("global", var_id)
    call_arg_writes[current_key].add((callee_key, name, index, target))


def _alias_target(var, init, current_key):
    """What the local `var` points at when set from `init`: the root of `&x`, of an array
    that decays (`int* q = m_tab;`), of the variable a reference binds to, what another
    local pointer points at (`q = p`), or what a pointer parameter points at (`q = pNode`).
    A pointer a function returns is not followed."""
    return _points_at(init, _is_reference(var), current_key)


def _points_at(init, by_reference, current_key):
    """What a pointer or reference set from `init` points at (see _alias_target): a local
    variable's initializer, or an argument passed to a pointer or reference parameter.
    A pointer moved along an array points into the same object: `p = g.a + i`,
    `p = &g.a[0] + i`, `q = p + 1` (S3-31)."""
    init = _unwrapped(init)
    while not by_reference and init.kind == cindex.CursorKind.BINARY_OPERATOR \
            and _is_pointer_expr(init):
        moved = _pointer_operand(init)
        if moved is None:
            break
        init = _unwrapped(moved)
    kids = _expr_kids(init)
    if by_reference:
        root = _lvalue_root(init)
    elif init.kind == cindex.CursorKind.UNARY_OPERATOR and len(kids) == 1 and _unary_is(init, "&"):
        root = _lvalue_root(kids[0])
    else:
        root = _lvalue_root(init)
        if root and root[0] == "param":
            # A copy of the pointer itself; `q = pNode->next` points at another object.
            return {("param", root[1])} if not root[2] and _is_pointer_expr(init) else set()
        try:
            decays = init.type.get_canonical().kind in (cindex.TypeKind.CONSTANTARRAY,
                                                        cindex.TypeKind.INCOMPLETEARRAY)
        except Exception:
            decays = False
        # `T* p = m_ptr;` points where m_ptr points, not at m_ptr: only an array, or a copy
        # of another local pointer, says where p points.
        if root and root[0] != "local" and not decays:
            return set()
    if not root:
        return set()
    if root[0] == "param":
        # `T* q = &pNode->a;`, `T& r = *pNode;`, `T& r = ref`: the caller's object. `&n` of a
        # parameter passed by value is the local copy.
        return {("param", root[1])} if _reaches_caller(root[1], root[2]) else set()
    if root[0] == "local":
        return set(_local_aliases.get((current_key, _local_id(root[1])), ()))
    return {root}


def _note_local_alias(var, current_key):
    try:
        kind = var.type.get_canonical().kind
    except Exception:
        return
    if kind not in (cindex.TypeKind.POINTER, cindex.TypeKind.LVALUEREFERENCE,
                    cindex.TypeKind.RVALUEREFERENCE):
        return
    kids = _expr_kids(var)
    if not kids:
        return
    targets = _alias_target(var, kids[-1], current_key)
    if targets:
        _local_aliases[(current_key, _local_id(var))] |= targets


def _note_pointer_set(lhs, rhs, current_key):
    """`p = &g_tab[i];` points the local pointer `p` at `g_tab` from here on."""
    if not current_key:
        return
    root = _lvalue_root(lhs)
    if not root or root[0] != "local" or root[2]:
        return
    var = root[1]
    try:
        if var.type.get_canonical().kind != cindex.TypeKind.POINTER:
            return
    except Exception:
        return
    targets = _alias_target(var, rhs, current_key)
    if targets:
        _local_aliases[(current_key, _local_id(var))] |= targets


def _called_on_this(call):
    """`f()`, `this->f()`, `Base::f()` inside a method: a call on its own object."""
    callee = next(iter(call.get_children()), None)
    if callee is None:
        return False
    callee = _unwrapped(callee)
    return callee.kind == cindex.CursorKind.MEMBER_REF_EXPR and _is_own_object(callee)


def visit_calls(cursor, current_key=None):
    if cursor.kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD):
        if cursor.is_definition() and cursor.location.file and is_project_file(cursor.location.file.name):
            func_key = get_function_key(cursor)
            # Skip if already visited (from header included in another translation unit)
            if func_key in _visited_call_keys:
                for child in cursor.get_children():
                    visit_calls(child, current_key)
                return
            # Mark as visited
            _visited_call_keys.add(func_key)
            current_key = func_key
    elif cursor.kind == cindex.CursorKind.CALL_EXPR and current_key:
        called_key = None
        _ref = cursor.referenced
        # A method called on its own object: the member variables it writes are its
        # caller's too (SWE3-UI-05). A virtual one may run an override below it.
        if _ref is not None and _ref.kind == cindex.CursorKind.CXX_METHOD \
                and not _ref.is_static_method() and _called_on_this(cursor):
            _self_key = get_function_key(_ref)
            if _self_key:
                self_calls[current_key].add(
                    (_self_key, _is_virtual(_ref) and not _names_its_class(cursor)))
        # A call through a function pointer names a field, a variable or a parameter, not a
        # function (`o->read(x)`, `table[i](x)`, `cb(x)`). It is recorded against that slot and
        # linked in build_metadata to what the slot holds -- and never matched by NAME below:
        # a field `read` used to link the call to the first function anywhere called `read`.
        if _ref is None or _ref.kind in (cindex.CursorKind.FIELD_DECL, cindex.CursorKind.VAR_DECL,
                                         cindex.CursorKind.PARM_DECL):
            _slot = _ptr_call_slot(cursor)
            if _slot:
                _ptr_calls.add((current_key, _slot))
                if (current_key, _slot) not in _ptr_call_sites:
                    try:
                        _ptr_call_sites[(current_key, _slot)] = (
                            _rel_path(cursor.location.file.name), cursor.location.line,
                            _call_text(cursor))
                    except Exception:
                        pass
            elif _ref is not None:
                _record_unresolved_call(cursor, "a call through a field or variable that is "
                                                "not a function pointer")
            if _ref is not None or _slot:
                for child in cursor.get_children():
                    visit_calls(child, current_key)
                return
        # A virtual call (review SWE3-028) reaches the method it names and the overrides below
        # it, linked in build_metadata -- never a function found by NAME below, which picked
        # the first `read` anywhere when the method named was pure virtual. A call naming the
        # class (`Base::f()`) does not dispatch: it is not recorded, so it reaches that one.
        if _ref is not None and _ref.kind == cindex.CursorKind.CXX_METHOD and _is_virtual(_ref):
            _named = get_function_key(_ref)
            if _named:
                if not _names_its_class(cursor):
                    _virtual_calls.add((current_key, _named))
                if _named in functions or _named in _baseline_func_keys:
                    if _named not in call_graph[current_key]:
                        call_graph[current_key].append(_named)
                    if current_key not in reverse_call_graph[_named]:
                        reverse_call_graph[_named].append(current_key)
            for child in cursor.get_children():
                visit_calls(child, current_key)
            return
        if cursor.referenced:
            called_key = get_function_key(cursor.referenced)
            # M4.4 narrowed parse: a callee defined in an UN-parsed file isn't in `functions`;
            # accept it if the baseline knows it (so cross-TU call edges survive). For a full
            # parse `_baseline_func_keys` is empty, so this is unchanged.
            if called_key not in functions and called_key not in _baseline_func_keys:
                called_key = None
        if not called_key:
            for k in functions:
                if functions[k]["functionName"] == cursor.spelling:
                    called_key = k
                    break
        if not called_key and _ref is None:
            # Nothing names a function: typically a type or a declaration the parse cannot
            # see -- `e->run()` on a class that is only declared, whose header was not reached.
            _callee = _strip_ptr_expr(next(iter(cursor.get_children()), cursor))
            _record_unresolved_call(
                cursor, "a member call on a class the parse cannot see"
                if _callee.kind in (cindex.CursorKind.MEMBER_REF_EXPR, cindex.CursorKind.MEMBER_REF)
                else "a callee the parse cannot see")
        if called_key and (called_key in functions or called_key in _baseline_func_keys):
            # Use list to preserve insertion order, but avoid duplicates
            if called_key not in call_graph[current_key]:
                call_graph[current_key].append(called_key)
            if current_key not in reverse_call_graph[called_key]:
                reverse_call_graph[called_key].append(current_key)

    for child in cursor.get_children():
        visit_calls(child, current_key)


def _project_type_qn(t):
    """Given a clang Type, return the qualified name of the underlying *project*
    type declaration (struct/class/enum/typedef), stripping pointer/reference/array
    layers; or None if it isn't a named project type. Used to build typeUsers."""
    if t is None:
        return None
    try:
        for _ in range(10):  # peel pointer/ref/array layers to reach the named type
            k = t.kind
            if k == cindex.TypeKind.POINTER:
                t = t.get_pointee()
            elif k in (cindex.TypeKind.LVALUEREFERENCE, cindex.TypeKind.RVALUEREFERENCE):
                t = t.get_pointee()
            elif k in (cindex.TypeKind.CONSTANTARRAY, cindex.TypeKind.INCOMPLETEARRAY,
                       cindex.TypeKind.VARIABLEARRAY, cindex.TypeKind.DEPENDENTSIZEDARRAY):
                t = t.get_array_element_type()
            else:
                break
        decl = t.get_declaration()
        if decl and decl.kind in (cindex.CursorKind.STRUCT_DECL, cindex.CursorKind.CLASS_DECL,
                                  cindex.CursorKind.ENUM_DECL, cindex.CursorKind.TYPEDEF_DECL):
            if decl.location.file and is_project_file(decl.location.file.name):
                return get_qualified_name(decl)
    except Exception:
        return None
    return None


def _record_type_use(t, func_key):
    qn = _project_type_qn(t)
    if qn:
        type_users[qn].add(func_key)


def visit_usage(cursor, current_key=None):
    """Collect per-function TYPE usage (AST) + identifier tokens (for MACRO usage).
    Mirrors visit_calls: threads current_key for the enclosing function so usage is
    attributed to it. Macro matching is done later (in main) once #defines are known."""
    k = cursor.kind
    if k in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD):
        if cursor.is_definition() and cursor.location.file and is_project_file(cursor.location.file.name):
            fkey = get_function_key(cursor)
            if fkey in _visited_usage_keys:
                for child in cursor.get_children():
                    visit_usage(child, current_key)
                return
            _visited_usage_keys.add(fkey)
            current_key = fkey
            # Signature types (return + parameters).
            _record_type_use(cursor.result_type, current_key)
            try:
                for arg in cursor.get_arguments():
                    _record_type_use(arg.type, current_key)
            except Exception:
                pass
            # Identifier tokens over the function extent, for later macro-name matching.
            try:
                function_tokens[fkey] = {
                    t.spelling for t in cursor.get_tokens()
                    if t.kind == cindex.TokenKind.IDENTIFIER
                }
            except Exception:
                function_tokens[fkey] = set()
    elif current_key:
        if k == cindex.CursorKind.TYPE_REF:
            _record_type_use(cursor.type, current_key)
        elif k == cindex.CursorKind.VAR_DECL:
            _record_type_use(cursor.type, current_key)

    for child in cursor.get_children():
        visit_usage(child, current_key)


def _capture_tu_includes(tu, path):
    """M4.0: record this TU's in-repo transitive include closure (doc 04 §11.2).
    Best-effort — must never break parsing if libclang has no inclusion info."""
    try:
        inc_paths = []
        for fi in tu.get_includes():
            inc = getattr(fi, "include", None)
            name = getattr(inc, "name", None)
            if name:
                inc_paths.append(name)
        src_rel = to_repo_relative(path, MODULE_BASE_PATH)
        if src_rel is not None:
            tu_includes[src_rel] = build_closure(path, inc_paths, MODULE_BASE_PATH)
    except Exception as e:  # pragma: no cover - defensive
        print(f"include-closure capture failed for {path}: {e}")


def _collect_macro_defs(tu_cursor):
    """Record the source line(s) of each macro libclang's preprocessor actually
    defined — i.e. the *active* #if/#else branch only (inactive branches are not
    compiled, so they never appear here). _scan_defines uses this to drop
    inactive-branch #define duplicates. Project files only; built-in/system
    macros (location.file is None or non-project) are ignored."""
    for cur in tu_cursor.get_children():
        if cur.kind != cindex.CursorKind.MACRO_DEFINITION:
            continue
        f = cur.location.file
        if f is None or not is_project_file(f.name):
            continue
        try:
            rel = os.path.relpath(f.name, MODULE_BASE_PATH).replace("\\", "/")
        except ValueError:
            rel = f.name.replace("\\", "/")
        _active_macro_lines.setdefault((cur.spelling, rel), set()).add(cur.location.line)


def _record_tu_diagnostics(tu, rel: str) -> int:
    """Count clang's own complaints about a TU that loaded. Returns the error count.

    A TU can parse "successfully" and still be full of errors: one missing include
    makes clang recover and hand back a partial AST, so definitions vanish with no
    failure reported anywhere. Phase 1 discarded these entirely before, which is why
    a missing function had no trail. Reporting them never changes what gets recorded.
    """
    try:
        errors = [d for d in tu.diagnostics if d.severity >= cindex.Diagnostic.Error]
    except Exception:
        return 0
    if not errors:
        return 0
    _diag_counts["tus_with_errors"] += 1
    try:
        first = errors[0].spelling
    except Exception:
        first = "(unavailable)"
    _diag_tu_errors.append((rel, len(errors), first))
    for header in {m.group(1) for m in (_MISSING_HEADER_RE.match(_spelling(d)) for d in errors) if m}:
        _diag_missing_headers[header] += 1
    return len(errors)


def _spelling(diagnostic) -> str:
    try:
        return diagnostic.spelling or ""
    except Exception:
        return ""


# Where Phase 1's time goes, one log line at its end: waiting for libclang's parse vs the AST walks
# (docs/design/PIPELINE_SPEED_PLAN.md) -- a large wait is what parse-ahead can win back.
_PHASE_T = {"wait": 0.0, "walk1": 0.0, "walk2": 0.0}
import time as _time


def _parsed(path, tu=None, err=None):
    """The TU a worker parsed ahead (core.tu_prefetch), its error raised here so the caller's
    `except` handles it as before -- or, with neither, a parse now on this thread."""
    if err is not None:
        raise err
    if tu is not None:
        return tu
    return index.parse(path, args=clang_args_for(path), options=_TU_PARSE_OPTIONS)


def _parse_ahead(source_files, stage):
    """`(path, tu, err)` for each file in order, parsed ahead on worker threads, each parse with
    an index lent to it alone (one libclang index must not be used by two threads at once). The arguments are
    worked out here, on this thread, before any worker starts."""
    workers = _PARSE["workers"]
    if workers <= 1:
        # One file at a time: parse_file parses it itself, on the parser's own index, with its
        # arguments worked out then (`_parsed` with no TU) -- develop's way exactly.
        return ((p, None, None) for p in source_files)
    args = {p: clang_args_for(p) for p in source_files}
    # a native crash in libclang on a worker thread prints every thread's stack; best-effort
    # (a stderr without a file descriptor cannot take it), and only when threads parse
    import faulthandler
    try:
        if not faulthandler.is_enabled():
            faulthandler.enable(all_threads=True)
    except (RuntimeError, ValueError, OSError, AttributeError):
        pass
    return _prefetch(source_files,
                     lambda idx, p: idx.parse(p, args=args[p], options=_TU_PARSE_OPTIONS),
                     cindex.Index.create, workers=workers)


def parse_file(path, tu=None, err=None):
    rel = _rel_path(path)
    _defs_before = len(functions)
    try:
        _t0 = _time.perf_counter()
        tu = _parsed(path, tu, err)
        _t1 = _time.perf_counter()
        _PHASE_T["wait"] += _t1 - _t0
        _capture_tu_includes(tu, path)  # incremental (M4.0): per-TU include closure
        visit_definitions(tu.cursor)
        visit_type_definitions(tu.cursor)
        visit_usage(tu.cursor)  # incremental (M1.2b): type/macro usage on the same TU
        _collect_macro_defs(tu.cursor)  # active #if/#else macro branch (for _scan_defines)
        _PHASE_T["walk1"] += _time.perf_counter() - _t1
    except cindex.TranslationUnitLoadError as e:
        # ERROR, not CRITICAL: this TU is lost but the run continues, so the model
        # comes out partial rather than absent.
        _diag_counts["tus_failed"] += 1
        _diag_tu_failures.append((rel, str(e)))
        _log.error("TU failed to load: %s: %s", rel, e)
        return
    _diag_counts["tus_ok"] += 1
    n_defs = len(functions) - _defs_before
    _diag_tu_defs[rel] = n_defs
    n_err = _record_tu_diagnostics(tu, rel)
    # DEBUG is per-FILE, never per-cursor: the file handler captures DEBUG on every
    # run, so this stays at roughly one line per TU.
    _log.debug("TU %s: ok, %d def(s), %d clang error(s)", rel, n_defs, n_err)


def _collapse_class_static_declarations():
    """One static data member, one entry -- across translation units.

    `static int Foo::s_count` is declared in a header and defined in ONE .cpp. Every TU that
    includes the header but is not the defining one records the DECLARATION (its own
    file:line, since clang can see no definition there), while the defining TU records the
    DEFINITION. Left alone that is one variable split into two model entries: two interface
    rows when the two files' stems differ, a silent overwrite when they match, and either way
    the reads and writes divided between the halves -- so a writer can land on the entry that
    records no writes and come out `Out: accesses no globals`, the exact bug this task fixes.

    So: when a definition was seen anywhere in the run, drop the declaration-only entries for
    that qualified name and repoint the access sets at the definition. A member never defined
    in the parsed scope (or an in-class initialised `static const int N = 5;`) has no
    definition to collapse onto and keeps its declaration entry.
    """
    defs = {}
    for vid in sorted(globals_data):
        g = globals_data[vid]
        if g.get("_classStatic") and g.get("isDefinition"):
            defs[g["qualifiedName"]] = vid
    if not defs:
        return
    redirect = {}
    for vid in sorted(globals_data):
        g = globals_data[vid]
        if not g.get("_classStatic") or g.get("isDefinition"):
            continue
        target = defs.get(g["qualifiedName"])
        if target and target != vid:
            redirect[vid] = target
    if not redirect:
        return
    for vid in redirect:
        globals_data.pop(vid, None)
    for access_map in (global_access_reads, global_access_writes):
        for func_key, touched in list(access_map.items()):
            if touched & redirect.keys():
                access_map[func_key] = {redirect.get(v, v) for v in touched}
    print(f"  class statics: collapsed {len(redirect)} declaration-only entr(y/ies) onto "
          f"{len(set(redirect.values()))} definition(s)")


def parse_calls_and_globals(path, tu=None, err=None):
    """Second (and final) parse of a TU: call edges + global read/write access.

    Why this is a separate parse from parse_file(): both visitors resolve against the
    *complete* definition registries — `visit_calls` drops an edge whose callee is not
    yet in `functions`, and `visit_global_access` only records a var already in
    `globals_data`. Those registries are only complete once parse_file() has run over
    every file, so these visitors cannot move into the first pass without silently
    losing cross-file call edges.

    They do NOT depend on each other, though (separate registries, separate visited-key
    sets), so they share ONE parse instead of taking one each — removing a third full
    parse of every translation unit. Parsing dominates Phase 1 (~12s of 13s on the
    19-file sample), so this is a ~1/3 cut that scales with the codebase.
    """
    try:
        # clang_args_for, not CLANG_ARGS: both walks must see the same defines and include
        # dirs as the definition pass, or a layer-gated #ifdef makes them disagree about
        # which globals a function touches.
        _t0 = _time.perf_counter()
        tu = _parsed(path, tu, err)
        _t1 = _time.perf_counter()
        _PHASE_T["wait"] += _t1 - _t0
        visit_calls(tu.cursor)
        # BOTH visitors, on the one parse. Collapsing the two passes into this function
        # dropped this call, and with it every global read/write in the model: direction
        # became "Out: accesses no globals" for everything, and returnExpr -- captured by
        # this same visitor on RETURN_STMT -- went with it.
        visit_global_access(tu.cursor)
        _PHASE_T["walk2"] += _time.perf_counter() - _t1
    except cindex.TranslationUnitLoadError:
        pass


def build_metadata():
    base_path = os.path.abspath(MODULE_BASE_PATH)
    # In-body address-takes become ordinary call edges (`pFunc = &helper` => taker -> helper),
    # so calledByIds, Source/Destination, unit diagrams and behaviour diagrams all pick the
    # relationship up with no further change. Same over-approximation shape as D7 below.
    # Must run BEFORE spread_virtual_calls and the call_graph -> ids mapping.
    _n_addr_edges = 0
    for _taker, _target in sorted(_address_taken_in_body):
        if _taker not in functions or _target not in functions or _taker == _target:
            continue
        if _target not in call_graph[_taker]:
            call_graph[_taker].append(_target)
            _n_addr_edges += 1
        if _taker not in reverse_call_graph[_target]:
            reverse_call_graph[_target].append(_taker)
    if _n_addr_edges:
        print(f"  address-taken: linked {_n_addr_edges} in-body address-of-function edge(s)")
    # Calls through a function pointer reach what the pointer can hold (SWE3-027). Before
    # the virtual spread and the ids mapping below, like the address-taken edges above.
    _ptr_edges = link_pointer_calls(call_graph, reverse_call_graph, _ptr_stores, _ptr_calls,
                                    set(functions) | set(_baseline_func_keys))
    if _ptr_calls:
        print(f"  pointer calls: {len(_ptr_calls)} call(s) through a function pointer, "
              f"linked {len(_ptr_edges)} edge(s) from {len(_ptr_stores)} store(s)")
        _note_empty_pointer_calls()
    # A virtual call reaches the method it names and every override below it (review
    # SWE3-028; D7's family spread linked every caller of any member to all of them, the
    # base and the siblings too). A call through a `Base*` still reaches every override, so
    # changing one still impacts the dispatcher. Must run before the call_graph ->
    # calledByIds/callsIds mapping below.
    _n_edges, _n_calls = spread_virtual_calls(call_graph, reverse_call_graph, _override_pairs,
                                              _virtual_calls, set(functions))
    if _n_edges:
        print(f"  virtual calls: linked {_n_edges} caller->override edge(s) from "
              f"{_n_calls} call(s)")
    functions_dict = {}
    global_variables_dict = {}

    # Map internal function keys -> final functionIds (model keys) so we can expose precise call relationships
    func_key_to_fid = {}

    for func_key, f in functions.items():
        file_path = f["functionId"].rsplit(":", 1)[0]
        try:
            rel_file = os.path.relpath(file_path, base_path).replace("\\", "/")
        except ValueError:
            rel_file = file_path.replace("\\", "/")
        fid = make_function_key(f["componentName"], rel_file, f["qualifiedName"], f["parameters"])
        func_key_to_fid[func_key] = fid
        _func_key_to_fid[func_key] = fid  # incremental (M1.2b): for edges.json remap
        entity_hashes[fid] = f.get("_sourceHash", "")  # incremental (M1.2)
        entity_files[fid] = rel_file  # M4.3: defining file for the narrowed-parse merge
        functions_dict[fid] = {
            "qualifiedName": f["qualifiedName"],
            "location": {
                "file": rel_file,
                "line": int(f["functionId"].rsplit(":", 1)[1]),
                "endLine": f.get("endLine", int(f["functionId"].rsplit(":", 1)[1])),
            },
            "params": f["parameters"],
            "returnType": f.get("returnType", ""),
            "description": f.get("description", ""),
        }
        functions_dict[fid]["visibility"] = f.get("visibility", "default")
        if f.get("className"):
            functions_dict[fid]["className"] = f["className"]
        if f.get("syntheticFromVarDecl"):
            functions_dict[fid]["syntheticFromVarDecl"] = True
        if f.get("declarationOnly"):
            functions_dict[fid]["declarationOnly"] = True
        if f.get("returnsVoid"):
            functions_dict[fid]["returnsVoid"] = True
        # Attach first return expression text if available (for its output name)
        ret_expr = function_return_expr.get(func_key)
        if ret_expr:
            functions_dict[fid]["returnExpr"] = ret_expr

    _collapse_class_static_declarations()

    # Build globalVariables model entries and map raw var ids to model keys
    var_id_to_vid = {}
    for var_id, g in globals_data.items():
        file_path = var_id.rsplit(":", 1)[0]
        try:
            rel_file = os.path.relpath(file_path, base_path).replace("\\", "/")
        except ValueError:
            rel_file = file_path.replace("\\", "/")
        vid = make_global_key(rel_file, g["qualifiedName"])
        var_id_to_vid[var_id] = vid
        entity_hashes[vid] = g.get("_sourceHash", "")  # incremental (M1.2)
        entity_files[vid] = rel_file  # M4.3: defining file for the narrowed-parse merge
        g_entry = {
            "qualifiedName": g["qualifiedName"],
            "location": {"file": rel_file, "line": int(var_id.rsplit(":", 1)[1])},
            "type": g["type"],
        }
        if g.get("value"):
            g_entry["value"] = g["value"]
        g_entry["visibility"] = g.get("visibility", "default")
        g_entry["isDefinition"] = bool(g.get("isDefinition"))
        if g.get("className"):
            g_entry["className"] = g["className"]
        # The key drops the line, so `extern int g_x;` in Foo.h and `int g_x = 0;` in
        # Foo.cpp -- one unit, one qualified name -- land on ONE key. Last cursor used to
        # win, which could leave the unit describing its own variable as an extern promise
        # and (with the interface-table rule below) drop its row. A definition wins.
        _prev = global_variables_dict.get(vid)
        if _prev is not None and _prev.get("isDefinition") and not g_entry["isDefinition"]:
            continue
        global_variables_dict[vid] = g_entry

    # M4.4 narrowed parse: cross-TU callees live in files we did NOT re-parse, so they
    # aren't in func_key_to_fid yet — add the baseline's mapping so their edges resolve to
    # the right fid. (No-op for a full parse: _baseline_func_keys is empty.)
    for _bk, _bfid in _baseline_func_keys.items():
        func_key_to_fid.setdefault(_bk, _bfid)
        _func_key_to_fid.setdefault(_bk, _bfid)

    # File-scope address-takes have no caller FUNCTION — the taker is a table. Record the
    # units that publish each function so `_fn_is_private` can keep it public and the
    # interface table / unit diagram can name the registering unit.
    # unit_key of every function that READS a global of a given qualified name — for a
    # registration table, those units are its actual consumers.
    _readers_by_global_name = defaultdict(set)
    for _fk, _read_vars in global_access_reads.items():
        _reader_fid = func_key_to_fid.get(_fk)
        if not _reader_fid:
            continue
        _rp = _reader_fid.split(KEY_SEP)
        if len(_rp) < 2:
            continue
        _reader_unit = KEY_SEP.join(_rp[:2])
        for _v in _read_vars:
            _g = globals_data.get(_v)
            if _g and _g.get("qualifiedName"):
                _readers_by_global_name[_g["qualifiedName"]].add(_reader_unit)

    _address_taken_fid.clear()
    for _target_key, _sites in _address_taken_at_file_scope.items():
        _target_fid = func_key_to_fid.get(_target_key)
        if not _target_fid or _target_fid not in functions_dict:
            continue
        _units = {make_unit_key(rf) for rf, _ in _sites if rf}
        # The consuming units matter more than the registering one for Source/Destination:
        # the table usually lives in the SAME unit as the function it publishes.
        for _, _tbl_name in _sites:
            _units |= _readers_by_global_name.get(_tbl_name, set())
        _units = sorted(u for u in _units if u)
        if not _units:
            continue
        functions_dict[_target_fid]["addressTakenByUnits"] = _units
        for _u in _units:
            _address_taken_fid.append([_target_fid, _u])
    if _address_taken_fid:
        print(f"  address-taken: {len(_address_taken_fid)} function/unit registration(s) "
              f"from file-scope initializers")

    # SWE3-027: the pointer facts at fid level, for a narrowed parse to link again with the
    # stores of files it does not re-parse. Slots stay as they are (opaque, stable names);
    # a function a store names, and every caller, becomes its fid. `edges` are the ones this
    # parse ADDED, which a merge takes back out before it links again.
    def _ptr_value_fid(v):
        if v.startswith(_PTR_FN):
            _f = func_key_to_fid.get(v[len(_PTR_FN):])
            return (_PTR_FN + _f) if _f else None
        return v
    _pointer_calls_fid["stores"] = sorted(
        {(s, sl, fv) for s, sl, v in _ptr_stores for fv in [_ptr_value_fid(v)] if fv})
    _pointer_calls_fid["calls"] = sorted(
        {(func_key_to_fid[c], sl) for c, sl in _ptr_calls if c in func_key_to_fid})
    _pointer_calls_fid["edges"] = sorted(
        {(func_key_to_fid[c], func_key_to_fid[t]) for c, t in _ptr_edges
         if c in func_key_to_fid and t in func_key_to_fid})
    # The virtual calls (SWE3-028): caller fid -> the method named, its fid when defined,
    # else its key (like a base in override_pairs).
    _pointer_calls_fid["virtual"] = sorted(
        {(func_key_to_fid[c], func_key_to_fid.get(m, m)) for c, m in _virtual_calls
         if c in func_key_to_fid})
    for _k in ("stores", "calls", "edges", "virtual"):
        _pointer_calls_fid[_k] = [list(r) for r in _pointer_calls_fid[_k]]

    # M4.6: fid-level override->base pairs for the narrowed-parse virtual re-spread. base is
    # its fid when defined, else its (stable) mangled key as a grouping token.
    _override_pairs_fid.clear()
    for _ov_fk, _base_fk in _override_pairs:
        _ov_fid = func_key_to_fid.get(_ov_fk)
        if _ov_fid:
            _override_pairs_fid.append([_ov_fid, func_key_to_fid.get(_base_fk, _base_fk)])

    _below = overrides_below(_override_pairs)
    # Add precise caller/callee ids, global read/write ids and direction (In/Out) from global read/write analysis
    for func_key, f in functions.items():
        fid = func_key_to_fid.get(func_key)
        if not fid:
            continue
        called_ids = [
            func_key_to_fid[c]
            for c in reverse_call_graph.get(func_key, [])
            if c in func_key_to_fid
        ]
        calls_ids = [
            func_key_to_fid[c]
            for c in call_graph.get(func_key, [])
            if c in func_key_to_fid
        ]
        functions_dict[fid]["calledByIds"] = called_ids
        functions_dict[fid]["callsIds"] = calls_ids

        # Map raw global var ids to model keys for reads/writes
        read_raw = global_access_reads.get(func_key, set())
        write_raw = global_access_writes.get(func_key, set())
        read_vids = sorted({var_id_to_vid[v] for v in read_raw if v in var_id_to_vid})
        write_vids = sorted({var_id_to_vid[v] for v in write_raw if v in var_id_to_vid})
        if read_vids:
            functions_dict[fid]["readsGlobalIds"] = read_vids
        if write_vids:
            functions_dict[fid]["writesGlobalIds"] = write_vids

        # Struct fields this function reads, for the SWE.4 mock write-back inputs.
        fields_read = field_access_reads.get(func_key, set())
        if fields_read:
            functions_dict[fid]["readsFields"] = [
                {"var": v, "structType": t, "field": f}
                for v, t, f in sorted(fields_read)
            ]
        # Its own parameters only: a lambda's are written in its body too.
        written_params = param_writes.get(func_key, set()) & {
            p.get("name") for p in f.get("parameters") or []}
        if written_params:
            functions_dict[fid]["writesParams"] = sorted(written_params)

        # A call that writes (S3-22): what each call may write through an argument. Phase 2
        # decides which the callee does (model_deriver._resolve_call_writes); "callee" is ""
        # for a function the project has no entry for (`memset`).
        _own_params = {p.get("name") for p in f.get("parameters") or []}
        _arg_writes = []
        for _ck, _cn, _ci, (_tk, _tv) in call_arg_writes.get(func_key, ()):
            _b = {"callee": func_key_to_fid.get(_ck, ""), "name": _cn, "index": _ci}
            if _tk == "global":
                if _tv not in var_id_to_vid:
                    continue
                _b["global"] = var_id_to_vid[_tv]
            elif _tk == "param":
                if _tv not in _own_params:
                    continue
                _b["param"] = _tv
            else:
                _b["member"] = _tv
            if _ci < 0 and _ck in virtual_callees:
                _b["virtual"] = True
            if _b not in _arg_writes:
                _arg_writes.append(_b)
        if _arg_writes:
            functions_dict[fid]["callArgWrites"] = sorted(
                _arg_writes, key=lambda b: (b["name"], b["index"], b.get("global", ""),
                                            b.get("member", ""), b.get("param", ""), b["callee"]))

        # Direction (SWE3-UI-05): its own object's member variables it writes, and the
        # methods it calls on that object -- Phase 2 follows them, as it does globals.
        if member_writes.get(func_key):
            functions_dict[fid]["writesMembers"] = sorted(member_writes[func_key])
        _self_ids = set()
        for _callee, _dispatches in self_calls.get(func_key, ()):
            for _k in [_callee] + (sorted(_below.get(_callee, ())) if _dispatches else []):
                if _k in func_key_to_fid and _k != func_key:
                    _self_ids.add(func_key_to_fid[_k])
        if _self_ids:
            functions_dict[fid]["selfCallIds"] = sorted(_self_ids)

        # Direction: Get=Out, Set=In, both=In. No direct global access -> In.
        if write_raw:
            functions_dict[fid]["direction"] = "In"
        else:
            functions_dict[fid]["direction"] = "Out"

    return {
        "version": 1,
        "basePath": base_path,
        "projectName": PROJECT_NAME,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "functions": functions_dict,
        "globalVariables": global_variables_dict,
    }


def _collect_source_files():
    # Parse .cpp translation units first, then headers (3.2). Symbols declared in a header and
    # defined in a .cpp are already captured during the .cpp parse (its #include pulls the header
    # into the TU); parsing headers as their own TUs additionally captures header-only definitions
    # (inline functions / header-only components) that no parsed .cpp includes. Headers go LAST so a
    # full-context .cpp definition wins the dedup (stable mangled func_key / _visited_usage_keys) and
    # standalone header parses only ADD what was otherwise missing.
    sources, headers = [], []
    for root, _, fnames in os.walk(MODULE_BASE_PATH):
        for f in fnames:
            if _is_source_file(f):
                bucket = sources
            elif _is_header_file(f):
                bucket = headers
            else:
                continue
            path = os.path.join(root, f)
            _diag_counts["files_walked"] += 1
            if is_project_file(path):
                _diag_counts["files_project"] += 1
                bucket.append(path)
            else:
                # Per-file, so bounded by file count rather than cursor count. This is
                # where an excludeNamePatterns hit or a component-map gap shows up.
                _log.debug("file skipped (not project file): %s", _rel_path(path))
    return sources + headers


def _restrict_to_only_files(source_files):
    """Narrowed parse (M4.3): keep only the TUs listed in --only-files (repo-relative,
    one per line). Matched against the collected absolute paths (case-insensitive)."""
    try:
        with open(_only_files_path, "r", encoding="utf-8") as fh:
            wanted = {
                os.path.normcase(os.path.abspath(os.path.join(MODULE_BASE_PATH, ln.strip())))
                for ln in fh if ln.strip()
            }
    except OSError:
        return source_files
    return [p for p in source_files if os.path.normcase(os.path.abspath(p)) in wanted]


def _collect_define_files():
    """Files to scan for #define: the files the parse reads, headers included."""
    files = []
    for root, _, fnames in os.walk(MODULE_BASE_PATH):
        for f in fnames:
            if _is_source_file(f) or _is_header_file(f):
                path = os.path.join(root, f)
                if is_project_file(path):
                    files.append(path)
    return files


def _scan_defines():
    """Populate data_dictionary with kind=define entries from #define lines.

    When one macro name is #defined more than once in a file (e.g. one per
    #if/#else branch), the textual scan alone would emit *every* branch. Pass 2
    keeps only the branch libclang's preprocessor actually took — the active
    line(s) collected in `_active_macro_lines` during parse_file. On any
    ambiguity (no libclang info for the name, or none of the textual lines match)
    all definitions are kept, so a macro is never lost.
    """
    files = _collect_define_files()
    grouped = {}  # (name, rel_file) -> list of entry dicts, in declaration order
    for path in files:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except (OSError, IOError):
            continue
        try:
            rel_file = os.path.relpath(path, MODULE_BASE_PATH).replace("\\", "/")
        except ValueError:
            rel_file = path.replace("\\", "/")
        # Piggyback: this loop already holds every project file's lines in memory, so
        # the "definition in the text but not in the model" check costs no extra read.
        _scan_unrecorded_functions(rel_file, lines)
        i = 0
        n = len(lines)
        while i < n:
            raw = lines[i]
            i += 1
            stripped = raw.lstrip()
            if not stripped.startswith("#define"):
                continue
            line_no = i
            # Collect continuation lines ending with backslash
            macro_lines = [raw.rstrip("\n")]
            while macro_lines[-1].rstrip().endswith("\\") and i < n:
                macro_lines.append(lines[i].rstrip("\n"))
                i += 1
            full = "\n".join(macro_lines).strip()
            # Parse "#define NAME [value...]". Join continuation lines into one
            # logical line (drop the trailing "\") so a multi-line macro's value
            # is captured in full, not just its first line.
            logical = " ".join(
                ml.rstrip().rstrip("\\").strip() for ml in macro_lines
            ).strip()
            after = logical[len("#define"):].strip()
            if not after:
                continue
            parts = after.split(None, 1)
            name = parts[0]
            value = parts[1].strip() if len(parts) > 1 else ""
            grouped.setdefault((name, rel_file), []).append(
                {"line": line_no, "value": value, "full": full}
            )

    for (name, rel_file), entries in grouped.items():
        chosen = entries
        if len(entries) > 1:
            # Same macro defined on multiple lines in one file = conditional
            # (#if/#else) branches. Keep only the branch libclang compiled;
            # fall back to all if libclang can't disambiguate (never drop all).
            active = _active_macro_lines.get((name, rel_file))
            if active:
                matching = [e for e in entries if e["line"] in active]
                if matching:
                    chosen = matching
        for e in chosen:
            key = f"{name}@{rel_file}:{e['line']}"
            data_dictionary[key] = {
                "kind": "define",
                "name": name,
                "qualifiedName": name,
                # Key already carries file+line, so no cross-layer collision is
                # possible here; the stamp scopes the lookup.
                "layer": layer_for_rel_file(rel_file),
                "value": e["value"],
                "text": e["full"],
                "location": {"file": rel_file, "line": e["line"]},
            }
            # Incremental (M1.2): macro hash keyed by the line-stable `name@relFile`
            # (matches edges.json macroUsers; avoids false "changed" when a macro
            # shifts lines). Last definition of a name in a file wins.
            entity_hashes[f"{name}@{rel_file}"] = hash_macro_text(e["full"])
            _macro_keys.add(f"{name}@{rel_file}")  # M1.2b: known macro (edges.json)
            entity_files[f"{name}@{rel_file}"] = rel_file  # M4.3


def _format_csv_merge_report(matched_names, new_names, orphan_children,
                             duplicate_names=None, blank_name_rows=0, *, limit=10):
    """Lines telling the CSV author which rows actually landed on a parsed type.

    "new, not found in source" is the one that matters: a typo'd or renamed type is
    silently added as its own entry, so without this it looks exactly like a
    successful override while the real type keeps its old range.

    `duplicate_names` and `blank_name_rows` cover the two ways a row goes wrong
    without changing any count above: a repeated Name (last one wins, and the
    earlier entry's enumerators/fields are reset out from under it) and a row whose
    Name cell is empty on a non-child Kind, which the merge loop drops outright.
    """
    def _names(names):
        shown = ", ".join(names[:limit])
        return shown + (f", +{len(names) - limit} more" if len(names) > limit else "")

    lines = []
    if matched_names:
        lines.append(f"    {len(matched_names)} matched a parsed type: {_names(matched_names)}")
    if new_names:
        lines.append(f"    {len(new_names)} new, not found in source: {_names(new_names)}")
    if duplicate_names:
        lines.append(
            f"    {len(duplicate_names)} name(s) appear on more than one row (last row wins): "
            f"{_names(duplicate_names)}"
        )
    if blank_name_rows:
        lines.append(
            f"    {blank_name_rows} row(s) dropped: empty Name on a row that is not "
            "Kind=enumerator/field"
        )
    if orphan_children:
        lines.append(f"    {orphan_children} child row(s) skipped: no parent Name above them")
    return lines


def _dd_target_key(name: str, layer: "str | None") -> str:
    """Key a CSV row should be written to for `layer`.

    Mirrors the lookup rule so a merge and a read agree:
      * no layer (project-wide CSV) -> the bare name, as before;
      * layer already has an entry  -> update it in place;
      * bare slot free or already this layer's -> the bare name;
      * bare slot owned by the global tier or another layer -> `name@layer`,
        leaving that entry untouched. This is what stops a layer's CSV from
        rewriting a builtin's range for every other layer.
    """
    if not layer:
        return name
    qualified = f"{name}@{layer}"
    if qualified in data_dictionary:
        return qualified
    existing = data_dictionary.get(name)
    if existing is not None and existing.get("layer") != layer:
        return qualified
    return name


def _dd_row_base(source: dict, name: str, target_key: str) -> "dict | None":
    """The existing entry a CSV row builds on, looked up in `source`.

    Called twice per row against two different dicts: the live dictionary, to build the
    new entry from, and the pre-loop snapshot, to decide matched-vs-new. Those answers
    differ exactly for a duplicated Name — where the live dictionary already holds what
    the earlier row wrote — which is why the report cannot read the live one.
    """
    hit = source.get(target_key)
    if hit is None and target_key != name:
        # First row for this layer on a name the global tier already holds: seed from
        # the global entry so location/fields survive, but never from another LAYER's.
        _global = source.get(name)
        if _global is not None and _global.get("layer") is None:
            hit = _global
    return hit


def _merge_dd_rows(path: str, layer: "str | None" = None) -> list:
    """Merge a user-authored CSV into data_dictionary (external wins).

    `layer` scopes every row to one layer; None is the project-wide dictionary and
    keeps the pre-layer behaviour exactly.

    Returns the merge-report lines (also logged) so callers and tests can see which
    rows landed.

    CSV columns: Name, Kind, EntryName, Range, Comment
    - Name (required for top-level rows): type key in dataDictionary.
    - Kind: typedef/enum/define/struct/class/primitive (default: typedef).
    - EntryName: enumerator name (for Kind=enumerator) or field name (for Kind=field).
    - Range: range string (e.g. 0-255) or numeric value for enumerators.
    - Comment: description.

    Child rows (Kind=enumerator or Kind=field) have an empty Name column —
    the parser carries forward the last non-empty Name as the parent key.
    This matches how Excel merged-cell exports look in CSV.
    """
    if not os.path.isfile(path):
        # CRITICAL: aborts Phase 1, so there is no model at all — distinct from an ERROR,
        # where one TU is lost and the run continues with partial output.
        _log.critical("data dictionary CSV not found: %s - Phase 1 aborted", path)
        print(f"[parser] ERROR: data dictionary CSV not found: {path}", file=sys.stderr)
        sys.exit(2)

    try:
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                _log.critical("data dictionary CSV is empty: %s - Phase 1 aborted", path)
                print(f"[parser] ERROR: data dictionary CSV is empty: {path}", file=sys.stderr)
                sys.exit(2)

            # Normalise header names: strip BOM and whitespace.
            reader.fieldnames = [f.lstrip("﻿").strip() for f in reader.fieldnames]

            parent_key: str | None = None
            merged = 0
            # Which rows actually landed on something the parse found. A row naming a
            # type that does not exist (typo, or a type renamed in the code) is added as
            # a brand-new entry and would otherwise look identical to a successful
            # override — the author would believe it applied.
            #
            # Snapshot the dictionary BEFORE the loop: testing `data_dictionary.get(name)`
            # per row asks "is it there *now*", so the second row of a duplicated Name sees
            # the entry the FIRST row just wrote and gets filed under "matched a parsed
            # type" — reporting a type absent from the source as a successful override.
            #
            # A dict, not a set of keys, because the layered lookup (`_dd_row_base`) has to
            # read each candidate's `layer` to tell the global tier from another layer's
            # entry — and the loop stamps `layer` on the entries it writes. A SHALLOW copy
            # is enough: the loop rebinds `data_dictionary[target_key]` to a fresh
            # `dict(existing)` rather than mutating in place, and the only in-place writes
            # (child rows appending to enumerators/fields) go to that fresh dict.
            pre_existing = dict(data_dictionary)
            matched_names: list = []
            new_names: list = []
            orphan_children = 0
            blank_name_rows = 0
            seen_names: dict = {}       # Name -> times seen, for the duplicate report

            for row in reader:
                name     = (row.get("Name")      or "").strip()
                kind     = (row.get("Kind")       or "").strip().lower()
                entry_nm = (row.get("EntryName")  or "").strip()
                range_v  = (row.get("Range")      or "").strip()
                comment  = (row.get("Comment")    or "").strip()

                # Child rows: enumerator or field — attach to current parent.
                if not name and kind in ("enumerator", "field"):
                    if parent_key is None or not entry_nm:
                        orphan_children += 1
                        continue
                    entry = data_dictionary.get(parent_key)
                    if entry is None:
                        orphan_children += 1
                        continue
                    if kind == "enumerator":
                        entry.setdefault("enumerators", [])
                        try:
                            val = int(range_v) if range_v else 0
                        except ValueError:
                            val = range_v
                        child = {"name": entry_nm, "value": val}
                        if comment:
                            child["comment"] = comment
                        entry["enumerators"].append(child)
                    else:  # field
                        entry.setdefault("fields", [])
                        child = {"name": entry_nm}
                        if range_v:
                            child["range"] = range_v
                        if comment:
                            child["comment"] = comment
                        entry["fields"].append(child)
                    continue

                # Top-level row: create or update a dictionary entry.
                if not name:
                    # An empty Name on a non-child Kind. Counted here because the merge
                    # drops it and every other number in the report stays the same — a
                    # merged-cell Excel export turns into a file of these.
                    if any((kind, entry_nm, range_v, comment)):
                        blank_name_rows += 1
                    continue

                kind = kind or "typedef"
                seen_names[name] = seen_names.get(name, 0) + 1

                target_key = _dd_target_key(name, layer)
                parent_key = target_key

                # Start from existing entry so unspecified sub-lists are preserved.
                existing = _dd_row_base(data_dictionary, name, target_key) or {}
                if seen_names[name] == 1:
                    # Decided against the PRE-LOOP snapshot, and only on a name's first
                    # row: resolving this against the live dictionary meant the 2nd row
                    # of a duplicated Name found what the 1st row had just written and
                    # was filed under "matched a parsed type", reporting a type absent
                    # from the source as a successful override.
                    _prior = _dd_row_base(pre_existing, name, target_key)
                    (matched_names if _prior is not None else new_names).append(name)
                entry: dict = dict(existing)
                entry["kind"] = kind
                entry["layer"] = layer
                if range_v:
                    entry["range"] = range_v
                if comment:
                    entry["comment"] = comment
                # Reset enumerators/fields so child rows below append fresh.
                if kind in ("enum",):
                    entry["enumerators"] = []
                if kind in ("struct", "class"):
                    entry["fields"] = []

                data_dictionary[target_key] = entry
                merged += 1

    except csv.Error as exc:
        _log.critical("failed to parse data dictionary CSV %s: %s - Phase 1 aborted", path, exc)
        print(f"[parser] ERROR: failed to parse data dictionary CSV {path}: {exc}", file=sys.stderr)
        sys.exit(2)

    # Through the logger, not print(): this is the record of whether a client's CSV
    # actually applied, so it has to survive in logs/run_<date>.log rather than
    # scrolling past on the console. (The other Phase 1 summary lines are still
    # print-only.)
    from core.logging_setup import get_logger
    _plog = get_logger("parser")
    _scope = f" [{layer}]" if layer else ""
    _plog.info(f"data dictionary{_scope}: merged {merged} entries from {os.path.basename(path)}")
    _csv_top_level_names.setdefault(layer, set()).update(seen_names)
    duplicate_names = [n for n, count in seen_names.items() if count > 1]
    lines = _format_csv_merge_report(matched_names, new_names, orphan_children,
                                     duplicate_names, blank_name_rows)
    for line in lines:
        _plog.info(line.strip())
    # Returned as well as logged so the counting can be asserted directly in tests;
    # main() ignores it and reads the log like everyone else.
    return lines


def _dd_base_name(type_str: str) -> str:
    """The key `get_range` looks a type up under: no cv-qualifiers, no pointer/ref."""
    base = (type_str or "").replace("const ", "").replace("volatile ", "").strip()
    for sep in ("*", "&"):
        if sep in base:
            base = base.split(sep)[0].strip()
    return base


def _is_derived_type(type_str: str) -> bool:
    """Pointer, reference, array or function-pointer spelling — not a scalar itself."""
    return any(ch in (type_str or "") for ch in "*&[(")


def _reresolve_struct_field_ranges() -> int:
    """Re-answer struct/class field ranges from the completed dictionary.

    A field's range is baked during the parse from the CANONICAL clang type
    (`visit_type_definitions`), which happens long before the external CSV is read and
    knows nothing about it. So a `BOOL32` field kept the width-derived
    `0-0xFFFFFFFF` while the CSV set the BOOL32 *type* to `0-1` — both in the same
    model, disagreeing, and only the field one reaching a struct table.

    Two cases are re-answered, and only these two:

      - the baked range is "NA" — libclang had no answer (a typedef of a project type,
        or a type declared outside the project), but the dictionary may have one now;
      - the field's base type was named by the CSV — the author deliberately overrode
        it, and "external entries win on conflict" is the merge's existing contract.

    Everything else keeps its baked range: a measured width is a fact about the target
    being parsed and outranks anything inferred from a name.

    This also closes a split-brain between a field and a *parameter* of the same type —
    parameters are resolved through `get_range` at view time, fields never were.

    Returns the number of fields changed (for the Phase 1 log).
    """
    changed = 0
    # Global + own layer only, never another layer's — the rule every per-layer input
    # follows. Cached per layer because the union is the same for every struct in it.
    _global_csv = _csv_top_level_names.get(None, frozenset())
    _visible_csv: dict = {}
    for entry in data_dictionary.values():
        if entry.get("kind") not in ("struct", "class"):
            continue
        _layer = entry.get("layer")
        if _layer not in _visible_csv:
            # For _layer None this is the global set unioned with itself.
            _visible_csv[_layer] = _global_csv | _csv_top_level_names.get(_layer, frozenset())
        csv_names = _visible_csv[_layer]
        for field in entry.get("fields") or []:
            # CSV-authored field rows carry no `type`, only a name/range the author gave.
            ftype = field.get("type") or ""
            if not ftype:
                continue
            baked = field.get("range") or "NA"
            csv_named = _dd_base_name(ftype) in csv_names
            if baked != "NA" and not csv_named:
                continue
            # `get_range` answers a pointer/array from its POINTEE, which is right for a
            # `BOOL32 *` the author ranged but wrong for `const char *name` — that would
            # stamp a signed-char range on a string where "NA" was the honest answer. An
            # unknown derived type keeps NA; a CSV-named one still resolves, because
            # naming the type is the author saying they mean it.
            if not csv_named and _is_derived_type(ftype):
                continue
            # Layer-scoped like every other dictionary read: a Layer1 struct's field
            # must not be answered by a Layer2 entry of the same type name.
            resolved = get_range(ftype, data_dictionary, _layer)
            if resolved and resolved != "NA" and resolved != baked:
                field["range"] = resolved
                changed += 1
    return changed


def _merge_external_data_dictionary(path: str) -> list:
    """Project-wide CSV merge (no layer). Kept as the name the tests drive directly.

    Passes the merge-report lines straight through, so a caller holding this name sees
    the same report `_merge_dd_rows` returns.
    """
    return _merge_dd_rows(path, None)


def main():
    from core.progress import ProgressReporter
    from core.logging_setup import get_logger
    plog = get_logger("parser")
    # Resolved inputs, not the raw flags — when the parse scope is wrong, this block is
    # what shows it. Same shape as the flowchart engine's startup banner.
    _log.info("=" * 60)
    _log.info("Phase 1 (parser) starting")
    _log.info("  project name    : %s", PROJECT_NAME)
    _log.info("  base path       : %s", MODULE_BASE_PATH)
    _log.info("  selected layer  : %s", ", ".join(_selected_layers) or "(all)")
    _log.info("  selected group  : %s", _selected_group or "(all)")
    _log.info("  component map   : %d file(s)", len(_FILE_COMPONENT_MAP))
    _log.info("  exclude patterns: %s", ", ".join(_EXCLUDE_NAME_PATTERNS) or "(none)")
    _log.info("  include dirs    : %d", sum(len(v) for v in _layer_include_paths.values()))
    # Every source, not just --data-dictionary: a run on per-layer dictionaries read "(none)".
    _log.info("  data dictionary : %s", "; ".join(
        f"{layer or 'project-wide'} <- {path}" for layer, path in _dd_sources) or "(none)")
    _log.info("=" * 60)
    _settle_target_args()
    _log.debug("CLANG_ARGS (global): %s", " ".join(CLANG_ARGS))
    for _lname in sorted(_LAYER_INCLUDE_ARGS):
        _log.debug("  include dirs [%s]: %d", _lname, len(_LAYER_INCLUDE_ARGS[_lname]))
    source_files = _collect_source_files()
    if _only_files_path:
        # Narrowed parse (M4.3): restrict to the listed TUs (repo-relative, one per line).
        source_files = _restrict_to_only_files(source_files)
        plog.info(f"narrowed parse: {len(source_files)} affected TU(s) (--only-files)")
        # M4.4: load the baseline's func-key map so cross-TU calls (to functions defined in
        # files we did NOT re-parse) still produce call edges. Without it, a call from a
        # re-parsed file into an un-parsed one resolves to nothing and the edge vanishes —
        # the document then shows a function as calling less than it does.
        #
        # Read from `parse_snapshots` by version id. It was a path to func_keys.json passed in
        # the ANALYZER_BASELINE_FUNCKEYS environment variable, which stopped being a file when
        # the model moved to the database, and was an environment variable deciding run
        # behaviour besides (D10-3).
        if _baseline_version_id:
            try:
                # Import core.model_store FIRST: it puts the repo root on sys.path for
                # `api.db.postgres`. Importing that directly here raised ModuleNotFoundError —
                # parser.py runs as a subprocess whose sys.path has engine/ but not the root.
                from core.model_store import load_parse_snapshot_file as _load_snap
                from core.db import get_engine as _get_engine
                with _get_engine().connect() as _cx:
                    _fk = _load_snap(_cx, _baseline_version_id, "func_keys.json") or {}
                _baseline_func_keys.update(_fk)
                plog.info(f"narrowed parse: loaded {len(_baseline_func_keys)} baseline func-keys "
                          f"from version {_baseline_version_id} for cross-TU call resolution")
            except Exception as _exc:
                # Degrade to no map: edges into un-parsed files are lost, which the caller's
                # --verify-parse gate would catch. Never fail the parse over it.
                plog.warning(f"narrowed parse: could not load baseline func-keys "
                             f"({type(_exc).__name__}: {_exc}) — cross-TU edges may be missing")
    total = len(source_files)

    # The notes come BEFORE the progress starts. The web app's line under a running stage is the
    # run's last printed line, and with a note after "parsing N files" the note stood there until
    # the first progress line -- minutes, on thousands of files.
    from core.config import parse_workers_note
    _workers_note = parse_workers_note(_config)
    if _workers_note:
        plog.info("Parsing %d file(s) at once (speedups.parseWorkers: %s)", _PARSE["workers"], _workers_note)
    # Said only when it costs time: bindings with no null guard ("no guard") have nothing to save.
    if _FAST_NULL_ASKED and _NULL_CHECK not in (_NULL_CHECK_ON, _NULL_CHECK_NO_GUARD):
        plog.info("the fast null check is off: %s (slower parse, same output)", _NULL_CHECK)
    # A progress line every 1% of the files, with the file's name (every 10%, bare, before): the
    # line under the stage then moves on a parse of thousands of files.
    every = max(1, total // 100)
    p1 = ProgressReporter("parser:parse", total=total, logger=plog, log_every=every)
    p1.start(f"parsing {total} files")
    for path, tu, err in _parse_ahead(source_files, "parse"):
        p1.step(label=_rel_path(path))
        parse_file(path, tu, err)
        del tu
    p1.done()

    # One parse serves both call edges and global access (see parse_calls_and_globals).
    p2 = ProgressReporter("parser:calls+globals", total=total, logger=plog, log_every=every)
    p2.start(f"collecting calls + global access ({total} files)")
    for path, tu, err in _parse_ahead(source_files, "calls+globals"):
        p2.step(label=_rel_path(path))
        parse_calls_and_globals(path, tu, err)
        del tu
    p2.done()

    from core.durations import human as _human
    plog.info("time: waiting for libclang's parses %s, AST walks: definitions %s, calls+globals %s",
              _human(_PHASE_T["wait"]), _human(_PHASE_T["walk1"]), _human(_PHASE_T["walk2"]))
    metadata = build_metadata()
    # ensure_model_dir() resolves via paths(), so it follows --model-root. The old
    # PROJECT_ROOT hardcode created an empty <repo>/model on every run even when the real
    # model was written elsewhere (the writes below already go through write_model_file).
    from core.model_io import ensure_model_dir
    ensure_model_dir()

    base_path = metadata["basePath"]
    meta_header = {
        "basePath": base_path,
        "projectName": metadata["projectName"],
        "generatedAt": metadata["generatedAt"],
        "version": metadata["version"],
    }
    # M4.6: a parse fingerprint over the clang args/std + libclang lib — the narrowed-parse
    # gate compares it to the baseline's and forces a full re-parse on any flag/toolchain change.
    from incremental.fingerprint import parse_fingerprint
    try:
        _toolchain = cindex.conf.get_filename() or ""
    except Exception:
        _toolchain = ""
    # WHAT goes in and WHAT comes out are two separate corrections, and the fingerprint is
    # wrong without either one.
    #
    # WHAT GOES IN — every arg any TU could be parsed with, and the parse options
    # (_fingerprint_args).
    #
    # WHAT COMES OUT — base_path folds the commit-keyed checkout root out of the -I paths.
    # Without it the fingerprint changes on EVERY commit, so the gate refuses every time and
    # a narrowed parse never runs at all.
    meta_header["parseFingerprint"] = parse_fingerprint(
        _fingerprint_args(), std="", toolchain=str(_toolchain), base_path=base_path)
    from core.model_io import (write_model_file, METADATA, FUNCTIONS, GLOBALS, DATA_DICTIONARY,
                               HASHES, EDGES, TU_INCLUDES, ENTITY_FILES, FUNC_KEYS, OVERRIDE_PAIRS,
                               ADDRESS_TAKEN, POINTER_CALLS)
    write_model_file(METADATA, meta_header)
    write_model_file(FUNCTIONS, metadata["functions"])
    write_model_file(GLOBALS, metadata["globalVariables"])
    # Add primitives (name as key). setdefault, NOT assignment: ranges measured from
    # libclang during the parse (_register_builtin_range) are facts about the target
    # and outrank this portable table, which e.g. hardcodes `long` as 32-bit.
    for name, info in PRIMITIVES.items():
        data_dictionary.setdefault(
            name, {"kind": "primitive", "range": info["range"], "layer": None})
    # Recorded names for the text reconciliation inside _scan_defines below. Built from
    # what is actually written out, so the comparison is against the real model. Entries
    # carry qualifiedName only, so take the bare trailing name — that is what a text scan
    # of the definition line can see.
    _diag_recorded_names.update(
        _bare
        for _bare in (
            (f.get("qualifiedName") or "").rsplit("::", 1)[-1]
            for f in metadata["functions"].values()
        )
        if _bare
    )
    # Add defines (kind=define)
    _scan_defines()
    # Merge user-supplied data dictionary CSVs (external entries win on conflict).
    # Project-wide sources land on the bare name; a layer's rows are scoped to that
    # layer so they cannot answer for any other one.
    for _dd_scope, _dd_path in _dd_sources:
        _merge_dd_rows(_dd_path, _dd_scope)
    _log_dd_collisions()
    # After every CSV, so a field can pick up a range only the dictionary knows — and so
    # a field can never contradict the entry for its own type.
    _n_fields = _reresolve_struct_field_ranges()
    if _n_fields:
        from core.logging_setup import get_logger
        get_logger("parser").info(
            f"data dictionary: re-resolved {_n_fields} struct field range(s) "
            "from the completed dictionary")
    write_model_file(DATA_DICTIONARY, data_dictionary)

    # Incremental (M1.2): entity hash snapshot for change detection.
    # Functions/globals were keyed in build_metadata; types/macros above.
    write_model_file(HASHES, entity_hashes)

    # Incremental (M1.2b): slim type/macro usage index -> model/edges.json.
    # Reverse maps {typeKey/macroKey -> [model fids that use it]}. Calls/globals are
    # NOT here (they live in functions.json); M2's impact BFS reads those from there.
    edges = build_edges(type_users, function_tokens, _type_keys, _macro_keys, _func_key_to_fid)
    write_model_file(EDGES, edges)

    # Incremental (M4.0): per-TU include closure -> model/tu_includes.json. The
    # narrowed-parse engine (M4) intersects this with the git diff to find affected TUs.
    write_model_file(TU_INCLUDES, {k: tu_includes[k] for k in sorted(tu_includes)})

    # Incremental (M4.3): per-entity defining file -> model/entity_files.json. Lets the
    # narrowed-parse merge resolve each entity's file (types/hashes have no inline location).
    write_model_file(ENTITY_FILES, {k: entity_files[k] for k in sorted(entity_files)})

    # Incremental (M4.4): {mangled-func-key -> fid} -> model/func_keys.json. A future
    # narrowed parse loads the baseline's map to resolve calls into UN-parsed files.
    write_model_file(FUNC_KEYS, {k: _func_key_to_fid[k] for k in sorted(_func_key_to_fid)})

    # Incremental (M4.6): fid-level override->base pairs -> model/override_pairs.json, for
    # the narrowed-parse virtual-dispatch re-spread across affected + un-parsed files.
    write_model_file(OVERRIDE_PAIRS, sorted(_override_pairs_fid))

    # Address-taken registrations -> model/address_taken.json, so a narrowed parse that does
    # not re-parse the table's file can replay them (otherwise the function flips back to
    # private and the same source produces a different document run to run).
    write_model_file(ADDRESS_TAKEN, sorted(_address_taken_fid))

    # Calls through function pointers -> model/pointer_calls.json, for the same reason: a
    # narrowed parse links them again with the stores of the files it does not re-parse.
    write_model_file(POINTER_CALLS, _pointer_calls_fid)

    n_funcs = len(metadata["functions"])
    n_vars = len(metadata["globalVariables"])
    n_types = len(data_dictionary)
    # Through the logger rather than print() so these survive in logs/run_<date>.log
    # instead of scrolling past on the console.
    #
    # Named by ARTIFACT and asked where it went, not printed as `model/<name>.json`. That
    # file has not existed since the file backing was removed, so the old wording sent a
    # reader looking on disk for something the run had put in Postgres.
    from core.model_io import artifact_location as _where
    _log.info("  metadata -> %s", _where("metadata"))
    _log.info("  functions (%d) -> %s", n_funcs, _where("functions"))
    _log.info("  globalVariables (%d) -> %s", n_vars, _where("globalVariables"))
    kinds = {}
    for t in data_dictionary.values():
        k = t.get("kind", "?")
        kinds[k] = kinds.get(k, 0) + 1
    plural = lambda k: "classes" if k == "class" else k + "s"
    parts = [f"{v} {plural(k)}" for k, v in sorted(kinds.items())]
    _log.info("  dataDictionary (%d types: %s) -> %s", n_types, ", ".join(parts),
              _where("dataDictionary"))
    _log.info("  hashes (%d entities) -> %s", len(entity_hashes), _where("hashes"))
    _log.info("  edges (%d types used, %d macros used) -> %s",
              len(edges["typeUsers"]), len(edges["macroUsers"]), _where("edges"))
    _n_inc = sum(len(v) for v in tu_includes.values())
    _log.info("  tu_includes (%d TUs, %d in-repo include edges) -> %s",
              len(tu_includes), _n_inc, _where("tu_includes"))

    # Path matching folds case on every platform (incremental/affected._norm), which is what
    # lets a baseline parsed on Windows be compared on Linux. The one place that costs
    # something is a repo holding two files whose paths differ only by case: on Linux those
    # are separate translation units and the fold treats them as one. Rare enough to be
    # worth naming rather than absorbing silently.
    try:
        from incremental.affected import case_collisions
        _paths = set(tu_includes) | {h for hs in tu_includes.values() for h in (hs or [])}
        _clash = case_collisions(_paths)
        if _clash:
            _log.warning("  %d path(s) in this repo differ only by CASE. Change detection "
                         "folds case, so each such group is matched as one file — on Linux "
                         "they are separate translation units:", len(_clash))
            for _k, _spellings in list(_clash.items())[:5]:
                _log.warning("      %s", " | ".join(_spellings))
    except Exception:                       # never fail a parse over a diagnostic
        pass

    # Change detection is only as good as the hashes. libclang returns no tokens for
    # some valid cursors (a macro-produced declaration, notably) and hash_cursor then
    # hashes the extent's raw text instead. That is a correct hash, but the count is
    # worth seeing: it was silently `sha256("")` for every one of them before, which
    # pinned those entities to "unchanged" forever.
    _fb = getattr(hash_cursor, "fallbacks", {}) or {}
    if _fb.get("extent_text"):
        _log.info("  %d entity hash(es) came from the extent's source text (libclang "
                  "returned no tokens)", _fb["extent_text"])
    if _fb.get("identity"):
        _log.warning("  %d entity hash(es) could not be read from source at all and fall "
                     "back to name+position — those entities re-generate whenever they "
                     "move, which is the safe direction but not free", _fb["identity"])

    _log_parse_summary(n_funcs)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        # Deliberate exits (the CRITICAL paths above) already logged their reason.
        raise
    except BaseException:
        # Without this an unhandled crash left nothing in the log but the orchestrator's
        # "failed with exit code 1". Re-raised, never swallowed: turning a crash into a
        # silent success would be far worse than having no traceback.
        _log.critical("Phase 1 crashed - traceback follows", exc_info=True)
        raise
    # DB mode: land this phase's buffered model writes (doc 10, step 3). Database writes are
    # buffered so the pieces persist together in one transaction, so without this the phase
    # exits and the buffer is lost — the next phase then finds no model at all. Deliberately
    # after main() RETURNS, never in a finally and never inside the try: a phase that failed
    # must not publish a half-built model.
    from core.run_context import flush_model
    flush_model()
