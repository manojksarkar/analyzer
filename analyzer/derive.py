"""Phase 2, the part that needs no LLM: what each function and global is in the document.

published    used from another unit: a function another unit calls, a global another unit reads or
             writes. No PUBLIC/PRIVATE marking and no C++ access specifier is consulted.
direction    the first that matches: the name holds the word `set` -> `In`, the word `get` -> `Out`; it
             returns a value -> `Out`; it writes a global (itself or through a function it calls),
             what a pointer or reference parameter points at, or its own object's members -> `In`;
             otherwise `Out`.
interface id `IF_<LAYER>_<GROUP>_<UNIT>_<NN>` when published, `PIF_...` when not. Group and unit keep
             their letters only, the layer its digits too; units that give the same code share one
             count. Numbered per prefix, functions before globals, then by file and line.
printed name the class-qualified name; with its namespace when the unit has the name in two namespaces;
             with its parameter types when the unit has two functions of that name.
"""

import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from analyzer.model import Function, Global, Model, unit_key


@dataclass(frozen=True, slots=True)
class FunctionInfo:
    printed_name: str
    published: bool
    direction: str
    interface_id: str


@dataclass(frozen=True, slots=True)
class GlobalInfo:
    published: bool
    interface_id: str


@dataclass(frozen=True, slots=True)
class Derived:
    functions: dict[str, FunctionInfo]
    globals: dict[str, GlobalInfo]


def derive(model: Model, groups: Mapping[str, tuple[str, str]]) -> Derived:
    """`groups`: component id -> (layer, group)."""
    published_fns = published_functions(model.functions.values())
    published_globals = published_global_keys(model)
    ids = interface_ids(model, groups, published_fns, published_globals)
    names = printed_names(model.functions.values())
    through_calls = writes_globals_through_calls(model)
    functions = {
        key: FunctionInfo(names[key], key in published_fns, direction(fn, key in through_calls), ids[key])
        for key, fn in model.functions.items()
    }
    globals_ = {key: GlobalInfo(key in published_globals, ids[key]) for key in model.globals}
    return Derived(functions=functions, globals=globals_)


_WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z][a-z]*|[a-z]+|\d+")


def direction(fn: Function, writes_global_through_calls: bool = False) -> str:
    words = {word.lower() for word in _WORDS.findall(fn.name)}
    if "set" in words:
        return "In"
    if "get" in words or fn.returns_value:
        return "Out"
    writes = fn.writes_globals or fn.writes_params or fn.writes_members or writes_global_through_calls
    return "In" if writes else "Out"


def writes_globals_through_calls(model: Model) -> set[str]:
    """The functions that write a global themselves or through any chain of calls."""
    writers = {key for key, fn in model.functions.items() if fn.writes_globals}
    grew = True
    while grew:
        grew = False
        for key, fn in model.functions.items():
            if key not in writers and any(callee in writers for callee in fn.calls):
                writers.add(key)
                grew = True
    return writers


def published_functions(functions: Iterable[Function]) -> set[str]:
    by_key = {fn.key: fn for fn in functions}
    return {
        callee
        for fn in by_key.values()
        for callee in fn.calls
        if callee in by_key and _unit(by_key[callee]) != _unit(fn)
    }


def published_global_keys(model: Model) -> set[str]:
    used: set[str] = set()
    for fn in model.functions.values():
        for key in (*fn.reads_globals, *fn.writes_globals):
            g = model.globals.get(key)
            if g is not None and _unit(g) != _unit(fn):
                used.add(key)
    return used


def interface_ids(
    model: Model, groups: Mapping[str, tuple[str, str]], published_fns: set[str], published_globals: set[str]
) -> dict[str, str]:
    buckets: dict[str, list[tuple[int, str, int, str]]] = defaultdict(list)
    for key, fn in model.functions.items():
        prefix = "IF" if key in published_fns else "PIF"
        buckets[_stem(prefix, fn, groups)].append((0, fn.file, fn.start_line, key))
    for key, g in model.globals.items():
        prefix = "IF" if key in published_globals else "PIF"
        buckets[_stem(prefix, g, groups)].append((1, g.file, g.line, key))
    ids: dict[str, str] = {}
    for stem, entries in buckets.items():
        for number, (*_order, key) in enumerate(sorted(entries), start=1):
            ids[key] = f"{stem}_{number:02d}"
    return ids


def _stem(prefix: str, item: Function | Global, groups: Mapping[str, tuple[str, str]]) -> str:
    layer, group = groups[item.component]
    return f"{prefix}_{_code(layer, digits=True)}_{_code(group)}_{_code(item.unit)}"


def printed_names(functions: Iterable[Function]) -> dict[str, str]:
    by_unit: dict[str, list[Function]] = defaultdict(list)
    for fn in functions:
        by_unit[_unit(fn)].append(fn)
    names: dict[str, str] = {}
    for unit_functions in by_unit.values():
        short = {fn.key: _class_qualified(fn) for fn in unit_functions}
        scoped = _disambiguate(unit_functions, short, lambda fn: fn.qualified_name, distinct_only=True)
        names.update(_disambiguate(unit_functions, scoped, _with_types(scoped)))
    return names


def _with_types(names: dict[str, str]) -> Callable[[Function], str]:
    return lambda fn: f"{names[fn.key]}({_types(fn)})"


def _disambiguate(
    functions: list[Function],
    names: dict[str, str],
    longer: Callable[[Function], str],
    distinct_only: bool = False,
) -> dict[str, str]:
    """Give the longer name to every function whose name another function of the unit shares. With
    `distinct_only`, only when the longer names actually tell the functions apart."""
    groups: dict[str, list[Function]] = defaultdict(list)
    for fn in functions:
        groups[names[fn.key]].append(fn)
    out = dict(names)
    for group in groups.values():
        if len(group) < 2:
            continue
        if distinct_only and len({longer(fn) for fn in group}) < 2:
            continue
        for fn in group:
            out[fn.key] = longer(fn)
    return out


def _class_qualified(fn: Function) -> str:
    if fn.class_name is None:
        return fn.name
    return f"{fn.class_name.split('::')[-1]}::{fn.name}"


def _types(fn: Function) -> str:
    return ", ".join(p.type for p in fn.params)


def _unit(item: Function | Global) -> str:
    return unit_key(item.component, item.unit)


def _code(name: str, digits: bool = False) -> str:
    """Capitals only (`My Group 2` -> `MYGROUP`); with `digits` the digits too (`Layer1` -> `LAYER1`)."""
    return re.sub(r"[^A-Z0-9]" if digits else r"[^A-Z]", "", name.upper())
