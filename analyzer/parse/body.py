"""Read one function body: what it calls, the globals it reads, and where its writes land.

A write lands on a target: a global (`("global", usr)`), a parameter the caller passed (`("param", name)`)
or the function's own object (`MEMBER`). A static member is a global however it is reached (`this->s_x`,
`obj.s_x`).

  lvalue                         target
  g / g.m / g[i]                 global g
  r / r.m (r a reference param)  param r
  *p / p->m / p[i]               what p points to: param p, global g for `&g`, `g.a + i`, `&g.a[i]`,
                                 the object for `this`, what a local pointer was last pointed at
  m / this->m (in a method)      MEMBER

A pointer moved along an array (`p + i`, `p++`) points into the same variable; a pointer a call returns,
or one read out of a member (`p->next`), points to another object: no target.

Writes: `=`, compound assignments, `++`, `--`, a class object's `operator=` and update operators. A call
can write too: it is kept as a `CallSite` and resolved once every function is known (`writes.py`).
"""

from dataclasses import dataclass, field

from clang.cindex import Cursor, CursorKind, TypeKind

from analyzer.parse.kinds import FUNCTION_KINDS, is_global_var
from analyzer.parse.operators import (
    ADD,
    ADDR_OF,
    ASSIGN,
    ASSIGN_METHODS,
    COMPOUND_ASSIGN,
    DEREF,
    INC_DEC,
    SUB,
    UPDATE_METHODS,
    binary_kind,
    unary_kind,
)

Target = tuple[str, str]
MEMBER: Target = ("member", "")
POINTER_KINDS = frozenset({TypeKind.POINTER, TypeKind.INCOMPLETEARRAY, TypeKind.CONSTANTARRAY})
ARRAY_KINDS = frozenset({TypeKind.INCOMPLETEARRAY, TypeKind.CONSTANTARRAY})
REFERENCE_KINDS = frozenset({TypeKind.LVALUEREFERENCE, TypeKind.RVALUEREFERENCE})
WRAPPER_KINDS = frozenset(
    {
        CursorKind.UNEXPOSED_EXPR,
        CursorKind.PAREN_EXPR,
        CursorKind.CSTYLE_CAST_EXPR,
        CursorKind.CXX_STATIC_CAST_EXPR,
        CursorKind.CXX_REINTERPRET_CAST_EXPR,
        CursorKind.CXX_CONST_CAST_EXPR,
        CursorKind.CXX_FUNCTIONAL_CAST_EXPR,
    }
)


@dataclass(frozen=True, slots=True)
class CallSite:
    """One call: where each pointer or reference argument and the object point, and, for a callee the
    project may not define, which of its parameters can write (a non-const pointer or reference)."""

    callee: str
    args: tuple[tuple[int, Target], ...]
    object: Target | None
    writable_params: frozenset[int]
    const_method: bool


@dataclass
class BodyFacts:
    calls: set[str] = field(default_factory=set)
    reads: set[str] = field(default_factory=set)
    writes: set[Target] = field(default_factory=set)
    call_sites: list[CallSite] = field(default_factory=list)


def read_body(body: Cursor, params: dict[str, str], is_method: bool) -> BodyFacts:
    """`params`: parameter USR -> `pointer`, `reference` or `value`."""
    reader = _Reader(params, is_method)
    reader.visit(body)
    return reader.facts


def param_kind(parm: Cursor) -> str:
    kind = parm.type.get_canonical().kind
    if kind in REFERENCE_KINDS:
        return "reference"
    if kind in POINTER_KINDS:
        return "pointer"
    return "value"


class _Reader:
    def __init__(self, params: dict[str, str], is_method: bool) -> None:
        self.params = params
        self.is_method = is_method
        self.aliases: dict[str, Target | None] = {}
        self.references: dict[str, Target | None] = {}
        self.write_only: set[int] = set()
        self.facts = BodyFacts()

    def visit(self, node: Cursor) -> None:
        kind = node.kind
        if kind == CursorKind.CALL_EXPR:
            self._call(node)
        elif kind in (CursorKind.DECL_REF_EXPR, CursorKind.MEMBER_REF_EXPR):
            decl = node.referenced
            if decl is not None and is_global_var(decl) and node.hash not in self.write_only:
                self.facts.reads.add(decl.get_usr())
        elif kind == CursorKind.VAR_DECL:
            self._local(node)
        lhs, rhs, also_read = _write_target(node)
        if lhs is not None:
            self._write(lhs, rhs, also_read)
        for child in node.get_children():
            self.visit(child)

    def _write(self, expr: Cursor, value: Cursor | None, also_read: bool) -> None:
        target = self.lvalue(expr)
        if target is None:
            if value is not None:
                self._repoint(expr, value)
            return
        if target != MEMBER or self.is_method:
            self.facts.writes.add(target)
        if not also_read and target[0] == "global":
            self.write_only.add(_strip(expr).hash)

    def lvalue(self, expr: Cursor) -> Target | None:
        """Where a write to `expr` lands."""
        node = _strip(expr)
        is_ref = node.kind in (CursorKind.DECL_REF_EXPR, CursorKind.MEMBER_REF_EXPR)
        decl = node.referenced if is_ref else None
        if decl is not None and is_global_var(decl):
            return ("global", decl.get_usr())
        if node.kind == CursorKind.DECL_REF_EXPR:
            if decl is None:
                return None
            if self.params.get(decl.get_usr()) == "reference":
                return ("param", decl.spelling)
            return self.references.get(decl.get_usr())
        if node.kind == CursorKind.MEMBER_REF_EXPR:
            base = _object_expr(node)
            if base is None:
                return MEMBER
            return self.pointee(base) if _is_pointer(base) else self.lvalue(base)
        if node.kind == CursorKind.ARRAY_SUBSCRIPT_EXPR:
            base = next(node.get_children(), None)
            return self.pointee(base) if base is not None else None
        if node.kind == CursorKind.UNARY_OPERATOR and unary_kind(node) == DEREF:
            child = next(node.get_children(), None)
            return self.pointee(child) if child is not None else None
        return None

    def pointee(self, expr: Cursor) -> Target | None:
        """What the pointer (or array) `expr` points into."""
        node = _strip(expr)
        kind = node.kind
        if kind == CursorKind.CXX_THIS_EXPR:
            return MEMBER
        if kind == CursorKind.UNARY_OPERATOR:
            op, child = unary_kind(node), next(node.get_children(), None)
            if child is None:
                return None
            if op == ADDR_OF:
                return self.lvalue(child)
            return self.pointee(child) if op in INC_DEC else None
        if kind == CursorKind.BINARY_OPERATOR and binary_kind(node) in (ADD, SUB):
            pointer = next((c for c in node.get_children() if _is_pointer(c)), None)
            return self.pointee(pointer) if pointer is not None else None
        if kind == CursorKind.DECL_REF_EXPR:
            return self._pointee_of_variable(node)
        if kind in (CursorKind.MEMBER_REF_EXPR, CursorKind.ARRAY_SUBSCRIPT_EXPR) and _is_array(node):
            return self.lvalue(node)
        return None

    def _pointee_of_variable(self, node: Cursor) -> Target | None:
        decl = node.referenced
        if decl is None:
            return None
        usr = decl.get_usr()
        if is_global_var(decl):
            return ("global", usr)
        if usr in self.params:
            return ("param", decl.spelling) if self.params[usr] != "value" else None
        return self.aliases.get(usr)

    def _local(self, node: Cursor) -> None:
        """A local pointer remembers what it points into; a local reference, what it names."""
        init = _object_expr(node)
        if node.type.get_canonical().kind in REFERENCE_KINDS:
            self.references[node.get_usr()] = self.lvalue(init) if init is not None else None
        elif _is_pointer(node):
            self.aliases[node.get_usr()] = self.pointee(init) if init is not None else None

    def _repoint(self, expr: Cursor, value: Cursor) -> None:
        """`p = <pointer>` for a local pointer `p`: remember where it points now."""
        node = _strip(expr)
        if node.kind != CursorKind.DECL_REF_EXPR:
            return
        decl = node.referenced
        if decl is not None and decl.get_usr() not in self.params and _is_pointer(node):
            self.aliases[decl.get_usr()] = self.pointee(value)

    def _call(self, node: Cursor) -> None:
        callee = node.referenced
        if callee is None or callee.kind not in FUNCTION_KINDS:
            return
        self.facts.calls.add(callee.get_usr())
        if callee.spelling in ASSIGN_METHODS or callee.spelling in UPDATE_METHODS:
            return
        params = list(callee.get_arguments())
        args: list[tuple[int, Target]] = []
        for index, arg in enumerate(node.get_arguments()):
            if index >= len(params):
                break
            target = self._argument(arg, params[index])
            if target is not None:
                args.append((index, target))
        self.facts.call_sites.append(
            CallSite(
                callee=callee.get_usr(),
                args=tuple(args),
                object=self._object(node, callee),
                writable_params=frozenset(i for i, p in enumerate(params) if _can_write(p)),
                const_method=callee.kind == CursorKind.CXX_METHOD and callee.is_const_method(),
            )
        )

    def _argument(self, arg: Cursor, param: Cursor) -> Target | None:
        kind = param.type.get_canonical().kind
        if kind in REFERENCE_KINDS:
            return self.lvalue(arg)
        if kind in POINTER_KINDS:
            return self.pointee(arg)
        return None

    def _object(self, node: Cursor, callee: Cursor) -> Target | None:
        if callee.kind != CursorKind.CXX_METHOD or callee.is_static_method():
            return None
        member = next((c for c in node.get_children() if c.kind == CursorKind.MEMBER_REF_EXPR), None)
        if member is None:
            return MEMBER
        base = _object_expr(member)
        if base is None:
            return MEMBER
        return self.pointee(base) if _is_pointer(base) else self.lvalue(base)


def _write_target(node: Cursor) -> tuple[Cursor | None, Cursor | None, bool]:
    """What an assignment, compound assignment, `++` or `--` writes, the value a plain `=` assigns, and
    whether the target is read too; all None for anything else. A class object's `=` is a call to its
    `operator=`."""
    kind = node.kind
    if kind in (CursorKind.BINARY_OPERATOR, CursorKind.COMPOUND_ASSIGNMENT_OPERATOR):
        op = binary_kind(node)
        if op == ASSIGN or op in COMPOUND_ASSIGN:
            children = list(node.get_children())
            value = children[1] if op == ASSIGN and len(children) == 2 else None
            return (children[0] if children else None), value, op != ASSIGN
    elif kind == CursorKind.UNARY_OPERATOR and unary_kind(node) in INC_DEC:
        return next(node.get_children(), None), None, True
    elif kind == CursorKind.CALL_EXPR:
        callee = node.referenced
        if callee is not None and callee.kind == CursorKind.CXX_METHOD:
            if callee.spelling in ASSIGN_METHODS:
                return next(node.get_children(), None), None, False
            if callee.spelling in UPDATE_METHODS:
                return next(node.get_children(), None), None, True
    return None, None, False


def _object_expr(node: Cursor) -> Cursor | None:
    """The expression child of a member reference or a variable's initializer, past any `Base::` or type
    reference written before it."""
    return next((c for c in node.get_children() if c.kind.is_expression()), None)


def _strip(node: Cursor) -> Cursor:
    while node.kind in WRAPPER_KINDS:
        child = next(node.get_children(), None)
        if child is None:
            break
        node = child
    return node


def _is_pointer(node: Cursor) -> bool:
    return node.type.get_canonical().kind in POINTER_KINDS


def _is_array(node: Cursor) -> bool:
    return node.type.get_canonical().kind in ARRAY_KINDS


def _can_write(param: Cursor) -> bool:
    """A non-const pointer or reference parameter."""
    canonical = param.type.get_canonical()
    if canonical.kind not in POINTER_KINDS | REFERENCE_KINDS:
        return False
    pointee = canonical.get_pointee() if canonical.kind not in ARRAY_KINDS else canonical.element_type
    return not pointee.is_const_qualified()
