"""
Control Flow Graph (CFG) builder.

Traverses the libclang AST of a function body and produces a ControlFlowGraph
(nodes + directed edges) that precisely represents the C++ control flow.

Rules (ABSOLUTE — never change):
  - Structural truth comes only from the AST; no heuristics.
  - Loop back-edges are always explicit.
  - break → after-loop / after-switch.
  - continue → loop head.
  - return → END node.
  - All open (fall-through) exits connect to the next sequential node.
"""

import logging
import re
from typing import Callable, Dict, List, Optional, Tuple

import clang.cindex as ci

from ast_engine.parser import SourceExtractor, skipped_lines
from models import CfgEdge, CfgNode, ControlFlowGraph, FunctionEntry, NodeType

logger = logging.getLogger(__name__)

# Cursor kinds that break sequential grouping and need dedicated CFG nodes
_CONTROL_FLOW_KINDS = frozenset({
    ci.CursorKind.IF_STMT,
    ci.CursorKind.FOR_STMT,
    ci.CursorKind.WHILE_STMT,
    ci.CursorKind.DO_STMT,
    ci.CursorKind.CXX_FOR_RANGE_STMT,
    ci.CursorKind.SWITCH_STMT,
    ci.CursorKind.RETURN_STMT,
    ci.CursorKind.BREAK_STMT,
    ci.CursorKind.CONTINUE_STMT,
    ci.CursorKind.CXX_TRY_STMT,
    ci.CursorKind.GOTO_STMT,
    ci.CursorKind.LABEL_STMT,
})

# Matches any assertion macro call — no line-start anchor so finditer()
# can locate ASSERTs at any column position within a source line.
# Uses `*` (not `?`) for the prefix group so macros with multiple ALL-CAPS
# prefix segments are covered: ASSERT, POS_ASSERT, UTIL_DEBUG_ASSERT, etc.
_ASSERT_RE = re.compile(
    r'(?:assert|static_assert|(?:[A-Z][A-Z0-9_]*_)*ASSERT)\s*\(',
    re.ASCII,
)


def _collect_assert_locations(src_lines: List[str]) -> frozenset:
    """Scan source lines once and return every ASSERT call site as (line, col).

    Both values are 1-indexed, matching libclang's cursor.extent.start
    line/column convention.  The frozenset is built once per CFGBuilder
    instance so CFG traversal does O(1) set-lookups instead of per-cursor
    regex matches.

    Using finditer (not match) means ASSERTs are found at any column —
    handles standalone calls, inline calls, and any indentation level.
    """
    locs: set = set()
    for i, text in enumerate(src_lines, start=1):
        for m in _ASSERT_RE.finditer(text):
            locs.add((i, m.start() + 1))   # m.start() is 0-indexed → +1
    return frozenset(locs)


def _is_assert_stmt(cursor: ci.Cursor, assert_locs: frozenset) -> bool:
    """Return True if cursor originates from an ASSERT/assert macro call.

    Looks up (line, col) of cursor.extent.start in the pre-scanned set.
    cursor.extent.start maps to the macro call site in the user's source
    for both single-level and nested macro chains — verified empirically.

    O(1) frozenset lookup — no regex, no source text read per cursor call.

    Must be called BEFORE _CONTROL_FLOW_KINDS dispatch.
    """
    try:
        return (cursor.extent.start.line,
                cursor.extent.start.column) in assert_locs
    except Exception:
        return False


# (node_id, edge_label_or_None) — edges waiting to connect to next node
OpenExits = List[Tuple[str, Optional[str]]]


class CFGBuilder:
    """
    Builds a ControlFlowGraph for a single C++ function.

    Usage:
        builder = CFGBuilder(source_lines, max_stmts, max_lines)
        cfg = builder.build(func_cursor, func_entry)
    """

    def __init__(self, source_lines: List[str],
                 max_stmts: int = 5, max_lines: int = 10) -> None:
        self._src = source_lines
        self._skipped: set = set()        # lines of an `#if` branch the build leaves out
        self._assert_locs = _collect_assert_locations(source_lines)
        self._max_stmts = max_stmts
        self._max_lines = max_lines

        self._counter = 0
        self._nodes: Dict[str, CfgNode] = {}
        self._edges: List[CfgEdge] = []
        self._labels: Dict[str, str] = {}              # label_name → entry node_id
        self._gotos: List[Tuple[str, str]] = []         # (goto_node_id, label_name)

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def build(self, func_cursor: ci.Cursor,
              func_entry: FunctionEntry) -> ControlFlowGraph:
        """Build and return the CFG for func_entry."""
        if func_cursor.location.file:
            self._skipped = skipped_lines(func_cursor.translation_unit,
                                          func_cursor.location.file.name)

        param_str = _params_str(func_entry.params)
        start = self._new_node(
            NodeType.START,
            f"{func_entry.qualified_name}({param_str})",
            func_entry.line, func_entry.line,
        )
        end = self._new_node(
            NodeType.END, "End",
            func_entry.end_line, func_entry.end_line,
        )

        body = _get_body(func_cursor)
        if body is None:
            self._edge(start.node_id, end.node_id)
        else:
            entry_id, opens, returns, _, _ = self._process_compound(body)

            if entry_id:
                self._edge(start.node_id, entry_id)
            else:
                self._edge(start.node_id, end.node_id)

            for (nid, lbl) in opens:
                self._edge(nid, end.node_id, lbl)
            for nid in returns:
                self._edge(nid, end.node_id)

            # Resolve deferred goto → label edges.
            # Both goto and label may appear in any order in the source,
            # so resolution must happen after the full body is traversed.
            for goto_id, label_name in self._gotos:
                target_id = self._labels.get(label_name)
                if target_id:
                    self._edge(goto_id, target_id)
                else:
                    logger.warning("goto target label '%s' not found in "
                                   "function '%s'",
                                   label_name, func_entry.qualified_name)

        return ControlFlowGraph(
            function_key=func_entry.key,
            qualified_name=func_entry.qualified_name,
            source_file=func_entry.file,
            start_line=func_entry.line,
            end_line=func_entry.end_line,
            nodes=self._nodes,
            edges=self._edges,
            entry_node_id=start.node_id,
            exit_node_ids=[end.node_id],
        )

    # ------------------------------------------------------------------
    # Node / edge helpers
    # ------------------------------------------------------------------

    def _new_id(self) -> str:
        self._counter += 1
        return f"N{self._counter}"

    def _new_node(self, ntype: NodeType, raw: str,
                  sl: int, el: int) -> CfgNode:
        nid = self._new_id()
        node = CfgNode(node_id=nid, node_type=ntype,
                       raw_code=raw.strip(), start_line=sl, end_line=el)
        self._nodes[nid] = node
        return node

    def _edge(self, src: str, tgt: str,
              label: Optional[str] = None) -> None:
        self._edges.append(CfgEdge(source=src, target=tgt, label=label))

    def _connect_open(self, opens: OpenExits, to_id: str) -> None:
        for (nid, lbl) in opens:
            self._edge(nid, to_id, lbl)

    def _holds_control_flow(self, cursor: ci.Cursor) -> bool:
        """True for a `{ ... }` block written inside a statement list that holds a
        return, break, branch or loop, directly or in a block nested in it.

        Such a block is not a plain action: folded into one box, its `return`
        or `break` was lost, and the box flowed on to the next statement -- a
        Return pointing at the next step, a braced `case X: { ...; break; }`
        falling into the next case. A block of plain statements stays one box."""
        if cursor.kind != ci.CursorKind.COMPOUND_STMT:
            return False
        for child in cursor.get_children():
            if _is_assert_stmt(child, self._assert_locs):
                continue
            if child.kind in _CONTROL_FLOW_KINDS or self._holds_control_flow(child):
                return True
        return False

    def _src_text(self, cursor: ci.Cursor) -> str:
        ext = cursor.extent
        return SourceExtractor.get_extent_text(
            self._src,
            ext.start.line, ext.end.line,
            ext.start.column, ext.end.column,
            self._skipped,
        )

    # ------------------------------------------------------------------
    # Statement dispatcher
    # ------------------------------------------------------------------

    def _process_stmt(self, cursor: ci.Cursor):
        """
        Process any statement cursor.
        Returns (entry_id, open_exits, return_nodes, break_nodes, continue_nodes).
        """
        k = cursor.kind
        if k == ci.CursorKind.COMPOUND_STMT:
            return self._process_compound(cursor)
        if k == ci.CursorKind.IF_STMT:
            return self._process_if(cursor)
        if k in (ci.CursorKind.FOR_STMT, ci.CursorKind.CXX_FOR_RANGE_STMT):
            return self._process_for(cursor)
        if k == ci.CursorKind.WHILE_STMT:
            return self._process_while(cursor)
        if k == ci.CursorKind.DO_STMT:
            return self._process_do_while(cursor)
        if k == ci.CursorKind.SWITCH_STMT:
            return self._process_switch(cursor)
        if k == ci.CursorKind.RETURN_STMT:
            return self._process_return(cursor)
        if k == ci.CursorKind.BREAK_STMT:
            return self._process_break(cursor)
        if k == ci.CursorKind.CONTINUE_STMT:
            return self._process_continue(cursor)
        if k == ci.CursorKind.CXX_TRY_STMT:
            return self._process_try(cursor)
        if k == ci.CursorKind.GOTO_STMT:
            return self._process_goto(cursor)
        if k == ci.CursorKind.LABEL_STMT:
            return self._process_label(cursor)
        # Default: treat as an action node
        raw = self._src_text(cursor)
        node = self._new_node(NodeType.ACTION, raw,
                              cursor.extent.start.line,
                              cursor.extent.end.line)
        return (node.node_id, [(node.node_id, None)], [], [], [])

    # ------------------------------------------------------------------
    # Compound statement (sequential block)
    # ------------------------------------------------------------------

    def _process_compound(self, cursor: ci.Cursor):
        pending: List[ci.Cursor] = []
        current_open: OpenExits = []
        first_entry: Optional[str] = None
        all_returns: List[str] = []
        all_breaks: List[str] = []
        all_continues: List[str] = []

        def flush():
            nonlocal current_open, first_entry
            if not pending:
                return
            for seg in self._segment(pending):
                raw = self._seg_text(seg)
                node = self._new_node(NodeType.ACTION, raw,
                                      seg[0].extent.start.line,
                                      seg[-1].extent.end.line)
                self._connect_open(current_open, node.node_id)
                if first_entry is None:
                    first_entry = node.node_id
                current_open = [(node.node_id, None)]
            pending.clear()

        for child in cursor.get_children():
            # Filter ASSERT macros before kind dispatch: some expand to IF_STMT
            # which would otherwise become a DECISION node.
            if _is_assert_stmt(child, self._assert_locs):
                continue
            if child.kind in _CONTROL_FLOW_KINDS or self._holds_control_flow(child):
                flush()
                entry, opens, rets, brks, conts = self._process_stmt(child)
                if entry is not None:
                    self._connect_open(current_open, entry)
                    if first_entry is None:
                        first_entry = entry
                current_open = opens
                all_returns.extend(rets)
                all_breaks.extend(brks)
                all_continues.extend(conts)
            else:
                pending.append(child)

        flush()
        return (first_entry, current_open, all_returns, all_breaks, all_continues)

    # ------------------------------------------------------------------
    # if / else-if / else
    # ------------------------------------------------------------------

    def _process_if(self, cursor: ci.Cursor):
        children = list(cursor.get_children())
        if len(children) < 2:
            return (None, [], [], [], [])

        cond = children[0]
        then_c = children[1]
        else_c = children[2] if len(children) > 2 else None

        dec = self._new_node(NodeType.DECISION, self._src_text(cond),
                             cond.extent.start.line, cond.extent.end.line)

        then_entry, then_opens, then_rets, then_brks, then_conts = \
            self._process_stmt(then_c)
        if then_entry:
            self._edge(dec.node_id, then_entry, "Yes")
        else:
            # An empty branch -- `{ }`, or one an #if whose macro is off or an
            # ASSERT emptied -- goes on to the next statement. It used to get no
            # arrow at all, and that side of the decision was missing.
            then_opens = [(dec.node_id, "Yes")] + then_opens

        all_rets = list(then_rets)
        all_brks = list(then_brks)
        all_conts = list(then_conts)

        if else_c:
            else_entry, else_opens, else_rets, else_brks, else_conts = \
                self._process_stmt(else_c)
            if else_entry:
                self._edge(dec.node_id, else_entry, "No")
            else:
                else_opens = [(dec.node_id, "No")] + else_opens
            open_exits = then_opens + else_opens
            all_rets.extend(else_rets)
            all_brks.extend(else_brks)
            all_conts.extend(else_conts)
        else:
            # No-else: decision "No" path goes forward
            open_exits = [(dec.node_id, "No")] + then_opens

        return (dec.node_id, open_exits, all_rets, all_brks, all_conts)

    # ------------------------------------------------------------------
    # for / range-based for
    # ------------------------------------------------------------------

    def _process_for(self, cursor: ci.Cursor):
        is_range = cursor.kind == ci.CursorKind.CXX_FOR_RANGE_STMT
        header = _for_header_text(cursor, self._src_text(cursor))

        loop = self._new_node(NodeType.LOOP_HEAD, header,
                              cursor.extent.start.line,
                              cursor.extent.start.line)

        children = list(cursor.get_children())
        body = children[-1] if children else None

        if body is None:
            return (loop.node_id, [(loop.node_id, "No")], [], [], [])

        b_entry, b_opens, b_rets, b_brks, b_conts = self._process_stmt(body)
        if b_entry:
            self._edge(loop.node_id, b_entry, "Yes")
        else:
            self._edge(loop.node_id, loop.node_id, "Yes")   # empty body: loops on itself

        # Body fall-through and continues → back to loop head
        for (nid, lbl) in b_opens:
            self._edge(nid, loop.node_id, lbl)
        for nid in b_conts:
            self._edge(nid, loop.node_id)

        open_exits = [(loop.node_id, "No")] + [(b, None) for b in b_brks]
        return (loop.node_id, open_exits, b_rets, [], [])

    # ------------------------------------------------------------------
    # while
    # ------------------------------------------------------------------

    def _process_while(self, cursor: ci.Cursor):
        children = list(cursor.get_children())
        if len(children) < 2:
            return (None, [], [], [], [])

        cond, body = children[0], children[1]
        loop = self._new_node(NodeType.LOOP_HEAD, self._src_text(cond),
                              cond.extent.start.line, cond.extent.end.line)

        b_entry, b_opens, b_rets, b_brks, b_conts = self._process_stmt(body)
        if b_entry:
            self._edge(loop.node_id, b_entry, "Yes")
        else:
            self._edge(loop.node_id, loop.node_id, "Yes")   # empty body: loops on itself

        for (nid, lbl) in b_opens:
            self._edge(nid, loop.node_id, lbl)
        for nid in b_conts:
            self._edge(nid, loop.node_id)

        open_exits = [(loop.node_id, "No")] + [(b, None) for b in b_brks]
        return (loop.node_id, open_exits, b_rets, [], [])

    # ------------------------------------------------------------------
    # do-while
    # ------------------------------------------------------------------

    def _process_do_while(self, cursor: ci.Cursor):
        children = list(cursor.get_children())
        if len(children) < 2:
            return (None, [], [], [], [])

        body_c, cond_c = children[0], children[1]

        b_entry, b_opens, b_rets, b_brks, b_conts = self._process_stmt(body_c)

        loop = self._new_node(NodeType.LOOP_HEAD,
                              f"do-while: {self._src_text(cond_c)}",
                              cond_c.extent.start.line, cond_c.extent.end.line)

        # Body fall-through and continues → condition check
        for (nid, lbl) in b_opens:
            self._edge(nid, loop.node_id, lbl)
        for nid in b_conts:
            self._edge(nid, loop.node_id)

        # Condition True → back to body start
        if b_entry:
            self._edge(loop.node_id, b_entry, "Yes")
        else:
            # Empty body: the condition is the whole loop -- entered first, loops on itself.
            self._edge(loop.node_id, loop.node_id, "Yes")
            b_entry = loop.node_id

        open_exits = [(loop.node_id, "No")] + [(b, None) for b in b_brks]
        return (b_entry, open_exits, b_rets, [], [])

    # ------------------------------------------------------------------
    # switch / case / default
    # ------------------------------------------------------------------

    def _process_switch(self, cursor: ci.Cursor):
        children = list(cursor.get_children())
        if not children:
            return (None, [], [], [], [])

        cond = children[0]
        sw = self._new_node(NodeType.SWITCH_HEAD, self._src_text(cond),
                            cond.extent.start.line, cond.extent.end.line)

        body = children[1] if len(children) > 1 else None
        all_rets: List[str] = []
        all_conts: List[str] = []
        open_exits: OpenExits = []

        if body and body.kind == ci.CursorKind.COMPOUND_STMT:
            open_exits, all_rets, all_conts = self._process_switch_body(sw.node_id, body)

        # If no cases connected, switch head is open exit
        if not open_exits:
            open_exits = [(sw.node_id, None)]

        # A `break` ends the switch; a `continue` belongs to the enclosing loop, so
        # it is passed out (it used to be dropped, leaving its box a dead end).
        return (sw.node_id, open_exits, all_rets, [], all_conts)

    def _process_switch_body(self, sw_id: str,
                              body: ci.Cursor) -> Tuple[OpenExits, List[str], List[str]]:
        """
        Process the COMPOUND_STMT of a switch statement.

        No intermediate CASE/DEFAULT_CASE nodes are created.  Instead the
        switch head connects directly to the first statement of each case
        body.  The case value appears only as the Mermaid edge label, which
        avoids the redundancy of having both an edge labelled "case 1" AND
        a box labelled "Case: 1".

        Fallthrough is handled in two ways:
          1. Empty case (no body statements): its edge label is accumulated
             and attached to the next non-empty case's first statement node,
             producing  sw -->|case 1| N  and  sw -->|case 2| N  for the
             same node N.
          2. Fall-through body (previous case has statements but no break):
             a direct edge is added from the last node of the previous case
             body to the first node of the next, matching C++ semantics.
        """
        cases = self._flatten_switch_cases(body)

        open_exits: OpenExits = []
        all_rets: List[str] = []
        all_conts: List[str] = []
        prev_open: OpenExits = []       # open exits carried forward for fallthrough
        pending_labels: List[str] = []  # edge labels waiting for next non-empty case

        for label, body_stmts in cases:
            pending_labels.append(label)

            if body_stmts:
                e, opens, rets, brks, conts = self._process_case_stmts(body_stmts)
                all_conts.extend(conts)
                if e is not None:
                    # Connect switch head → first body node for every accumulated label
                    for lbl in pending_labels:
                        self._edge(sw_id, e, lbl)
                    pending_labels = []
                    # Connect fallthrough from previous case body (if any)
                    self._connect_open(prev_open, e)
                all_rets.extend(rets)
                open_exits.extend([(b, None) for b in brks])
                prev_open = opens
            # else: empty case — accumulate label, keep prev_open unchanged

        # Trailing empty cases (no body at all) exit directly after the switch
        for lbl in pending_labels:
            open_exits.append((sw_id, lbl))

        # Last case without a break falls through to after-switch
        open_exits.extend(prev_open)
        return open_exits, all_rets, all_conts

    def _flatten_switch_cases(
            self,
            body: ci.Cursor,
    ) -> List[Tuple[str, List[ci.Cursor]]]:
        """
        Flatten the COMPOUND_STMT of a switch into an ordered list of
        (edge_label, body_stmts) pairs.

        libclang represents consecutive empty fallthrough cases by nesting:
            case 1:          →  CASE_STMT(1)  children: [val=1, CASE_STMT(2)]
            case 2: stmt;    →  CASE_STMT(2)  children: [val=2, stmt]

        Recursing through this nesting gives a flat, ordered list that
        _process_switch_body can iterate uniformly.

        A `case X:` whose X clang cannot resolve -- an enum value or a macro of a
        header it could not find -- has no CASE_STMT at all: clang drops the label and
        leaves the case's statements loose in the body. Those labels are read back
        from the source text (`_flatten_with_dropped_labels`), or the whole branch
        would be missing from the flowchart.
        """
        dropped = self._dropped_case_labels(body)
        if dropped:
            return self._flatten_with_dropped_labels(body, dropped)

        result: List[Tuple[str, List[ci.Cursor]]] = []

        def collect(cursor: ci.Cursor) -> None:
            if cursor.kind == ci.CursorKind.CASE_STMT:
                children = list(cursor.get_children())
                val_text = self._src_text(children[0]) if children else "?"
                label = f"case {val_text}"
                stmts: List[ci.Cursor] = []
                for c in children[1:]:
                    if c.kind in (ci.CursorKind.CASE_STMT,
                                  ci.CursorKind.DEFAULT_STMT):
                        result.append((label, stmts))
                        collect(c)   # recurse into nested case/default
                        return
                    stmts.append(c)
                result.append((label, stmts))

            elif cursor.kind == ci.CursorKind.DEFAULT_STMT:
                children = list(cursor.get_children())
                stmts = []
                for c in children:
                    if c.kind in (ci.CursorKind.CASE_STMT,
                                  ci.CursorKind.DEFAULT_STMT):
                        result.append(("default", stmts))
                        collect(c)
                        return
                    stmts.append(c)
                result.append(("default", stmts))

        for child in body.get_children():
            if child.kind in (ci.CursorKind.CASE_STMT,
                              ci.CursorKind.DEFAULT_STMT):
                collect(child)
            elif result:
                # Sibling statement (e.g. break) that clang places at
                # the COMPOUND_STMT level rather than as a child of the
                # preceding CASE_STMT.  Append it to the most recent
                # case's body so break / goto / etc. are not lost.
                last_label, last_stmts = result[-1]
                result[-1] = (last_label, last_stmts + [child])

        return result

    # -- case labels clang dropped ---------------------------------------

    _CASE_KINDS = (ci.CursorKind.CASE_STMT, ci.CursorKind.DEFAULT_STMT)

    def _case_cursors(self, body: ci.Cursor) -> List[ci.Cursor]:
        """Every CASE/DEFAULT clang kept in a switch body: its direct children, and the
        ones nested in them (`case 1: case 2: stmt;` nests 2 in 1)."""
        found: List[ci.Cursor] = []

        def walk(cursor: ci.Cursor) -> None:
            found.append(cursor)
            for c in cursor.get_children():
                if c.kind in self._CASE_KINDS:
                    walk(c)

        for child in body.get_children():
            if child.kind in self._CASE_KINDS:
                walk(child)
        return found

    def _dropped_case_labels(self, body: ci.Cursor) -> List[Tuple[int, str]]:
        """(offset, edge label) of each `case ...:` / `default:` written directly in a switch
        body that clang made no CASE/DEFAULT statement for. Empty for a switch clang
        understood, which is every switch of code whose headers are all found.

        Read from the body's own tokens, at its own brace depth: a label of a switch nested
        in a case is that switch's, and is found when it is processed.
        """
        try:
            tokens = list(body.get_tokens())
        except Exception:                                   # no token stream: nothing to recover
            return []
        kept = {(c.location.line, c.location.column) for c in self._case_cursors(body)}
        labels: List[Tuple[int, str]] = []
        braces = parens = 0
        i, n = 0, len(tokens)
        while i < n:
            tok = tokens[i]
            sp = tok.spelling
            if sp == "{":
                braces += 1
            elif sp == "}":
                braces -= 1
            elif sp in ("(", "["):
                parens += 1
            elif sp in (")", "]"):
                parens -= 1
            elif braces == 1 and parens == 0 and sp in ("case", "default"):
                # the label ends at its own colon: not one inside (...) or of a `?:`
                j, depth, ternary = i + 1, 0, 0
                while j < n:
                    s = tokens[j].spelling
                    if s in ("(", "["):
                        depth += 1
                    elif s in (")", "]"):
                        depth -= 1
                    elif s == "?":
                        ternary += 1
                    elif s == ":" and depth == 0:
                        if ternary == 0:
                            break
                        ternary -= 1
                    elif s in (";", "{", "}"):
                        j = n                               # not a label after all
                        break
                    j += 1
                if j < n and (tok.location.line, tok.location.column) not in kept:
                    if sp == "default":
                        text = "default"
                    else:
                        first, colon = tokens[i + 1], tokens[j]
                        value = SourceExtractor.get_extent_text(
                            self._src, first.extent.start.line, colon.extent.start.line,
                            first.extent.start.column, colon.extent.start.column,
                            self._skipped)
                        text = "case " + " ".join(value.split())
                    labels.append((tok.extent.start.offset, text))
                if j < n:
                    i = j
            i += 1
        return labels

    def _flatten_with_dropped_labels(
            self,
            body: ci.Cursor,
            dropped: List[Tuple[int, str]],
    ) -> List[Tuple[str, List[ci.Cursor]]]:
        """`_flatten_switch_cases` for a body with labels clang dropped: every label -- clang's
        and the ones read from the source -- in source order, each with the statements written
        between it and the next label. That is what the plain walk gives a switch clang
        understood; here the statements of a dropped case sit loose in the body, and by
        position is the only way to tell whose they are. Statements before the first label
        are unreachable and left out, as there.
        """
        labels: List[Tuple[int, str]] = list(dropped)
        stmts: List[Tuple[int, ci.Cursor]] = []

        def take(cursor: ci.Cursor) -> None:
            children = list(cursor.get_children())
            if cursor.kind == ci.CursorKind.CASE_STMT:
                value = self._src_text(children[0]) if children else "?"
                labels.append((cursor.extent.start.offset, f"case {value}"))
                children = children[1:]
            else:
                labels.append((cursor.extent.start.offset, "default"))
            for c in children:
                if c.kind in self._CASE_KINDS:
                    take(c)
                else:
                    stmts.append((c.extent.start.offset, c))

        for child in body.get_children():
            if child.kind in self._CASE_KINDS:
                take(child)
            else:
                stmts.append((child.extent.start.offset, child))

        labels.sort(key=lambda item: item[0])
        stmts.sort(key=lambda item: item[0])
        result: List[Tuple[str, List[ci.Cursor]]] = []
        for k, (offset, label) in enumerate(labels):
            end = labels[k + 1][0] if k + 1 < len(labels) else None
            result.append((label, [c for o, c in stmts
                                   if o > offset and (end is None or o < end)]))
        return result

    def _process_case_stmts(self, stmts: List[ci.Cursor]):
        """Process statement list inside a case body (may contain sub-control-flow)."""
        pending: List[ci.Cursor] = []
        current_open: OpenExits = []
        first_entry: Optional[str] = None
        all_rets: List[str] = []
        all_brks: List[str] = []
        all_conts: List[str] = []

        def flush():
            nonlocal current_open, first_entry
            if not pending:
                return
            for seg in self._segment(pending):
                raw = self._seg_text(seg)
                node = self._new_node(NodeType.ACTION, raw,
                                      seg[0].extent.start.line,
                                      seg[-1].extent.end.line)
                self._connect_open(current_open, node.node_id)
                if first_entry is None:
                    first_entry = node.node_id
                current_open = [(node.node_id, None)]
            pending.clear()

        for s in stmts:
            # Nested CASE_STMT inside a case means fallthrough — stop here
            if s.kind in (ci.CursorKind.CASE_STMT, ci.CursorKind.DEFAULT_STMT):
                break
            # Filter ASSERT macros before kind dispatch (same reason as _process_compound)
            if _is_assert_stmt(s, self._assert_locs):
                continue
            if s.kind in _CONTROL_FLOW_KINDS or self._holds_control_flow(s):
                flush()
                entry, opens, rets, brks, conts = self._process_stmt(s)
                if entry is not None:
                    self._connect_open(current_open, entry)
                    if first_entry is None:
                        first_entry = entry
                current_open = opens
                all_rets.extend(rets)
                all_brks.extend(brks)
                all_conts.extend(conts)
            else:
                pending.append(s)

        flush()
        return (first_entry, current_open, all_rets, all_brks, all_conts)

    # ------------------------------------------------------------------
    # return / break / continue
    # ------------------------------------------------------------------

    def _process_return(self, cursor: ci.Cursor):
        node = self._new_node(NodeType.RETURN, self._src_text(cursor),
                              cursor.extent.start.line, cursor.extent.end.line)
        return (node.node_id, [], [node.node_id], [], [])

    def _process_break(self, cursor: ci.Cursor):
        node = self._new_node(NodeType.BREAK, "break",
                              cursor.extent.start.line, cursor.extent.end.line)
        return (node.node_id, [], [], [node.node_id], [])

    def _process_continue(self, cursor: ci.Cursor):
        node = self._new_node(NodeType.CONTINUE, "continue",
                              cursor.extent.start.line, cursor.extent.end.line)
        return (node.node_id, [], [], [], [node.node_id])

    # ------------------------------------------------------------------
    # goto / label
    # ------------------------------------------------------------------

    def _process_goto(self, cursor: ci.Cursor):
        """Process a goto statement.

        goto is terminal — it transfers control to the target label and does
        NOT fall through to the next sequential statement.  The actual edge
        to the label is deferred and resolved in build() after the entire
        function body has been traversed (the label may appear later).
        """
        raw = self._src_text(cursor)
        node = self._new_node(NodeType.ACTION, raw,
                              cursor.extent.start.line,
                              cursor.extent.end.line)
        # Extract target label name from "goto <name>;" source text
        label = raw.replace("goto", "", 1).strip().rstrip(";").strip()
        if label:
            self._gotos.append((node.node_id, label))
        # No open exits — goto terminates sequential flow (like return)
        return (node.node_id, [], [], [], [])

    def _process_label(self, cursor: ci.Cursor):
        """Process a labeled statement (e.g. ``fail: sink = -1;``).

        Registers the label name → entry node mapping so deferred goto
        edges can be resolved later.  The labeled sub-statement is
        processed normally and participates in sequential flow (code can
        fall through into a label from above).
        """
        label_name = cursor.spelling
        if not label_name:
            # Fallback: extract from source text ("fail: ..." → "fail")
            raw = self._src_text(cursor)
            label_name = raw.split(":")[0].strip()

        children = list(cursor.get_children())
        # LABEL_STMT has one child: the sub-statement after the colon
        sub = children[-1] if children else None

        if sub is None:
            # Label with no sub-statement (shouldn't happen in valid C++)
            node = self._new_node(NodeType.ACTION, f"{label_name}:",
                                  cursor.extent.start.line,
                                  cursor.extent.start.line)
            self._labels[label_name] = node.node_id
            return (node.node_id, [(node.node_id, None)], [], [], [])

        entry, opens, rets, brks, conts = self._process_stmt(sub)

        if entry is not None:
            self._labels[label_name] = entry
            # Carry the name onto the node itself. The label is not a node, so
            # this is the only place it survives serialization.
            if entry in self._nodes:
                self._nodes[entry].goto_label = label_name
        else:
            # Sub-statement produced no entry — create passthrough node
            node = self._new_node(NodeType.ACTION, f"{label_name}:",
                                  cursor.extent.start.line,
                                  cursor.extent.start.line)
            self._labels[label_name] = node.node_id
            entry = node.node_id
            opens = [(node.node_id, None)]

        return (entry, opens, rets, brks, conts)

    # ------------------------------------------------------------------
    # try / catch
    # ------------------------------------------------------------------

    def _process_try(self, cursor: ci.Cursor):
        children = list(cursor.get_children())
        if not children:
            return (None, [], [], [], [])

        try_node = self._new_node(NodeType.TRY_HEAD, "try",
                                  cursor.extent.start.line,
                                  cursor.extent.start.line)

        # First child = try body
        b_entry, b_opens, b_rets, b_brks, b_conts = \
            self._process_stmt(children[0])
        if b_entry:
            self._edge(try_node.node_id, b_entry)

        all_opens: OpenExits = list(b_opens)
        all_rets = list(b_rets)

        for catch_c in children[1:]:
            if catch_c.kind != ci.CursorKind.CXX_CATCH_STMT:
                continue

            exc_type = _catch_exception_type(catch_c)
            catch_node = self._new_node(NodeType.CATCH,
                                        f"catch ({exc_type})",
                                        catch_c.extent.start.line,
                                        catch_c.extent.end.line)
            self._edge(try_node.node_id, catch_node.node_id, "exception")

            catch_body = _get_body(catch_c)
            if catch_body:
                ce, co, cr, _, _ = self._process_compound(catch_body)
                if ce:
                    self._edge(catch_node.node_id, ce)
                all_opens.extend(co)
                all_rets.extend(cr)
            else:
                all_opens.append((catch_node.node_id, None))

        return (try_node.node_id, all_opens, all_rets, b_brks, b_conts)

    # ------------------------------------------------------------------
    # Statement segmentation
    # ------------------------------------------------------------------

    def _segment(self, stmts: List[ci.Cursor]) -> List[List[ci.Cursor]]:
        """Split a list of sequential statements into size-bounded segments."""
        segments: List[List[ci.Cursor]] = []
        current: List[ci.Cursor] = []
        line_count = 0

        for s in stmts:
            s_lines = s.extent.end.line - s.extent.start.line + 1
            if current and (len(current) >= self._max_stmts
                            or line_count + s_lines > self._max_lines):
                segments.append(current)
                current = []
                line_count = 0
            current.append(s)
            line_count += s_lines

        if current:
            segments.append(current)

        return segments or [[]]

    def _seg_text(self, stmts: List[ci.Cursor]) -> str:
        """Combine source text of a segment."""
        return "\n".join(self._src_text(s) for s in stmts if s)


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _get_body(cursor: ci.Cursor) -> Optional[ci.Cursor]:
    """Find the COMPOUND_STMT child of a function or catch cursor."""
    for child in cursor.get_children():
        if child.kind == ci.CursorKind.COMPOUND_STMT:
            return child
    return None


def _params_str(params: List[dict]) -> str:
    return ", ".join(
        f"{p.get('type', '')} {p.get('name', '')}".strip()
        for p in params
    )


def _for_header_text(cursor: ci.Cursor, full_text: str) -> str:
    """Extract the for() header (without the body braces)."""
    for child in cursor.get_children():
        if child.kind == ci.CursorKind.COMPOUND_STMT:
            body_start = child.extent.start
            cur_start = cursor.extent.start
            if body_start.line == cur_start.line:
                offset = body_start.column - cur_start.column
                return full_text[:offset].strip()
            else:
                line_offset = body_start.line - cur_start.line
                return "\n".join(full_text.splitlines()[:line_offset]).strip()
    return full_text.split("{")[0].strip()


def _catch_exception_type(catch_cursor: ci.Cursor) -> str:
    """Extract exception type from a CXX_CATCH_STMT cursor."""
    for child in catch_cursor.get_children():
        if child.kind in (ci.CursorKind.VAR_DECL, ci.CursorKind.PARM_DECL):
            t = child.type.spelling
            return t if t else child.spelling
    return "..."
