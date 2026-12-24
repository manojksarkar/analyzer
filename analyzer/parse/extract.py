"""Read, from one translation unit, every function definition and global definition that lies in a
component. Everything is keyed by libclang's USR here; `build` turns USRs into model keys once every file
has been read. What a body does is read by `body.py`."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from clang.cindex import Cursor, CursorKind, TranslationUnit, TypeKind

from analyzer.model import Param
from analyzer.parse.body import CallSite, Target, param_kind, read_body
from analyzer.parse.kinds import CLASS_KINDS, FUNCTION_KINDS, SCOPE_KINDS, is_global_var

Accept = Callable[[Cursor], str | None]
"""A cursor's root-relative file when it lies in a component, else None."""


@dataclass
class RawFunction:
    usr: str
    name: str
    qualified_name: str
    params: tuple[Param, ...]
    return_type: str
    file: str
    start_line: int
    end_line: int
    class_name: str | None
    returns_value: bool
    calls: set[str] = field(default_factory=set)
    reads: set[str] = field(default_factory=set)
    writes: set[Target] = field(default_factory=set)
    """Grows when `writes.py` adds what the function's calls write."""
    call_sites: list[CallSite] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class RawGlobal:
    usr: str
    name: str
    qualified_name: str
    type: str
    file: str
    line: int


@dataclass
class Extracted:
    functions: dict[str, RawFunction] = field(default_factory=dict)
    globals: dict[str, RawGlobal] = field(default_factory=dict)


def extract(tu: TranslationUnit, accept: Accept) -> Extracted:
    out = Extracted()
    for cursor in _declarations(tu.cursor):
        if not cursor.is_definition():
            continue
        is_function = cursor.kind in FUNCTION_KINDS
        if not is_function and not is_global_var(cursor):
            continue
        rel = accept(cursor)
        if rel is None:
            continue
        if is_function:
            fn = _function(cursor, rel)
            out.functions.setdefault(fn.usr, fn)
        else:
            g = RawGlobal(
                cursor.get_usr(),
                cursor.spelling,
                qualified_name(cursor),
                cursor.type.spelling,
                rel,
                cursor.location.line,
            )
            out.globals.setdefault(g.usr, g)
    return out


def qualified_name(cursor: Cursor) -> str:
    """The enclosing namespaces and classes joined with `::`; anonymous ones are left out."""
    parts = [cursor.spelling]
    parent = cursor.semantic_parent
    while parent is not None and parent.kind != CursorKind.TRANSLATION_UNIT:
        if parent.kind in SCOPE_KINDS and parent.spelling:
            parts.append(parent.spelling)
        parent = parent.semantic_parent
    return "::".join(reversed(parts))


def _declarations(root: Cursor) -> Iterator[Cursor]:
    for cursor in root.get_children():
        yield cursor
        if cursor.kind in SCOPE_KINDS:
            yield from _declarations(cursor)


def _function(cursor: Cursor, rel: str) -> RawFunction:
    parms = [p for p in cursor.get_children() if p.kind == CursorKind.PARM_DECL]
    parent = cursor.semantic_parent
    in_class = parent is not None and parent.kind in CLASS_KINDS
    fn = RawFunction(
        usr=cursor.get_usr(),
        name=cursor.spelling,
        qualified_name=qualified_name(cursor),
        params=tuple(Param(p.spelling, p.type.spelling) for p in parms),
        return_type=cursor.result_type.spelling,
        file=rel,
        start_line=cursor.extent.start.line,
        end_line=cursor.extent.end.line,
        class_name=qualified_name(parent) if in_class else None,
        returns_value=cursor.result_type.get_canonical().kind != TypeKind.VOID,
    )
    body = next((c for c in cursor.get_children() if c.kind == CursorKind.COMPOUND_STMT), None)
    if body is not None:
        facts = read_body(body, {p.get_usr(): param_kind(p) for p in parms}, in_class)
        fn.calls, fn.reads, fn.writes = facts.calls, facts.reads, facts.writes
        fn.call_sites = facts.call_sites
    return fn
