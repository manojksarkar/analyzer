"""Read, from one translation unit, every function definition and global definition that lies in a
component. Everything is keyed by libclang's USR here; `build` turns USRs into model keys once every file
has been read."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from clang.cindex import Cursor, CursorKind, TranslationUnit, TypeKind

from analyzer.model import Param

FUNCTION_KINDS = frozenset(
    {
        CursorKind.FUNCTION_DECL,
        CursorKind.CXX_METHOD,
        CursorKind.CONSTRUCTOR,
        CursorKind.DESTRUCTOR,
        CursorKind.FUNCTION_TEMPLATE,
    }
)
CLASS_KINDS = frozenset(
    {CursorKind.STRUCT_DECL, CursorKind.CLASS_DECL, CursorKind.UNION_DECL, CursorKind.CLASS_TEMPLATE}
)
SCOPE_KINDS = CLASS_KINDS | {CursorKind.NAMESPACE, CursorKind.LINKAGE_SPEC}
GLOBAL_PARENT_KINDS = SCOPE_KINDS | {CursorKind.TRANSLATION_UNIT}

Accept = Callable[[Cursor], str | None]
"""A cursor's root-relative file when it lies in a component, else None."""


@dataclass(frozen=True, slots=True)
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


def is_global_var(cursor: Cursor) -> bool:
    """A variable at namespace or file scope, or a static class member."""
    parent = cursor.semantic_parent
    return cursor.kind == CursorKind.VAR_DECL and parent is not None and parent.kind in GLOBAL_PARENT_KINDS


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
    return RawFunction(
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
