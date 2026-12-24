"""The libclang cursor kinds the parse looks for, shared by the declarations and the bodies."""

from clang.cindex import Cursor, CursorKind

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


def is_global_var(cursor: Cursor) -> bool:
    """A variable at namespace or file scope, or a static class member."""
    parent = cursor.semantic_parent
    return cursor.kind == CursorKind.VAR_DECL and parent is not None and parent.kind in GLOBAL_PARENT_KINDS
