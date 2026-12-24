"""Operator kinds from libclang's syntax tree, not from tokens, so an operator inside a macro is seen too.

libclang 17+ has `clang_getCursorBinaryOperatorKind` and `clang_getCursorUnaryOperatorKind`; the Python
bindings do not wrap them yet. The values are `CXBinaryOperatorKind` and `CXUnaryOperatorKind` of
clang-c/Index.h.
"""

import ctypes
from functools import cache
from typing import Any

from clang import cindex

ADD, SUB = 6, 7
ASSIGN = 22
COMPOUND_ASSIGN = frozenset(range(23, 33))
INC_DEC = frozenset({1, 2, 3, 4})
ADDR_OF, DEREF = 5, 6
ASSIGN_METHODS = frozenset({"operator="})
UPDATE_METHODS = frozenset(
    {"operator+=", "operator-=", "operator*=", "operator/=", "operator%=", "operator&=", "operator|=",
     "operator^=", "operator<<=", "operator>>=", "operator++", "operator--"}
)  # fmt: skip


@cache
def _lib() -> Any:
    lib = cindex.conf.lib
    for name in ("clang_getCursorBinaryOperatorKind", "clang_getCursorUnaryOperatorKind"):
        function = getattr(lib, name)
        function.argtypes = [cindex.Cursor]
        function.restype = ctypes.c_int
    return lib


def binary_kind(cursor: cindex.Cursor) -> int:
    return int(_lib().clang_getCursorBinaryOperatorKind(cursor))


def unary_kind(cursor: cindex.Cursor) -> int:
    return int(_lib().clang_getCursorUnaryOperatorKind(cursor))
