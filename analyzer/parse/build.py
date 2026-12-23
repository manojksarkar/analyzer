"""Every translation unit's results into one model: USRs become keys, and a function seen in several
translation units (a header's inline function) is kept once."""

from collections.abc import Iterable
from pathlib import PurePosixPath

from analyzer.model import Diagnostic, Function, Global, Model, Unit, function_key, global_key, unit_key
from analyzer.parse.extract import Extracted, RawFunction, RawGlobal
from analyzer.parse.layout import SourceLayout


def build_model(layout: SourceLayout, parts: Iterable[Extracted], diagnostics: Iterable[Diagnostic]) -> Model:
    raw_functions: dict[str, RawFunction] = {}
    raw_globals: dict[str, RawGlobal] = {}
    for part in parts:
        for usr, fn in sorted(part.functions.items()):
            raw_functions.setdefault(usr, fn)
        for usr, g in sorted(part.globals.items()):
            raw_globals.setdefault(usr, g)
    notes = list(diagnostics)
    functions: dict[str, Function] = {}
    for _usr, fn in sorted(raw_functions.items()):
        function = _function(layout, fn)
        if function.key in functions:
            notes.append(
                Diagnostic(fn.file, fn.start_line, f"a second definition of {function.key} is ignored")
            )
            continue
        functions[function.key] = function
    globals_ = {g.key: g for g in (_global(layout, raw) for _usr, raw in sorted(raw_globals.items()))}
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


def _function(layout: SourceLayout, fn: RawFunction) -> Function:
    component, unit = _component(layout, fn.file), unit_of(fn.file)
    return Function(
        key=function_key(component, unit, fn.qualified_name, tuple(p.type for p in fn.params)),
        component=component,
        unit=unit,
        name=fn.name,
        qualified_name=fn.qualified_name,
        params=fn.params,
        return_type=fn.return_type,
        file=fn.file,
        start_line=fn.start_line,
        end_line=fn.end_line,
        class_name=fn.class_name,
        returns_value=fn.returns_value,
    )


def _global(layout: SourceLayout, g: RawGlobal) -> Global:
    component, unit = _component(layout, g.file), unit_of(g.file)
    return Global(
        key=global_key(component, unit, g.qualified_name),
        component=component,
        unit=unit,
        name=g.name,
        qualified_name=g.qualified_name,
        type=g.type,
        file=g.file,
        line=g.line,
    )
