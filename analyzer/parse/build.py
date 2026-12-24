"""Every translation unit's results into one model: USRs become keys, a function seen in several
translation units (a header's inline function) is kept once, and calls and accesses to anything outside
the components are dropped."""

from collections.abc import Iterable
from pathlib import PurePosixPath

from analyzer.model import Diagnostic, Function, Global, Model, Unit, function_key, global_key, unit_key
from analyzer.parse.body import MEMBER
from analyzer.parse.extract import Extracted, RawFunction, RawGlobal
from analyzer.parse.layout import SourceLayout
from analyzer.parse.writes import resolve_call_writes


def build_model(layout: SourceLayout, parts: Iterable[Extracted], diagnostics: Iterable[Diagnostic]) -> Model:
    raw_functions: dict[str, RawFunction] = {}
    raw_globals: dict[str, RawGlobal] = {}
    for part in parts:
        for usr, fn in sorted(part.functions.items()):
            raw_functions.setdefault(usr, fn)
        for usr, g in sorted(part.globals.items()):
            raw_globals.setdefault(usr, g)
    resolve_call_writes(raw_functions)
    notes = list(diagnostics)
    function_keys = _function_keys(layout, raw_functions, notes)
    global_keys = {usr: _global_key(layout, g) for usr, g in raw_globals.items()}
    functions = {
        function_keys[usr]: _function(layout, fn, function_keys, global_keys)
        for usr, fn in raw_functions.items()
        if usr in function_keys
    }
    globals_ = {global_keys[usr]: _global(layout, g, global_keys[usr]) for usr, g in raw_globals.items()}
    return Model(
        functions=dict(sorted(functions.items())),
        globals=dict(sorted(globals_.items())),
        units=units(layout),
        diagnostics=tuple(sorted(set(notes), key=lambda d: (d.file, d.line, d.message))),
    )


def units(layout: SourceLayout) -> dict[str, Unit]:
    """Every unit of every component, with its files sorted; a header with no source file is a unit too."""
    files: dict[tuple[str, str], list[str]] = {}
    for path in (*layout.source_files(), *layout.header_files()):
        rel = layout.relative(path)
        if rel is not None:
            files.setdefault((_component(layout, rel), unit_of(rel)), []).append(rel)
    found = {
        unit_key(component, name): Unit(unit_key(component, name), component, name, tuple(sorted(paths)))
        for (component, name), paths in files.items()
    }
    return dict(sorted(found.items()))


def unit_of(rel_file: str) -> str:
    return PurePosixPath(rel_file).stem


def _component(layout: SourceLayout, rel_file: str) -> str:
    component = layout.component_of(rel_file)
    if component is None:
        raise ValueError(f"{rel_file} is in no component")
    return component


def _function_keys(
    layout: SourceLayout, raw: dict[str, RawFunction], notes: list[Diagnostic]
) -> dict[str, str]:
    """USR -> key. Two definitions that make one key: the second is left out, with a diagnostic."""
    keys: dict[str, str] = {}
    taken: set[str] = set()
    for usr, fn in sorted(raw.items()):
        types = tuple(p.type for p in fn.params)
        key = function_key(_component(layout, fn.file), unit_of(fn.file), fn.qualified_name, types)
        if key in taken:
            notes.append(Diagnostic(fn.file, fn.start_line, f"a second definition of {key} is ignored"))
            continue
        taken.add(key)
        keys[usr] = key
    return keys


def _global_key(layout: SourceLayout, g: RawGlobal) -> str:
    return global_key(_component(layout, g.file), unit_of(g.file), g.qualified_name)


def _function(
    layout: SourceLayout, fn: RawFunction, function_keys: dict[str, str], global_keys: dict[str, str]
) -> Function:
    return Function(
        key=function_keys[fn.usr],
        component=_component(layout, fn.file),
        unit=unit_of(fn.file),
        name=fn.name,
        qualified_name=fn.qualified_name,
        params=fn.params,
        return_type=fn.return_type,
        file=fn.file,
        start_line=fn.start_line,
        end_line=fn.end_line,
        class_name=fn.class_name,
        returns_value=fn.returns_value,
        calls=_keys(fn.calls, function_keys),
        reads_globals=_keys(fn.reads, global_keys),
        writes_globals=_keys({usr for kind, usr in fn.writes if kind == "global"}, global_keys),
        writes_params=tuple(sorted({name for kind, name in fn.writes if kind == "param"})),
        writes_members=MEMBER in fn.writes,
    )


def _global(layout: SourceLayout, g: RawGlobal, key: str) -> Global:
    return Global(
        key=key,
        component=_component(layout, g.file),
        unit=unit_of(g.file),
        name=g.name,
        qualified_name=g.qualified_name,
        type=g.type,
        file=g.file,
        line=g.line,
    )


def _keys(usrs: set[str], keys: dict[str, str]) -> tuple[str, ...]:
    """The model keys of the USRs the model holds, sorted; a USR outside the components is dropped."""
    return tuple(sorted({keys[usr] for usr in usrs if usr in keys}))
