"""Writes that reach a static data member through a FIELD.

`StatCounters::s_counts.inserts++` is the shape a cache insert has in firmware: a void
function, named for what it does rather than Set/Get, whose only effect is a bump of one
counter inside a shared struct. Its In/Out direction is decided entirely by rule 3 of the
3.17 precedence (model_deriver.main) -- the name carries no Set/Get and there is no return
value -- so it comes down to whether the parser put the member in the WRITE set.

Two independent things have to hold for that, and each one fails the same way:

  * `x++` must register as a write. The operator is the LAST token in the postfix form,
    so a check of tokens[0] alone sees only `++x` (parser._is_inc_dec_op).
  * that write must be carried down the MEMBER_REF_EXPR to its base, or the walker
    records `s_counts` from the `.inserts` access alone, with is_write lost on the way.

Either miss is worse than dropping the access, because the fallback is to record a READ --
and a read-only bump reads out as Out, the exact inverse of the truth.

Parsed from the real SampleCppProject fixture rather than an inline snippet, so the fixture
cannot drift away from the test. Needs libclang, so the module skips without it
(see test_define_conditional.py).
"""
import os
import sys

import pytest

pytestmark = pytest.mark.unit

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ENGINE = os.path.join(PROJECT_ROOT, "engine")

if _ENGINE not in sys.path:
    sys.path.insert(0, _ENGINE)

from model_deriver import _name_words  # noqa: E402

DIAG = os.path.join(PROJECT_ROOT, "SampleCppProject", "Layer1", "Diag")
FIXTURE = os.path.join(DIAG, "ClassStatics.cpp")


@pytest.fixture(scope="module")
def parser_mod():
    """Import parser.py (reads argv at import; also configures libclang)."""
    old_argv = sys.argv
    sys.argv = ["parser.py", PROJECT_ROOT]
    try:
        import parser as P
    except Exception as e:  # libclang missing / load failure
        pytest.skip(f"parser/libclang unavailable: {e}")
    finally:
        sys.argv = old_argv
    yield P


@pytest.fixture(scope="module")
def access(parser_mod):
    """{function name: (writes, reads)} of qualified global names, over the real fixture."""
    return _walk(parser_mod, FIXTURE)[0]


def _walk(P, fixture):
    """({function name: (writes, reads)}, {function name: written pointer params}) for one
    translation unit of the real fixture."""
    from clang import cindex

    # The visibility macros are the project's own; define them away rather than pulling in
    # the macro config, which is not what this test is about.
    args = ["-x", "c++", "-std=c++14", f"-I{DIAG}",
            "-DPUBLIC=", "-DPRIVATE=", "-DPROTECTED="]
    tu = cindex.Index.create().parse(fixture, args=args)

    # The fixture must COMPILE, not merely parse. Clang error-recovers from an access
    # violation and hands the walker a usable AST, so an invalid fixture can sit here for
    # months passing every assertion below -- which is exactly what `statBumpPrivate`
    # writing a private member did until the `friend` declaration was added.
    fatal = [d.spelling for d in tu.diagnostics if d.severity >= 3]
    assert not fatal, f"fixture does not compile: {fatal}"

    # is_project_file gates on the configured component map; the walker's own logic is what
    # is under test. Module-level state is shared with every other test that imports parser,
    # so it is cleared going in and left clean going out.
    real = P.is_project_file
    P.is_project_file = lambda _p: True
    try:
        P.globals_data.clear()
        P.functions.clear()
        P.global_access_reads.clear()
        P.global_access_writes.clear()
        P._visited_global_access_keys.clear()
        P.param_writes.clear()
        P.visit_definitions(tu.cursor)
        P.visit_global_access(tu.cursor)

        def gname(vid):
            return P.globals_data.get(vid, {}).get("qualifiedName", vid)

        out, params, ids = {}, {}, {}

        def walk(c):
            if c.kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD) \
                    and c.is_definition() and c.spelling:
                k = P.get_function_key(c)
                out[c.spelling] = (
                    {gname(v) for v in P.global_access_writes.get(k, set())},
                    {gname(v) for v in P.global_access_reads.get(k, set())},
                )
                params[c.spelling] = set(P.param_writes.get(k, set()))
                ids[c.spelling] = (set(P.global_access_writes.get(k, set()))
                                   | set(P.global_access_reads.get(k, set())))
            for ch in c.get_children():
                walk(ch)

        walk(tu.cursor)
        # The entry each qualified name is recorded under where this TU holds its definition.
        defs = {g["qualifiedName"]: vid for vid, g in P.globals_data.items()
                if g.get("isDefinition")}
        result = (out, params, ids, defs)
    finally:
        P.is_project_file = real
        P.globals_data.clear()
        P.functions.clear()
        P.global_access_reads.clear()
        P.global_access_writes.clear()
        P._visited_global_access_keys.clear()
        P.param_writes.clear()
    return result


COUNTS = "StatCounters::s_counts"


class TestTheAggregateMemberIsAGlobal:
    def test_the_struct_typed_static_member_is_recorded(self, access):
        """A static member of aggregate type is storage like any other; the type is
        irrelevant to whether it is an interface."""
        touched = set()
        for writes, reads in access.values():
            touched |= writes | reads
        assert COUNTS in touched


class TestFieldWrites:
    """Each one is void and free of Get/Set, so the write set alone decides direction."""

    def test_postfix_bump_of_a_field_is_a_write(self, access):
        writes, reads = access["statInsertCache"]
        assert COUNTS in writes, "s_counts.inserts++ must be a WRITE -> In"
        assert COUNTS not in reads, "a pure bump is not a read"

    def test_assignment_to_a_field_is_a_write(self, access):
        writes, reads = access["statPrimeCache"]
        assert COUNTS in writes
        assert COUNTS not in reads

    def test_compound_assignment_to_a_field_is_both(self, access):
        """`+=` consults the old value before storing the new one, so the member is in
        both sets -- writing decides the direction, the read still has to be recorded for
        the SWE.4 precondition that sets the member up."""
        writes, reads = access["statAddCacheHits"]
        assert COUNTS in writes
        assert COUNTS in reads

    def test_reading_a_field_is_not_a_write(self, access):
        """The mirror case: a walker that logged every member access as a write would pass
        all three above and fail here."""
        writes, reads = access["statReadCacheHits"]
        assert COUNTS in reads
        assert COUNTS not in writes, "reading a field must not be recorded as a write -> Out"


class TestNamingTheMemberDirectlyStillWorks:
    """The shapes that were already in the fixture, so a regression cannot hide behind the
    new cases."""

    def test_bump_of_a_scalar_member(self, access):
        writes, _ = access["statBumpPublic"]
        assert "StatCounters::s_publicCount" in writes

    def test_read_of_a_scalar_member(self, access):
        writes, reads = access["statReadPublic"]
        assert "StatCounters::s_publicCount" in reads
        assert not writes


class TestTheNameRuleDoesNotDecideThese:
    """Rule 1 runs before the global-access rule, so a false Set/Get match would settle the
    direction without ever consulting the write set."""

    @pytest.mark.parametrize("name", [
        "statInsertCache", "statPrimeCache", "statAddCacheHits", "statReadCacheHits",
    ])
    def test_no_setter_or_getter_word(self, name):
        words = _name_words(name)
        assert "set" not in words, f"'{name}' contains the letters of 'set' but is not a setter"
        assert "get" not in words

    def test_insert_is_one_word(self):
        """The specific trap: 'Insert' would match a substring test for 'set'."""
        assert _name_words("InsertCache") == {"insert", "cache"}


# ---------------------------------------------------------------------------------------
# A static member reached THROUGH AN OBJECT: `this->s_x`, `obj.s_x`, `ref.s_x`, `ptr->s_x`.
# Clang gives this spelling a MEMBER_REF_EXPR, like a field, where `Cls::s_x` and a bare
# `s_x` give a DECL_REF_EXPR -- and the walker used to record only the second. Fixture:
# Diag/StaticViaObject.{h,cpp} and StaticViaObjectUser.cpp (a second unit, so a second TU).
# ---------------------------------------------------------------------------------------

VIA = os.path.join(DIAG, "StaticViaObject.cpp")
VIA_USER = os.path.join(DIAG, "StaticViaObjectUser.cpp")

MARK = "ViaCounters::s_mark"                    # protected
PUB = "ViaCounters::s_public"
PAIR = "ViaCounters::s_pair"
PRIV = "ViaCounters::s_private"
SEEN = "ViaCounters::s_seenOnlyViaObject"
CAP = "ViaLimits::s_cap"                        # in-class initialised, in an orphan header


@pytest.fixture(scope="module")
def via(parser_mod):
    """Both translation units, walked one at a time as the parser walks them."""
    own = _walk(parser_mod, VIA)
    other = _walk(parser_mod, VIA_USER)
    merged = tuple({**a, **b} for a, b in zip(own[:3], other[:3]))
    return merged + (own[3],)


class TestStaticMemberThroughAnObject:
    """Every function's EXACT read and write sets. Exact, not `in`: a global that must stay
    out -- the object named only to reach the member -- is as much the point as the member."""

    @pytest.mark.parametrize("fn, writes, reads", [
        # this->
        ("bumpThis",             {MARK}, set()),
        ("peekThis",             set(),  {MARK}),
        ("orThis",               {MARK}, {MARK}),          # |= reads the old value
        ("bumpPairThis",         {PAIR}, set()),           # through a field of the member
        ("getAndBump",           {MARK}, {MARK}),
        ("bumpAndReturn",        {MARK}, {MARK}),
        # through a local object, a pointer, a reference, an array element
        ("viaBumpLocalObject",   {PUB},  set()),
        ("viaBumpByPointer",     {PUB},  {PUB}),           # +=
        ("viaBumpPrivateByRef",  {PRIV}, set()),
        ("viaBumpArrayElement",  {PUB},  set()),
        # through a global object / a global pointer: those two are in NEITHER set
        ("viaBumpGlobalObject",  {PUB},  set()),
        ("viaBumpGlobalPointer", {PUB},  set()),
        # an in-class-initialised static with no definition anywhere
        ("viaReadCap",           set(),  {CAP}),
        # from the other translation unit, where the reference resolves to the declaration
        ("markFromDerived",      {MARK}, set()),
        ("viaReadFromOtherUnit", set(),  {SEEN}),
    ])
    def test_the_member_is_recorded(self, via, fn, writes, reads):
        got_w, got_r = via[0][fn]
        assert got_w == writes, f"{fn} writes"
        assert got_r == reads, f"{fn} reads"

    @pytest.mark.parametrize("fn", [
        "touchField",       # this->m_count is a FIELD of the object, not a global
        "callsBumpThis",    # writes only through a callee -- phase 2's transitive set
        "viaDriveDerived",  # calls only
        "viaDriveAll",      # calls only
    ])
    def test_nothing_is_recorded(self, via, fn):
        assert via[0][fn] == (set(), set()), fn

    @pytest.mark.parametrize("fn", ["viaBumpByPointer", "viaBumpPrivateByRef"])
    def test_the_object_is_not_an_output_parameter(self, via, fn):
        """`p->s_public += 2` stores into the member, which does not live inside `*p`. The
        FIELD form (`p->n = 1`) does write through p and is recorded; this one must not be."""
        assert via[1][fn] == set(), fn

    def test_this_arrow_lands_on_the_same_entry_as_the_qualified_name(self, via):
        """`this->s_mark` must resolve to the entry `ViaCounters::s_mark` resolves to -- the
        DEFINITION where the translation unit holds one -- or one variable is split in two,
        with its reads and writes divided between the halves."""
        defs = via[3]
        assert via[2]["bumpThis"] == {defs[MARK]}
        assert via[2]["viaBumpGlobalObject"] == {defs[PUB]}


class TestTheFieldFormIsUnchanged:
    """The FIELD branch shares the MEMBER_REF_EXPR case with the new one; a write through a
    field must still reach its base -- including when the base is a static member reached
    through `this->` (bumpPairThis above) or named directly (below)."""

    def test_field_of_a_named_static_member_is_still_a_write(self, access):
        writes, _ = access["statInsertCache"]
        assert COUNTS in writes

    def test_a_named_protected_member_through_a_field_is_still_a_write(self, access):
        writes, reads = access["bumpNsPlain"]
        assert writes == {"NsCounters::var"} and not reads


# ---------------------------------------------------------------------------------------
# A method's own member variables (review SWE3-025, SWE3_WIKI SWE3-UI-05 rows 3-4): a void
# method that writes one -- itself, through a method it calls on its own object, or through
# a local pointer it points there -- is In, like one that writes a global. Fixture:
# Direction/MemberWrites.{h,cpp}; App/Main.cpp calls every public method of MwTable.
# ---------------------------------------------------------------------------------------

MW_DIR = os.path.join(PROJECT_ROOT, "SampleCppProject", "Layer1", "Direction")
MW = os.path.join(MW_DIR, "MemberWrites.cpp")


def _clear_member_state(P):
    for store in (P.globals_data, P.functions, P.global_access_reads, P.global_access_writes,
                  P.param_writes, P.member_writes, P.self_calls, P._local_aliases,
                  P.call_graph, P.reverse_call_graph, P.call_arg_writes, P.virtual_callees):
        store.clear()
    P._visited_global_access_keys.clear()
    P._visited_call_keys.clear()


@pytest.fixture(scope="module")
def members(parser_mod):
    """{method: {"members", "globals", "self", "params", "returnType"}} over the real fixture:
    the own members it writes, the globals it writes, the methods it calls on its own object,
    the parameters it writes through."""
    from clang import cindex

    P = parser_mod
    tu = cindex.Index.create().parse(MW, args=["-x", "c++", "-std=c++14", f"-I{MW_DIR}"])
    fatal = [d.spelling for d in tu.diagnostics if d.severity >= 3]
    assert not fatal, f"fixture does not compile: {fatal}"
    real = P.is_project_file
    P.is_project_file = lambda _p: True
    try:
        _clear_member_state(P)
        P.visit_definitions(tu.cursor)
        P.visit_global_access(tu.cursor)
        P.visit_calls(tu.cursor)
        names = {}
        for c in tu.cursor.walk_preorder():
            if c.kind == cindex.CursorKind.CXX_METHOD and c.is_definition():
                names[P.get_function_key(c)] = (c.spelling, c.result_type.spelling)
        out = {}
        for k, (name, ret) in names.items():
            out[name] = {
                "members": set(P.member_writes.get(k, ())),
                "globals": {P.globals_data.get(v, {}).get("qualifiedName", v)
                            for v in P.global_access_writes.get(k, ())},
                "self": {names.get(c, (c,))[0] for c, _ in P.self_calls.get(k, ())},
                "params": set(P.param_writes.get(k, ())),
                "returnType": ret,
            }
    finally:
        P.is_project_file = real
        _clear_member_state(P)
    return out


class TestOwnMemberWrites:
    """Every method's EXACT sets: what must stay out -- another object's member, a pointer a
    function returns -- is as much the point as what goes in."""

    @pytest.mark.parametrize("fn, written", [
        ("mwDeleteEntry", {"MwTable::m_table", "MwTable::m_used"}),   # m_x[i] = 0, m_x--
        ("mwBumpBase",    {"MwBase::m_cx"}),                          # MwBase::m_cx.a++
        ("mwMarkRow",     {"MwTable::m_rows"}),                       # a local reference to it
        ("mwBaseReset",   {"MwBase::m_baseCount"}),
        ("mwHelperReset", {"MwHelper::m_n"}),
        ("mwClearAll",    set()),     # only through mwDeleteEntry: Phase 2 follows it
        ("mwResetAll",    set()),     # only through MwBase::mwBaseReset
        ("mwInsertX",     set()),     # a global, not a member (below)
        ("mwDump",        set()),     # reads only
        ("mwCopyTo",      set()),     # other.m_used: another object's (a parameter, below)
        ("mwResetHelper", set()),     # helper.mwHelperReset(): another object's
        ("mwFind",        set()),     # returns &m_rows[id]: an address, no write
        ("mwMarkFound",   set()),     # through a pointer mwFind returns: not followed
    ])
    def test_the_members_written(self, members, fn, written):
        assert members[fn]["members"] == written, fn

    def test_a_global_written_through_a_local_pointer(self, members):
        """`MwEntry* bbx = &MwBase::s_block.xa[id]; bbx->a = id;` writes the static member."""
        assert members["mwInsertX"]["globals"] == {"MwBase::s_block"}

    def test_no_other_method_writes_a_global(self, members):
        assert {fn for fn, m in members.items() if m["globals"]} == {"mwInsertX"}

    @pytest.mark.parametrize("fn, called", [
        ("mwClearAll",    {"mwDeleteEntry"}),   # f()
        ("mwResetAll",    {"mwBaseReset"}),     # Base::f()
        ("mwMarkFound",   {"mwFind"}),
        ("mwResetHelper", set()),               # helper.f(): not its own object
    ])
    def test_the_methods_called_on_its_own_object(self, members, fn, called):
        assert members[fn]["self"] == called, fn


class TestMemberWritesDecideDirection:
    """Phase 2 (`derive_directions`) over the parser's facts for the fixture."""

    @pytest.fixture(scope="class")
    def directions(self, members):
        from model_deriver import derive_directions

        functions = {
            fn: {"qualifiedName": f"MwTable::{fn}", "returnType": m["returnType"],
                 "writesMembers": sorted(m["members"]),
                 "selfCallIds": sorted(m["self"]),
                 "writesGlobalIds": sorted(m["globals"]),
                 "writesParams": sorted(m["params"])}
            for fn, m in members.items()
        }
        for f in functions.values():
            for k in ("writesMembers", "selfCallIds", "writesGlobalIds", "writesParams"):
                if not f[k]:
                    del f[k]
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction", [
        ("mwDeleteEntry", "In"),
        ("mwClearAll",    "In"),
        ("mwResetAll",    "In"),
        ("mwBumpBase",    "In"),
        ("mwInsertX",     "In"),
        ("mwMarkRow",     "In"),
        ("mwDump",        "Out"),
        ("mwCopyTo",      "In"),     # other.m_used, through its reference parameter
        ("mwResetHelper", "Out"),
        ("mwMarkFound",   "Out"),
        ("mwFind",        "Out"),    # returns a value
    ])
    def test_direction(self, directions, fn, direction):
        assert directions[fn]["direction"] == direction, directions[fn]["directionReason"]

    def test_the_reason_names_the_members(self, directions):
        assert directions["mwDeleteEntry"]["directionReason"] == \
            "In: writes member variable(s) m_table, m_used directly."
        assert directions["mwClearAll"]["directionReason"] == \
            "In: writes member variable(s) through its own methods: " \
            "m_table (via mwDeleteEntry); m_used (via mwDeleteEntry)."

    def test_a_global_still_comes_first(self, directions):
        assert directions["mwInsertX"]["directionReason"].startswith("In: writes global(s)")

    def test_a_value_returned_still_means_out(self):
        """Rule 2 is before the member rule: writing a member does not make it In."""
        from model_deriver import derive_directions

        fns = {"f": {"qualifiedName": "C::count", "returnType": "int",
                     "writesMembers": ["C::m_n"]}}
        derive_directions(fns, {})
        assert fns["f"]["direction"] == "Out"


# ---------------------------------------------------------------------------------------
# A write through a pointer or reference parameter (SWE3_WIKI SWE3-UI-05 rows 3-4): what
# `pNode->length = ...` writes is the caller's object, so a void function is In, like one
# that writes a global. Moving the pointer (`p = p->next`) and writing a parameter passed by
# value write only its own copy. Fixture: Direction/ParamWrites.{h,cpp}; App/Main.cpp calls
# every function in it.
# ---------------------------------------------------------------------------------------

PW = os.path.join(MW_DIR, "ParamWrites.cpp")


@pytest.fixture(scope="module")
def params(parser_mod):
    """{function: {"params", "own", "globals", "members", "returnType"}} over the real
    fixture: the parameters the walker saw written through, the function's own parameter
    names, and anything else it writes."""
    from clang import cindex

    P = parser_mod
    tu = cindex.Index.create().parse(PW, args=["-x", "c++", "-std=c++14", f"-I{MW_DIR}"])
    fatal = [d.spelling for d in tu.diagnostics if d.severity >= 3]
    assert not fatal, f"fixture does not compile: {fatal}"
    real = P.is_project_file
    P.is_project_file = lambda _p: True
    try:
        _clear_member_state(P)
        P.visit_definitions(tu.cursor)
        P.visit_global_access(tu.cursor)
        out = {}
        for c in tu.cursor.walk_preorder():
            if c.kind in (cindex.CursorKind.FUNCTION_DECL, cindex.CursorKind.CXX_METHOD) \
                    and c.is_definition() and c.location.file \
                    and c.location.file.name.endswith("ParamWrites.cpp"):
                k = P.get_function_key(c)
                out[c.spelling] = {
                    "params": set(P.param_writes.get(k, ())),
                    "own": {a.spelling for a in c.get_arguments()},
                    "globals": set(P.global_access_writes.get(k, ())),
                    "members": set(P.member_writes.get(k, ())),
                    "returnType": c.result_type.spelling,
                    # (callee name, index, target): a call that may write an argument (S3-22)
                    "calls": {(cn, ci, tgt) for _ck, cn, ci, tgt in P.call_arg_writes.get(k, ())},
                }
    finally:
        P.is_project_file = real
        _clear_member_state(P)
    return out


class TestParamWrites:
    """Every function's EXACT set: what writes only its own copy is as much the point as
    what reaches the caller."""

    @pytest.mark.parametrize("fn, written", [
        ("pwDeleteNode",   {"pNode"}),   # pNode->length; P_PwNode is a pointer by typedef
        ("pwClearNode",    {"pNode"}),   # Node* spelled out
        ("pwResetNode",    {"node"}),    # a reference
        ("pwFillBuffer",   {"buf"}),     # *(buf + i)
        ("pwStepFill",     {"buf"}),     # *buf++; n-- steps its own copy
        ("pwClearViaCopy", {"pNode"}),   # cur = pNode; cur->length
        ("pwMarkViaRef",   {"pNode"}),   # PwNode& node = *pNode; node.length
        ("pwWalk",         set()),       # pNode = pNode->next moves the copy
        ("pwByValue",      set()),       # its own copy
        ("pwClearNext",    set()),       # next = pNode->next points at another object
        ("pwPassOn",       set()),       # passed on to pwClearNode: a call (below, S3-22)
    ])
    def test_the_parameters_written(self, params, fn, written):
        assert params[fn]["params"] == written, fn

    def test_a_lambdas_parameter_is_not_its_own(self, params):
        """The walk sees the lambda's `p->length = 0` inside pwLambda; build_metadata keeps
        only pwLambda's own parameters, and it has none."""
        assert params["pwLambda"]["params"] == {"p"}
        assert not params["pwLambda"]["own"]

    def test_nothing_else_is_written(self, params):
        assert not any(p["globals"] or p["members"] for p in params.values())

    def test_a_parameter_passed_on_is_a_call_that_may_write(self, params):
        """`pwClearNode(pNode)`: Phase 2 asks pwClearNode's body (S3-22)."""
        assert params["pwPassOn"]["calls"] == {("pwClearNode", 0, ("param", "pNode"))}
        assert {fn for fn, p in params.items() if p["calls"]} == {"pwPassOn"}


class TestParamWritesDecideDirection:
    """Phase 2 (`derive_directions`) over the parser's facts for the fixture."""

    @pytest.fixture(scope="class")
    def directions(self, params):
        from model_deriver import derive_directions

        from model_deriver import _resolve_call_writes

        functions = {fn: {"qualifiedName": fn, "returnType": p["returnType"],
                          "parameters": [{"name": a} for a in sorted(p["own"])]}
                     for fn, p in params.items()}
        for fn, p in params.items():
            own = p["params"] & p["own"]             # what build_metadata stores
            if own:
                functions[fn]["writesParams"] = sorted(own)
            calls = [{"callee": cn if cn in params else "", "name": cn, "index": ci, tk: tv}
                     for cn, ci, (tk, tv) in sorted(p["calls"])
                     if tk != "param" or tv in p["own"]]     # build_metadata's own-parameter filter
            if calls:
                functions[fn]["callArgWrites"] = calls
        _resolve_call_writes(functions)
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction", [
        ("pwDeleteNode",   "In"),
        ("pwClearNode",    "In"),
        ("pwResetNode",    "In"),
        ("pwFillBuffer",   "In"),
        ("pwStepFill",     "In"),
        ("pwClearViaCopy", "In"),
        ("pwMarkViaRef",   "In"),
        ("pwWalk",         "Out"),
        ("pwByValue",      "Out"),
        ("pwClearNext",    "Out"),
        ("pwPassOn",       "In"),     # pwClearNode writes what it is handed (S3-22)
        ("pwLambda",       "Out"),
    ])
    def test_direction(self, directions, fn, direction):
        assert directions[fn]["direction"] == direction, directions[fn]["directionReason"]

    def test_the_reason_names_the_parameter(self, directions):
        assert directions["pwDeleteNode"]["directionReason"] == \
            "In: writes through parameter(s) pNode."

    def test_a_member_still_comes_first(self):
        from model_deriver import derive_directions

        fns = {"f": {"qualifiedName": "C::touch", "returnType": "void",
                     "writesMembers": ["C::m_n"], "writesParams": ["p"]}}
        derive_directions(fns, {})
        assert fns["f"]["directionReason"].startswith("In: writes member variable(s)")

    def test_a_value_returned_still_means_out(self):
        """Rule 2 is before the write rules: writing through a parameter does not make it In."""
        from model_deriver import derive_directions

        fns = {"f": {"qualifiedName": "C::take", "returnType": "int", "writesParams": ["p"]}}
        derive_directions(fns, {})
        assert fns["f"]["direction"] == "Out"


# ---------------------------------------------------------------------------------------
# A return written as a typedef of void (S3-23; SWE3_WIKI SWE3-UI-05 row 2): libclang spells
# `typedef void VOID;` as written, so the spelling read `VOID` as a value -- `Out: returns a
# value (VOID)` -- before any write was looked at. The parser records the canonical fact,
# `returnsVoid`, where the spelling hides it. Fixture: Direction/VoidReturn.{h,cpp};
# App/Main.cpp calls every function in it.
# ---------------------------------------------------------------------------------------

VR = os.path.join(MW_DIR, "VoidReturn.cpp")


def _void_facts(P, path):
    """{function: {"returnType", "returnsVoid", "writes", "reads"}} for one translation unit."""
    from clang import cindex

    tu = cindex.Index.create().parse(path, args=["-x", "c++", "-std=c++14", f"-I{MW_DIR}"])
    fatal = [d.spelling for d in tu.diagnostics if d.severity >= 3]
    assert not fatal, f"fixture does not compile: {fatal}"
    real = P.is_project_file
    P.is_project_file = lambda _p: True
    try:
        _clear_member_state(P)
        P.visit_definitions(tu.cursor)
        P.visit_global_access(tu.cursor)
        out = {}
        for k, f in P.functions.items():
            out[f["functionName"]] = {
                "returnType": f.get("returnType", ""),
                "returnsVoid": f.get("returnsVoid", False),
                "params": [p.get("type", "") for p in f.get("parameters") or []],
                "writes": sorted(P.global_access_writes.get(k, ())),
                "reads": sorted(P.global_access_reads.get(k, ())),
            }
    finally:
        P.is_project_file = real
        _clear_member_state(P)
    return out


@pytest.fixture(scope="module")
def voids(parser_mod):
    return _void_facts(parser_mod, VR)


class TestVoidTypedefReturn:
    @pytest.mark.parametrize("fn, spelled", [
        ("vrStore", "VOID"),
        ("vrClear", "VOID_T"),   # a typedef of the typedef
        ("vrPeek",  "VOID"),
    ])
    def test_a_typedef_of_void_is_recorded_as_void(self, voids, fn, spelled):
        assert voids[fn]["returnType"] == spelled   # Data Type still prints it as written
        assert voids[fn]["returnsVoid"] is True

    def test_a_pointer_to_void_is_a_value(self, voids):
        assert voids["vrBuffer"]["returnType"] == "VOID *"
        assert not voids["vrBuffer"]["returnsVoid"]

    def test_a_void_parameter_list_is_no_parameter(self, voids):
        """`vrClear(VOID)` takes nothing: the Data Type column says VOID, not a parameter."""
        assert voids["vrClear"]["params"] == voids["vrPeek"]["params"] == []
        assert voids["vrStore"]["params"] == ["int"]

    def test_a_written_void_needs_no_flag(self, parser_mod, tmp_path):
        """`void`, and `#define VOID void` -- libclang spells that return `void` -- say it."""
        src = tmp_path / "written_void.cpp"
        src.write_text("#define MVOID void\nMVOID fMacro(MVOID) {}\nvoid fPlain() {}\n"
                       "int fInt() { return 0; }\n")
        facts = _void_facts(parser_mod, str(src))
        assert facts["fMacro"]["returnType"] == facts["fPlain"]["returnType"] == "void"
        assert not any(facts[fn]["returnsVoid"] for fn in ("fMacro", "fPlain", "fInt"))


class TestVoidTypedefDecidesDirection:
    """Phase 2 (`derive_directions`) over the parser's facts for the fixture."""

    @pytest.fixture(scope="class")
    def directions(self, voids):
        from model_deriver import derive_directions

        functions = {}
        for fn, v in voids.items():
            f = {"qualifiedName": fn, "returnType": v["returnType"]}
            if v["returnsVoid"]:
                f["returnsVoid"] = True
            if v["writes"]:
                f["writesGlobalIds"] = v["writes"]
            if v["reads"]:
                f["readsGlobalIds"] = v["reads"]
            functions[fn] = f
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction, reason", [
        ("vrStore",  "In",  "In: writes global(s) "),
        ("vrClear",  "In",  "In: writes global(s) "),
        ("vrPeek",   "Out", "Out: reads global(s) "),
        ("vrBuffer", "Out", "Out: returns a value (VOID *)."),
    ])
    def test_direction(self, directions, fn, direction, reason):
        assert directions[fn]["direction"] == direction, directions[fn]["directionReason"]
        assert directions[fn]["directionReason"].startswith(reason)

    def test_a_model_parsed_before_the_fact_reads_the_spelling(self):
        """No `returnsVoid` (a version parsed before S3-23): as it was, until a re-parse."""
        from model_deriver import derive_directions

        fns = {"f": {"qualifiedName": "vrStore", "returnType": "VOID", "writesGlobalIds": ["g"]}}
        derive_directions(fns, {})
        assert fns["f"]["directionReason"] == "Out: returns a value (VOID)."


# ---------------------------------------------------------------------------------------
# A call that writes is a write (S3-22; SWE3_WIKI SWE3-UI-05 rows 3-4): a variable handed to
# a call by address or by reference, and the object a non-const method is called on. The
# parser records what each call MAY write (a non-const pointer or reference parameter);
# Phase 2 asks the callee's body, or its declaration when the project has no body for it.
# Fixture: Direction/CallWrites.{h,cpp}, memset and memcpy from ExternalLib/ExtMem.h (outside
# the project, as <string.h> is); App/Main.cpp calls every function in it.
# ---------------------------------------------------------------------------------------

CW = os.path.join(MW_DIR, "CallWrites.cpp")


def _call_facts(P, path):
    """{function name: its entry as build_metadata stores it} for one translation unit:
    globals by qualified name, callees by function name ("" for one outside the project)."""
    from clang import cindex

    tu = cindex.Index.create().parse(path, args=["-x", "c++", "-std=c++14", f"-I{MW_DIR}"])
    fatal = [d.spelling for d in tu.diagnostics if d.severity >= 3]
    assert not fatal, f"fixture does not compile: {fatal}"
    real = P.is_project_file
    P.is_project_file = lambda p: "ExternalLib" not in p.replace("\\", "/")
    try:
        _clear_member_state(P)
        P.visit_definitions(tu.cursor)
        P.visit_global_access(tu.cursor)
        names = {k: f["functionName"] for k, f in P.functions.items()}

        def gname(v):
            return P.globals_data[v]["qualifiedName"]

        out = {}
        for k, f in P.functions.items():
            own = {p.get("name") for p in f.get("parameters") or []}
            calls = []
            for ck, cn, ci, (tk, tv) in sorted(P.call_arg_writes.get(k, ()), key=str):
                if tk == "param" and tv not in own:
                    continue
                calls.append({"callee": names.get(ck, ""), "name": cn, "index": ci,
                              tk: gname(tv) if tk == "global" else tv,
                              **({"virtual": True} if ci < 0 and ck in P.virtual_callees else {})})
            e = {"qualifiedName": f.get("qualifiedName") or f["functionName"],
                 "returnType": f.get("returnType", ""),
                 "parameters": f.get("parameters") or [],
                 "writesGlobalIds": sorted(gname(v) for v in P.global_access_writes.get(k, ())),
                 "readsGlobalIds": sorted(gname(v) for v in P.global_access_reads.get(k, ())),
                 "writesMembers": sorted(P.member_writes.get(k, ())),
                 "writesParams": sorted(P.param_writes.get(k, set()) & own),
                 "callArgWrites": calls}
            out[names[k]] = {kk: v for kk, v in e.items() if v or kk == "returnType"}
    finally:
        P.is_project_file = real
        _clear_member_state(P)
    return out


@pytest.fixture(scope="module")
def calls(parser_mod):
    return _call_facts(parser_mod, CW)


def _bindings(entry):
    return {(b["name"], b["index"], next((k, b[k]) for k in ("global", "member", "param") if k in b))
            for b in entry.get("callArgWrites") or []}


class TestCallArgWrites:
    """What each call MAY write: the arguments taken as a non-const pointer or reference.
    The exact sets -- a pointer to const, a value, memcpy's source stay out."""

    @pytest.mark.parametrize("fn, bindings", [
        ("cwMemset",        {("memset", 0, ("global", "g_cwRec"))}),     # f(&x, N)
        ("cwMemcpy",        {("memcpy", 0, ("global", "g_cwCopy"))}),    # not the const source
        ("cwFillGlobal",    {("cwFill", 0, ("global", "g_cwA"))}),
        ("cwLookGlobal",    {("cwLookOnly", 0, ("global", "g_cwA"))}),   # Phase 2 asks the body
        ("cwPeekGlobal",    set()),                                      # const int *
        ("cwRefGlobal",     {("cwSetRef", 0, ("global", "g_cwB"))}),     # int &
        ("cwLibGlobal",     {("cwLibWrite", 0, ("global", "g_cwB"))}),
        ("cwLibReadGlobal", set()),                                      # const int *
        ("cwFillTable",     {("cwFill", 0, ("global", "g_cwTab"))}),     # an array passed
        ("cwPassOn",        {("cwFill", 0, ("param", "pOut"))}),         # a parameter passed on
        ("cwPassOnGlobal",  {("cwPassOn", 0, ("global", "g_cwC"))}),
        ("cwFillMember",    {("cwFill", 0, ("member", "CwOwner::m_x"))}),
        ("cwClearGlobalList", {("cwClear", -1, ("global", "g_cwList"))}),  # its object
        ("cwTouchGlobalList", {("cwTouch", -1, ("global", "g_cwList"))}),  # Phase 2 asks the body
        ("cwLibResetGlobalList", {("cwLibReset", -1, ("global", "g_cwList"))}),
        ("cwCountGlobalList", set()),                                    # a const method
        ("cwClearVia",      {("cwClear", -1, ("param", "pList"))}),      # what pList points at
        ("cwReset",         {("cwClear", -1, ("member", "CwOwner::m_list"))}),
        ("cwLook",          set()),                                      # a const method
        ("cwFill",          set()),                                      # v is an int
    ])
    def test_the_arguments_a_call_may_write(self, calls, fn, bindings):
        assert _bindings(calls[fn]) == bindings, fn

    def test_a_library_function_is_no_function_of_the_project(self, calls):
        assert "memset" not in calls
        assert [b["callee"] for b in calls["cwMemset"]["callArgWrites"]] == [""]

    def test_a_function_only_declared_is_no_function_of_the_project(self, calls):
        """The parser keeps definitions only: cwLibWrite, declared and never defined, is
        taken at its declaration, like memset."""
        assert "cwLibWrite" not in calls
        assert [b["callee"] for b in calls["cwLibGlobal"]["callArgWrites"]] == [""]


class TestMethodCallWrites:
    """The object a non-const method is called on is a call binding at index -1, for Phase 2
    to decide by the method's body -- not the caller's own write. A const method is not one."""

    @pytest.mark.parametrize("fn", ["cwClearGlobalList", "cwTouchGlobalList", "cwCountGlobalList"])
    def test_a_global_object_is_read_by_name(self, calls, fn):
        assert not calls[fn].get("writesGlobalIds"), fn
        assert calls[fn].get("readsGlobalIds") == ["g_cwList"], fn

    def test_nor_a_member_or_a_parameter_by_itself(self, calls):
        assert not calls["cwReset"].get("writesMembers")
        assert not calls["cwClearVia"].get("writesParams")

    def test_on_its_own_object_is_not_one(self, calls):
        """`m_n = 0` inside CwList::cwClear is its own member, as before."""
        assert calls["cwClear"].get("writesMembers") == ["CwList::m_n"]
        assert not calls["cwTouch"].get("writesMembers")


class TestCallWritesDecideDirection:
    """Phase 2 (`_resolve_call_writes`, the propagation, `derive_directions`) over the parser's
    facts for the fixture."""

    @pytest.fixture(scope="class")
    def derived(self, calls):
        import copy

        from model_deriver import _propagate_global_access, _resolve_call_writes, derive_directions

        functions = copy.deepcopy(calls)
        _resolve_call_writes(functions)
        _propagate_global_access(functions)
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction, reason", [
        ("cwMemset", "In", "In: writes global(s) through a call: g_cwRec (via memset)."),
        ("cwMemcpy", "In", "In: writes global(s) through a call: g_cwCopy (via memcpy)."),
        ("cwFillGlobal", "In", "In: writes global(s) through a call: g_cwA (via cwFill)."),
        ("cwLookGlobal", "Out", "Out: reads global(s) g_cwA but writes none."),
        ("cwPeekGlobal", "Out", "Out: reads global(s) g_cwA but writes none."),
        ("cwRefGlobal", "In", "In: writes global(s) through a call: g_cwB (via cwSetRef)."),
        ("cwLibGlobal", "In", "In: writes global(s) through a call: g_cwB (via cwLibWrite)."),
        ("cwLibReadGlobal", "Out", "Out: reads global(s) g_cwB but writes none."),
        ("cwFillTable", "In", "In: writes global(s) through a call: g_cwTab (via cwFill)."),
        ("cwPassOn", "In", "In: writes through parameter(s) by a call: pOut (via cwFill)."),
        ("cwPassOnGlobal", "In", "In: writes global(s) through a call: g_cwC (via cwPassOn)."),
        ("cwClearGlobalList", "In", "In: writes global(s) through a call: g_cwList (via cwClear)."),
        ("cwCountGlobalList", "Out", "Out: reads global(s) g_cwList but writes none."),
        ("cwTouchGlobalList", "Out", "Out: reads global(s) g_cwList but writes none."),
        ("cwLibResetGlobalList", "In",
         "In: writes global(s) through a call: g_cwList (via cwLibReset)."),
        ("cwClearVia", "In", "In: writes through parameter(s) by a call: pList (via cwClear)."),
        ("cwReset", "In", "In: writes member variable(s) through a call: m_list (via cwClear)."),
        ("cwLook", "Out", "Out: accesses no globals (reads none, writes none)."),
        ("cwFillMember", "In", "In: writes member variable(s) through a call: m_x (via cwFill)."),
    ])
    def test_direction(self, derived, fn, direction, reason):
        assert (derived[fn]["direction"], derived[fn]["directionReason"]) == (direction, reason)

    def test_memcpys_source_is_read_not_written(self, derived):
        assert derived["cwMemcpy"]["writesByCall"] == [
            {"callee": "", "name": "memcpy", "index": 0, "global": "g_cwCopy"}]
        assert "g_cwRec" in derived["cwMemcpy"]["readsGlobalIds"]

    def test_the_body_decides_over_the_declaration(self, derived):
        """cwLookOnly takes `int *` but only reads through it: no write."""
        assert "writesByCall" not in derived["cwLookGlobal"]

    def test_a_write_through_a_call_reaches_the_callers(self, derived):
        """runCallWriteTests is not here, so: cwPassOnGlobal's g_cwC is in its transitive set."""
        assert derived["cwPassOnGlobal"]["writesGlobalIdsTransitive"] == ["g_cwC"]


class TestResolveCallWrites:
    """`_resolve_call_writes` on its own: recomputed every run, never kept."""

    def _fns(self, writes):
        return {
            "caller": {"qualifiedName": "caller", "returnType": "void",
                       "callArgWrites": [{"callee": "fill", "name": "fill", "index": 0,
                                          "global": "g"}],
                       "writesByCall": [{"callee": "fill", "name": "fill", "index": 0,
                                         "global": "g"}]},      # last run's verdict
            "fill": {"qualifiedName": "fill", "returnType": "void",
                     "parameters": [{"name": "p", "type": "int *"}],
                     **({"writesParams": ["p"]} if writes else {})},
        }

    def test_a_callee_that_stops_writing_takes_the_callers_write_with_it(self):
        from model_deriver import _resolve_call_writes

        fns = self._fns(writes=False)
        _resolve_call_writes(fns)
        assert "writesByCall" not in fns["caller"]

    def test_a_callee_that_writes(self):
        from model_deriver import _resolve_call_writes

        fns = self._fns(writes=True)
        _resolve_call_writes(fns)
        assert fns["caller"]["writesByCall"][0]["global"] == "g"

    @staticmethod
    def _object(**caller):
        """A method `m` called on the global g's object, as `g.m()`: index -1."""
        b = {"callee": "m", "name": "m", "index": -1, "global": "g"}
        return {"caller": {"qualifiedName": "caller", "returnType": "void",
                           "callArgWrites": [b], **caller}}

    @pytest.mark.parametrize("method, written", [
        ({"writesMembers": ["C::n"]}, True),                 # its body writes a member
        ({}, False),                                         # non-const, writes nothing
        ({"selfCallIds": ["helper"]}, True),                 # through its own helper
    ])
    def test_the_object_by_the_methods_body(self, method, written):
        from model_deriver import _resolve_call_writes

        fns = self._object()
        fns["m"] = {"qualifiedName": "C::m", "returnType": "void", **method}
        fns["helper"] = {"qualifiedName": "C::helper", "returnType": "void",
                         "writesMembers": ["C::n"]}
        _resolve_call_writes(fns)
        assert ("writesByCall" in fns["caller"]) is written

    def test_a_method_with_no_body_is_taken_at_its_declaration(self):
        """The parser kept only the non-const ones: a library class's `clear()` writes."""
        from model_deriver import _resolve_call_writes

        fns = self._object()
        fns["caller"]["callArgWrites"][0]["callee"] = ""
        _resolve_call_writes(fns)
        assert fns["caller"]["writesByCall"][0]["global"] == "g"

    @pytest.mark.parametrize("override_writes, written", [(False, False), (True, True)])
    def test_a_virtual_call_by_the_overrides_it_reaches(self, override_writes, written):
        """`op->apply()` on a pure virtual method: the overrides the call graph spread it to,
        same name, decide; a method of another name the caller calls does not."""
        from model_deriver import _resolve_call_writes

        fns = self._object(callsIds=["D::m", "other"])
        b = fns["caller"]["callArgWrites"][0]
        b.update(callee="", virtual=True)
        fns["D::m"] = {"qualifiedName": "D::m", "returnType": "void",
                       **({"writesMembers": ["D::n"]} if override_writes else {})}
        fns["other"] = {"qualifiedName": "C::other", "returnType": "void",
                        "writesMembers": ["C::n"]}
        _resolve_call_writes(fns)
        assert ("writesByCall" in fns["caller"]) is written

    def test_a_value_returned_still_means_out(self):
        """Rule 2 is before the write rules."""
        from model_deriver import derive_directions

        fns = {"f": {"qualifiedName": "f", "returnType": "int",
                     "writesByCall": [{"callee": "", "name": "memset", "index": 0, "global": "g"}]}}
        derive_directions(fns, {})
        assert fns["f"]["direction"] == "Out"


# ---------------------------------------------------------------------------------------
# A local pointer moved along an array (S3-31, SWE3_WIKI SWE3-UI-05): `p = g.a + i`,
# `p = &g.a[0] + i` and `q = p + 1` point into g as `p = &g.a[i]` does, so a write through
# them is a write to g. Fixture: Direction/PointerSteps.{h,cpp}; App/Main.cpp calls every
# public method.
# ---------------------------------------------------------------------------------------

PS = os.path.join(MW_DIR, "PointerSteps.cpp")


@pytest.fixture(scope="module")
def steps(parser_mod):
    return _call_facts(parser_mod, PS)


class TestPointerSteps:
    """Every method's EXACT writes: a read through a moved pointer and a distance stay out."""

    @pytest.mark.parametrize("fn, written, members", [
        ("psPutPlus",     ["PsStore::s_block"], []),    # p = s_block.a + i
        ("psPutAddrPlus", ["PsStore::s_block"], []),    # p = &s_block.a[0] + i
        ("psPutNext",     ["PsStore::s_block"], []),    # q = p + 1
        ("psPutFromEnd",  ["g_psTab"], []),             # p = g_psTab + 8 - i
        ("psPutRow",      [], ["PsSteps::m_rows"]),     # p = m_rows + i
        ("psClearFrom",   [], []),                      # through memset (below)
        ("psMeasure",     ["g_psGap"], []),             # q - p is a distance
        ("psPeekPlus",    [], []),                      # reads through p = g_psTab + i
    ])
    def test_the_variables_written(self, steps, fn, written, members):
        assert steps[fn].get("writesGlobalIds", []) == written, fn
        assert steps[fn].get("writesMembers", []) == members, fn

    def test_a_moved_pointer_handed_to_a_call(self, steps):
        """`memset(g_psTab + i, 0, n)` writes g_psTab (S3-22)."""
        assert _bindings(steps["psClearFrom"]) == {("memset", 0, ("global", "g_psTab"))}
        assert {fn for fn, e in steps.items() if e.get("callArgWrites")} == {"psClearFrom"}

    def test_a_read_through_a_moved_pointer_stays_a_read(self, steps):
        assert steps["psPeekPlus"]["readsGlobalIds"] == ["g_psTab"]


class TestPointerStepsDecideDirection:
    """Phase 2 over the parser's facts for the fixture."""

    @pytest.fixture(scope="class")
    def derived(self, steps):
        import copy

        from model_deriver import _propagate_global_access, _resolve_call_writes, derive_directions

        functions = copy.deepcopy(steps)
        _resolve_call_writes(functions)
        _propagate_global_access(functions)
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction, reason", [
        ("psPutPlus", "In", "In: writes global(s) PsStore::s_block directly."),
        ("psPutAddrPlus", "In", "In: writes global(s) PsStore::s_block directly."),
        ("psPutNext", "In", "In: writes global(s) PsStore::s_block directly."),
        ("psPutFromEnd", "In", "In: writes global(s) g_psTab directly."),
        ("psPutRow", "In", "In: writes member variable(s) m_rows directly."),
        ("psClearFrom", "In", "In: writes global(s) through a call: g_psTab (via memset)."),
        ("psMeasure", "In", "In: writes global(s) g_psGap directly."),
    ])
    def test_direction(self, derived, fn, direction, reason):
        assert (derived[fn]["direction"], derived[fn]["directionReason"]) == (direction, reason)

    def test_a_value_returned_is_out_before_the_reads(self, derived):
        assert derived["psPeekPlus"]["direction"] == "Out"


# ---------------------------------------------------------------------------------------
# A write inside a macro and a whole-object `=` (S3-21, SWE3_WIKI SWE3-UI-05): libclang names
# the operator; the tokens of a macro's expansion are the macro's own text, so the `=` of
# `MX_SET_FLAG(g_x)` was never found. A struct `=` in C++ is a call of operator=. Fixture:
# Direction/MacroWrites.{h,cpp}; App/Main.cpp calls every function.
# ---------------------------------------------------------------------------------------

MX = os.path.join(MW_DIR, "MacroWrites.cpp")


@pytest.fixture(scope="module")
def macros(parser_mod):
    return _call_facts(parser_mod, MX)


def _written(entry):
    return (entry.get("writesGlobalIds", []), entry.get("writesMembers", []),
            entry.get("writesParams", []))


class TestMacroAndObjectWrites:
    """Every function's EXACT writes: a macro that only reads and a copy into a local stay out."""

    @pytest.mark.parametrize("fn, globals_, members, params", [
        ("mxRaiseFlag",    ["g_mxFlag"], [], []),            # ((x) = 1)
        ("mxBump",       ["g_mxCount"], [], []),           # ((x)++)
        ("mxClear",      ["g_mxCount"], [], []),           # x = 0
        ("mxLook",       [], [], []),                      # ((x) + 1): a read
        ("mxFillThrough", [], [], ["pOut"]),                # (*(p)) = 1
        ("mxTakeRec",    ["g_mxRec"], [], []),             # g_mxRec = rec
        ("mxGiveRec",    [], [], ["pOut"]),                # *pOut = g_mxRec
        ("mxCopyLocal",  [], [], []),                      # r = g_mxRec, r a local
        ("mxTake",       [], ["MxOwner::m_rec"], []),      # m_rec = rec
        ("mxMark",       [], ["MxOwner::m_n"], []),        # MX_SET_FLAG(m_n)
    ])
    def test_the_variables_written(self, macros, fn, globals_, members, params):
        assert _written(macros[fn]) == (globals_, members, params), fn

    def test_a_set_is_no_read(self, macros):
        """`MX_SET_FLAG(g_x)` reads g_x no more than `g_x = 1;` does."""
        assert "readsGlobalIds" not in macros["mxRaiseFlag"]

    @pytest.mark.parametrize("fn, read", [
        ("mxLook", ["g_mxCount"]), ("mxCopyLocal", ["g_mxRec"]), ("mxGiveRec", ["g_mxRec"]),
        ("mxTakeRec", []),
    ])
    def test_the_right_side_is_read(self, macros, fn, read):
        assert macros[fn].get("readsGlobalIds", []) == read, fn

    def test_without_operator_kinds_the_tokens_decide(self, parser_mod, monkeypatch, tmp_path):
        """A libclang older than 17 names no operator: a plain `=` and `++` are still found."""
        src = tmp_path / "plain.cpp"
        src.write_text("int g_a;\nint g_b;\nvoid f() { g_a = 1; g_b++; }\n")
        monkeypatch.setattr(parser_mod, "_binary_op", lambda _c: None)
        monkeypatch.setattr(parser_mod, "_unary_op", lambda _c: None)
        assert _call_facts(parser_mod, str(src))["f"]["writesGlobalIds"] == ["g_a", "g_b"]


class TestMacroWritesDecideDirection:
    """Phase 2 over the parser's facts for the fixture."""

    @pytest.fixture(scope="class")
    def derived(self, macros):
        import copy

        from model_deriver import _propagate_global_access, _resolve_call_writes, derive_directions

        functions = copy.deepcopy(macros)
        _resolve_call_writes(functions)
        _propagate_global_access(functions)
        derive_directions(functions, {})
        return functions

    @pytest.mark.parametrize("fn, direction", [
        ("mxRaiseFlag", "In"), ("mxBump", "In"), ("mxClear", "In"), ("mxLook", "Out"),
        ("mxFillThrough", "In"), ("mxTakeRec", "In"), ("mxGiveRec", "In"), ("mxCopyLocal", "Out"),
        ("mxTake", "In"), ("mxMark", "In"),
    ])
    def test_direction(self, derived, fn, direction):
        assert derived[fn]["direction"] == direction, derived[fn].get("directionReason")
