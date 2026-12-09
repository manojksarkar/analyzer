"""Every field Phase 1 produces must survive the hand-off to Phase 2.

In database mode the phases talk through the database, not through model/*.json, so a
field the store does not carry is a field Phase 2 never sees. Two bugs of exactly that
shape shipped together and between them wrecked every interface table:

  * `_FN_PAYLOAD_FIELDS` listed `parameters` but Phase 1 emits `params` (parser.py:2072);
    Phase 2 normalises `params` -> `parameters` and pops it (model_deriver.py:449,1180).
    The store dropped the only spelling that existed at hand-off time, so Phase 2 computed
    an empty list and 112 of 140 functions rendered as VOID.
  * `className` and `addressTakenByUnits` have no column and no edge, so the payload was
    their only route through, and they were not listed either.

These are cheap structural checks. The behavioural proof is a round-trip through a real
database in tests/unit/test_model_store.py.
"""

import os
import re
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (_ROOT, os.path.join(_ROOT, "engine")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _src(rel):
    with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


@pytest.mark.parametrize("field", ["params", "parameters", "className", "addressTakenByUnits",
                                   "returnExpr", "syntheticFromVarDecl",
                                   # SWE.4's out-parameters and mock write-backs
                                   "readsFields", "writesParams",
                                   # Direction: own members written, methods called on itself
                                   "writesMembers", "selfCallIds",
                                   # Direction rule 2 and the Output Name: a VOID return
                                   "returnsVoid",
                                   # A call that writes (S3-22): Phase 1's candidates,
                                   # Phase 2's verdict (read by SWE.4)
                                   "callArgWrites", "writesByCall"])
def test_field_is_carried_by_the_store(field):
    """Each of these reaches Phase 2 only through the payload allow-list."""
    from core.model_store import _FN_PAYLOAD_FIELDS
    assert field in _FN_PAYLOAD_FIELDS


def test_both_parameter_spellings_are_carried():
    """`params` is Phase 1's name, `parameters` is Phase 2's. The hand-off needs both:
    keeping only Phase 2's name stores a field that does not exist yet."""
    from core.model_store import _FN_PAYLOAD_FIELDS
    assert {"params", "parameters"} <= set(_FN_PAYLOAD_FIELDS)


def test_the_second_parse_walks_globals_as_well_as_calls():
    """parse_calls_and_globals() promises both walks -- and for a while did only one.

    visit_global_access is the sole producer of readsGlobalIds/writesGlobalIds AND of
    function_return_expr (parser.py:1765, on RETURN_STMT). With the call missing, the
    model had no global access at all: every function's direction came out
    "Out: accesses no globals", the transitive sets were empty, and returnExpr went to
    zero across the board. Nothing failed -- the pipeline reported success.
    """
    src = _src(os.path.join("engine", "parser.py"))
    body = src.split("def parse_calls_and_globals(", 1)[1].split("\ndef ", 1)[0]
    assert "visit_calls(tu.cursor)" in body
    assert "visit_global_access(tu.cursor)" in body


def test_global_access_has_exactly_one_top_level_entry_point():
    """The bug was a dead entry point: the two passes were merged, the old
    parse_global_access() was left behind uncalled, and the merged function forgot the
    walk. A second uncalled entry point is how that hid -- the code looked present."""
    src = _src(os.path.join("engine", "parser.py"))
    # Calls of the form `visit_global_access(tu.cursor)` -- the top-level walk of a
    # translation unit, as opposed to the visitor's own recursion into children.
    tops = re.findall(r"visit_global_access\(tu\.cursor\)", src)
    assert len(tops) == 1, f"expected exactly one top-level global-access walk, found {len(tops)}"


def test_the_parsers_function_entry_carries_returns_void():
    """Phase 1 copies each function into the model field by field; a fact recorded on the
    parse entry and not copied there never reaches the store at all (S3-23)."""
    src = _src(os.path.join("engine", "parser.py"))
    assert 'functions_dict[fid]["returnsVoid"] = True' in src
    assert 'functions_dict[fid]["callArgWrites"] = sorted(' in src


def test_globals_carry_their_class_scope():
    """Same omission, the other allow-list. parser.py sets className on a global declared
    inside a class; it has no column, so the payload is its only route. The sample project
    has no class-scoped global, which is why this one stayed latent rather than showing up
    in a document diff."""
    from core.model_store import _GLOBAL_PAYLOAD_FIELDS
    assert "className" in _GLOBAL_PAYLOAD_FIELDS


def test_every_payload_allow_list_is_covered_here():
    """If a third allow-list appears, this file should grow a case for it -- the whole
    class of bug is 'a model field with no column, no edge, and no allow-list entry'."""
    import core.model_store as ms
    lists = [n for n in dir(ms) if n.endswith("_PAYLOAD_FIELDS")]
    assert sorted(lists) == ["_FN_PAYLOAD_FIELDS", "_GLOBAL_PAYLOAD_FIELDS"], lists
